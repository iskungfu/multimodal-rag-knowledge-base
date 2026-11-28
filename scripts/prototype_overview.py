"""Throwaway local UI preview. No application imports, storage, or model dependencies."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "/front/investment-overview.prototype.html": ("text/html", "knowledge/front/investment-overview.prototype.html"),
    "/front/assets/css/investment-overview.prototype.css": ("text/css", "knowledge/front/assets/css/investment-overview.prototype.css"),
    "/front/assets/js/investment-overview.prototype.js": ("text/javascript", "knowledge/front/assets/js/investment-overview.prototype.js"),
}


class PreviewHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/front/investment-overview.prototype.html?variant=A")
            self.end_headers()
            return
        if path == "/prototype-config.js":
            content_type, content = "text/javascript", b"window.OVERVIEW_PROTOTYPE = true;"
        elif path in FILES:
            content_type, filename = FILES[path]
            content = (ROOT / filename).read_bytes()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8012)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), PreviewHandler) as server:
        url = f"http://127.0.0.1:{args.port}/front/investment-overview.prototype.html?variant=A"
        print(f"PROTOTYPE / example data only: {url}", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
