#!/bin/sh
# Use a disposable container with no host mounts or published ports.
set -eu
cd "$(dirname "$0")"
COPYFILE_DISABLE=1 tar --no-xattrs -cf - linux.py stalled.py |
docker --context "${1:?pass a Docker context}" run --init --rm -i debian:12 sh -ec '
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq </dev/null
    apt-get install -y -qq --no-install-recommends openssh-server openssh-client sudo python3 </dev/null >/dev/null
    tar -xf - -C /opt linux.py stalled.py
    mv /opt/linux.py /opt/trial.py
    exec timeout 120 python3 -I /opt/trial.py
'
