"""Check the browser-side pure helpers with Node.js.

``src/kamchatka/web/app.js`` exposes ``KamchatkaCore`` and skips all DOM work
outside a browser, so the geometry picker, the selection state and the request
guard can be exercised without a real page. The test is skipped when Node.js
is not installed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
HARNESS = Path(__file__).resolve().parent / "web_client_check.js"


@pytest.mark.skipif(
    NODE is None,
    reason="Node.js is required for the browser core checks",
)
def test_browser_core_helpers_behave_like_the_page() -> None:
    assert NODE is not None
    result = subprocess.run(
        [NODE, str(HARNESS)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.stdout.strip(), f"harness produced no output: {result.stderr}"
    payload = json.loads(result.stdout)
    checks = payload.get("checks", [])
    failed = [check for check in checks if not check.get("passed")]
    detail = "\n".join(str(item) for item in failed)
    assert result.returncode == 0, (
        f"harness exited with {result.returncode}\n{detail}\n{result.stderr}"
    )
    assert not failed, detail
    assert len(checks) >= 6
