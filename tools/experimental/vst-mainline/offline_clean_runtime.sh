#!/usr/bin/env bash
# Fetch signed Ubuntu runtime closure on the runner, then install in the same
# clean image with network disabled. Never install packages on the runner.
set -euo pipefail
mode=$1
shift
case "$mode" in
stage)
  image=$1; stage=$(realpath "$2"); shift 2
  [[ "$image" =~ ^sha256:[0-9a-f]{64}$ ]]
  test "$#" -gt 0 && test -d "$stage" && test -z "$(ls -A "$stage")" || exit 1
  test "$(dpkg --print-architecture)" = amd64
  test "$(docker image inspect --format '{{.Architecture}}' "$image")" = amd64
  mkdir -p "$stage/etc/empty" "$stage/lists/partial" "$stage/archives/partial"
  touch "$stage/etc/empty.conf"
  cid=$(docker create "$image" /bin/true)
  trap 'docker rm "$cid" >/dev/null' EXIT
  docker cp "$cid:/var/lib/dpkg/status" "$stage/status"
  docker cp "$cid:/etc/apt/sources.list.d/ubuntu.sources" "$stage/etc/ubuntu.sources"
  docker cp "$cid:/usr/share/keyrings/ubuntu-archive-keyring.gpg" "$stage/etc/ubuntu-archive-keyring.gpg"
  test -s "$stage/status" && test -s "$stage/etc/ubuntu-archive-keyring.gpg" || exit 1
  sources=$stage/etc/ubuntu.sources
  sed -i -e 's|http://archive.ubuntu.com/ubuntu|https://archive.ubuntu.com/ubuntu|g' \
         -e 's|http://security.ubuntu.com/ubuntu|https://security.ubuntu.com/ubuntu|g' "$sources"
  test "$(grep -c '^URIs:' "$sources")" -eq 2
  grep -Eq '^URIs: https://archive\.ubuntu\.com/ubuntu/?$' "$sources"
  grep -Eq '^URIs: https://security\.ubuntu\.com/ubuntu/?$' "$sources"
  if grep -Eiq '^(Trusted|Allow-Insecure|Allow-Weak|Allow-Downgrade-To-Insecure):[[:space:]]*yes' "$sources"; then exit 1; fi
  test "$(grep -c '^Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg$' "$sources")" -eq 2
  # Replace the keyring location only, not its content or trust policy.
  sed -i "s|^Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg$|Signed-By: $stage/etc/ubuntu-archive-keyring.gpg|" "$sources"
  cat > "$stage/apt.conf" <<CONF
Dir::Etc "$stage/etc";
Dir::Etc::parts "empty";
Dir::Etc::main "empty.conf";
Dir::Etc::sourcelist "ubuntu.sources";
Dir::Etc::sourceparts "empty";
Dir::Etc::preferences "empty.conf";
Dir::Etc::preferencesparts "empty";
Dir::Etc::trustedparts "empty";
Dir::State "$stage";
Dir::State::status "$stage/status";
Dir::State::lists "$stage/lists";
Dir::Cache "$stage";
Dir::Cache::archives "$stage/archives";
Dir::Cache::pkgcache "";
Dir::Cache::srcpkgcache "";
APT::Architecture "amd64";
Acquire::Languages "none";
Acquire::AllowInsecureRepositories "false";
APT::Get::AllowUnauthenticated "false";
Acquire::Retries "1";
Acquire::https::Timeout "20";
APT::Update::Error-Mode "any";
CONF
  # APT_CONFIG is read first; the runner's normal sources/hooks are excluded.
  export APT_CONFIG="$stage/apt.conf"
  timeout --kill-after=10s 180s apt-get update
  timeout --kill-after=10s 360s apt-get --download-only -y --no-install-recommends install "$@"
  (cd "$stage"; sha256sum status etc/ubuntu-archive-keyring.gpg archives/*.deb; find lists -maxdepth 1 -type f ! -name lock -print0 | sort -z | xargs -0 -r sha256sum) > "$stage/SHA256SUMS"
  test -s "$stage/SHA256SUMS"
  printf 'OFFLINE_RUNTIME_IMAGE=%s\n' "$image"
  cat "$stage/SHA256SUMS"
  ;;
install)
  stage=$1; shift
  test "$#" -gt 0
  (cd "$stage"; sha256sum -c SHA256SUMS)
  cmp "$stage/status" /var/lib/dpkg/status
  cmp "$stage/etc/ubuntu-archive-keyring.gpg" /usr/share/keyrings/ubuntu-archive-keyring.gpg
  # Fresh image only; copy authenticated lists and archives into its own cache.
  find "$stage/lists" -maxdepth 1 -type f ! -name lock -exec cp -- {} /var/lib/apt/lists/ \;
  cp -- "$stage"/archives/*.deb /var/cache/apt/archives/
  timeout --kill-after=10s 360s apt-get --no-download -y --no-install-recommends install "$@"
  ;;
*) exit 2;;
esac
