# BankFlow on two laptops

Use synthetic data on a trusted classroom LAN. Both browsers use the same HTTPS hostname. Only the host runs Docker. Keep that laptop awake with Docker Desktop, PostgreSQL, RabbitMQ, Nginx, the API, dispatchers and workers running. There is no internet or offline access.

## Open the portals

On the host, run `scripts/open_shared_mac.command` to open a dedicated Chrome profile. To print both addresses and the public issuer fingerprint, run these commands from the checkout.

```sh
host=$(sed -n 's/^BANKFLOW_SHARED_HOST=//p' .env.shared.local)
printf 'Customer  https://%s:8443/customer/login\nStaff     https://%s:8443/bank/login\n' "$host" "$host"
openssl x509 -in .phase11/shared/BankFlow-LAN.crt -noout -fingerprint -sha256
```

1. Give the other laptop **only** the public `BankFlow-LAN.crt` or the prepared classroom client ZIP. Compare the SHA-256 certificate fingerprint directly with the host. Never share the internal CA, keys, configuration directory, backups or database access.
2. In a dedicated Chrome profile, open `chrome://certificate-manager/localcerts/usercerts`. Under **Trusted Certificates**, import the public certificate and verify the displayed hash. Remove it if it differs. Use the same profile for sign-in. No keychain change is needed. Never bypass certificate warnings.
3. Open `/health/database` at the printed HTTPS origin. Expect `connected` and `bankflow_ai`. If the hostname does not resolve, use a network administrator-approved DNS or hosts entry mapping that name to the host's current private IPv4. Guest Wi-Fi may isolate clients. Use the hostname in the browser even with a manual mapping. Check for a verified connection before signing in.
4. Submit a synthetic request. On the other laptop, open **All Requests**, clear filters and search the exact ID. Compare service, status and version. Check **Human Review**, **Needs Correction** or **Completed** as appropriate. Recorded Replay defaults to completed requests. Pick the **Customer portal · MAIN** pool for customer history.

Use separate browser profiles for simultaneous logins on one device. On your friend's laptop, `localhost` opens their own machine. Staff can request corrections. Approval requires a supervisor or administrator.

## Configure or restart the host

This overlay requires a working [local installation](../DEPLOYMENT.md) and its original Compose project name. It requires existing PostgreSQL and secure RabbitMQ volumes. Keep the original `.env` and `.phase11`. Do not run another installation against those volumes or copy active messaging keys to another host.

For first setup only, copy `.env.shared.example` to `.env.shared.local`. Set the lowercase Mac LocalHostName followed by `.local` and a private interface IPv4 address. Use `scutil --get LocalHostName` and check the active interface in Network settings. Reserve the IP if possible.

```sh
python3 scripts/issue_shared_tls.py "$(sed -n 's/^BANKFLOW_SHARED_HOST=//p' .env.shared.local)"
scripts/shared.sh config -q
scripts/shared.sh build migrate frontend
```

The issuer is constrained to the hostname and its signing key is discarded. The web certificate lasts 89 days. To renew or change names, stop the frontend, preserve the old shared TLS directory privately outside the checkout, issue a new pair and recreate the frontend. Replace the public certificate on both clients and in any client ZIP. Remove the old browser trust. An IP-only change requires updating `BANKFLOW_LAN_IP` and running `scripts/shared.sh up -d --no-deps frontend`.

Start an already migrated installation without running the bootstrap or seeding.

```sh
scripts/shared.sh up -d --wait --no-deps postgres rabbitmq
scripts/shared.sh up -d --wait --no-deps backend agent-worker dispatch-main blr001 che001 hyd001 dispatch-blr001 dispatch-che001 dispatch-hyd001 frontend
scripts/shared.sh ps
```

Use `scripts/shared.sh restart backend agent-worker dispatch-main frontend` for an application restart. To return to loopback-only access, run `docker compose up -d --wait --no-deps backend agent-worker dispatch-main frontend`. The local launcher also selects loopback-only mode.

## Data and provisioning

MAIN uses `postgres:5432`, database `bankflow_ai`, schema `public`. The API and worker use `bf_main`. The dispatcher uses `bf_main_dispatch`. The owner runs one-off provisioning and migrations. The broker vhost is `main`. `BR-MAIN-001` is a customer business branch. BLR001, CHE001 and HYD001 have separate databases, credentials and vhosts. SIM does not feed LIVE delivery.

The wrapper loads the root environment first, then the private shared overlay. Compose service environment entries override generated role files. Shell overrides can take precedence, so clear unrelated Compose variables first. MAIN rejects unexpected database and broker settings. PostgreSQL stays inside the trusted private Docker network. Only the TLS listener on port 8443 is shared. Nginx checks Host and Origin, verifies upstream TLS and forwards the original Host. The HTTPS API ignores forwarded headers for trust decisions. Login cookies stay Secure and HttpOnly.

No migration is needed at Alembic head. For an actual schema upgrade, back up and stop application writers first, keep PostgreSQL running and run `scripts/shared.sh run --rm --no-deps migrate`. This owner-only bootstrap is for the dedicated Compose cluster. Never run it on a hosted provider. A remote cutover needs separate grants, CA and hostname verification with `verify-full`, and a new deployment plan.

```sh
scripts/shared.sh run --rm --no-deps migrate python -m app.provision_staff --database bankflow_ai
scripts/shared.sh run --rm --no-deps tests python -m pytest tests/test_shared_bankflow.py -q
```

Use the hidden password prompt. The command audits changes, checks for conflicting usernames, codes and emails, and leaves other identities untouched. Matching credentials are unchanged on rerun. It never runs at startup. Tests use the TEST pool and restricted test role only.

## Private backup and recovery

Run `scripts/backup_shared.sh "$HOME/Library/Application Support/BankFlow Backups"` on the Mac during a quiet period. It briefly stops the stack, archives both volumes and matching keys, writes checksums, and restarts the same containers. Keep the owner-only snapshots on encrypted storage. The archives contain secrets. A second private copy on separate media protects against host loss.

Restore only during a maintenance window. Stop the old project with `scripts/shared.sh stop` and leave it stopped. Retain its files and volumes for rollback. Use a clean private copy of the same application source and the PostgreSQL and RabbitMQ images recorded in `images.txt`. Set `snapshot` to the absolute backup folder. The following restores into **new, empty volumes**.

```sh
set -eu
umask 077
(cd "$snapshot" && shasum -a 256 -c SHA256SUMS)
test ! -e .env && test ! -e .env.shared.local && test ! -e .phase11 || exit 1
tar -xzf "$snapshot/private.tgz"
export COMPOSE_PROJECT_NAME="bankflow-recovered-$(date +%s)"
printf '\nCOMPOSE_PROJECT_NAME=%s\n' "$COMPOSE_PROJECT_NAME" >> .env
restore_volume() {
  vol="${COMPOSE_PROJECT_NAME}_$1"
  if docker volume inspect "$vol" >/dev/null 2>&1; then return 1; fi
  docker volume create "$vol"
  docker run -i --rm --network none --pull never --mount "type=volume,src=$vol,dst=/data" \
    --entrypoint sh postgres:16-alpine -ec 'test -z "$(ls -A /data)" && tar -xzpf - -C /data' < "$snapshot/$2.tgz"
}
restore_volume postgres_data postgres
restore_volume secure_rabbit rabbitmq
python3 scripts/setup_local.py --rotate
scripts/shared.sh build migrate frontend
scripts/shared.sh up -d --wait --no-deps postgres rabbitmq
scripts/shared.sh run --rm --no-deps migrate
```

Keep the field-encryption key. [Message rotation](MESSAGE_ENCRYPTION_AND_SECURITY.md#rotate-in-a-maintenance-window) retains historical keys and pins new signers before any new emissions because the restored nonce sequence may have gone backwards. Check the restored table counts, references and target IP before starting applications. Verify historical decryption, receipts and fulfillment counts. To roll back, stop recovery before returning to the original folder and original project name. Reconcile any post-restore writes before switching. Never remove source volumes or run both stacks.
