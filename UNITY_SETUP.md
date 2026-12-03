# Unity 2D viewer

The optional Unity project is in `unity-dashboard`. Its read-only data source is the Python API and the PostgreSQL evidence produced by agents and RabbitMQ. The editor was unavailable during this upgrade. JSON Schema, runtime API payloads and local scene references were checked. C# compilation, package resolution, scene import, visual placement, certificate trust and live polling in Unity still require editor verification.

## Recorded replay

1. Open the project in Unity Hub with the Unity 2022.3 LTS editor family targeted by the original project. Allow package import. Open `Assets/Scenes/BankFlowDashboard.unity`.
2. Press Play. `SimulationManager` loads `recorded_federation.json` from `Assets/Data` by default. It is a real, sanitized Bengaluru-to-Chennai run captured on 3 December 2026.
3. Use **Play**, **Pause**, **Next**, **Previous**, the slider or a history entry. The route highlight traces an observed event. Failed or negative outcomes use a warning color. Historical frames show only evidence about the acting agent and request at that event. The last frame is the measured snapshot at export.
4. To use a new run, click **Export Unity replay** in the web visualizer. Save the JSON in `Assets/Data`. Set **Replay File Name** on `SimulationCoreManagers → SimulationManager` and start Play again.
5. `sample_simulation.json` is a scripted compatibility fixture. It uses schema 1.0 and has no cryptographic evidence. Choose it manually to demonstrate the older replay layout.

## Live monitoring

Enable [optional HTTPS](DEPLOYMENT.md#browser-trust) for live Unity. Portable HTTP supports exported replay. In `SimulationCoreManagers → NetworkManager` set **Base Url** to the printed HTTPS loopback origin. Choose **Pool** and optionally **Run Id**. Start the editor process with a short-lived staff bearer token in its private `BANKFLOW_UNITY_TOKEN` environment. For example, a trusted local operator may perform an ordinary staff login using a private client and pass the return value to the editor process in memory. Do not put tokens in scene files, shell history, recordings or screenshots. Unity needs to trust the local CA. Use exported replay when a managed machine cannot allow this.

Select **Connect live**. The client polls `/api/bank/visualizer/live/<pool>/manifest` over HTTPS with redirects disabled. A failed connection leaves the panel unavailable. **Open recording** returns to the local file. There are no review or customer-write controls in Unity.

## Contract and checks

- `SimulationManifestExport` and `Assets/Data/simulation_schema.json` describe the frames. `SimulationManifest.cs` reads 1.0.0 and 1.1.0.
- Schema 1.1 carries delivery status, encrypted-envelope indicator, correlation, branch, rejection reason, federation outcome and recovery events. `encrypted` means that the recorded envelope used the encrypted format. For acceptance check `delivery_status`. A value of −1 for an unmeasured metric means unavailable.
- The scene and app-owned prefab script references have corresponding `.meta` files. `ClassroomPanel` draws the controls and evidence without requiring inspector-assigned labels. Existing optional panel and trajectory components remain available.
- Run `python3 scripts/unity_check.py` for scene IDs and contract checks. It performs full schema validation when the host has `jsonschema`. The backend suite and `scripts/phase11_check.py` compare actual delivery IDs and outcomes with exported events.

## Editor checklist

Check for missing scripts and console errors. Play the bundled recording, then export lessons 5, 9 and 10. Verify that failure and human-review events match the web trace, a rejected packet cannot appear as a completed service, and stepping through a federation event shows the measured route. Finally test a live session, token expiry and switching back to a recording. Record editor version, errors and observed results before claiming editor support.
