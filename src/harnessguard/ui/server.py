"""Localhost web UI for inspecting HarnessGuard verifications and evidence."""

from __future__ import annotations

import json
import webbrowser
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


_SAMPLE_VERIFICATIONS: list[dict[str, Any]] = [
    {
        "verification_id": "hg_demo_01a9f2",
        "status": "VERIFIED",
        "provider": "github",
        "operation": "issue.create",
        "resource": {
            "type": "issue",
            "number": 42,
            "url": "https://github.com/lingeshwar7755/build_that/issues/42",
        },
        "assertions": [
            {
                "field": "title",
                "operator": "equals",
                "expected": "Fix login redirect loop",
                "observed": "Fix login redirect loop",
                "status": "PASSED",
                "required": True,
            },
            {
                "field": "state",
                "operator": "equals",
                "expected": "open",
                "observed": "open",
                "status": "PASSED",
                "required": True,
            },
        ],
        "evidence": [
            {
                "type": "github_api_observation",
                "source": "GET /repos/lingeshwar7755/build_that/issues/42",
                "timestamp": "2026-12-08T00:30:00Z",
            }
        ],
        "reason": None,
    },
    {
        "verification_id": "hg_demo_02b4c8",
        "status": "FAILED",
        "provider": "github",
        "operation": "pr.create",
        "resource": {
            "type": "pull_request",
            "number": 108,
            "url": "https://github.com/lingeshwar7755/build_that/pull/108",
        },
        "assertions": [
            {
                "field": "base.ref",
                "operator": "equals",
                "expected": "main",
                "observed": "develop",
                "status": "FAILED",
                "required": True,
            },
            {
                "field": "state",
                "operator": "equals",
                "expected": "open",
                "observed": "open",
                "status": "PASSED",
                "required": True,
            },
        ],
        "evidence": [
            {
                "type": "github_api_observation",
                "source": "GET /repos/lingeshwar7755/build_that/pulls/108",
                "timestamp": "2026-12-08T00:31:12Z",
            }
        ],
        "reason": "PR #108 targets 'develop' instead of 'main'.",
    },
    {
        "verification_id": "hg_demo_03d7e1",
        "status": "UNKNOWN",
        "provider": "github",
        "operation": "pr.create",
        "resource": {
            "type": "pull_request",
            "number": 109,
            "url": "https://github.com/lingeshwar7755/build_that/pull/109",
        },
        "assertions": [
            {
                "field": "base.ref",
                "operator": "equals",
                "expected": "main",
                "observed": "main",
                "status": "PASSED",
                "required": True,
            },
            {
                "field": "checks.status",
                "operator": "equals",
                "expected": "completed",
                "observed": "pending",
                "status": "UNKNOWN",
                "required": True,
            },
        ],
        "evidence": [
            {
                "type": "github_api_observation",
                "source": "GET /repos/lingeshwar7755/build_that/commits/a1b2c3d/check-runs",
                "timestamp": "2026-12-08T00:32:05Z",
            }
        ],
        "reason": "CI checks are still in progress.",
    },
]


_HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>HarnessGuard — Local Verification Viewer</title>
  <style>
    :root {
      --bg: #070b14;
      --glass: rgba(255, 255, 255, 0.06);
      --glass-strong: rgba(255, 255, 255, 0.09);
      --border: rgba(255, 255, 255, 0.14);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --verified: #34d399;
      --failed: #f87171;
      --unknown: #fbbf24;
      --accent: #60a5fa;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background:
        radial-gradient(circle at 15% 15%, rgba(59, 130, 246, 0.25), transparent 40%),
        radial-gradient(circle at 85% 20%, rgba(16, 185, 129, 0.18), transparent 42%),
        radial-gradient(circle at 50% 85%, rgba(139, 92, 246, 0.2), transparent 45%),
        var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      position: sticky;
      top: 0;
      z-index: 10;
      padding: 18px 28px;
      background: rgba(10, 15, 28, 0.65);
      backdrop-filter: blur(20px);
      -webkit-backdrop-filter: blur(20px);
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }
    header h1 {
      margin: 0;
      font-size: 19px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }
    header span { color: var(--muted); font-size: 13px; }
    main { max-width: 1040px; margin: 28px auto; padding: 0 20px 48px; }
    .toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 18px;
    }
    .actions { display: flex; gap: 10px; }
    button {
      background: rgba(96, 165, 250, 0.2);
      color: #e0f2fe;
      border: 1px solid rgba(96, 165, 250, 0.45);
      backdrop-filter: blur(12px);
      border-radius: 10px;
      padding: 8px 14px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.18s ease;
    }
    button:hover {
      background: rgba(96, 165, 250, 0.34);
      transform: translateY(-1px);
    }
    .card {
      background: var(--glass);
      backdrop-filter: blur(18px);
      -webkit-backdrop-filter: blur(18px);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 18px 20px;
      margin-bottom: 16px;
      box-shadow: 0 8px 32px rgba(0, 0, 0, 0.32);
      transition: border-color 0.2s ease, background 0.2s ease;
    }
    .card:hover {
      background: var(--glass-strong);
      border-color: rgba(255, 255, 255, 0.24);
    }
    .banner {
      background: rgba(96, 165, 250, 0.12);
      border: 1px solid rgba(96, 165, 250, 0.35);
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 13px;
      color: #bfdbfe;
      margin-bottom: 16px;
    }
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }
    .badge {
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.04em;
      padding: 4px 11px;
      border-radius: 999px;
      text-transform: uppercase;
    }
    .VERIFIED { background: rgba(52, 211, 153, 0.16); color: var(--verified); border: 1px solid rgba(52, 211, 153, 0.45); }
    .FAILED { background: rgba(248, 113, 113, 0.16); color: var(--failed); border: 1px solid rgba(248, 113, 113, 0.45); }
    .UNKNOWN { background: rgba(251, 191, 36, 0.16); color: var(--unknown); border: 1px solid rgba(251, 191, 36, 0.45); }
    .meta { color: var(--muted); font-size: 13px; margin-top: 6px; }
    .assertions { margin-top: 14px; border-top: 1px solid rgba(255, 255, 255, 0.1); padding-top: 12px; }
    .assertion { font-size: 13px; padding: 5px 0; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    code {
      background: rgba(15, 23, 42, 0.65);
      border: 1px solid rgba(255, 255, 255, 0.08);
      padding: 2px 7px;
      border-radius: 6px;
      font-size: 12px;
      color: #e2e8f0;
    }
    a { color: #93c5fd; text-decoration: none; }
    a:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>HarnessGuard</h1>
      <span>Independent AI Agent Verification · Local Viewer</span>
    </div>
    <span id="dir-label"></span>
  </header>
  <main>
    <div id="sample-banner" class="banner" style="display:none;">
      Showing <strong>sample verification data</strong> because no local evidence files exist yet. Run <code>harnessguard verify examples/create-issue.json --evidence-dir .harnessguard/evidence</code> to record live results.
    </div>
    <div class="toolbar">
      <div id="summary" class="meta">Loading verifications...</div>
      <div class="actions">
        <button onclick="loadData()">Refresh</button>
      </div>
    </div>
    <div id="list"></div>
  </main>
  <script>
    async function loadData() {
      const res = await fetch('/api/verifications');
      const payload = await res.json();
      document.getElementById('dir-label').textContent = payload.evidence_dir;
      const items = payload.verifications || [];
      const isSample = Boolean(payload.is_sample);
      document.getElementById('sample-banner').style.display = isSample ? 'block' : 'none';
      document.getElementById('summary').textContent = `${items.length} verification record(s)${isSample ? ' (sample preview)' : ''}`;
      const list = document.getElementById('list');
      list.innerHTML = items.map(v => `
        <div class="card">
          <div class="card-header">
            <div>
              <strong>${v.operation}</strong>
              <span class="meta">(${v.verification_id})</span>
            </div>
            <span class="badge ${v.status}">${v.status}</span>
          </div>
          <div class="meta">
            Provider: <code>${v.provider}</code>
            ${v.resource && v.resource.url ? `· <a href="${v.resource.url}" target="_blank">${v.resource.url}</a>` : ''}
            ${v.reason ? `<br/>Reason: ${v.reason}` : ''}
          </div>
          ${(v.assertions && v.assertions.length) ? `
            <div class="assertions">
              ${v.assertions.map(a => `
                <div class="assertion">
                  <span class="badge ${a.status === 'PASSED' ? 'VERIFIED' : (a.status === 'FAILED' ? 'FAILED' : 'UNKNOWN')}">${a.status}</span>
                  <span><code>${a.field}</code> ${a.operator} <code>${JSON.stringify(a.expected)}</code> (observed: <code>${JSON.stringify(a.observed)}</code>)</span>
                </div>
              `).join('')}
            </div>
          ` : ''}
        </div>
      `).join('');
    }
    loadData();
  </script>
</body>
</html>
"""


def load_verifications(evidence_dir: Path) -> list[dict[str, Any]]:
    """Load all saved verification JSON files from evidence_dir, newest first."""
    if not evidence_dir.exists():
        return []
    files = sorted(evidence_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    records: list[dict[str, Any]] = []
    for f in files:
        try:
            records.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            continue
    return records


class _UIHandler(BaseHTTPRequestHandler):
    def __init__(self, *args: Any, evidence_dir: Path, **kwargs: Any) -> None:
        self.evidence_dir = evidence_dir
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = _HTML_PAGE.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/verifications":
            records = load_verifications(self.evidence_dir)
            is_sample = False
            if not records:
                records = _SAMPLE_VERIFICATIONS
                is_sample = True
            payload = {
                "evidence_dir": str(self.evidence_dir.resolve()),
                "is_sample": is_sample,
                "verifications": records,
            }
            body = json.dumps(payload).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy default stderr logging
        return


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    evidence_dir: str | Path = ".harnessguard/evidence",
) -> ThreadingHTTPServer:
    """Create the local HarnessGuard UI HTTP server."""
    handler = partial(_UIHandler, evidence_dir=Path(evidence_dir))
    return ThreadingHTTPServer((host, port), handler)


def serve_ui(
    host: str = "127.0.0.1",
    port: int = 8765,
    evidence_dir: str | Path = ".harnessguard/evidence",
    open_browser: bool = True,
) -> None:
    """Start the local HarnessGuard UI server until interrupted."""
    server = create_server(host=host, port=port, evidence_dir=evidence_dir)
    url = f"http://{host}:{server.server_address[1]}"
    print(f"HarnessGuard UI running at {url} (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
