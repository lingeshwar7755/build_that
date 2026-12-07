"""Tests for the local HarnessGuard web UI server."""

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from harnessguard.ui.server import create_server


class TestUI(unittest.TestCase):
    def test_ui_serves_html_and_verifications(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            evidence_dir = Path(tmp)
            sample = {
                "verification_id": "hg_ui123",
                "status": "VERIFIED",
                "provider": "github",
                "operation": "issue.create",
                "resource": {"type": "issue", "number": 42},
                "assertions": [],
                "evidence": [],
            }
            (evidence_dir / "hg_ui123.json").write_text(json.dumps(sample), encoding="utf-8")

            server = create_server(host="127.0.0.1", port=0, evidence_dir=evidence_dir)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
                    self.assertEqual(resp.status, 200)
                    html = resp.read().decode("utf-8")
                    self.assertIn("HarnessGuard", html)

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/verifications") as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(data["verifications"]), 1)
                    self.assertEqual(data["verifications"][0]["verification_id"], "hg_ui123")
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
