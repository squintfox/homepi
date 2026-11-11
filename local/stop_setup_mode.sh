#!/bin/bash

set -euo pipefail

# Always run from the directory containing this script.
cd "$(dirname "${BASH_SOURCE[0]}")"

STACKS_FOLDER="../hpi-stacks"
WEBPROXY_NETWORK_NAME="webproxy-backend"

# Load stack-level environment variables used by compose interpolation.
ENV_FILE="$STACKS_FOLDER/command/.env"
if [[ -f "$ENV_FILE" ]]; then
	set -a
	. "$ENV_FILE"
	set +a
fi

docker compose -f "$STACKS_FOLDER"/webproxy/docker-compose.yml -f "$STACKS_FOLDER"/webproxy/docker-compose.local.yml -p temp-webproxy down
docker compose -f "$STACKS_FOLDER"/vault/docker-compose.yml -p temp-vault down
docker compose -f "$STACKS_FOLDER"/mgmt/docker-compose.yml -p temp-mgmt down
docker compose -f "$STACKS_FOLDER"/dns/docker-compose.yml -p temp-dns down
