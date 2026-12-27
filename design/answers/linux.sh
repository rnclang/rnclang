#!/bin/sh
# Use a disposable container with no host mounts or published ports.
set -eu
cd "$(dirname "$0")"
docker --context "${1:?pass a Docker context}" run --init --rm -i debian:12 sh -ec '
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq </dev/null
    apt-get install -y -qq --no-install-recommends openssh-server openssh-client sudo python3 </dev/null >/dev/null
    cat >/opt/trial.py
    exec timeout 90 python3 -I /opt/trial.py
' <linux.py
