#!/bin/sh
# Use a separate package database in each trial and no host mounts.
set -eu
cd "$(dirname "$0")"
context=${1:?pass a Docker context}
for release in 12 13; do
    docker --context "$context" run --rm --init -i "debian:$release" sh -ec '
        export DEBIAN_FRONTEND=noninteractive
        apt-get update -qq </dev/null
        apt-get install -y -qq --no-install-recommends python3 locales strace </dev/null >/dev/null
        localedef -i de_DE -f UTF-8 de_DE.UTF-8 </dev/null
        exec timeout 90 python3 -I -u -
    ' <installer.py
done
