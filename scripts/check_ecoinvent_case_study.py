"""Check an ecoinvent-backed case study with an installed openLCA desktop app.

Imports the foreground JSON-LD into a disposable copy of the licensed ecoinvent
database, checks that every reference resolves, completes the supply chain,
calculates each scenario, and compares it with expected.json. The .zolca file
and your own openLCA databases are never modified.

    python scripts/check_ecoinvent_case_study.py <case dir> [--database FILE]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
LOGBACK = """<configuration>
<appender name="E" class="ch.qos.logback.core.ConsoleAppender"><target>System.err</target>
<encoder><pattern>%level %logger{0} %msg%n</pattern></encoder></appender>
<root level="WARN"><appender-ref ref="E"/></root></configuration>
"""


def zip_dir(source: Path, target: Path) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
        for path in sorted(source.rglob("*.json")):
            package.write(path, path.relative_to(source).as_posix())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def one(root: Path, pattern: str) -> Path:
    matches = sorted(root.glob(pattern))
    if not matches:
        raise SystemExit(f"{pattern} not found under {root}")
    return matches[-1]


def run_openlca(app: Path, work: Path, database: Path, request: dict, ld_dir: Path):
    java = next(
        (p for p in sorted(app.glob("jre/**/bin/java*")) if p.stem == "java"), None
    )
    if java is None:
        raise SystemExit(f"No bundled Java runtime under {app}")
    request["mkl_dir"] = str(one(app, "olca-mkl-*").parent)
    package, asked, result = (work / n for n in ("case.zip", "request.json", "result.json"))
    zip_dir(ld_dir, package)
    asked.write_text(json.dumps(request))
    (work / "logback.xml").write_text(LOGBACK)
    libs = one(app, "plugins/olca-app_*") / "libs"
    subprocess.run(
        [
            str(java), "-Xmx" + os.environ.get("OPENLCA_TEST_MEMORY", "3g"),
            f"-Dlogback.configurationFile={work / 'logback.xml'}",
            "-Dpython.cachedir.skip=true",
            "-cp", str(libs / "*"), "org.python.util.jython",
            str(SCRIPTS / "openlca_ecoinvent_worker.py"),
            str(database), str(package), str(asked), str(result),
        ],
        check=True, cwd=work,
    )
    return json.loads(result.read_text())


def check_references(processes: list, result: dict) -> list:
    """Every flow, unit and provider in the package must resolve after import."""
    own_flows = {
        e["flow"]["@id"] for p in processes for e in p["exchanges"]
        if e.get("isQuantitativeReference")
    }
    actual = {(e["process"], e["internal_id"]): e for e in result["exchanges"]}
    errors = []
    for process in processes:
        for e in process["exchanges"]:
            found = actual.get((process["@id"], e["internalId"]))
            label = f"{process['name']} / {e['flow']['name']}"
            if found is None:
                errors.append(f"{label}: exchange missing after import")
                continue
            if found["flow"] != e["flow"]["@id"]:
                errors.append(f"{label}: flow not resolved")
            elif e["flow"]["@id"] not in own_flows and not found["known_flow"]:
                errors.append(f"{label}: flow is not in the background database")
            if found["unit"] != e["unit"]["@id"]:
                errors.append(f"{label}: unit not resolved")
            if found["provider"] != e.get("defaultProvider", {}).get("@id"):
                errors.append(f"{label}: provider not resolved")
    if len(actual) != sum(len(p["exchanges"]) for p in processes):
        errors.append("exchange count differs after import")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case_dir", type=Path)
    parser.add_argument("--database", type=Path)
    parser.add_argument(
        "--openlca", type=Path,
        default=Path(os.environ.get(
            "OPENLCA_APP", "/Applications/openLCA.app/Contents/Eclipse"
        )),
        help="folder holding openLCA's 'plugins' and 'jre' directories",
    )
    parser.add_argument("--save", type=Path, help="write all calculated scores here")
    args = parser.parse_args()

    case_dir = args.case_dir.resolve()
    expected = json.loads((case_dir / "expected.json").read_text())
    background = json.loads((case_dir / "providers.json").read_text())["background"]
    archive = args.database or (
        ROOT / "source_data" / "ecoinvent" / background["openlca_database"]
    )
    if not archive.is_file():
        raise SystemExit(f"Database not found: {archive} (use --database)")
    if sha256(archive) != background["openlca_database_sha256"]:
        raise SystemExit(f"Unexpected checksum for {archive}")

    ld_dir = case_dir / "olca_ld"
    processes = [json.loads(p.read_text()) for p in sorted(ld_dir.glob("processes/*.json"))]
    system = json.loads(one(ld_dir, "product_systems/*.json").read_text())
    work = Path(tempfile.mkdtemp(prefix="lca-ecoinvent-"))
    try:
        with zipfile.ZipFile(archive) as zolca:
            zolca.extractall(work / "database")
        result = run_openlca(
            args.openlca, work, work / "database",
            {
                "process_ids": [p["@id"] for p in processes],
                "system_id": system["@id"],
                "method_name": expected["method_name"],
                "scenarios": list(expected["scenarios"]),
            },
            ld_dir,
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if args.save:
        args.save.write_text(json.dumps(result["scores"], indent=2, sort_keys=True))

    errors = check_references(processes, result)
    print(
        f"References: {len(result['exchanges'])} exchanges, {len(errors)} unresolved. "
        f"System: {result['seed_processes']} -> {result['system_processes']} processes"
    )
    if result["system_processes"] <= result["seed_processes"]:
        errors.append("ecoinvent's upstream supply chain was not included")

    base = result["scores"]["Base case"]
    published_tol = expected.get("published_relative_tolerance", 0.01)
    points_tol = expected.get("published_change_tolerance_points", 1.0)
    regression_tol = expected.get("openlca_relative_tolerance", 1e-6)
    exceptions = expected.get("known_differences", {})
    for name, scenario in expected["scenarios"].items():
        scores = result["scores"][name]
        print(f"\n{name}")
        for category, value in scenario.get("published_scores", {}).items():
            off = scores[category] / value - 1
            ok = abs(off) <= published_tol
            known = category in exceptions
            print(f"  {category:36} report {value:<10.4g} got {scores[category]:<10.4g} "
                  f"{off:+7.1%} {'OK' if ok else 'known' if known else 'DIFF'}")
            if not ok and not known:
                errors.append(f"{name} / {category}: {off:+.1%} from the report")
        for category, value in scenario.get("published_change_percent", {}).items():
            change = 100 * (scores[category] / base[category] - 1)
            ok = abs(change - value) <= points_tol
            print(f"  {category:36} report {value:+7.1f}%   got {change:+7.1f}% "
                  f"{'OK' if ok else 'DIFF'}")
            if not ok:
                errors.append(f"{name} / {category}: {change:+.1f}% vs {value:+.1f}%")
        for category, value in scenario.get("scores", {}).items():
            if not math.isclose(scores[category], value, rel_tol=regression_tol):
                errors.append(f"{name} / {category}: {scores[category]} != saved {value}")

    if errors:
        print("\nFAIL\n  " + "\n  ".join(errors))
        raise SystemExit(1)
    print(f"\nPASS ecoinvent/{case_dir.name}")


if __name__ == "__main__":
    main()
