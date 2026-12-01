#!/usr/bin/env bash
# Optional native APT test; synthetic signed local repository only, no real install.
# Requires Python 3, GnuPG, dpkg-dev, apt and curl; root uses nobody for APT.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(mktemp -d); server=
trap 'if [[ -n "$server" ]]; then kill "$server" 2>/dev/null || true; fi; rm -rf "$root"' EXIT
chmod 755 "$root"; mkdir -p "$root/repo/pool" "$root/repo/dists/fixture/main/binary-amd64" "$root/gnupg"; chmod 700 "$root/gnupg"
for p in mhac-fixture-lib mhac-fixture-app; do
 mkdir -p "$root/$p/DEBIAN" "$root/$p/usr/share/$p"
 { printf 'Package: %s\nVersion: 1.0\nArchitecture: amd64\nMaintainer: Test Fixture <test@example.invalid>\nDescription: synthetic local APT fixture\n' "$p"; if [[ "$p" == mhac-fixture-app ]]; then printf 'Depends: mhac-fixture-lib (= 1.0)\n'; fi; } > "$root/$p/DEBIAN/control"
 echo fixture > "$root/$p/usr/share/$p/data"
 dpkg-deb --build "$root/$p" "$root/repo/pool/$p.deb" >/dev/null
done
(cd "$root/repo"; dpkg-scanpackages pool /dev/null > dists/fixture/main/binary-amd64/Packages)
(cd "$root/repo/dists/fixture"; printf 'Origin: Synthetic fixture\nLabel: Fixture\nSuite: fixture\nCodename: fixture\nDate: %s\nArchitectures: amd64\nComponents: main\nSHA256:\n' "$(date -Ru)" > Release; f=main/binary-amd64/Packages; printf ' %s %s %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$(wc -c < "$f")" "$f" >> Release)
gpg --homedir "$root/gnupg" --batch --passphrase '' --quick-gen-key 'Fixture Test <fixture@example.invalid>' ed25519 sign 0 >/dev/null 2>&1
gpg --homedir "$root/gnupg" --batch --yes --clearsign --output "$root/repo/dists/fixture/InRelease" "$root/repo/dists/fixture/Release"
stage=$root/stage; mkdir -p "$stage/etc/empty" "$stage/lists/partial" "$stage/archives/partial"; touch "$stage/etc/empty.conf" "$stage/status"
gpg --homedir "$root/gnupg" --export > "$stage/etc/ubuntu-archive-keyring.gpg"
python3 - "$root" > "$root/http.log" 2>&1 <<'PYTHON' &
import functools, http.server, pathlib, sys
root = pathlib.Path(sys.argv[1])
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root / "repo")
with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
    (root / "port").write_text(str(server.server_port))
    server.serve_forever()
PYTHON
server=$!
for i in {1..20}; do test -s "$root/port" && break; sleep .1; done
port=$(cat "$root/port")
curl -fsS "http://127.0.0.1:$port/dists/fixture/InRelease" >/dev/null
printf 'Types: deb\nURIs: http://127.0.0.1:%s/\nSuites: fixture\nComponents: main\nSigned-By: %s/etc/ubuntu-archive-keyring.gpg\n' "$port" "$stage" > "$stage/etc/ubuntu.sources"
sed -n '/^Dir::Etc /,/^APT::Update::Error-Mode /p' "$here/offline_clean_runtime.sh" | sed "s|\$stage|$stage|g" > "$stage/apt.conf"
as_user=()
if [[ $(id -u) == 0 ]]; then
  chown -R nobody:nogroup "$stage"
  as_user=(runuser -u nobody --)
fi
"${as_user[@]}" env APT_CONFIG="$stage/apt.conf" apt-get update
"${as_user[@]}" env APT_CONFIG="$stage/apt.conf" apt-get --download-only -y --no-install-recommends install mhac-fixture-app
ls -l "$stage/archives"/*.deb
# Reject damaged package on an otherwise valid signed-index closure.
rm "$stage/archives"/*.deb
printf 'X' | dd of="$root/repo/pool/mhac-fixture-lib.deb" bs=1 seek=100 conv=notrunc status=none
if "${as_user[@]}" env APT_CONFIG="$stage/apt.conf" apt-get --download-only -y --no-install-recommends install mhac-fixture-app; then echo 'ERROR: corrupt package accepted'; exit 1; fi
printf 'PASS: native non-root signed APT dependency closure; corrupt package rejected\n'
