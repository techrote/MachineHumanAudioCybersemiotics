#!/usr/bin/env bash
# Provision only the requested runtime packages; retain signed Ubuntu indexes.
set -euo pipefail
sources=$1
ca=$2
shift 2
test -s "$sources" && test -s "$ca" && test "$#" -gt 0 || exit 1
# The official Ubuntu image uses deb822. Refuse unexpected mirror layouts.
sed -i -e 's|http://archive.ubuntu.com/ubuntu|https://archive.ubuntu.com/ubuntu|g' \
       -e 's|http://security.ubuntu.com/ubuntu|https://security.ubuntu.com/ubuntu|g' "$sources"
grep -Eq '^URIs: https://archive\.ubuntu\.com/ubuntu/?$' "$sources"
grep -Eq '^URIs: https://security\.ubuntu\.com/ubuntu/?$' "$sources"
if grep -Eq '^URIs:.*http://' "$sources"; then exit 1; fi
opts=(-o Acquire::Retries=1 -o Acquire::https::Timeout=20 -o "Acquire::https::CAInfo=$ca")
# Never continue after a partial index refresh or an unsuccessful install.
timeout --kill-after=10s 180s apt-get "${opts[@]}" -o APT::Update::Error-Mode=any update
timeout --kill-after=10s 360s apt-get "${opts[@]}" install -y --no-install-recommends "$@"
