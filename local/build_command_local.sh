#!/bin/bash

set -euo pipefail

# Always run from the directory containing this script.
cd "$(dirname "${BASH_SOURCE[0]}")"

FOLDER_NAME="../hpi-stacks/command"

# Load stack-level environment variables used by compose interpolation.
ENV_FILE="$FOLDER_NAME/.env"
if [[ -f "$ENV_FILE" ]]; then
	set -a
	. "$ENV_FILE"
	set +a
fi

UID_OPTION=""
GID_OPTION=""

while [[ $# -gt 0 ]]; do
	case "$1" in
		--uid|--gid)
			if [[ $# -lt 2 || ! "$2" =~ ^[0-9]+$ ]]; then
				echo "A numeric value is required for $1." >&2
				exit 1
			fi
			if [[ "$1" == "--uid" ]]; then
				UID_OPTION="$2"
			else
				GID_OPTION="$2"
			fi
			shift 2
			;;
		-h|--help)
			echo "Usage: $0 [--uid UID] [--gid GID]${USER_OPTIONS_USAGE_SUFFIX:-}"
			exit 0
			;;
		*)
			echo "Unknown argument: $1" >&2
			echo "Usage: $0 [--uid UID] [--gid GID]${USER_OPTIONS_USAGE_SUFFIX:-}" >&2
			exit 1
			;;
	esac
done

if [[ -n "$UID_OPTION" ]]; then
	export HPI_APP_UID="$UID_OPTION"
fi
if [[ -n "$GID_OPTION" ]]; then
	export HPI_APP_GID="$GID_OPTION"
fi

# build stack image(s) and push to local registry
BUILD_COMPOSE_FILES=(-f "$FOLDER_NAME"/docker-compose.yml)
BUILD_COMPOSE_FILES+=( -f "$FOLDER_NAME"/docker-compose.local.yml)
docker compose "${BUILD_COMPOSE_FILES[@]}" build --no-cache
