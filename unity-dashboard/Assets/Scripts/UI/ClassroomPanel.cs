using System.Collections.Generic;
using UnityEngine;
using BankFlowAI.Data;
using BankFlowAI.Managers;

namespace BankFlowAI.UI
{
    // A self-contained read-only panel for the existing, previously unwired scene.
    public class ClassroomPanel : MonoBehaviour
    {
        private Vector2 scroll;
        private string lastId = "";
        private float started;
        private readonly Color accent = new Color(.34f, .85f, .91f);
        private readonly Color warning = new Color(1f, .56f, .41f);

        void OnGUI()
        {
            var sim = SimulationManager.Instance;
            if (sim == null) return;
            bool live = sim.currentMode == VisualizationMode.LiveMonitoring;
            var network = NetworkManager.Instance;
            var heading = new GUIStyle(GUI.skin.label) { fontSize = 22, fontStyle = FontStyle.Bold };
            GUILayout.BeginArea(new Rect(16, 16, Screen.width-32, Screen.height-32), GUI.skin.box);
            GUILayout.BeginHorizontal();
            GUILayout.Label("BankFlow    /    " + (live ? "Live monitoring" : "Recorded replay"), heading);
            if (GUILayout.Button(live ? "Open recording" : "Connect live", GUILayout.Width(140))) {
                sim.SetMode(live ? VisualizationMode.RecordedReplay : VisualizationMode.LiveMonitoring);
                lastId = "";
            }
            GUILayout.EndHorizontal();
            var m = sim.activeManifest;
            if (m == null || sim.currentSnapshot == null || (live && (network == null || !network.isConnected))) {
                GUILayout.Label(live ? "Live data unavailable. Check HTTPS, staff token and branch." :
                    "Choose a valid local replay in SimulationManager.");
                GUILayout.EndArea();
                return;
            }
            GUILayout.Label(m.scenario_name + "     /     " + m.simulation_id);
            if (!live) {
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("Restart")) sim.ResetToStart();
                if (GUILayout.Button("Previous")) sim.StepBackward();
                if (GUILayout.Button("Play")) sim.Play();
                if (GUILayout.Button("Pause")) sim.Pause();
                if (GUILayout.Button("Next")) sim.StepForward();
                GUILayout.EndHorizontal();
                int index = Mathf.RoundToInt(GUILayout.HorizontalSlider(sim.currentTickIndex,0,sim.totalTicks-1));
                if (index != sim.currentTickIndex) { sim.Pause(); sim.SetTick(index); }
            }
            var s = sim.currentSnapshot;
            scroll = GUILayout.BeginScrollView(scroll);
            GUILayout.Label("Frame " + (s.tick+1) + " / " + sim.totalTicks + "    ·    " + s.timestamp);
            if (m.schema_version == "1.0.0")
                GUILayout.Label("Legacy illustration or snapshot. Message protection is unverified.");
            var events = m.events.FindAll(e => live || e.tick == s.tick);
            if (live && events.Count>0)
                ShowEvent(events[events.Count-1],m);
            else
                foreach (var e in events) ShowEvent(e,m);

            GUILayout.Label("Agent observations",heading);
            GUILayout.Label("UNKNOWN means there was no measurement for this agent at this step.");
            foreach (var a in s.agents) {
                GUI.contentColor = a.health_status=="FAILED" ? warning :
                    !string.IsNullOrEmpty(a.current_request_id) ? accent : Color.white;
                GUILayout.Label(a.agent_code + "    ·    " + a.health_status + "    ·    " +
                    a.processing_status + "    " + a.current_request_id);
            }
            GUI.contentColor = Color.white;
            GUILayout.Label("Request states",heading);
            foreach (var r in s.active_requests)
                GUILayout.Label(r.request_id + "    ·    v" + r.assignment_version + "    ·    " + r.service_type + "    " + r.status);
            GUILayout.Label("Event history",heading);
            for (int i=m.events.Count-1;i>=0;i--) {
                var e = m.events[i];
                string label=e.event_type+"    "+e.delivery_status+"    "+e.reason_code+"    "+e.request_id;
                if (live) GUILayout.Label(label);
                else if (GUILayout.Button(label)) { sim.Pause(); sim.SetTick(e.tick); scroll=Vector2.zero; }
            }
            GUILayout.EndScrollView();
            GUILayout.EndArea();
        }

        void ShowEvent(SimulationEvent e, SimulationManifest m)
        {
            var route = new List<string>{e.sender_agent};
            bool rejected = e.delivery_status=="REJECTED" || e.delivery_status=="DEAD_LETTER";
            if (e.encrypted) {
                if (rejected || e.delivery_status=="PROCESSED" || e.delivery_status=="DELIVERED") {
                    route.Add("RabbitMQ");
                    if (rejected) route.Add("Rejected");
                    if (e.delivery_status=="PROCESSED") route.Add(e.receiver_agent);
                } else route.Add("Outbox");
            } else if (e.event_type=="FEDERATION") {
                var f=m.federation_events.Find(x=>x.federation_event_id==e.event_id);
                if (f!=null) {
                    route.Add("Gateway");
                    if (f.reached_destination) { route.Add(f.destination_branch_id); route.Add("Gateway"); }
                    route.Add(f.source_branch_id);
                    rejected=!f.confirmed;
                    GUILayout.Label(f.requested_scope+"    ·    "+f.authorization_result+"    ·    confirmed="+f.confirmed);
                }
            } else if (!string.IsNullOrEmpty(e.receiver_agent)) route.Add(e.receiver_agent);
            string id=e.event_id+e.delivery_status;
            if (lastId!=id) { lastId=id; started=Time.unscaledTime; }
            GUILayout.Label((e.encrypted?"Encrypted    ·    ":"")+e.event_type+"    ·    "+e.delivery_status+"    "+e.reason_code);
            int step=Mathf.Min((int)((Time.unscaledTime-started)*5),route.Count-1);
            GUILayout.BeginHorizontal();
            for (int i=0;i<route.Count;i++) {
                GUI.contentColor = i==step ? rejected ? warning : accent : Color.white;
                GUILayout.Box(route[i] ?? "Unknown",GUILayout.ExpandWidth(true));
            }
            GUI.contentColor=Color.white;
            GUILayout.EndHorizontal();
        }
    }
}
