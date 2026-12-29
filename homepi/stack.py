import logging
import os
import subprocess
from pathlib import Path

from configtool.errors import InvalidCommandOutputError
from configtool_client import Config
from constants import *
from tofupy.tofu import Tofu

logger = logging.getLogger(__name__)
migrate_logger = logging.getLogger('migrate')
terragrunt_logger = logging.getLogger('terragrunt')


def _log_subprocess_output(
    output_logger: logging.Logger, stdout: str | None, stderr: str | None, *, failed: bool
) -> None:
    if stdout:
        for line in stdout.splitlines():
            output_logger.info('%s', line)
    if stderr:
        level = logging.ERROR if failed else logging.WARNING
        for line in stderr.splitlines():
            output_logger.log(level, '%s', line)


class Stack:
    def __init__(self, name: str, path: str, base_config: Config | None = None):
        self._name = name
        self._path = path
        self._base_config = base_config
        self._stack_config = self.read_config()

    @property
    def name(self) -> str:
        return self._name

    @property
    def path(self) -> str:
        return self._path

    @property
    def env_file(self) -> str:
        return os.path.join(self._path, '.env')

    @property
    def migration_script(self) -> str:
        return os.path.join(self._path, 'migrate.sh')

    @property
    def config_file(self) -> str:
        return os.path.join(self._path, 'configtool_db.yml')

    @property
    def config_file_user(self) -> str:
        return os.path.join(self._path, 'configtool_db.user.yml')

    @property
    def tofu_path(self) -> str:
        return os.path.join(self._path, 'tofu')

    @property
    def config(self) -> Config | None:
        return self._stack_config

    @property
    def base_config(self) -> Config | None:
        return self._base_config

    def read_config(self) -> Config | None:
        if os.path.exists(self.config_file):
            stack_config = Config(
                local_file_path=os.path.join(CONFIG_PATH, 'configtool.yml'),
                local_db_path=self.config_file,
            )
            if self.base_config:
                stack_config.merge(self.base_config)

            # unlock first, so you have the secrets available, then unlock again to capture
            # user unlocks
            stack_config.deploy_env(enable_secrets=False)
            stack_config.unlock_secrets()
            stack_config.deploy_env()

            if os.path.exists(self.config_file_user):
                logger.info(
                    f"User config found for stack '{self.name}' at: {self.config_file_user}"
                )
                try:
                    stack_user_config = Config(
                        local_file_path=os.path.join(CONFIG_PATH, 'configtool.yml'),
                        local_db_path=self.config_file_user,
                    )
                    stack_config.merge(stack_user_config)

                    stack_config.deploy_env(enable_secrets=False)
                    stack_config.unlock_secrets()
                    stack_config.deploy_env()
                except InvalidCommandOutputError as exc:
                    logger.warning(
                        f"Skipping invalid user config for stack '{self.name}' at "
                        f"{self.config_file_user}: {exc}"
                    )
        else:
            logger.warning(
                f"No config found for stack '{self.name}' at: {self.config_file}. Returning empty config."
            )
            stack_config = None
        return stack_config

    def migrate(self) -> bool:
        if os.path.exists(self.migration_script):
            try:
                result = subprocess.run(
                    ['bash', self.migration_script],
                    check=True,
                    capture_output=True,
                    text=True,
                    cwd=self._path,
                )
                _log_subprocess_output(
                    migrate_logger, result.stdout, result.stderr, failed=False
                )
                return True
            except FileNotFoundError:
                logger.error(
                    'bash was not found. Install bash or run this script in a Unix-like environment.'
                )
                return False
            except subprocess.CalledProcessError as exc:
                logger.error(
                    'Failed to run %s for stack "%s". Exit code: %s',
                    self.migration_script,
                    self.name,
                    exc.returncode,
                )
                _log_subprocess_output(migrate_logger, exc.stdout, exc.stderr, failed=True)
                return False
        else:
            logger.warning(
                f'migrate.sh for stack "{self.name}" not found at: {self.migration_script}'
            )
        return True

    def deploy_env_file(self, libraries: list[str] | None = None):
        """Deploy the .env file for this stack, merging in any secrets from the provided config."""
        config = self.config or self.base_config
        if config:
            if self.config is None and self.base_config is not None:
                logger.info(
                    f"No stack config found for '{self.name}'. "
                    "Using base config to generate .env."
                )
            config.deploy_env_file(self.env_file, libraries=libraries)
        else:
            logger.error(
                f"Unable to generate .env for stack '{self.name}': "
                "no config is available."
            )

    @staticmethod
    def _log_diagnostic(prefix: str, diagnostic):
        summary = getattr(diagnostic, 'summary', str(diagnostic))
        logger.error('%s: %s', prefix, summary)

        detail = getattr(diagnostic, 'detail', None)
        if detail:
            logger.error('%s detail: %s', prefix, detail)

    def _terragrunt_workspace(self) -> Path:
        cache_path = Path(self.tofu_path) / '.terragrunt-cache'
        candidates = []
        for manifest in cache_path.glob('*/**/.terragrunt-source-manifest'):
            workspace = manifest.parent
            fingerprint = workspace / '.terraform' / 'terragrunt-init-fingerprint'
            if fingerprint.is_file():
                candidates.append((fingerprint.stat().st_mtime_ns, workspace))

        if not candidates:
            raise RuntimeError(
                f'Terragrunt initialization did not create a cache workspace under {cache_path}'
            )

        return max(candidates, key=lambda candidate: candidate[0])[1]

    def deploy_stack(self) -> bool:
        """Deploy the stack using OpenTofu."""
        logger.info('Deploy target stack: "%s" at %s', self.name, self.tofu_path)
        # run any migrations
        if not self.migrate():
            return False

        # you shouldn't need to write env files for portainer stacks
        # though if you left it there, it would theoretically also deploy from the CLI, though
        # you might get into name conflicts

        # self.deploy_env_file(libraries=[self.name, 'homepi_shared'])

        terragrunt_config = os.path.join(self.tofu_path, 'terragrunt.hcl')
        uses_terragrunt = os.path.isfile(terragrunt_config)
        if uses_terragrunt:
            logger.info('Initializing Terragrunt for stack "%s"', self.name)
            try:
                result = subprocess.run(
                    [
                        'terragrunt',
                        'run',
                        '--all',
                        '--non-interactive',
                        '--',
                        'init',
                        '-upgrade',
                        '-input=false',
                        '-no-color',
                    ],
                    cwd=self.tofu_path,
                    env={**os.environ, 'TF_IN_AUTOMATION': '1'},
                    check=True,
                    capture_output=True,
                    text=True,
                )
                _log_subprocess_output(
                    terragrunt_logger, result.stdout, result.stderr, failed=False
                )
                workspace_path = self._terragrunt_workspace()
            except OSError as exc:
                logger.error('Unable to run Terragrunt for stack "%s": %s', self.name, exc)
                return False
            except subprocess.CalledProcessError as exc:
                logger.error(
                    'Terragrunt initialization failed for stack "%s" (exit code %s)',
                    self.name,
                    exc.returncode,
                )
                _log_subprocess_output(
                    terragrunt_logger, exc.stdout, exc.stderr, failed=True
                )
                return False
            except RuntimeError as exc:
                logger.error('%s', exc)
                return False
        else:
            workspace_path = Path(self.tofu_path)

        # Initialize a workspace
        workspace = Tofu(cwd=workspace_path)
        if not uses_terragrunt:
            workspace.init()

        # Validate configuration
        validation = workspace.validate()
        if not validation.valid:
            logger.error('Configuration is invalid!')
            for diagnostic in validation.diagnostics:
                self._log_diagnostic('Error', diagnostic)
            return False

        # Create and review a plan
        plan_log, plan = workspace.plan()
        if plan_log.errors:
            for err in plan_log.errors:
                self._log_diagnostic('Plan error', err)
            logger.error('Plan reported errors; skipping apply.')
            return False

        if plan is None:
            logger.error('No plan produced; skipping apply.')
            logger.error(
                "OpenTofu did not emit a saved plan file. This can happen when planning "
                "fails before plan output is written."
            )
            return False

        if plan.errored:
            logger.error('Plan errored; skipping apply.')
            return False

        logger.info(
            'Plan: %s added, %s changed, %s removed',
            plan_log.added,
            plan_log.changed,
            plan_log.removed,
        )

        has_changes = any((plan_log.added, plan_log.changed, plan_log.removed))
        if not has_changes:
            logger.info('No changes detected; stack is already up to date.')
            return True

        # Some OpenTofu/plan JSON combinations omit applyability metadata.
        plan_applyable = getattr(plan, 'applyable', None)

        if plan_applyable is False:
            logger.warning(
                "Plan reports applyable=false. "
                "Skipping apply because OpenTofu marked this plan as not applyable."
            )
            return False

        # Apply changes
        apply_log = workspace.apply()
        if apply_log.errors:
            logger.error('Apply reported errors:')
            for err in apply_log.errors:
                self._log_diagnostic('Apply error', err)
            logger.error(
                'Apply summary before failure: %s added, %s changed, %s removed',
                apply_log.added,
                apply_log.changed,
                apply_log.removed,
            )
            return False

        logger.info(
            'Applied: %s added, %s changed, %s removed',
            apply_log.added,
            apply_log.changed,
            apply_log.removed,
        )

        # Get outputs
        outputs = workspace.output()
        for name, output in outputs.items():
            logger.info('%s: %s (type: %s)', name, output.value, output.type)
        return True
