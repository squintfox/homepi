import argparse
import os
import sys

import requests
from constants import CONFIG_PATH
from stack import Stack

parser = argparse.ArgumentParser()
parser.add_argument(
    '--initialize',
    action='store_true',
    default=False,
    help='generate environment files and exit before deploying stacks',
)
parser.add_argument(
    '--command-deploy-only',
    action='store_true',
    default=False,
    help='allow deployment of the command stack. skipped when --initialize is specified',
)
args = parser.parse_args()
initialize = args.initialize
command_deploy_only = args.command_deploy_only


def set_technitium_token_from_env() -> None:
    """
    This basically a patch for the Terraform provider which doesn't seem to work with
    username and password in v0.22.  We get a token with default user creds and set to env.
    """
    host = 'http://technitium:5380'
    # USERNAME and PASSWORD can be set via env vars for flexibility, but default to 'admin'
    # if not set
    username = os.getenv('HPI_TECHNITIUM_USERNAME', 'admin')
    password = os.getenv('HPI_TECHNITIUM_PASSWORD', 'admin')

    try:
        response = requests.get(
            f'{host}/api/user/login',
            params={'user': username, 'pass': password},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        print(f"Unable to get Technitium token from {host}: {exc}")
        return

    if payload.get('status') != 'ok' or not payload.get('token'):
        print(
            'Technitium login did not return a token: '
            f"{payload.get('errorMessage', payload)}"
        )
        return

    token = str(payload['token'])
    os.environ['HPI_TECHNITIUM_TOKEN'] = token
    os.environ['TF_VAR_HPI_TECHNITIUM_TOKEN'] = token
    print(
        'Loaded Technitium API token into HPI_TECHNITIUM_TOKEN and TF_VAR_HPI_TECHNITIUM_TOKEN.'
    )


STACKS_PATH = os.path.join('/', 'stacks')
# STACKS_PATH = 'C:\\git\\homepi-stacks'


def resolve_stack_path(stack_name):
    """Find stack in CONFIG_PATH first, then fall back to STACKS_PATH."""
    config_stack_path = os.path.join(CONFIG_PATH, stack_name)
    if os.path.exists(config_stack_path):
        return config_stack_path
    return os.path.join(STACKS_PATH, stack_name)


base_stack = Stack(name='homepi', path=CONFIG_PATH)
base_config = base_stack.config
if base_config:
    base_config.deploy_env()

    # print("Current HomePi-related environment variables:")
    # for key in sorted(os.environ):
    #     if key.startswith(('HPI_', 'TF_VAR_', 'CFGT_')):
    #         print(f"{key}=***")

    # # TODO: Print contents of the .env file
    # env_file_path = crit_stack.env_file
    # try:
    #     with open(env_file_path, 'r') as env_file:
    #         print("\nContents of critical .env:")
    #         print(env_file.read())
    # except FileNotFoundError:
    #     print(f"\nCritical .env file not found at: {env_file_path}")
else:
    raise RuntimeError("Base config is required for setup but was not found.")

if initialize:
    # run migrations then, run TF for Technitium initialization, which is required for
    # the DNS stack
    set_technitium_token_from_env()
    dns_initial = Stack(
        name='hpi-dns-initial',
        path=os.path.join(CONFIG_PATH, 'dns-initial'),
        base_config=base_config,
    )
    dns_initial.deploy_env_file(libraries=['homepi', 'homepi_shared'])
    if not dns_initial.deploy_stack():
        print("DNS initialization deployment failed.", file=sys.stderr)
        sys.exit(1)
    print("First run detected. Exiting after DNS initialization.")
    sys.exit(0)

if command_deploy_only:
    # command requires also build because build allows the image to push to the registry
    stacks = ['build', 'command']
    for stack in stacks:
        print(f"Deploying {stack} stack.")
        deploy_stack = Stack(
            name=stack,
            path=resolve_stack_path(stack),
            base_config=base_config,
        )
        if not deploy_stack.deploy_stack():
            print(f"{stack} stack deployment failed.", file=sys.stderr)
            sys.exit(1)
    print("Stack deployment completed. Exiting.")
    sys.exit(0)

for stack_name in base_config.get_value('homepi', 'hpi_stacks_enabled'):
    print(f"\nDeploying stack: {stack_name}")
    stack = Stack(
        name=stack_name,
        path=resolve_stack_path(stack_name),
        base_config=base_config,
    )
    if stack_name in base_config.get_value('homepi', 'hpi_skip_stack_deploy'):
        print(f"Skipping Portainer deployment for {stack_name}.")
        stack.deploy_env_file(libraries=['homepi', 'homepi_shared', stack_name])
        if not stack.migrate():
            print(f"Migration failed for stack '{stack_name}'.", file=sys.stderr)
            sys.exit(1)
    else:
        if not stack.deploy_stack():
            print(f"Deployment failed for stack '{stack_name}'.", file=sys.stderr)
            sys.exit(1)
