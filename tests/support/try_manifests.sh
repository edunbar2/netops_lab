#!/usr/bin/env bash
# Run the example site on a throwaway kind cluster: open it through its ingress, back up and restore.
set -euo pipefail
cd "$(dirname "$0")/kind-site"

host=labs.example.com
work=$(mktemp -d)
kube() { kubectl -n netops-labs "$@"; }
backup() { kube exec deployment/netops-labs -- python -m netops_labs.learning.backup "$@"; }

kubectl create namespace netops-labs
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=$host" -addext "subjectAltName=DNS:$host" \
  -keyout "$work/tls.key" -out "$work/tls.crt" 2>/dev/null
kube create secret tls netops-labs-tls --key "$work/tls.key" --cert "$work/tls.crt"
kubectl kustomize --load-restrictor LoadRestrictionsNone . | kubectl apply -f -
kube rollout status deployment/netops-labs --timeout 180s

kubectl -n ingress-nginx port-forward service/ingress-nginx-controller 8443:443 >/dev/null &
forward=$!
trap 'kill $forward; rm -r "$work"' EXIT

ask() {
  curl --silent --show-error --fail --retry 10 --retry-delay 2 --retry-all-errors \
    --cacert "$work/tls.crt" --resolve "$host:8443:127.0.0.1" "https://$host:8443$1" "${@:2}"
}
expect() {
  answer=$(ask "$1")
  if ! grep --quiet "$2" <<<"$answer"; then
    echo "$1 does not contain $2: $answer" >&2
    exit 1
  fi
}

expect / '<html'
expect /health '"ok"'
backup now
ask /api/lessons/what-a-vlan-does/finish --request POST
expect /api/tracks/ccna-foundations '"done":true'

expect_the_backup() {
  kube rollout status deployment/netops-labs --timeout 120s
  answer=$(ask /api/tracks/ccna-foundations)
  if grep --quiet '"done":true' <<<"$answer"; then
    echo "The restore did not go back to the backup." >&2
    exit 1
  fi
}

copy=$(backup list | tail -1)
backup restore "$copy"
kube rollout restart deployment/netops-labs
expect_the_backup

# The way that also works when the site does not start.
ask /api/lessons/what-a-vlan-does/finish --request POST
kube set env deployment/netops-labs NETOPS_RESTORE="$copy"
expect_the_backup

expect /api/status '"working":true'
expect /api/status '"build":"local"'
echo "The site, a backup and both ways to restore work."
