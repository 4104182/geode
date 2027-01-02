import subprocess
import sys


def main():
    try:
        result = subprocess.run([
            "openapi-python-client",
            "generate",
            "--url", "http://localhost:8000/api/openapi.json",
            "--meta", "uv",
            "--overwrite",
            "--config", "openapi_config.yaml",
        ], check=False, timeout=120)
    except FileNotFoundError:
        print("Error: 'openapi-python-client' not found on PATH.", file=sys.stderr)
        sys.exit(127)
    except subprocess.TimeoutExpired:
        print("Error: 'openapi-python-client' timed out after 120 seconds.", file=sys.stderr)
        sys.exit(124)
    sys.exit(result.returncode)
