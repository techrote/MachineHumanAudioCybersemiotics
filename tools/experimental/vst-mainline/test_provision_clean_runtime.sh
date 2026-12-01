#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/bin"
export LOG="$tmp/calls"
export PATH="$tmp/bin:$PATH"
cat > "$tmp/bin/apt-get" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$LOG"
case " $* " in
  *' update '*) exit "${UPDATE_STATUS:-0}";;
  *' install '*) exit "${INSTALL_STATUS:-0}";;
  *) exit 99;;
esac
MOCK
chmod +x "$tmp/bin/apt-get"
fixture() {
  printf 'Types: deb\nURIs: http://archive.ubuntu.com/ubuntu/\nSuites: resolute\nSigned-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n\nTypes: deb\nURIs: http://security.ubuntu.com/ubuntu/\nSuites: resolute-security\n' > "$tmp/sources"
  printf 'test CA fixture\n' > "$tmp/ca"
  : > "$LOG"
}
run() { bash "$here/provision_clean_runtime.sh" "$tmp/sources" "$tmp/ca" libstdc++6 libx11-6; }
fixture
run
test "$(wc -l < "$LOG")" -eq 2
grep -Fq 'APT::Update::Error-Mode=any update' "$LOG"
grep -Fq 'install -y --no-install-recommends libstdc++6 libx11-6' "$LOG"
grep -Fq "Acquire::https::CAInfo=$tmp/ca" "$LOG"
grep -Fq 'Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg' "$tmp/sources"
test "$(grep -c '^URIs: https://' "$tmp/sources")" -eq 2
printf 'PASS: successful signed HTTPS provisioning command sequence\n'
fixture
if UPDATE_STATUS=100 run; then exit 1; fi
test "$(wc -l < "$LOG")" -eq 1
printf 'PASS: update failure prevents install\n'
fixture
if INSTALL_STATUS=100 run; then exit 1; fi
test "$(wc -l < "$LOG")" -eq 2
printf 'PASS: install failure propagates\n'
fixture
sed -i 's/security.ubuntu.com/example.invalid/' "$tmp/sources"
if run; then exit 1; fi
test ! -s "$LOG"
printf 'PASS: unexpected mirror fails before apt\n'
fixture
rm "$tmp/ca"
if run; then exit 1; fi
test ! -s "$LOG"
printf 'PASS: missing CA fails before apt\n'
