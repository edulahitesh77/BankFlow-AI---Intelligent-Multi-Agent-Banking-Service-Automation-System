# Measuring cooperation and performance

## Live comparison

Open lesson 11 in Demo Mode. One cohort uses in-order FIFO and the first idle worker by ID. Then the same six synthetic cheque requests use the idle worker with the fewest completed tasks. The latter can accept a later delivery while another is waiting for capacity. Both use the same customer, service fields, worker pool, authentication and verification rules. Workload counters reflect the pool's actual history. Cohorts run in a fixed order and do not reset those counters.

| Live measurement | Definition |
|---|---|
| Mean and P95 | Completion time minus creation time. PostgreSQL interpolates P95. |
| Time to assignment | Creation to first request-accepted event. Includes intake, publication and waiting for an owner. |
| Requests per second | Completions divided by time from first creation to last completion. |
| Owner occupancy | Sum of assignment-to-completion times divided by the cohort span and number of enabled owners. This is a workload estimate. |
| Recovery | Time from recorded failure to recovery, visible on the failure row. |
| Federation | Source-measured HTTPS round trip, including remote processing. |
| Seal and verify/open | Local wall-clock timings in microseconds around the actual security functions. Includes policy, encoding and key or nonce lookup. |
| Delivery | Processing timestamp minus creation of the encrypted outbox row, including deliberate holds and retries. |

See the [live recording](experiments/phase11-live.json) and [results](docs/PHASE_11_TEST_EVIDENCE.md). Scheduling, database work, retries, clock precision and service load affect the numbers. A single small experiment cannot demonstrate general superiority. Intermediate results for unfinished cohorts are hidden in the visualizer.

## Mesa experiments

Run the standard matrix inside the Bengaluru service. It uses the local synthetic fixture and can initiate authenticated P5 queries. Other pools lack the correct identity for these experiments.

```bash
docker compose exec -T blr001 python -m app.simulation.performance_evaluator
docker compose cp blr001:/app/experiments/results.csv ./mesa-run.csv
```

| Scenario | Workload |
|---|---|
| P1 | 10, 20, 50, 100 simultaneous forms with 4 request agents |
| P2 | 50 forms with 1, 2, 4 or 8 agents |
| P3 | 20 or 50 forms and a simulated worker fault at tick 10 |
| P4 | 20 or 50 forms, 70% applications requiring pre-screening |
| P5 | 20 or 50 forms, 30% marked for cross-branch verification |

Mesa controls tick order. P5 contacts actual services, so external availability and timing vary. CPU and resident memory are process samples. A negative value indicates unavailable measurements. Human referrals have their own column. Success percentage divides services completed by submissions. A referral is a valid safety outcome even though it lowers that percentage. P3 timing measures the injected detection/recovery call. For time to reassignment of a real queued request, use lesson 9. Check `failure_injected` and `federation_samples` before interpreting zeros. A service that rechecks a remote fact can generate more than one sample per request.

[Phase 11 matrix](experiments/phase11-mesa.csv) records 14 local runs. The earlier `experiments/results.csv` and `results.json` are historical Phase 10 material with different assumptions. The scripted Unity example is illustrative.
