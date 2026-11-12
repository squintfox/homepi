#!/bin/bash

set -euo pipefail

# Always run from the directory containing this script.
cd "$(dirname "${BASH_SOURCE[0]}")"

FOLDER_NAME="../hpi-stacks/build"

# Load stack-level environment variables used by compose interpolation.
ENV_FILE="$FOLDER_NAME/.env"
if [[ -f "$ENV_FILE" ]]; then
	set -a
	. "$ENV_FILE"
	set +a
fi

# build stack image(s) and push to local registry
BUILD_COMPOSE_FILES=(-f "$FOLDER_NAME"/docker-compose.yml)
BUILD_COMPOSE_FILES+=( -f "$FOLDER_NAME"/docker-compose.local.yml)
docker compose "${BUILD_COMPOSE_FILES[@]}" run --rm --no-deps build-command
docker compose "${BUILD_COMPOSE_FILES[@]}" run --rm --no-deps build-webproxy
