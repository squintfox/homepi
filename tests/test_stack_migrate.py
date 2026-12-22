import logging
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'homepi'))

from stack import Stack


class StackMigrateTests(unittest.TestCase):
    def test_logs_each_output_line_on_success_and_failure(self):
        for exit_code, stderr_level in ((0, logging.WARNING), (1, logging.ERROR)):
            with self.subTest(exit_code=exit_code), tempfile.TemporaryDirectory() as path:
                Path(path, 'migrate.sh').write_text(
                    "printf 'first  \\n\\nlast'\n"
                    "printf 'error one\\nerror two\\n' >&2\n"
                    f'exit {exit_code}\n'
                )
                with patch.object(Stack, 'read_config', return_value=None):
                    stack = Stack('test', path)
                with self.assertLogs(level='INFO') as captured:
                    self.assertEqual(stack.migrate(), exit_code == 0)

                output = [
                    (record.name, record.levelno, record.getMessage())
                    for record in captured.records
                    if not record.getMessage().startswith('Failed to run ')
                ]
                self.assertEqual(
                    output,
                    [
                        ('migrate', logging.INFO, 'first  '),
                        ('migrate', logging.INFO, ''),
                        ('migrate', logging.INFO, 'last'),
                        ('migrate', stderr_level, 'error one'),
                        ('migrate', stderr_level, 'error two'),
                    ],
                )


if __name__ == '__main__':
    unittest.main()
