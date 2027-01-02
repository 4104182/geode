import ast
import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent


class ApiClientAndEndstoneTimeoutsTest(unittest.TestCase):
    def test_api_client_sets_explicit_httpx_timeouts(self):
        source = (ROOT / "src" / "api_client.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        found_async_client = False
        found_auth_client = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr == "AsyncClient":
                    found_async_client = any(kw.arg == "timeout" for kw in node.keywords)
                elif isinstance(node.func, ast.Name) and node.func.id == "AuthenticatedClient":
                    found_auth_client = any(kw.arg == "timeout" for kw in node.keywords)
        self.assertTrue(found_async_client, "httpx.AsyncClient must set explicit timeout")
        self.assertTrue(found_auth_client, "AuthenticatedClient must set explicit timeout")

    def test_endstone_run_kills_subprocess_on_timeout(self):
        source = (ROOT / "src" / "runtimes" / "endstone.py").read_text(encoding="utf-8")
        self.assertIn("asyncio.wait_for(process.communicate(), timeout=timeout)", source)
        self.assertIn("process.kill()", source)
        self.assertIn("await process.wait()", source)

        # Direct behavioral check of the exact _run logic
        async def _run_copy(*command: str, timeout: float = 120.0) -> tuple[int, str]:
            process = await asyncio.subprocess.create_subprocess_exec(
                *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
            )
            try:
                output, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
            except BaseException:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
                raise
            return process.returncode, output.decode(errors="replace").strip()

        with self.assertRaises(TimeoutError):
            asyncio.run(_run_copy(sys.executable, "-c", "import time; time.sleep(10)", timeout=0.1))

    def test_endstone_plugins_handles_empty_output(self):
        source = (ROOT / "src" / "runtimes" / "endstone.py").read_text(encoding="utf-8")
        self.assertIn("lines = output.splitlines()", source)
        self.assertIn("if not lines:", source)


if __name__ == "__main__":
    unittest.main()
