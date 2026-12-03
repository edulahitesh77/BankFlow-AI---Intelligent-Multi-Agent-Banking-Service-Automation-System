# Local secure deployment

Use a user-owned folder with write access, Docker Desktop running Linux containers with Compose v2, Python 3.10+ and OpenSSL. The initial build needs internet access to pull dependencies and images. Subsequent lessons run locally. Python packages, PostgreSQL, RabbitMQ and the web build run in containers.

## macOS

Open Terminal at the repository root.

```bash
python3 scripts/setup_local.py && docker compose up -d --build
```

## Windows

Extract the ZIP. Open PowerShell in the folder containing `docker-compose.yml`. Install Python with the `py` launcher and make OpenSSL available. Git for Windows includes an executable under its `usr\bin` directory. If needed, add that directory to this shell session.

```powershell
$env:Path += ";$env:ProgramFiles\Git\usr\bin"
py -3 scripts/setup_local.py
if ($LASTEXITCODE -eq 0) { docker compose up -d --build }
```

Windows users should keep this folder outside shared or synced folders and check user-only file permissions. Use `docker compose run --rm --no-deps tests python -m pytest tests -q` in place of the shell test script. Use `py -3` for the host Python commands.

## Browser trust

1. Read the HTTPS address printed by setup. Keep the hostname `localhost`. Compare the local public CA fingerprint before accepting it.
2. Run `openssl x509 -in .phase11/ca.pem -noout -fingerprint -sha256` on the same host. Ensure this is the certificate you generated. Never install another person's CA or import `ca.key`.
3. On macOS use Keychain Access to import the **public** `.phase11/ca.pem` into your login keychain. Compare the SHA-256 fingerprint. Set trust for SSL only if you control this host and intend to trust this CA. On Windows a personal test machine can use the Current User trusted roots store. Browser profiles with a separate certificate store may require a separate import. On managed machines follow the administrator's policy.
4. Restart the browser. Confirm the address shows a verified connection before entering a password. Remove this trust after the demonstration. Trusting a CA allows it to certify other sites, so keep the private host directory secure.

Setup does not change system trust. The command-line smoke tools trust only the local CA. The optional Chrome check pins the local frontend public key for its own temporary browser instance.

## Endpoints and first login

| Endpoint | Address |
|---|---|
| Customer and staff web app | Printed `https://localhost:<FRONTEND_HOST_PORT>` |
| Staff login, API docs and database health | Append `/bank/login`, `/docs` or `/health/database` |
| WSS monitoring | `wss://localhost:<FRONTEND_HOST_PORT>/ws/agents/monitoring` with a valid staff session |
| Optional broker management | `https://localhost:<RABBITMQ_MANAGEMENT_HOST_PORT>` with private `bankflow` broker credentials |

Only the two loopback ports are published. The host ports usually start at 3000 and 15672. The secure service ports inside Compose are 443, 8000, 8443, 5671 and 15671. PostgreSQL on 5432 is internal.

| Synthetic login | Private password name in root `.env` |
|---|---|
| `demo_customer` | `DEMO_CUSTOMER_PASSWORD` |
| `demo_employee` | `DEMO_EMPLOYEE_PASSWORD` |
| `demo_supervisor` | `DEMO_SUPERVISOR_PASSWORD` |
| `demo_admin` | `DEMO_ADMIN_PASSWORD` |

The owner-only migration job upgrades eight databases, grants restricted roles and seeds missing teaching identities. Existing passwords remain unchanged. If a demo login was changed, the original generated value may no longer work. Do not project the configuration file. On a private Mac, copy only the supervisor password to the clipboard and clear it after use.

```bash
sed -n 's/^DEMO_SUPERVISOR_PASSWORD=//p' .env | tr -d '\r\n' | pbcopy
```

## Check startup and troubleshoot

```bash
docker compose config -q
docker compose ps -a
docker compose logs --tail 30 migrate
PORT=$(sed -n 's/^FRONTEND_HOST_PORT=//p' .env)
curl --fail --cacert .phase11/ca.pem "https://localhost:$PORT/health/database"
```

- `migrate` should exit with code zero. The portal waits for a healthy backend. Workers depend on successful migration and broker health. A fresh build can take several minutes.
- On a port conflict, choose unused loopback ports in `.env`, then rerun Compose. Legacy backend, AMQP and PostgreSQL host-port variables are unused.
- If a mounted file is missing, run setup again in the same directory. Keep original encryption keys, passwords and previous message generations. If a secret or database was lost, restore the consistent backup. Replacing a password in a file cannot change a populated database user.
- `DEMO_ENABLED=false` disables teaching actions and automatic seeding. `REQUEST_AGENTS=3` is the default. Apply pool-size changes while owners are idle. Changing the project or folder name changes which Compose volumes are selected. Reuse the original project name for upgrades.
- Leaf certificates last 180 days. Stop the stack, run `python3 scripts/setup_local.py --renew` and recreate the containers. The local CA lasts 1,825 days. CA replacement requires fresh trust and leaf issuance. [Message rotation](docs/MESSAGE_ENCRYPTION_AND_SECURITY.md#rotate-in-a-maintenance-window) is separate.

## Stop or upgrade

```bash
docker compose stop
docker compose up -d
```

Back up the private root configuration and consistent PostgreSQL and broker volumes together before upgrading. Keep `.env` and `.phase11` out of Git and ZIP files. This stack reuses `postgres_data` and uses a new `secure_rabbit` volume. Old broker queues are left untouched and disconnected. After database restoration, rotate message keys before emitting more messages. Never use a volume-deleting reset as a login repair. Use `docker compose down` without volume removal only when the project is no longer needed.
