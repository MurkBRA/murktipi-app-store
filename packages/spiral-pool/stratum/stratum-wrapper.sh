#!/bin/bash
set -euo pipefail

mkdir -p /spiralpool/config /spiralpool/logs /spiralpool/data /spiralpool/tls

# Runtipi bind-mounts an empty host directory over /spiralpool/config,
# so seed the template from /spiralpool/defaults when it is missing.
if [ ! -f /spiralpool/config/config.docker.template ] && [ -f /spiralpool/defaults/config.docker.template ]; then
    cp /spiralpool/defaults/config.docker.template /spiralpool/config/config.docker.template
fi

exec /usr/local/bin/stratum-entrypoint.sh "$@"
