"""Jython worker for check_ecoinvent_case_study.py; not run directly.

Arguments: <database dir> <JSON-LD zip> <request json> <result json>
"""
import json
import sys

from java.io import File
from org.openlca.core.database import Derby, FlowDao, ImpactMethodDao
from org.openlca.core.database import ProcessDao, ProductSystemDao
from org.openlca.core.database.upgrades import Upgrades
from org.openlca.core.math import SystemCalculator
from org.openlca.core.matrix import ProductSystemBuilder
from org.openlca.core.matrix.linking import LinkingConfig, ProviderLinking
from org.openlca.core.matrix.solvers.mkl import MKL, MKLSolver
from org.openlca.core.model import CalculationSetup
from org.openlca.jsonld import ZipStore
from org.openlca.jsonld.input import JsonImport

db_dir, package, request_path, result_path = sys.argv[1:5]
with open(request_path) as stream:
    request = json.load(stream)

if not MKL.loadFrom(File(request["mkl_dir"])):
    raise RuntimeError("Could not load openLCA's MKL solver")

db = Derby(File(db_dir))
try:
    Upgrades.on(db)
    background_flows = set(d.refId for d in FlowDao(db).getDescriptors())
    store = ZipStore.open(File(package))
    JsonImport(store, db).run()
    store.close()

    processes = ProcessDao(db)
    exchanges = []
    for ref_id in request["process_ids"]:
        process = processes.getForRefId(ref_id)
        for e in process.exchanges:
            provider = None
            if e.defaultProviderId:
                d = processes.getDescriptor(e.defaultProviderId)
                provider = d.refId if d is not None else None
            exchanges.append({
                "process": process.refId,
                "internal_id": e.internalId,
                "flow": e.flow.refId if e.flow is not None else None,
                "known_flow": e.flow is not None and e.flow.refId in background_flows,
                "unit": e.unit.refId if e.unit is not None else None,
                "provider": provider,
            })

    config = LinkingConfig().providerLinking(ProviderLinking.PREFER_DEFAULTS)
    # copy(): Jython cannot wrap the lazy-loading set of the stored system.
    system = ProductSystemDao(db).getForRefId(request["system_id"]).copy()
    seed_size = system.processes.size()
    ProductSystemBuilder(db, config).autoComplete(system)

    method = [
        m for m in ImpactMethodDao(db).getAll() if m.name == request["method_name"]
    ]
    if len(method) != 1:
        raise RuntimeError("Expected one impact method, found %d" % len(method))

    scores = {}
    for scenario in request["scenarios"]:
        parameter_set = [s for s in system.parameterSets if s.name == scenario]
        if len(parameter_set) != 1:
            raise RuntimeError("No parameter set for scenario " + scenario)
        setup = (
            CalculationSetup.of(system)
            .withImpactMethod(method[0])
            .withParameters(parameter_set[0].parameters)
        )
        result = SystemCalculator(db).withSolver(MKLSolver()).calculateLazy(setup)
        scores[scenario] = dict(
            (v.impact().name, v.value()) for v in result.getTotalImpacts()
        )
        result.dispose()

    with open(result_path, "w") as stream:
        json.dump({
            "exchanges": exchanges,
            "seed_processes": seed_size,
            "system_processes": system.processes.size(),
            "scores": scores,
        }, stream)
finally:
    db.close()
