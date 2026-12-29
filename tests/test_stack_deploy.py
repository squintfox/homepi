import logging
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'homepi'))

from stack import Stack


class StackDeployTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.tofu_path = Path(self.temp_dir.name, 'tofu')
        self.tofu_path.mkdir()
        with patch.object(Stack, 'read_config', return_value=None):
            self.stack = Stack('test', self.temp_dir.name)

        self.workspace = Mock()
        self.workspace.validate.return_value = SimpleNamespace(valid=True)
        self.workspace.plan.return_value = (
            SimpleNamespace(errors=[], added=0, changed=0, removed=0),
            SimpleNamespace(errored=False),
        )

    def test_terragrunt_initializes_then_tofupy_uses_cache_workspace(self):
        (self.tofu_path / 'terragrunt.hcl').touch()
        cache_workspace = self.tofu_path / '.terragrunt-cache' / 'source' / 'module'
        with (
            patch.object(self.stack, 'migrate', return_value=True),
            patch('stack.subprocess.run') as run,
            patch('stack.Tofu', return_value=self.workspace) as tofu,
            patch.object(self.stack, '_terragrunt_workspace', return_value=cache_workspace),
            patch.dict('os.environ', {'TF_VAR_TEST': 'value'}),
        ):
            run.return_value = subprocess.CompletedProcess([], 0, stdout='', stderr='')
            tofu.side_effect = lambda **kwargs: (run.assert_called_once() or self.workspace)
            self.assertTrue(self.stack.deploy_stack())

        args, kwargs = run.call_args
        self.assertEqual(
            args[0],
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
        )
        self.assertEqual(kwargs['cwd'], str(self.tofu_path))
        self.assertTrue(kwargs['check'])
        self.assertEqual(kwargs['env']['TF_VAR_TEST'], 'value')
        self.assertEqual(kwargs['env']['TF_IN_AUTOMATION'], '1')
        tofu.assert_called_once_with(cwd=cache_workspace)
        self.workspace.init.assert_not_called()
        self.workspace.validate.assert_called_once()

    def test_terragrunt_workspace_uses_latest_initialized_cache(self):
        cache_root = self.tofu_path / '.terragrunt-cache'
        old_workspace = cache_root / 'old-source' / 'old-module'
        new_workspace = cache_root / 'new-source' / 'new-module'
        for index, workspace in enumerate((old_workspace, new_workspace)):
            (workspace / '.terraform').mkdir(parents=True)
            (workspace / '.terragrunt-source-manifest').touch()
            fingerprint = workspace / '.terraform' / 'terragrunt-init-fingerprint'
            fingerprint.touch()
            os.utime(fingerprint, ns=(index + 1, index + 1))

        self.assertEqual(self.stack._terragrunt_workspace(), new_workspace)

    def test_plain_opentofu_still_uses_tofupy_init(self):
        with (
            patch.object(self.stack, 'migrate', return_value=True),
            patch('stack.subprocess.run') as run,
            patch('stack.Tofu', return_value=self.workspace),
        ):
            self.assertTrue(self.stack.deploy_stack())

        run.assert_not_called()
        self.workspace.init.assert_called_once()
        self.workspace.validate.assert_called_once()

    def test_terragrunt_logs_each_output_line_on_success_and_failure(self):
        (self.tofu_path / 'terragrunt.hcl').touch()
        stdout = 'first  \n\nlast'
        stderr = 'error one\nerror two\n'
        for failed, stderr_level in ((False, logging.WARNING), (True, logging.ERROR)):
            result = subprocess.CompletedProcess([], 0, stdout=stdout, stderr=stderr)
            failure = subprocess.CalledProcessError(
                1, 'terragrunt', output=stdout, stderr=stderr
            )
            with (
                self.subTest(failed=failed),
                patch.object(self.stack, 'migrate', return_value=True),
                patch(
                    'stack.subprocess.run',
                    return_value=result,
                    side_effect=failure if failed else None,
                ),
                patch('stack.Tofu', return_value=self.workspace),
                patch.object(
                    self.stack,
                    '_terragrunt_workspace',
                    return_value=self.tofu_path / '.terragrunt-cache' / 'source' / 'module',
                ),
                self.assertLogs(level=logging.INFO) as captured,
            ):
                self.assertEqual(self.stack.deploy_stack(), not failed)

            self.assertEqual(
                [
                    (record.levelno, record.getMessage())
                    for record in captured.records
                    if record.name == 'terragrunt'
                ],
                [
                    (logging.INFO, 'first  '),
                    (logging.INFO, ''),
                    (logging.INFO, 'last'),
                    (stderr_level, 'error one'),
                    (stderr_level, 'error two'),
                ],
            )

    def test_terragrunt_failure_stops_deployment(self):
        (self.tofu_path / 'terragrunt.hcl').touch()
        failures = (
            FileNotFoundError('missing'),
            subprocess.CalledProcessError(1, 'terragrunt', stderr='init failed'),
        )
        for failure in failures:
            with (
                self.subTest(failure=type(failure).__name__),
                patch.object(self.stack, 'migrate', return_value=True),
                patch('stack.subprocess.run', side_effect=failure),
                patch('stack.Tofu') as tofu,
                self.assertLogs(level=logging.ERROR) as captured,
            ):
                self.assertFalse(self.stack.deploy_stack())

            tofu.assert_not_called()
            self.assertTrue(any('Terragrunt' in line for line in captured.output))
            if isinstance(failure, subprocess.CalledProcessError):
                self.assertTrue(any('init failed' in line for line in captured.output))


if __name__ == '__main__':
    unittest.main()
