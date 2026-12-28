"""Build the organic cotton hoodie foreground for ecoinvent 3.8 cut-off.

Amounts come from the annex (Tables 6-12) of GreenDelta's "LCA Case Study:
Organic cotton sweater" (Loubert, 2022). The package holds foreground entities
only; every background input is a reference pinned in providers.json.
"""
import json
import sys
import uuid
from pathlib import Path

import olca_schema as o
from olca_schema import units

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from ld_dir import write_ld_dir

CASE_DIR = Path(__file__).resolve().parent
NAMESPACE = uuid.UUID("5d0f1b0e-6f43-4c55-9a53-0d6a0c1f7c38")
LAST_CHANGE = "2026-12-28T00:00:00Z"
CATEGORY = "Organic cotton hoodie"

MANIFEST = json.loads((CASE_DIR / "providers.json").read_text())
PROVIDERS = MANIFEST["providers"]
ELEMENTARY = MANIFEST["elementary_flows"]
SCENARIOS = json.loads((CASE_DIR / "expected.json").read_text())["scenarios"]

LOCATIONS = {
    "IN": ("13b5bfe9-6f3e-3fe4-91c9-f66f4a582adf", "India"),
    "DE": ("5f02f088-9301-3d7b-a1ac-972c11bf3e7d", "Germany"),
    "GLO": ("56bca136-90bb-3a77-9abb-7ce558af711e", "Global"),
}


def uid(name):
    return str(uuid.uuid5(NAMESPACE, name))


def process_ref(id_, name):
    return o.Ref(
        id=id_, ref_type=o.RefType.Process, name=name,
        process_type=o.ProcessType.UNIT_PROCESS,
    )


def flow_ref(id_, name, flow_type):
    return o.Ref(id=id_, ref_type=o.RefType.Flow, name=name, flow_type=flow_type)


def exchange(flow, unit, amount, is_input, formula=None, provider=None):
    return o.Exchange(
        flow=flow, amount=amount, amount_formula=formula,
        unit=units.unit_ref(unit), flow_property=units.property_ref(unit),
        is_input=is_input, is_quantitative_reference=False,
        default_provider=provider,
    )


def background(key, amount, formula=None):
    """Product input, or waste output, handled by an ecoinvent process."""
    p = PROVIDERS[key]
    waste = p.get("waste", False)
    activity = p.get("activity", f"market for {p['flow_name']}")
    return exchange(
        flow_ref(
            p["flow_uuid"], p["flow_name"],
            o.FlowType.WASTE_FLOW if waste else o.FlowType.PRODUCT_FLOW,
        ),
        p["unit"], amount, not waste, formula,
        process_ref(p["process_uuid"], f"{activity} | {p['flow_name']} | Cutoff, U"),
    )


def elementary(key, amount, is_input):
    e = ELEMENTARY[key]
    return exchange(
        flow_ref(e["flow_uuid"], e["flow_name"], o.FlowType.ELEMENTARY_FLOW),
        e["unit"], amount, is_input,
    )


def product(name, unit):
    return o.Flow(
        id=uid(f"flow:{name}"), last_change=LAST_CHANGE, name=name,
        category=CATEGORY, flow_type=o.FlowType.PRODUCT_FLOW,
        flow_properties=[
            o.FlowPropertyFactor(
                conversion_factor=1.0, is_ref_flow_property=True,
                flow_property=units.property_ref(unit),
            )
        ],
    )


FLOWS, PROCESSES = [], {}


def process(name, location, output, unit, inputs, parameters=(), description=""):
    """Create a process with one unit of `output` as quantitative reference."""
    flow = product(output, unit)
    FLOWS.append(flow)
    reference = exchange(
        flow_ref(flow.id, flow.name, flow.flow_type), unit, 1.0, False
    )
    reference.is_quantitative_reference = True
    exchanges = [reference, *inputs]
    for internal_id, item in enumerate(exchanges, start=1):
        item.internal_id = internal_id
    loc_id, loc_name = LOCATIONS[location]
    result = o.Process(
        id=uid(f"process:{name}"), last_change=LAST_CHANGE, name=name,
        category=CATEGORY, description=description,
        process_type=o.ProcessType.UNIT_PROCESS,
        location=o.Ref(id=loc_id, ref_type=o.RefType.Location, name=loc_name),
        exchanges=exchanges, last_internal_id=len(exchanges),
        parameters=[
            o.Parameter(
                id=uid(f"parameter:{name}:{key}"), last_change=LAST_CHANGE,
                name=key, value=value,
                description=text, is_input_parameter=True,
                parameter_scope=o.ParameterScope.PROCESS_SCOPE,
            )
            for key, value, text in parameters
        ],
    )
    PROCESSES[name] = result
    return result


def from_process(proc, amount, formula=None):
    """Input of another foreground process's product."""
    ref = proc.exchanges[0]
    return exchange(
        ref.flow, ref.unit.name, amount, True, formula,
        process_ref(proc.id, proc.name),
    )


yarn = process(
    "Yarn production, organic cotton", "IN", "Yarn, organic cotton", "kg",
    [
        background("organic_fibre", 1.05),
        background("electricity_in_low", 2.24),
        background("diesel_generator", 0.0637),
        background("building_hall", 1.61e-5),
        background("lubricating_oil", 1.73e-4),
        background("waste_mineral_oil", 1.73e-4),
        background("waste_textile", 0.05),
        elementary("well_water", 1e-4, True),
        elementary("water_to_air_urban", 1e-4, False),
    ],
    description="Report Table 12 (captioned 'textile production' in the report).",
)

fabric = process(
    "Knitting and dyeing, organic cotton", "IN",
    "Knit fabric, organic cotton", "kg",
    [
        from_process(yarn, 1.025),
        background("batch_dyeing", 1.0),
        background("electricity_in_low", 1.659),
        background("diesel_generator", 0.185937),
        background("building_hall", 3.85e-5),
        background("lubricating_oil", 4.9e-4),
        background("waste_mineral_oil", 4.9e-4),
        background("waste_textile", 0.025),
    ],
    description="Report Table 11 (captioned 'yarn production' in the report).",
)

manufacturing = process(
    "Hoodie manufacturing", "IN", "Manufactured hoodie", "Item(s)",
    [
        from_process(fabric, 0.70624 * 1.118, "0.70624*1.118"),
        background("brass", 0.02052),
        background("metal_working", 0.02052),
        background("polyester_resin", 0.02324),
        background("electricity_in_west", 2.472, "2.472*western_grid"),
        background("electricity_in_east", 0.0, "2.472*eastern_grid"),
        background("lorry", 0.70624 * 1.118 * 0.001 * 50, "0.70624*1.118*0.001*50"),
        background("waste_textile", 0.118 * 0.70624, "0.118*0.70624"),
    ],
    parameters=[
        ("western_grid", 1.0, "1 = made in Maharashtra (base case), else 0"),
        ("eastern_grid", 0.0, "1 = made in Odisha, else 0"),
    ],
    description="Report Table 6. Zipper (brass) 20.52 g, resin 23.24 g.",
)

distribution = process(
    "Hoodie distribution", "GLO", "Hoodie distribution to Berlin", "Item(s)",
    [
        background("ldpe_film", 0.1),
        background("barge", (8.38 + 4.93) * 0.75 * 0.001, "(8.38+4.93)*0.75*0.001"),
        background("lorry", 0.75),
        background("container_ship", 11401.18 * 0.75 * 0.001, "11401.18*0.75*0.001"),
        background("waste_polyethylene", 0.1),
    ],
    description=(
        "Report Table 7, with two unit typos corrected: packaging film is in "
        "kg and sea transport is in t*km."
    ),
)

washing = process(
    "Clothes washing", "DE", "Washed clothes", "kg",
    [
        background("electricity_de", 0.32, "wash_electricity"),
        background("electricity_de", 0.0, "0.73*tumble_dryer"),
        background("surfactant", 0.011428571),
        background("tap_water", 13.0),
        background("wastewater", 0.01248),
        elementary("water_to_air", 0.00052, False),
    ],
    parameters=[
        ("wash_electricity", 0.32, "kWh per kg: 0.19 at 40 C, 0.32 at 60 C, 0.41 at 90 C"),
        ("tumble_dryer", 0.0, "1 = tumble-dried, 0 = air-dried (base case)"),
    ],
    description="Report Table 8, per kg of machine capacity washed.",
)

end_of_life = process(
    "Hoodie end of life", "DE", "Hoodie disposal", "Item(s)",
    [background("municipal_waste", 0.75)],
    description="Report Table 9. Municipal waste; no reuse or recycling.",
)

life_cycle = process(
    "Hoodie life cycle", "GLO", "Hoodie, used for 1 year", "Item(s)",
    [
        from_process(manufacturing, 1.0),
        from_process(distribution, 1.0),
        from_process(washing, 52 * 0.75 * 6 / 3.8, "washes*0.75*6/filling"),
        from_process(end_of_life, 1.0),
    ],
    parameters=[
        ("washes", 52.0, "Number of washes in the year"),
        ("filling", 3.8, "kg of clothes per load in a 6 kg machine"),
    ],
    description=(
        "Report Table 10. One 750 g organic cotton 2XL hoodie, made in India, "
        "used in Berlin for one year, washed weekly at 60 C and air-dried."
    ),
)


def parameter_sets():
    sets = []
    for name, scenario in SCENARIOS.items():
        redefs = []
        for proc in PROCESSES.values():
            for parameter in proc.parameters:
                value = scenario["parameters"].get(parameter.name, parameter.value)
                redefs.append(
                    o.ParameterRedef(
                        name=parameter.name, value=value,
                        context=process_ref(proc.id, proc.name),
                    )
                )
        sets.append(
            o.ParameterRedefSet(
                name=name, is_baseline=name == "Base case", parameters=redefs
            )
        )
    return sets


links, linked = [], {}
for proc in PROCESSES.values():
    linked[proc.id] = process_ref(proc.id, proc.name)
    for item in proc.exchanges:
        if item.default_provider is None:
            continue
        linked.setdefault(item.default_provider.id, item.default_provider)
        links.append(
            o.ProcessLink(
                provider=item.default_provider, flow=item.flow,
                process=process_ref(proc.id, proc.name),
                exchange=o.ExchangeRef(internal_id=item.internal_id),
            )
        )

system = o.ProductSystem(
    id=uid("product-system:hoodie"), last_change=LAST_CHANGE,
    name="Organic cotton hoodie - ecoinvent 3.8 cut-off (foreground seed)",
    category=CATEGORY,
    description=(
        "INCOMPLETE UNTIL EXPANDED: holds only the foreground and its direct "
        "ecoinvent links. Complete the supply chain, or create a new product "
        "system from 'Hoodie life cycle', before calculating."
    ),
    ref_process=process_ref(life_cycle.id, life_cycle.name),
    ref_exchange=o.ExchangeRef(internal_id=1),
    target_amount=1.0,
    target_flow_property=units.property_ref("Item(s)"),
    target_unit=units.unit_ref("Item(s)"),
    processes=list(linked.values()), process_links=links,
    parameter_sets=parameter_sets(),
)

# Unit groups are deliberately not exported: ecoinvent already has the full
# ones, and importing a reduced copy could overwrite them.
ld_dir = CASE_DIR / "olca_ld"
write_ld_dir(ld_dir, [*FLOWS, *PROCESSES.values(), system])

print("Wrote", ld_dir)
print("Life cycle process id:", life_cycle.id)
print("Product system id:", system.id)
