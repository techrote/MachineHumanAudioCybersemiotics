#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/bin"
export LOG="$tmp/calls"
export PATH="$tmp/bin:$PATH"
cat > "$tmp/bin/docker" <<'MOCK'
#!/usr/bin/env bash
set -eu
case "$1" in
  image) echo amd64;;
  create) echo fixture-container;;
  rm) echo removed >> "$LOG";;
  cp) case "$2" in
    */status) printf 'Package: fixture\nStatus: install ok installed\n' > "$3";;
    */ubuntu.sources) printf 'Types: deb\nURIs: http://archive.ubuntu.com/ubuntu/\nSuites: resolute\nSigned-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n\nTypes: deb\nURIs: http://security.ubuntu.com/ubuntu/\nSuites: resolute-security\nSigned-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n' > "$3"; if [ "${BAD_MIRROR:-0}" = 1 ]; then sed -i 's/security.ubuntu.com/example.invalid/' "$3"; fi;;
    */ubuntu-archive-keyring.gpg) printf 'fixture keyring\n' > "$3";;
    *) exit 98;;
  esac;;
  *) exit 99;;
esac
MOCK
cat > "$tmp/bin/apt-get" <<'MOCK'
#!/usr/bin/env bash
set -eu
stage=$(dirname "$APT_CONFIG")
printf '%s\n' "$*" >> "$LOG"
# Use the actual apt-config parser to check that the host config is excluded.
config=$(apt-config dump)
grep -Fq "Dir::State::status \"$stage/status\";" <<< "$config"
grep -Fq "Dir::Cache::archives \"$stage/archives\";" <<< "$config"
grep -Fq 'Dir::Etc::parts "empty";' <<< "$config"
grep -Fq 'Dir::Etc::sourceparts "empty";' <<< "$config"
grep -Fq 'APT::Update::Error-Mode "any";' <<< "$config"
if grep -Eq 'Post-Invoke|Pre-Invoke' <<< "$config"; then exit 97; fi
case "$*" in
  update) [ "${UPDATE_STATUS:-0}" = 0 ] || exit "$UPDATE_STATUS"; printf 'fixture index\n' > "$stage/lists/index";;
  '--download-only -y --no-install-recommends install libstdc++6 libx11-6') [ "${INSTALL_STATUS:-0}" = 0 ] || exit "$INSTALL_STATUS"; printf 'fixture package\n' > "$stage/archives/fixture.deb";;
  *) exit 99;;
esac
MOCK
chmod +x "$tmp/bin/"*
fixture() { stage=$(mktemp -d "$tmp/stage.XXXXXX"); : > "$LOG"; }
run() { bash "$here/offline_clean_runtime.sh" stage sha256:0000000000000000000000000000000000000000000000000000000000000000 "$stage" libstdc++6 libx11-6; }
fixture
run
(cd "$stage"; sha256sum -c SHA256SUMS)
test "$(grep -c '^URIs: https://' "$stage/etc/ubuntu.sources")" -eq 2
test "$(grep -c "^Signed-By: $stage/etc/ubuntu-archive-keyring.gpg$" "$stage/etc/ubuntu.sources")" -eq 2
test "$(grep -c '^removed$' "$LOG")" -eq 1
printf 'PASS: isolated authenticated download command sequence and manifest\n'
printf 'changed\n' >> "$stage/archives/fixture.deb"
if (cd "$stage"; sha256sum -c SHA256SUMS); then exit 1; fi
printf 'PASS: changed package fails manifest verification\n'
fixture
if UPDATE_STATUS=100 run; then exit 1; fi
# Bash ignores errexit within a conditional function, but the child script retains it.
test "$(cat "$LOG")" = $'update\nremoved'
test ! -e "$stage/SHA256SUMS"
printf 'PASS: update failure prevents download and manifest\n'
fixture
if INSTALL_STATUS=100 run; then exit 1; fi
test ! -e "$stage/SHA256SUMS"
test "$(grep -c '^removed$' "$LOG")" -eq 1
printf 'PASS: download failure propagates\n'
fixture
if BAD_MIRROR=1 run; then exit 1; fi
test "$(cat "$LOG")" = removed
printf 'PASS: unexpected mirror rejected before APT\n'
