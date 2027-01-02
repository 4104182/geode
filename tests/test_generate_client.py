import io
import subprocess
import unittest
from contextlib import redirect_stderr
from types import SimpleNamespace
from unittest.mock import patch

from scripts import generate_client


class GenerateClientTests(unittest.TestCase):
    def test_missing_executable_exits_127(self):
        stderr = io.StringIO()
        with (
            patch("scripts.generate_client.subprocess.run", side_effect=FileNotFoundError),
            redirect_stderr(stderr),
            self.assertRaises(SystemExit) as ctx,
        ):
            generate_client.main()
        self.assertEqual(ctx.exception.code, 127)
        self.assertIn("not found", stderr.getvalue())

    def test_timeout_exits_124(self):
        stderr = io.StringIO()
        with (
            patch(
                "scripts.generate_client.subprocess.run",
                side_effect=subprocess.TimeoutExpired("openapi-python-client", 120),
            ),
            redirect_stderr(stderr),
            self.assertRaises(SystemExit) as ctx,
        ):
            generate_client.main()
        self.assertEqual(ctx.exception.code, 124)
        self.assertIn("timed out", stderr.getvalue())

    def test_passes_through_returncode(self):
        with (
            patch("scripts.generate_client.subprocess.run", return_value=SimpleNamespace(returncode=2)) as run,
            self.assertRaises(SystemExit) as ctx,
        ):
            generate_client.main()
        self.assertEqual(ctx.exception.code, 2)
        self.assertEqual(run.call_args.kwargs.get("timeout"), 120)


if __name__ == "__main__":
    unittest.main()
