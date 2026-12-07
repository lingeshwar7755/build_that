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


_HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>HarnessGuard — Local Verification Viewer</title>
  <style>
    :root {
      --bg: #0b0f17;
      --panel: #131a26;
      --border: #232f45;
      --text: #e6edf7;
      --muted: #8b9bb4;
      --verified: #22c55e;
      --failed: #ef4444;
      --unknown: #f59e0b;
      --accent: #3b82f6;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      padding: 18px 24px;
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: var(--panel);
    }
    header h1 { margin: 0; font-size: 18px; font-weight: 600; }
    header span { color: var(--muted); font-size: 13px; }
    main { max-width: 1080px; margin: 24px auto; padding: 0 20px; }
    .toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
    button {
      background: var(--accent);
      color: #fff;
      border: 0;
      border-radius: 6px;
      padding: 8px 14px;
      font-size: 13px;
      cursor: pointer;
    }
    button:hover { opacity: 0.9; }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px 18px;
      margin-bottom: 14px;
    }
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }
    .badge {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      text-transform: uppercase;
    }
    .VERIFIED { background: rgba(34,197,94,0.15); color: var(--verified); border: 1px solid rgba(34,197,94,0.4); }
    .FAILED { background: rgba(239,68,68,0.15); color: var(--failed); border: 1px solid rgba(239,68,68,0.4); }
    .UNKNOWN { background: rgba(245,158,11,0.15); color: var(--unknown); border: 1px solid rgba(245,158,11,0.4); }
    .meta { color: var(--muted); font-size: 13px; margin-top: 6px; }
    .assertions { margin-top: 12px; border-top: 1px solid var(--border); padding-top: 10px; }
    .assertion { font-size: 13px; padding: 4px 0; display: flex; gap: 8px; }
    .empty { text-align: center; padding: 48px 20px; color: var(--muted); }
    code { background: #0d131f; padding: 2px 6px; border-radius: 4px; font-size: 12px; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>HarnessGuard</h1>
      <span>Local Verification &amp; Evidence Viewer</span>
    </div>
    <span id="dir-label"></span>
  </header>
  <main>
    <div class="toolbar">
      <div id="summary" class="meta">Loading verifications...</div>
      <button onclick="loadData()">Refresh</button>
    </div>
    <div id="list"></div>
  </main>
  <script>
    async function loadData() {
      const res = await fetch('/api/verifications');
      const payload = await res.json();
      document.getElementById('dir-label').textContent = payload.evidence_dir;
      const items = payload.verifications || [];
      document.getElementById('summary').textContent = `${items.length} verification record(s)`;
      const list = document.getElementById('list');
      if (!items.length) {
        list.innerHTML = `<div class="card empty">No verification records found yet.<br/>Run <code>harnessguard verify examples/create-issue.json --evidence-dir .harnessguard/evidence</code> to record one.</div>`;
        return;
      }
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
            ${v.resource && v.resource.url ? `· <a href="${v.resource.url}" target="_blank" style="color:#60a5fa">${v.resource.url}</a>` : ''}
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
            payload = {
                "evidence_dir": str(self.evidence_dir.resolve()),
                "verifications": load_verifications(self.evidence_dir),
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
