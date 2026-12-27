#!/bin/bash
# Gets the newest version of the learning site and runs it on this Mac or Linux computer.
#
#   bash tools/run_latest.sh                        the newest main
#   bash tools/run_latest.sh 32                     pull request 32, before it is merged
#   bash tools/run_latest.sh --server http://...    use this GNS3 server from now on
#
# It works in its own folder, ~/.netops-labs-latest, and only reads from this clone: the address of
# the repository and the settings in config/. See docs/LEARNING_SITE.md.
set -euo pipefail

CLONE="$(cd "$(dirname "$0")/.." && pwd)"
FOLDER="$HOME/.netops-labs-latest"
SITE=http://127.0.0.1:8600
NODE_RELEASES=https://nodejs.org/dist/latest-v22.x

fail() {
    echo "$1" >&2
    exit 1
}

mkdir -p "$FOLDER/data" "$FOLDER/backups"
ref=refs/heads/main
name="the newest main"
while [ $# -gt 0 ]; do
    case "$1" in
        --server)
            [ $# -ge 2 ] || fail "--server needs an address, such as http://your-gns3-server"
            echo "$2" > "$FOLDER/server"
            shift
            ;;
        *[!0-9]* | "") fail "Give the number of a pull request, or nothing for the newest main." ;;
        *)
            ref="refs/pull/$1/head"
            name="pull request $1"
            ;;
    esac
    shift
done

if [ ! -f "$FOLDER/server" ] && [ ! -f "$CLONE/config/app_config.local.json" ]; then
    fail "Which GNS3 server? Name it once, and it is remembered: bash tools/run_latest.sh --server http://your-gns3-server"
fi
if curl -s -o /dev/null "$SITE"; then
    fail "Something already runs at $SITE. Stop it first, with Control-C in its window."
fi

PYTHON=""
for candidate in python3.14 python3.13 python3.12 python3.11 python3.10 python3; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done
[ -n "$PYTHON" ] || fail "This needs Python 3.10 or newer: https://www.python.org/downloads/"

# Node.js builds the pages. This copy stays in the folder, so nothing is installed on the computer.
if [ ! -x "$FOLDER/node/bin/node" ]; then
    echo "Getting Node.js, only this once..."
    case "$(uname -s)-$(uname -m)" in
        Darwin-arm64) system=darwin-arm64 ;;
        Darwin-x86_64) system=darwin-x64 ;;
        Linux-x86_64) system=linux-x64 ;;
        Linux-aarch64) system=linux-arm64 ;;
        *) fail "There is no Node.js download for this kind of computer." ;;
    esac
    download="$(mktemp -d)"
    line="$(curl -fsSL "$NODE_RELEASES/SHASUMS256.txt" | grep -- "-$system.tar.gz\$")"
    archive="${line##* }"
    curl -fsSL -o "$download/$archive" "$NODE_RELEASES/$archive"
    (cd "$download" && echo "$line" | shasum -a 256 -c - >/dev/null) || fail "The Node.js download is damaged. Try again."
    mkdir "$download/node"
    tar -xzf "$download/$archive" -C "$download/node" --strip-components 1
    rm -rf "$FOLDER/node"
    mv "$download/node" "$FOLDER/node"
    rm -rf "$download"
fi

echo "Getting $name..."
CODE="$FOLDER/code"
[ -d "$CODE/.git" ] || git init --quiet "$CODE"
git -C "$CODE" fetch --quiet --depth 1 "$(git -C "$CLONE" remote get-url origin)" "$ref"
git -C "$CODE" checkout --quiet --force --detach FETCH_HEAD
commit="$(git -C "$CODE" rev-parse --short HEAD)"
for settings in app_config.local.json template_overrides.local.json; do
    rm -f "$CODE/config/$settings"
    [ ! -f "$CLONE/config/$settings" ] || cp "$CLONE/config/$settings" "$CODE/config/"
done

if [ "$(cat "$FOLDER/built" 2>/dev/null)" != "$commit" ] || ! "$FOLDER/python/bin/python" -c '' 2>/dev/null; then
    echo "Building the site..."
    rm -f "$FOLDER/built"
    "$PYTHON" -m venv --clear "$FOLDER/python"
    "$FOLDER/python/bin/python" -m pip install --quiet --disable-pip-version-check -r "$CODE/install/requirements-web.txt"
    (
        cd "$CODE/web" && PATH="$FOLDER/node/bin:$PATH" && npm ci --no-audit --no-fund && npm run build
    ) >"$FOLDER/build.log" 2>&1 || fail "The pages could not be built. $FOLDER/build.log says why."
    echo "$commit" > "$FOLDER/built"
fi

echo
git -C "$CODE" log -1 --format="This is $name: %h, %s"
echo "Open $SITE and press Control-C here to stop."
export NETOPS_BUILD="$commit"
[ ! -f "$FOLDER/server" ] || export NETOPS_GNS3_SERVER="$(cat "$FOLDER/server")"
cd "$CODE"
exec "$FOLDER/python/bin/python" -m netops_labs.web \
    --instance latest --data-dir "$FOLDER/data" --backup-dir "$FOLDER/backups"
