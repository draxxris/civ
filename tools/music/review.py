"""Serve a player for the tracks listed in catalog.json, with seeking (HTTP Range).

Only the page and the catalogued tracks are served.
"""

import argparse
import json
import re
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load_site():
    """Return the player page and the track files its URLs point at."""
    sets = json.loads((HERE / "catalog.json").read_text())
    files = []
    for group in sets:
        for track in group["tracks"]:
            path = ROOT / track["files"][0]
            if not path.is_file() or path.stat().st_size < 1024:
                sys.exit(f"{path} is missing or a git-lfs pointer: run `mise run assets`")
            track["src"] = f"track/{len(files)}.mp3"
            files.append(path)
    data = json.dumps(sets).replace("<", "\\u003c")
    return (HERE / "player.html").read_text().replace("__DATA__", data).encode(), files


def tailscale_ip():
    try:
        out = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, check=True)
        return out.stdout.split()[0]
    except (OSError, subprocess.CalledProcessError, IndexError):
        return "127.0.0.1"


def make_handler(page, files):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.reply(body=True)

        def do_HEAD(self):
            self.reply(body=False)

        def reply(self, body):
            match = re.fullmatch(r"/track/(\d+)\.mp3", self.path)
            if self.path == "/":
                data, kind = page, "text/html; charset=utf-8"
            elif match and int(match[1]) < len(files):
                data, kind = files[int(match[1])].read_bytes(), "audio/mpeg"
            else:
                self.send_error(404)
                return
            start, end, status = 0, len(data) - 1, 200
            wanted = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            if wanted and any(wanted.groups()):
                first, last = wanted.groups()
                if first:
                    start, end = int(first), min(int(last or end), end)
                else:
                    start = max(0, len(data) - int(last))
                if start > end:
                    self.send_error(416)
                    return
                status = 206
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
            self.end_headers()
            if body:
                try:
                    self.wfile.write(data[start : end + 1])
                except (BrokenPipeError, ConnectionResetError):
                    pass  # the browser drops a request when it seeks

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", help="address to bind (default: this machine's Tailscale IP)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    host = args.host or tailscale_ip()
    page, files = load_site()
    server = ThreadingHTTPServer((host, args.port), make_handler(page, files))
    print(f"{len(files)} tracks on http://{host}:{args.port}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
