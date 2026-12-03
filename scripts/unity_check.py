"""Source-level Unity checks. Does not require or emulate the editor."""

import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "unity-dashboard"
assets = root / "Assets"
ids = {}
for file in assets.rglob("*.meta"):
    guid = re.search(r"^guid: ([a-f\d]{32})$", file.read_text(), re.M)[1]
    assert guid not in ids
    ids[guid] = file.with_suffix("")
    assert ids[guid].exists()

# Unity UI package components referenced by the original scene and prefabs.
builtin = {
    "0cd44c1031e13a943bb63640046fad76",
    "dc42784cf147c0c48a680349fa168899",
    "76c392e42b5098c458856cdf6ecaaaa1",
    "01614664b831546d2ae94a42149d80ac",
    "fe87c0e1cc204ed48ad3b37840f39efc",
}
bound = set()
for asset in [*assets.rglob("*.unity"), *assets.rglob("*.prefab")]:
    for guid in re.findall(r"m_Script: .*guid: ([a-f\d]{32})", asset.read_text()):
        if guid not in builtin:
            bound.add(ids[guid].stem)
assert {"ClassroomPanel", "NetworkManager", "SimulationManager"} <= bound
scene = re.search(
    r"m_Guid: ([a-f\d]{32})",
    (root / "ProjectSettings/EditorBuildSettings.asset").read_text(),
)[1]
assert ids[scene].stem == "BankFlowDashboard"
data = json.loads((assets / "Data/sample_simulation.json").read_text())
assert (
    data["schema_version"] == "1.0.0"
    and data["metrics"]["message_integrity_rate"] == -1
)
schema = json.loads((assets / "Data/simulation_schema.json").read_text())
cs = (assets / "Scripts/Data/SimulationManifest.cs").read_text()
assert '"1.0.0"' in cs and '"1.1.0"' in cs
for key in ("encrypted", "delivery_status", "branch", "correlation_id"):
    assert key in schema["$defs"]["SimulationEventExportItem"]["properties"]
    assert " " + key + ";" in cs
for key in ("confirmed", "reached_destination", "tick"):
    assert key in schema["$defs"]["FederationEventExportItem"]["properties"]
    assert " " + key in cs
print(
    len(bound),
    "local Unity script links, scene ID, legacy fixture and Phase 11 fields checked",
)

recorded = json.loads((assets / "Data/recorded_federation.json").read_text())
assert recorded["schema_version"] == "1.1.0"
assert recorded["total_events"] == len(recorded["events"])
assert recorded["total_ticks"] == len(recorded["snapshots"])
assert recorded["federation_events"] and all(
    f["reached_destination"] for f in recorded["federation_events"]
)
assert all(0 <= e["tick"] < recorded["total_ticks"] for e in recorded["events"])
print("Recorded federation replay matches its frame and event counts")
try:
    from jsonschema import validate
except ImportError:
    print("Optional full JSON Schema verification unavailable")
else:
    for item in (data, recorded):
        validate(item, schema)
    print("Both recordings pass JSON Schema validation")
