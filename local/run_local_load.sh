#!/bin/bash

set -euo pipefail

# Always run from the directory containing this script.
cd "$(dirname "${BASH_SOURCE[0]}")"

FOLDER_NAME="../hpi-stacks/command"
WEBPROXY_NETWORK_NAME="webproxy-backend"

# Load stack-level environment variables used by compose interpolation.
ENV_FILE="$FOLDER_NAME/.env"
if [[ -f "$ENV_FILE" ]]; then
	set -a
	. "$ENV_FILE"
	set +a
fi

INITIALIZE_OPTION=false
while [[ $# -gt 0 ]]; do
	case "$1" in
		--initialize)
			INITIALIZE_OPTION=true
			shift
			;;
		-h|--help)
			echo "Usage: $0 [--initialize]"
			exit 0
			;;
		*)
			echo "Unknown argument: $1" >&2
			echo "Usage: $0 [--initialize]" >&2
			exit 1
			;;
	esac
done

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

# Run "load" as a one-off swarm service (not part of the stack).
SERVICE_NAME="homepi-load-local"
docker service rm "$SERVICE_NAME" >/dev/null 2>&1 || true
trap 'docker service rm "$SERVICE_NAME" >/dev/null 2>&1 || true' EXIT

LOAD_COMMAND="git -C /stacks/ pull && git pull && uv run homepi/load.py"
if [[ "$INITIALIZE_OPTION" == true ]]; then
	LOAD_COMMAND+=" --initialize"
fi

docker service create \
	--name "$SERVICE_NAME" \
	--detach \
	--restart-condition none \
	--replicas 1 \
	--no-resolve-image \
	--network "$WEBPROXY_NETWORK_NAME" \
	--env HOME=/home/app \
	--env UV_CACHE_DIR=/home/app/.cache/uv \
	--env UV_LINK_MODE=copy \
	--mount type=volume,src=homepi_repo,dst=/homepi \
	--mount type=volume,src=homepi_stacks,dst=/stacks \
	--mount type=volume,src=local_data_path,dst=/local-data \
	--secret hpi_vault_token \
	--secret hpi_portainer_token \
	--secret hpi_desec_token \
	--secret hpi_tfstate_passphrase \
	hpi-command:local \
	bash -c "$LOAD_COMMAND" >/dev/null

docker service logs --follow --raw "$SERVICE_NAME" &
LOGS_PID=$!
while :; do
	STATE="$(docker service ps "$SERVICE_NAME" --format '{{.CurrentState}}' --no-trunc | head -n1)"
	case "$STATE" in
		Complete*) break ;;
		Failed*|Rejected*|Shutdown*) sleep 1; kill "$LOGS_PID" 2>/dev/null || true; echo "load $STATE" >&2; exit 1 ;;
	esac
	sleep 2
done
sleep 1
kill "$LOGS_PID" 2>/dev/null || true
