using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;
using BankFlowAI.Data;

namespace BankFlowAI.Managers
{
    public class NetworkManager : MonoBehaviour
    {
        public static NetworkManager Instance { get; private set; }

        [Header("FastAPI Connection")]
        public string baseUrl = "https://localhost:3001";
        public string pool = "BLR001";
        public string runId = "";
        [System.NonSerialized] public string authToken = "";
        public float pollingInterval = 1.0f;

        [Header("Status")]
        public bool isConnected = false;
        public string lastError = "";

        public event Action<bool, string> OnConnectionStatusChanged;
        public event Action<SimulationSnapshot> OnLiveSnapshotReceived;

        private Coroutine pollingCoroutine;

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }
            Instance = this;
        }

        private void Start()
        {
            if (SimulationManager.Instance != null)
            {
                SimulationManager.Instance.OnModeChanged += HandleModeChanged;
            }
        }

        private void OnDestroy()
        {
            if (SimulationManager.Instance != null)
            {
                SimulationManager.Instance.OnModeChanged -= HandleModeChanged;
            }
        }

        private void HandleModeChanged(VisualizationMode mode)
        {
            if (mode == VisualizationMode.LiveMonitoring)
            {
                StartPolling();
            }
            else
            {
                StopPolling();
            }
        }

        public void StartPolling()
        {
            StopPolling();
            pollingCoroutine = StartCoroutine(PollLiveEndpoint());
        }

        public void StopPolling()
        {
            if (pollingCoroutine != null)
            {
                StopCoroutine(pollingCoroutine);
                pollingCoroutine = null;
            }
        }

        private IEnumerator PollLiveEndpoint()
        {
            isConnected = false;
            if (!Uri.TryCreate(baseUrl, UriKind.Absolute, out Uri endpoint)
                || endpoint.Scheme != "https" || !endpoint.IsLoopback) yield break;
            authToken = System.Environment.GetEnvironmentVariable("BANKFLOW_UNITY_TOKEN") ?? authToken;
            string url = $"{baseUrl.TrimEnd('/')}/api/bank/visualizer/live/{pool}/manifest";
            if (!string.IsNullOrEmpty(runId)) url += "?run=" + UnityWebRequest.EscapeURL(runId);

            while (true)
            {
                using (UnityWebRequest req = UnityWebRequest.Get(url))
                {
                    req.redirectLimit = 0;
                    req.timeout = 6;
                    if (!string.IsNullOrEmpty(authToken))
                    {
                        req.SetRequestHeader("Authorization", $"Bearer {authToken}");
                    }

                    yield return req.SendWebRequest();

                    if (req.result == UnityWebRequest.Result.Success)
                    {
                        if (!isConnected)
                        {
                            isConnected = true;
                            lastError = "";
                            OnConnectionStatusChanged?.Invoke(true, "Connected to BankFlow AI Backend");
                        }

                        try
                        {
                            SimulationManifest manifest = JsonUtility.FromJson<SimulationManifest>(req.downloadHandler.text);
                            if (!manifest.IsValid(out string error)) throw new System.Exception(error);
                            SimulationManager.Instance.ApplyLive(manifest);
                            SimulationSnapshot snapshot = manifest.snapshots[manifest.snapshots.Count-1];
                            if (snapshot != null)
                            {
                                OnLiveSnapshotReceived?.Invoke(snapshot);
                            }
                        }
                        catch (Exception ex)
                        {
                            isConnected = false;
                            OnConnectionStatusChanged?.Invoke(false, "Invalid snapshot");
                            Debug.LogWarning($"[NetworkManager] Snapshot parsing error: {ex.GetType().Name}");
                        }
                    }
                    else
                    {
                        isConnected = false;
                        lastError = req.error;
                        OnConnectionStatusChanged?.Invoke(false, req.error);
                    }
                }

                yield return new WaitForSeconds(pollingInterval);
            }
        }
    }
}
