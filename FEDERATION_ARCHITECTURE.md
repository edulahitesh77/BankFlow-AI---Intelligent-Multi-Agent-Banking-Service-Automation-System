# Federation architecture

[Read the complete protocol, diagram and recovery rules](docs/MULTI_BRANCH_FEDERATION.md).

The portal and three branch pools share a local PostgreSQL server and a TLS-only AMQP broker. They use distinct logins, databases and vhosts. Branch services receive private HTTPS calls. The trusted gateway verifies source signatures, limits scopes, reserves nonces and checks signed responses. A successful authorization can yield a negative result. Service requires a positive eligibility confirmation.

Use **AI Workflow Visualizer → Federation** for controlled synthetic queries, or **Demo Mode → lesson 6** for a request that depends on the result. `python3 scripts/phase11_check.py --outage` tests concurrent replay, independent audits, database isolation and the recovery of an offline destination. [Presenting the exchange](docs/ACADEMIC_DEMONSTRATION_GUIDE.md#inspect-federation) explains how to read the receipts.
