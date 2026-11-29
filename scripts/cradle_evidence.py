"""Convert actual pytest JUnit results and execute a small, model-free build notebook."""
import contextlib
import hashlib
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(xml_path):
    suite = ElementTree.parse(xml_path).getroot().find("testsuite")
    rows = []
    for case in suite.findall("testcase"):
        status = "failed" if case.find("failure") is not None or case.find("error") is not None else "skipped" if case.find("skipped") is not None else "passed"
        rows.append({"test": case.attrib["classname"]+"::"+case.attrib["name"], "status": status, "seconds": float(case.attrib.get("time", 0))})
    paths = sorted([*ROOT.joinpath("cradle").rglob("*.py"), ROOT / "cradle/frontend/index.html", ROOT / "tests/test_cradle.py", ROOT / "app.py"])
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    for filename, results in (("cradle-tests.json", [r for r in rows if "test_cradle." in r["test"] or "test_cradle::" in r["test"]]), ("cradle-regression.json", rows)):
        report = {"recorded_at": datetime.now(timezone.utc).isoformat(), "method": "pytest; actual SDK calls mocked at HTTP transport; no live model calls",
                  "command": "python -m pytest tests -q -m 'not integration' --junitxml=cradle-all-tests.xml",
                  "scope": "Cradle contract cases" if filename == "cradle-tests.json" else "Existing shopper tests plus Cradle; 1 opt-in integration case deselected",
                  "source_sha256": hashes, "counts": {s: sum(r["status"] == s for r in results) for s in ("passed", "failed", "skipped")},
                  "cases": results, "not_established": ["Live model interpretation accuracy", "Vision/label extraction accuracy", "Care recommendation suitability", "Production service reliability"]}
        (ROOT / "results" / filename).write_text(json.dumps(report, indent=2)+"\n")
    cells = []
    def markdown(text):
        cells.append({"cell_type": "markdown", "id": f"cradle-{len(cells)}", "metadata": {}, "source": text.splitlines(keepends=True)})
    namespace = {}
    def code(source):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(source, "cradle_notebook", "exec"), namespace)
        cells.append({"cell_type": "code", "id": f"cradle-{len(cells)}", "metadata": {}, "source": source.splitlines(keepends=True),
                      "execution_count": sum(c["cell_type"] == "code" for c in cells)+1,
                      "outputs": [{"name": "stdout", "output_type": "stream", "text": out.getvalue().splitlines(keepends=True)}]})
    markdown("# Cradle: inspect the build\n\nExecuted, model-free walkthrough of the real record, calculation, and action functions. No paid API calls. Synthetic example data. The live Understand panel shows individual requests; the evaluation report contains the saved software-test results.\n\n[Architecture and references](../docs/cradle-architecture.md) · [Evaluation plan](../docs/cradle-evaluation.md)")
    code("from pathlib import Path\nimport sys, json\nfrom datetime import date\nroot = Path.cwd() if (Path.cwd() / 'cradle').exists() else Path.cwd().parent\nsys.path.insert(0, str(root))\nfrom cradle.domain import sample_wardrobe, snapshot, apply_action, fingerprint\nstate = sample_wardrobe(date(2026, 11, 29))\nprint(json.dumps([{k:g[k] for k in ('id','name','condition','label_confirmed','synthetic')} for g in state['garments']], indent=2))")
    markdown("## Exact measures\n\nFixed parameterized SQL operates on the current supplied records. These counts cover recorded activity only; a synthetic provider update is not a real cleaning event.")
    code("result = snapshot(state, 'g_knit', today=date(2026, 11, 29))\nprint(result['sql'])\nprint('Bound values:', result['parameters'])\nprint(json.dumps(result['rows'], indent=2))")
    markdown("## Prepare, confirm, and deduplicate\n\nThe model may prepare a typed action. Only explicit confirmation commits it. The domain function returns a new state; replaying the action does not add another event.")
    code("action = {'id':'notebook_wear_1','kind':'log_wear','arguments':{'garment_id':'g_knit','date':'2026-11-29','note':'Example confirmed wear'}}\nupdated, message = apply_action(state, action)\nreplayed, replay_message = apply_action(updated, action)\nprint(message)\nprint('Original wears:', snapshot(state, 'g_knit')['rows'][0]['recorded_wears'])\nprint('Updated wears:', snapshot(updated, 'g_knit')['rows'][0]['recorded_wears'])\nprint(replay_message)\nprint('Replay preserves state:', replayed == updated)")
    markdown("## Saved test evidence\n\nThese are offline software contracts, including SDK HTTP fixtures. They do not establish live model or photo-recognition quality.")
    code("report = json.loads((root / 'results/cradle-tests.json').read_text())\nprint(report['method'])\nprint(json.dumps(report['counts'], indent=2))\nprint('Live model quality benchmark: not run')")
    notebook = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python", "version": sys.version.split()[0]}}, "nbformat": 4, "nbformat_minor": 5}
    (ROOT / "notebooks/05_cradle_build.ipynb").write_text(json.dumps(notebook, indent=2)+"\n")
    print(json.dumps({"cradle": len([r for r in rows if "test_cradle" in r['test']]), "all": len(rows), "artifacts": 3}))


if __name__ == "__main__":
    main(sys.argv[1])
