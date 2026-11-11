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

# Ensure shared external network exists before stack deploy.
if docker network inspect "$WEBPROXY_NETWORK_NAME" >/dev/null 2>&1; then
	NETWORK_DRIVER="$(docker network inspect -f '{{.Driver}}' "$WEBPROXY_NETWORK_NAME")"
	NETWORK_SCOPE="$(docker network inspect -f '{{.Scope}}' "$WEBPROXY_NETWORK_NAME")"
	if [[ "$NETWORK_DRIVER" != "overlay" || "$NETWORK_SCOPE" != "swarm" ]]; then
		echo "Network '$WEBPROXY_NETWORK_NAME' exists but is '$NETWORK_DRIVER/$NETWORK_SCOPE'; expected 'overlay/swarm'." >&2
		echo "Remove or rename the conflicting network, then re-run deploy." >&2
		exit 1
	fi
else
	echo "Creating missing overlay network: $WEBPROXY_NETWORK_NAME"
	docker network create --driver overlay --attachable "$WEBPROXY_NETWORK_NAME" >/dev/null
fi

docker compose -f "$STACKS_FOLDER"/dns/docker-compose.yml -p temp-dns up -d
docker compose -f "$STACKS_FOLDER"/mgmt/docker-compose.yml -p temp-mgmt up -d
docker compose -f "$STACKS_FOLDER"/vault/docker-compose.yml -p temp-vault up -d
docker compose -f "$STACKS_FOLDER"/webproxy/docker-compose.yml -f "$STACKS_FOLDER"/webproxy/docker-compose.local.yml -p temp-webproxy up -d
