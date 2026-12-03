# BankFlow viva practice

Try giving the short answer before opening the evidence.

| Question | Short answer | Evidence |
|---|---|---|
| What makes this an AI project? | Several agents perceive events and choose actions using explicit rules. We study their cooperation, scheduling and recovery. The rules are written by people. | Select an agent and read **Rules evaluated**. |
| What is the environment? | Synthetic customer requests, accounts, work queues, other agents, time and human decisions. | Lesson 1 |
| Does an agent learn? | No. It adapts its action to current evidence and workload. There is no training, language model or prediction of credit risk. | Compare lessons 1 and 3. |
| What is autonomy? | An agent can take an allowed next step without a person pressing a button. Its authority ends at limits such as mandatory review. | Lessons 6 and 10 |
| Why have six roles? | Customers submit and receive outcomes. Intake checks forms. Request workers own tasks. Verification checks facts. Specialists perform simulated services. The supervisor watches and recovers work. | Open all six tiles. |
| Why use Mesa and RabbitMQ? | Mesa gives a repeatable order of stages for experiments. In live mode a real delivery triggers the next stage. Separate request modes prevent double processing. | Mesa & replay, then Demo Mode |
| Can two agents serve the same request? | PostgreSQL locks the request and stores one owner. A delivery must match the current version and stage. Services cannot complete a closed request again. | Lessons 2 and 9 |
| What does a correlation ID do? | It ties all records for a request together. The causal ID points to a preceding message. A version distinguishes corrections and reassignments. | Compare two rows in lesson 3. |
| What if RabbitMQ stops? | The committed event remains in a database outbox. A dispatcher retries after reconnecting. It records transmission only after broker confirmation. | Recovery and the outage test |
| Why can a message arrive twice? | A worker can commit before its acknowledgment reaches the broker. The next copy finds an existing receipt. Different subscribers can still act independently. | Duplicate preset and lesson 1 |
| Is AES enough to identify an agent? | Members sharing an AES key could create valid encrypted messages. An Ed25519 signature also proves possession of a specific sender key. | Security Operations |
| Why hide some fields and expose others? | The transport needs a queue and the verifier needs a signer and key ID. Form details never travel in the broker event. | Compare permitted content and envelope. |
| Why use TLS too? | TLS protects the connection and verifies the server. The encrypted and signed event remains protected on the queue and in a dead letter. | Open a delivered message. |
| Why check KYC separately? | A record can exist without a completed identity check. A valid account can belong to somebody else. The branch tests both where required. | Negative federation preset |
| Does AUTHORIZED mean the account passed? | It means the caller was allowed to ask. The destination must also return a positive authenticated result. | Compare valid and negative exchanges. |
| What prevents replay? | Each signed query has a timestamp and unique nonce. A database reservation prevents two simultaneous queries with the same nonce. | Lesson 8 |
| Are the audit stores atomic together? | No. Each side commits locally. An encrypted intent allows later lookup of a missing receipt. Recovery cannot approve a failed request. | Offline destination test |
| How does the supervisor recover a task? | It releases the failed owner, advances the version and chooses a different worker. A previous approval must be renewed if the version changes. | Lesson 9 |
| Can the supervisor agent approve a lost card? | No. Only an authenticated human supervisor or administrator can approve the current version. Verification still runs. | Lesson 10 and the customer portal |
| Is least-loaded scheduling better? | It shares work among idle agents. Compare measured latency, throughput and occupancy on identical workloads. A small run cannot establish a general advantage. | Lesson 11 |
| What is P95? | It estimates the time below which 95% of samples finish. With six samples it is close to the slowest request. | Paired workload |
| Does a restart approve the service? | No. Exhaustion releases the owner and invalidates approval. Staff authorize a new intake event linked to the encrypted dead letter. Verification and any required approval must succeed on the new version. A notification failure leaves completed work alone. |
| What does Unity decide? | Nothing about banking. It shows recorded observations or polls the read-only API. Unknown historical state stays unknown. | Unity replay |
| What would need more work beyond a classroom? | Stronger operational isolation, managed secrets, production auditing, tested backup and incident procedures, and performance evaluation at scale. | Security and limitations |
