# Files in the local review

The Phase 11 commit follows the preserved startup and login repair. These paths are relative to the repository root. A means added and M means modified.

## Phase 11 · 158 paths

### Repository root

| Change | File |
|---|---|
| M | [`.gitignore`](../.gitignore) |
| M | [`DEPLOYMENT.md`](../DEPLOYMENT.md) |
| M | [`FAILURE_RECOVERY.md`](../FAILURE_RECOVERY.md) |
| M | [`FEDERATION_ARCHITECTURE.md`](../FEDERATION_ARCHITECTURE.md) |
| M | [`LOCAL_SETUP_MAC.md`](../LOCAL_SETUP_MAC.md) |
| M | [`PERFORMANCE_EVALUATION.md`](../PERFORMANCE_EVALUATION.md) |
| M | [`README.md`](../README.md) |
| M | [`REPAIR_REPORT.md`](../REPAIR_REPORT.md) |
| M | [`SECURITY.md`](../SECURITY.md) |
| M | [`UNITY_SETUP.md`](../UNITY_SETUP.md) |
| M | [`docker-compose.yml`](../docker-compose.yml) |

### Teaching material and screenshots

| Change | File |
|---|---|
| A | [`docs/ACADEMIC_DEMONSTRATION_GUIDE.md`](../docs/ACADEMIC_DEMONSTRATION_GUIDE.md) |
| A | [`docs/AGENT_COMMUNICATION_PROTOCOL.md`](../docs/AGENT_COMMUNICATION_PROTOCOL.md) |
| A | [`docs/AI_AGENT_ARCHITECTURE.md`](../docs/AI_AGENT_ARCHITECTURE.md) |
| A | [`docs/AI_VIVA_QUESTIONS_AND_ANSWERS.md`](../docs/AI_VIVA_QUESTIONS_AND_ANSWERS.md) |
| A | [`docs/MESSAGE_ENCRYPTION_AND_SECURITY.md`](../docs/MESSAGE_ENCRYPTION_AND_SECURITY.md) |
| A | [`docs/MULTI_BRANCH_FEDERATION.md`](../docs/MULTI_BRANCH_FEDERATION.md) |
| A | [`docs/PHASE_11_FILES.md`](../docs/PHASE_11_FILES.md) |
| A | [`docs/PHASE_11_INITIAL_AUDIT.md`](../docs/PHASE_11_INITIAL_AUDIT.md) |
| A | [`docs/PHASE_11_TEST_EVIDENCE.md`](../docs/PHASE_11_TEST_EVIDENCE.md) |
| A | [`docs/phase11-agent.png`](../docs/phase11-agent.png) |
| A | [`docs/phase11-demo.png`](../docs/phase11-demo.png) |
| A | [`docs/phase11-federation.png`](../docs/phase11-federation.png) |
| A | [`docs/phase11-lab.png`](../docs/phase11-lab.png) |
| A | [`docs/phase11-recovery.png`](../docs/phase11-recovery.png) |

### Portal

| Change | File |
|---|---|
| M | [`frontend/nginx.conf`](../frontend/nginx.conf) |
| M | [`frontend/src/pages/HomePage.jsx`](../frontend/src/pages/HomePage.jsx) |
| M | [`frontend/src/pages/bank/BankDashboardPage.jsx`](../frontend/src/pages/bank/BankDashboardPage.jsx) |
| M | [`frontend/src/pages/bank/components/AdminManagementTab.jsx`](../frontend/src/pages/bank/components/AdminManagementTab.jsx) |
| M | [`frontend/src/pages/bank/components/AgentMonitoringTab.jsx`](../frontend/src/pages/bank/components/AgentMonitoringTab.jsx) |
| M | [`frontend/src/pages/bank/components/BankOverviewTab.jsx`](../frontend/src/pages/bank/components/BankOverviewTab.jsx) |
| M | [`frontend/src/pages/bank/components/BranchFederationTab.jsx`](../frontend/src/pages/bank/components/BranchFederationTab.jsx) |
| M | [`frontend/src/pages/bank/components/RejectedRequestsTab.jsx`](../frontend/src/pages/bank/components/RejectedRequestsTab.jsx) |
| M | [`frontend/src/pages/bank/components/ReviewActionModal.jsx`](../frontend/src/pages/bank/components/ReviewActionModal.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/AgentInspectorDrawer.jsx`](../frontend/src/pages/bank/components/visualizer/AgentInspectorDrawer.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/AgentWorkDeck.jsx`](../frontend/src/pages/bank/components/visualizer/AgentWorkDeck.jsx) |
| A | [`frontend/src/pages/bank/components/visualizer/Classroom.jsx`](../frontend/src/pages/bank/components/visualizer/Classroom.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/EdgeInspectorDrawer.jsx`](../frontend/src/pages/bank/components/visualizer/EdgeInspectorDrawer.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/FailureRecoveryView.jsx`](../frontend/src/pages/bank/components/visualizer/FailureRecoveryView.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/FederationNetworkView.jsx`](../frontend/src/pages/bank/components/visualizer/FederationNetworkView.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/InfrastructureNode.jsx`](../frontend/src/pages/bank/components/visualizer/InfrastructureNode.jsx) |
| A | [`frontend/src/pages/bank/components/visualizer/LiveViews.jsx`](../frontend/src/pages/bank/components/visualizer/LiveViews.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/SecurityOperationsView.jsx`](../frontend/src/pages/bank/components/visualizer/SecurityOperationsView.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/SupervisorNode.jsx`](../frontend/src/pages/bank/components/visualizer/SupervisorNode.jsx) |
| M | [`frontend/src/pages/bank/components/visualizer/WorkflowVisualizerTab.jsx`](../frontend/src/pages/bank/components/visualizer/WorkflowVisualizerTab.jsx) |

### Backend, migration and worker

| Change | File |
|---|---|
| A | [`backend/.dockerignore`](../backend/.dockerignore) |
| M | [`backend/.env.example`](../backend/.env.example) |
| M | [`backend/alembic/versions/2026_11_20_1200-e4f5a6b7c8d9_reconcile_branch_key_hashes.py`](../backend/alembic/versions/2026_11_20_1200-e4f5a6b7c8d9_reconcile_branch_key_hashes.py) |
| A | [`backend/alembic/versions/2026_12_03_phase11.py`](../backend/alembic/versions/2026_12_03_phase11.py) |
| A | [`backend/alembic/versions/2026_12_03_phase11_evidence.py`](../backend/alembic/versions/2026_12_03_phase11_evidence.py) |
| M | [`backend/app/agents/customer_agent.py`](../backend/app/agents/customer_agent.py) |
| M | [`backend/app/agents/intake_agent.py`](../backend/app/agents/intake_agent.py) |
| M | [`backend/app/agents/request_agent.py`](../backend/app/agents/request_agent.py) |
| M | [`backend/app/agents/service_agent.py`](../backend/app/agents/service_agent.py) |
| M | [`backend/app/agents/supervisor_agent.py`](../backend/app/agents/supervisor_agent.py) |
| M | [`backend/app/agents/verification_agent.py`](../backend/app/agents/verification_agent.py) |
| M | [`backend/app/auth/dependencies.py`](../backend/app/auth/dependencies.py) |
| M | [`backend/app/auth/encryption.py`](../backend/app/auth/encryption.py) |
| M | [`backend/app/auth/jwt_handler.py`](../backend/app/auth/jwt_handler.py) |
| M | [`backend/app/config.py`](../backend/app/config.py) |
| M | [`backend/app/database.py`](../backend/app/database.py) |
| A | [`backend/app/federation/branch.py`](../backend/app/federation/branch.py) |
| M | [`backend/app/federation/gateway.py`](../backend/app/federation/gateway.py) |
| M | [`backend/app/federation/schemas.py`](../backend/app/federation/schemas.py) |
| M | [`backend/app/federation/security.py`](../backend/app/federation/security.py) |
| M | [`backend/app/federation/seed.py`](../backend/app/federation/seed.py) |
| A | [`backend/app/live/__init__.py`](../backend/app/live/__init__.py) |
| A | [`backend/app/live/api.py`](../backend/app/live/api.py) |
| A | [`backend/app/live/demo.py`](../backend/app/live/demo.py) |
| A | [`backend/app/live/dispatch.py`](../backend/app/live/dispatch.py) |
| A | [`backend/app/live/evidence.py`](../backend/app/live/evidence.py) |
| A | [`backend/app/live/pipeline.py`](../backend/app/live/pipeline.py) |
| A | [`backend/app/live/protocol.py`](../backend/app/live/protocol.py) |
| A | [`backend/app/live/provision.py`](../backend/app/live/provision.py) |
| A | [`backend/app/live/unity.py`](../backend/app/live/unity.py) |
| M | [`backend/app/main.py`](../backend/app/main.py) |
| M | [`backend/app/messaging/broker_service.py`](../backend/app/messaging/broker_service.py) |
| M | [`backend/app/messaging/connection.py`](../backend/app/messaging/connection.py) |
| M | [`backend/app/messaging/consumer.py`](../backend/app/messaging/consumer.py) |
| M | [`backend/app/messaging/dead_letter.py`](../backend/app/messaging/dead_letter.py) |
| M | [`backend/app/messaging/duplicate_protection.py`](../backend/app/messaging/duplicate_protection.py) |
| M | [`backend/app/messaging/message_schema.py`](../backend/app/messaging/message_schema.py) |
| M | [`backend/app/messaging/notifications.py`](../backend/app/messaging/notifications.py) |
| M | [`backend/app/messaging/publisher.py`](../backend/app/messaging/publisher.py) |
| M | [`backend/app/messaging/queues.py`](../backend/app/messaging/queues.py) |
| M | [`backend/app/messaging/worker.py`](../backend/app/messaging/worker.py) |
| M | [`backend/app/migrate_databases.py`](../backend/app/migrate_databases.py) |
| M | [`backend/app/models/customer.py`](../backend/app/models/customer.py) |
| M | [`backend/app/models/request.py`](../backend/app/models/request.py) |
| M | [`backend/app/routes/admin.py`](../backend/app/routes/admin.py) |
| M | [`backend/app/routes/agents.py`](../backend/app/routes/agents.py) |
| M | [`backend/app/routes/auth.py`](../backend/app/routes/auth.py) |
| M | [`backend/app/routes/federation.py`](../backend/app/routes/federation.py) |
| M | [`backend/app/routes/recovery.py`](../backend/app/routes/recovery.py) |
| M | [`backend/app/routes/simulation.py`](../backend/app/routes/simulation.py) |
| M | [`backend/app/routes/visualizer.py`](../backend/app/routes/visualizer.py) |
| M | [`backend/app/schemas/request.py`](../backend/app/schemas/request.py) |
| M | [`backend/app/schemas/unity_export.py`](../backend/app/schemas/unity_export.py) |
| M | [`backend/app/services/agent_service.py`](../backend/app/services/agent_service.py) |
| M | [`backend/app/services/auth_service.py`](../backend/app/services/auth_service.py) |
| M | [`backend/app/services/bank_service.py`](../backend/app/services/bank_service.py) |
| M | [`backend/app/services/failure_simulation_service.py`](../backend/app/services/failure_simulation_service.py) |
| M | [`backend/app/services/recovery_service.py`](../backend/app/services/recovery_service.py) |
| M | [`backend/app/services/request_service.py`](../backend/app/services/request_service.py) |
| M | [`backend/app/services/visualizer_service.py`](../backend/app/services/visualizer_service.py) |
| M | [`backend/app/simulation/exporter.py`](../backend/app/simulation/exporter.py) |
| M | [`backend/app/simulation/model.py`](../backend/app/simulation/model.py) |
| M | [`backend/app/simulation/performance_evaluator.py`](../backend/app/simulation/performance_evaluator.py) |
| M | [`backend/app/simulation/simulation_runner.py`](../backend/app/simulation/simulation_runner.py) |

### Local services

| Change | File |
|---|---|
| A | [`docker/rabbitmq.conf`](../docker/rabbitmq.conf) |

### Setup and checks

| Change | File |
|---|---|
| A | [`scripts/browser_check.cjs`](../scripts/browser_check.cjs) |
| A | [`scripts/phase11_check.py`](../scripts/phase11_check.py) |
| M | [`scripts/run_tests.sh`](../scripts/run_tests.sh) |
| A | [`scripts/secure_config.py`](../scripts/secure_config.py) |
| M | [`scripts/setup_local.py`](../scripts/setup_local.py) |
| M | [`scripts/smoke_test.py`](../scripts/smoke_test.py) |
| A | [`scripts/unity_check.py`](../scripts/unity_check.py) |
| M | [`scripts/ws_probe.mjs`](../scripts/ws_probe.mjs) |

### Regression tests

| Change | File |
|---|---|
| M | [`tests/test_bank_dashboard.py`](../tests/test_bank_dashboard.py) |
| M | [`tests/test_failure_recovery.py`](../tests/test_failure_recovery.py) |
| M | [`tests/test_federation.py`](../tests/test_federation.py) |
| M | [`tests/test_message_broker.py`](../tests/test_message_broker.py) |
| M | [`tests/test_message_retry.py`](../tests/test_message_retry.py) |
| M | [`tests/test_messaging_api.py`](../tests/test_messaging_api.py) |
| M | [`tests/test_messaging_schema.py`](../tests/test_messaging_schema.py) |
| A | [`tests/test_phase11.py`](../tests/test_phase11.py) |
| M | [`tests/test_realtime_monitoring.py`](../tests/test_realtime_monitoring.py) |
| M | [`tests/test_unity_export.py`](../tests/test_unity_export.py) |
| M | [`tests/test_visualizer_upgrades.py`](../tests/test_visualizer_upgrades.py) |

### Measurements

| Change | File |
|---|---|
| A | [`experiments/phase11-live.json`](../experiments/phase11-live.json) |
| A | [`experiments/phase11-mesa.csv`](../experiments/phase11-mesa.csv) |

### Unity

| Change | File |
|---|---|
| A | [`unity-dashboard/Assets/Data/recorded_federation.json`](../unity-dashboard/Assets/Data/recorded_federation.json) |
| M | [`unity-dashboard/Assets/Data/sample_simulation.json`](../unity-dashboard/Assets/Data/sample_simulation.json) |
| M | [`unity-dashboard/Assets/Data/simulation_schema.json`](../unity-dashboard/Assets/Data/simulation_schema.json) |
| M | [`unity-dashboard/Assets/Prefabs/AgentActorPrefab.prefab`](../unity-dashboard/Assets/Prefabs/AgentActorPrefab.prefab) |
| M | [`unity-dashboard/Assets/Prefabs/RequestTokenPrefab.prefab`](../unity-dashboard/Assets/Prefabs/RequestTokenPrefab.prefab) |
| M | [`unity-dashboard/Assets/Scenes/BankFlowDashboard.unity`](../unity-dashboard/Assets/Scenes/BankFlowDashboard.unity) |
| A | [`unity-dashboard/Assets/Scenes/BankFlowDashboard.unity.meta`](../unity-dashboard/Assets/Scenes/BankFlowDashboard.unity.meta) |
| A | [`unity-dashboard/Assets/Scripts/Agents/AgentController.cs.meta`](../unity-dashboard/Assets/Scripts/Agents/AgentController.cs.meta) |
| M | [`unity-dashboard/Assets/Scripts/Data/SimulationManifest.cs`](../unity-dashboard/Assets/Scripts/Data/SimulationManifest.cs) |
| A | [`unity-dashboard/Assets/Scripts/Managers/AgentManager.cs.meta`](../unity-dashboard/Assets/Scripts/Managers/AgentManager.cs.meta) |
| M | [`unity-dashboard/Assets/Scripts/Managers/FederationManager.cs`](../unity-dashboard/Assets/Scripts/Managers/FederationManager.cs) |
| A | [`unity-dashboard/Assets/Scripts/Managers/FederationManager.cs.meta`](../unity-dashboard/Assets/Scripts/Managers/FederationManager.cs.meta) |
| M | [`unity-dashboard/Assets/Scripts/Managers/NetworkManager.cs`](../unity-dashboard/Assets/Scripts/Managers/NetworkManager.cs) |
| A | [`unity-dashboard/Assets/Scripts/Managers/NetworkManager.cs.meta`](../unity-dashboard/Assets/Scripts/Managers/NetworkManager.cs.meta) |
| M | [`unity-dashboard/Assets/Scripts/Managers/SimulationManager.cs`](../unity-dashboard/Assets/Scripts/Managers/SimulationManager.cs) |
| A | [`unity-dashboard/Assets/Scripts/Managers/SimulationManager.cs.meta`](../unity-dashboard/Assets/Scripts/Managers/SimulationManager.cs.meta) |
| A | [`unity-dashboard/Assets/Scripts/Managers/UIManager.cs.meta`](../unity-dashboard/Assets/Scripts/Managers/UIManager.cs.meta) |
| A | [`unity-dashboard/Assets/Scripts/Managers/WorkflowManager.cs.meta`](../unity-dashboard/Assets/Scripts/Managers/WorkflowManager.cs.meta) |
| A | [`unity-dashboard/Assets/Scripts/Requests/RequestToken.cs.meta`](../unity-dashboard/Assets/Scripts/Requests/RequestToken.cs.meta) |
| A | [`unity-dashboard/Assets/Scripts/UI/AgentMonitorPanel.cs.meta`](../unity-dashboard/Assets/Scripts/UI/AgentMonitorPanel.cs.meta) |
| A | [`unity-dashboard/Assets/Scripts/UI/ClassroomPanel.cs`](../unity-dashboard/Assets/Scripts/UI/ClassroomPanel.cs) |
| A | [`unity-dashboard/Assets/Scripts/UI/ClassroomPanel.cs.meta`](../unity-dashboard/Assets/Scripts/UI/ClassroomPanel.cs.meta) |
| M | [`unity-dashboard/Assets/Scripts/UI/EventInspectionPanel.cs`](../unity-dashboard/Assets/Scripts/UI/EventInspectionPanel.cs) |
| M | [`unity-dashboard/Assets/Scripts/UI/MetricsPanel.cs`](../unity-dashboard/Assets/Scripts/UI/MetricsPanel.cs) |
| A | [`unity-dashboard/Assets/Scripts/UI/TopNavBar.cs.meta`](../unity-dashboard/Assets/Scripts/UI/TopNavBar.cs.meta) |
| M | [`unity-dashboard/Assets/Scripts/Visualization/MessageTrajectory.cs`](../unity-dashboard/Assets/Scripts/Visualization/MessageTrajectory.cs) |
| M | [`unity-dashboard/ProjectSettings/EditorBuildSettings.asset`](../unity-dashboard/ProjectSettings/EditorBuildSettings.asset) |

## Earlier local repair · 45 paths

Preserved separately at `2b891fd`. Overlap with Phase 11 is expected.

- `.gitignore`
- `DEPLOYMENT.md`
- `LOCAL_SETUP_MAC.md`
- `README.md`
- `REPAIR_REPORT.md`
- `backend/.env.example`
- `backend/Dockerfile.worker`
- `backend/alembic/env.py`
- `backend/alembic/versions/2026_11_18_1800-92027e05a472_create_initial_banking_tables.py`
- `backend/alembic/versions/2026_11_19_0310-ed58f27c40ab_create_review_correction_notification_.py`
- `backend/alembic/versions/2026_11_19_0700-c3d4e5f6a7b8_add_branches_and_federation_events.py`
- `backend/alembic/versions/2026_11_20_1200-e4f5a6b7c8d9_reconcile_branch_key_hashes.py`
- `backend/app/agents/intake_agent.py`
- `backend/app/agents/service_agent.py`
- `backend/app/auth/dependencies.py`
- `backend/app/auth/jwt_handler.py`
- `backend/app/config.py`
- `backend/app/database.py`
- `backend/app/federation/seed.py`
- `backend/app/messaging/connection.py`
- `backend/app/messaging/consumer.py`
- `backend/app/messaging/duplicate_protection.py`
- `backend/app/messaging/worker.py`
- `backend/app/migrate_databases.py`
- `backend/app/models/__init__.py`
- `backend/app/models/revoked_token.py`
- `backend/app/routes/agents.py`
- `backend/app/routes/federation.py`
- `backend/app/seed_demo.py`
- `backend/app/services/auth_service.py`
- `backend/app/services/request_service.py`
- `backend/app/services/user_service.py`
- `backend/app/services/visualizer_service.py`
- `backend/app/simulation/model.py`
- `backend/seed_employee.py`
- `docker-compose.yml`
- `frontend/Dockerfile`
- `frontend/nginx.conf`
- `frontend/src/pages/bank/BankLoginPage.jsx`
- `frontend/vite.config.js`
- `scripts/run_tests.sh`
- `scripts/setup_local.py`
- `scripts/smoke_test.py`
- `scripts/ws_probe.mjs`
- `tests/test_local_repair.py`
