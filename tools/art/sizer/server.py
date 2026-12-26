#!/usr/bin/env python3
"""Serve the model sizer: resize the improvement models' parts beside a warrior and keep the numbers.

Run: mise run art:sizer -- [--port N] [--host ADDR] [--dir DIR]
Sizes are saved to DIR/sizes.json as they change; the page's Export button writes DIR/export.json.
The /links page marks parts that must never be moved apart, saved to DIR/links.json as they change.
"""
import argparse
import json
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import catalog

HERE = Path(__file__).resolve().parent
REFERENCE = Path("/var/tmp/ariel/sizer")
PAGES = {"/": ("index.html", "text/html"), "/sizes.js": ("sizes.js", "text/javascript"),
         "/links": ("links.html", "text/html")}


def host():
    try:
        return subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, check=True).stdout.split()[0]
    except (OSError, subprocess.CalledProcessError, IndexError):
        return "127.0.0.1"


def bake():
    """The warrior and workboat, rebuilt when missing or older than their sources."""
    sources = [HERE / "bake_reference.py",
               *(catalog.ROOT / f"src/Ariel.Rules/Military/art/models/{n}.glb" for n in ("warrior", "workboat"))]
    made = [REFERENCE / "warrior.glb", REFERENCE / "workboat.glb"]
    if all(m.exists() for m in made) and min(m.stat().st_mtime for m in made) >= max(s.stat().st_mtime for s in sources):
        return
    subprocess.run([str(catalog.ROOT / "tools/art/blender.sh"), "-P", str(HERE / "bake_reference.py"), "--", str(REFERENCE)],
                   check=True)


class Handler(BaseHTTPRequestHandler):
    data: Path

    def send(self, body, kind, status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json(self, value, status=200):
        self.send(json.dumps(value).encode(), "application/json", status)

    def saved(self, name="sizes.json"):
        file = self.data / name
        return json.loads(file.read_text()) if file.exists() else {}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in PAGES:
            name, kind = PAGES[path]
            return self.send((HERE / name).read_bytes(), kind)
        if path == "/api/catalog":
            commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=catalog.ROOT, capture_output=True,
                                    text=True).stdout.strip()
            return self.json({"commit": commit, "models": [catalog.model(k) for k in catalog.keys()]})
        if path == "/api/sizes":
            return self.json(self.saved())
        if path == "/api/links":
            return self.json(self.saved("links.json"))
        folder, _, name = path.lstrip("/").partition("/")
        if folder == "model" and name in catalog.keys():
            return self.send(catalog.path_of(name).read_bytes(), "model/gltf-binary")
        if folder == "reference" and name in ("warrior", "workboat"):
            return self.send((REFERENCE / f"{name}.glb").read_bytes(), "model/gltf-binary")
        self.json({"error": "not found"}, 404)

    def do_POST(self):
        name = {"/api/sizes": "sizes.json", "/api/export": "export.json", "/api/links": "links.json"}.get(self.path)
        length = int(self.headers.get("Content-Length", 0))
        if not name or not 0 < length < 1_000_000:
            return self.json({"error": "not found"}, 404)
        value = json.loads(self.rfile.read(length))
        partial = self.data / f".{name}"
        partial.write_text(json.dumps(value, indent=1))
        os.replace(partial, self.data / name)
        self.json({"saved": str(self.data / name)})

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8792)
    parser.add_argument("--host", default=None)
    parser.add_argument("--dir", type=Path, default=Path.home() / ".local/share/ariel-sizer")
    args = parser.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)
    bake()
    Handler.data = args.dir
    address = args.host or host()
    print(f"Model sizer on http://{address}:{args.port}/  (saving to {args.dir})", flush=True)
    ThreadingHTTPServer((address, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
