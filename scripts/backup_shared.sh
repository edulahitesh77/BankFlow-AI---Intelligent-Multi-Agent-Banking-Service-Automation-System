#!/bin/sh
# Cold snapshot of both volumes and the matching private configuration.
set -eu
umask 077
cd "$(dirname "$0")/.."
dc() { sh scripts/shared.sh "$@"; }
root="${1:?Pass an absolute private backup directory outside the checkout}"
case "$root" in /*) ;; *) echo "Absolute path required" >&2; exit 1 ;; esac
mkdir -p "$root"
case "$(cd "$root" && pwd -P)/" in
    "$(pwd -P)"/*) echo "Keep backups outside the checkout" >&2; exit 1 ;;
esac
dest=$(mktemp -d "$root/bankflow-$(date +%Y%m%d)-XXXXXX")

pg=$(dc ps -q postgres)
broker=$(dc ps -q rabbitmq)
pgvol=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}' "$pg")
mqvol=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/rabbitmq"}}{{.Name}}{{end}}{{end}}' "$broker")
test -n "$pgvol" && test -n "$mqvol" || exit 1
docker inspect -f '{{.Config.Image}} {{.Image}}' "$pg" "$broker" > "$dest/images.txt"
helper=$(docker inspect -f '{{.Image}}' "$pg")
apps=$(dc ps --services --status running | grep -Ev '^(postgres|rabbitmq)$')
# Only resume existing application containers, never launch an owner or test job.
if echo "$apps" | grep -Eq '^(tests|migrate)$'; then
    echo "Wait for tests and migration to finish" >&2
    exit 1
fi
resume() {
    dc up -d --no-deps --no-recreate --wait postgres rabbitmq
    dc up -d --no-deps --no-recreate --wait $apps
}
archive() {
    docker run --rm --network none --read-only --pull never \
        --mount "type=volume,src=$1,dst=/data,readonly" \
        --entrypoint tar "$helper" -czf - -C /data . > "$dest/$2.tgz"
    tar -tzf "$dest/$2.tgz" >/dev/null
}
trap resume EXIT
trap 'exit 1' HUP INT TERM
dc stop -t 60 $apps
dc stop -t 60 postgres rabbitmq
for id in "$pg" "$broker"; do
    test "$(docker inspect -f '{{.State.Status}}:{{.State.ExitCode}}' "$id")" = "exited:0" || {
        echo "Unclean stop. Snapshot cancelled." >&2
        exit 1
    }
done
archive "$pgvol" postgres
archive "$mqvol" rabbitmq
tar --exclude='.phase11/bootcheck-*' -czf "$dest/private.tgz" .env .env.shared.local .phase11
tar -tzf "$dest/private.tgz" >/dev/null
(cd "$dest" && shasum -a 256 images.txt *.tgz > SHA256SUMS)
echo "Private snapshot saved in $dest"
