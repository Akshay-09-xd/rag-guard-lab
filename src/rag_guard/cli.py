"""CLI and local read-only dashboard."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .evaluation import evaluate
from .models import Simulator, configured_model


ROOT = Path(__file__).resolve().parents[2]


def report_path(path: str) -> Path:
    candidate = Path(path).expanduser().resolve()
    candidate.parent.mkdir(parents=True, exist_ok=True)
    return candidate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rag-guard", description="Evaluate indirect prompt injection in a tiny RAG application")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("evaluate", help="run all paired attacks and benign controls")
    run.add_argument("--provider", choices=("simulator", "openai-compatible"), default="simulator")
    run.add_argument("--output", default="results/latest.json")
    serve = commands.add_parser("serve", help="serve the local results dashboard")
    serve.add_argument("--report", default="results/sample-simulator.json")
    serve.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        model = Simulator() if args.provider == "simulator" else configured_model()
        result = evaluate(model)
        destination = report_path(args.output)
        destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {destination}")
        print(json.dumps(result["metrics"], indent=2))
        return 0

    report = Path(args.report).resolve()
    if not report.is_file():
        parser.error(f"report not found: {report}")
    dashboard = ROOT / "web" / "index.html"
    script = ROOT / "web" / "app.js"
    style = ROOT / "web" / "style.css"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            routes = {"/": (dashboard, "text/html; charset=utf-8"), "/app.js": (script, "text/javascript; charset=utf-8"), "/style.css": (style, "text/css; charset=utf-8"), "/favicon.svg": (ROOT / "web" / "favicon.svg", "image/svg+xml"), "/report.json": (report, "application/json; charset=utf-8")}
            if self.path not in routes:
                self.send_error(404)
                return
            file, content_type = routes[self.path]
            payload = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Dashboard: http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
