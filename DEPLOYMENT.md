# Local demonstration setup

Use a private, writable folder outside shared or synced locations. Start Docker Desktop with local Linux containers (Engine 28+ and Compose v2 or later). Install Python 3.10+ with the standard library. The first build needs internet. If OpenSSL is missing the launcher generates internal certificates in an offline Python container. No host packages or browser trust changes are required.

## macOS

Double-click `start_mac.command` or run `bash start_mac.command` in the extracted folder.

## Windows

Double-click `start_windows.bat` or run `.\start_windows.bat` there in PowerShell. The script uses `py -3` or `python`. Check user-only folder permissions. Windows execution remains unverified.

## Portable mode

The launcher checks Docker, generates private configuration, builds the stack, waits for database health through Nginx and opens the default browser. Use the printed **localhost** URL in Chrome. The browser link uses unencrypted HTTP and WS on loopback. Nginx still verifies the backend certificate against the internal CA. Never change the loopback mapping, forward ports or use tunnels. Use synthetic data on a trusted laptop. Cookies remain Secure, HttpOnly and SameSite=Lax. Chrome supports these cookies on localhost. Other browsers may differ. Localhost cookies are shared across ports. Sign out before switching installations.

A fresh launcher install gets its own Compose project name in `.env`. Existing installations keep their original volumes, passwords and free ports. To upgrade, back up private data and overlay source files in the original folder. Keep its name, `.env` and `.phase11`. Stop with `docker compose stop` in that folder. Rerun the launcher to resume.

For a two-laptop classroom, follow [Shared BankFlow setup](docs/SHARED_BANKFLOW_SETUP.md). The explicit LAN overlay adds a separate HTTPS listener and keeps the default loopback mapping.

## Browser trust

**Optional HTTPS only.** After the first startup, add `BANKFLOW_BROWSER_MODE=https` to the private root `.env` and rerun the launcher. This switches the single browser listener to HTTPS/WSS. Only use this mode if the local CA is trusted. Set the value to `http` to return to portable mode.

1. Read the HTTPS address printed by setup. Keep the hostname `localhost`. Compare the local public CA fingerprint before accepting it.
2. Run `openssl x509 -in .phase11/ca.pem -noout -fingerprint -sha256` on the same host. Ensure this is the certificate you generated. Never install another person's CA or import `ca.key`.
3. On macOS use Keychain Access to import the **public** `.phase11/ca.pem` into your login keychain. Compare the SHA-256 fingerprint. Set trust for SSL only if you control this host and intend to trust this CA. On Windows a personal test machine can use the Current User trusted roots store. Browser profiles with a separate certificate store may require a separate import. On managed machines follow the administrator's policy.
4. Restart the browser. Confirm the address shows a verified connection before entering a password. Remove this trust after the demonstration. Trusting a CA allows it to certify other sites, so keep the private host directory secure.

Setup does not change system trust. The command-line smoke tools trust only the local CA. The Chrome check uses normal browser trust.

## Endpoints and first login

| Endpoint | Address |
|---|---|
| Customer and staff web app | Printed `http://localhost:<FRONTEND_HOST_PORT>` |
| Staff login, API docs and database health | Append `/bank/login`, `/docs` or `/health/database` |
| Monitoring | `ws://localhost:<FRONTEND_HOST_PORT>/ws/agents/monitoring` with a valid staff session |
| Optional broker management | `https://localhost:<RABBITMQ_MANAGEMENT_HOST_PORT>` with private `bankflow` broker credentials |

Only the two loopback ports are published. The host ports usually start at 3001 and 15672. Nginx listens internally on 443 in the selected mode. Internal TLS services use 8000, 8443, 5671 and 15671. PostgreSQL on 5432 is internal.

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

On Windows use PowerShell privately and clear the clipboard after pasting.

```powershell
((Select-String -Path .env -Pattern '^DEMO_SUPERVISOR_PASSWORD=').Line -split '=',2)[1] | Set-Clipboard
```

## Check startup and troubleshoot

```bash
docker compose config -q
docker compose ps -a
docker compose logs --tail 30 migrate
PORT=$(sed -n 's/^FRONTEND_HOST_PORT=//p' .env)
curl --fail "http://localhost:$PORT/health/database"
```

- `migrate` should exit with code zero. The portal waits for a healthy backend. Workers depend on successful migration and broker health. A fresh build can take several minutes.
- On a port conflict, rerun the launcher. Legacy backend, AMQP and PostgreSQL host-port variables are unused.
- If a mounted file is missing, run setup again in the same directory. Keep original encryption keys, passwords and previous message generations. If a secret or database was lost, restore the consistent backup. Replacing a password in a file cannot change a populated database user.
- `DEMO_ENABLED=false` disables teaching actions and automatic seeding. `REQUEST_AGENTS=3` is the default. Apply pool-size changes while owners are idle. Changing the Compose project name changes which Compose volumes are selected. Reuse the original project name for upgrades.
- Leaf certificates last 180 days. Stop the stack, run `python3 scripts/setup_local.py --renew` and recreate the containers. The local CA lasts 1,825 days. CA replacement requires fresh trust and leaf issuance. [Message rotation](docs/MESSAGE_ENCRYPTION_AND_SECURITY.md#rotate-in-a-maintenance-window) is separate.

## Stop or upgrade

```bash
docker compose stop
docker compose up -d
```

Back up the private root configuration and consistent PostgreSQL and broker volumes together before upgrading. Keep `.env` and `.phase11` out of Git and ZIP files. This stack reuses `postgres_data` and uses a new `secure_rabbit` volume. Old broker queues are left untouched and disconnected. After database restoration, rotate message keys before emitting more messages. Never use a volume-deleting reset as a login repair. Use `docker compose down` without volume removal only when the project is no longer needed.
