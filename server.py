"""Mở editor Toxic Smash trên máy này và ghi level vào levels.json.

Chạy: python server.py   (hoặc bấm đúp "Mo editor.bat")
Chỉ nghe trên 127.0.0.1, máy khác không vào được.
"""
import hashlib
import json
import os
import sys
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5190
ROOT = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(ROOT, "levels.json")
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
LOCK = threading.Lock()


def read():
    try:
        with open(FILE, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        data = b""
    return data, hashlib.sha256(data).hexdigest()[:16]


# Các khối mà bản trang trước khi có header X-Blocks hiểu được.
OLD_BLOCKS = ".#sSbgwrlxhavTuioMAFCBcOWLGfVZP"


def blocks(data):
    try:
        return {k for lv in json.loads(data)["levels"] for row in lv["m"] for k in row}
    except (ValueError, KeyError, TypeError):
        return set()


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("X-Editor", "1")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def reply(self, code, body=b"", rev=""):
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if rev:
            self.send_header("X-Rev", rev)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS:
            return self.reply(403)
        if self.path == "/api/levels":
            return self.reply(200, *read())
        super().do_GET()

    def do_POST(self):
        origin = self.headers.get("Origin", "")
        if self.headers.get("Host") not in HOSTS or origin.removeprefix("http://") not in HOSTS:
            return self.reply(403)
        if self.path != "/api/levels" or self.headers.get("Content-Type") != "application/json":
            return self.reply(404)
        size = int(self.headers.get("Content-Length") or 0)
        if not 0 < size < 20_000_000:
            return self.reply(413)
        body = self.rfile.read(size)
        try:
            ok = isinstance(json.loads(body)["levels"], list)
        except (ValueError, KeyError, TypeError):
            ok = False
        if not ok:
            return self.reply(400)
        with LOCK:
            # File đã đổi từ lần trang đọc gần nhất (ví dụ vừa git pull): trang phải gộp lại trước.
            if self.headers.get("X-Rev", "") != read()[1]:
                return self.reply(409)
            # Trang cũ không biết khối mới sẽ làm mất các màn dùng khối đó: không cho ghi.
            if blocks(read()[0]) - set(self.headers.get("X-Blocks", OLD_BLOCKS)):
                return self.reply(426)
            tmp = FILE + ".tmp"
            with open(tmp, "wb") as f:
                f.write(body)
            os.replace(tmp, FILE)
            self.reply(200, b"{}", read()[1])

    def log_message(self, fmt, *args):
        if self.command == "POST":
            super().log_message(fmt, *args)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False


if __name__ == "__main__":
    url = f"http://127.0.0.1:{PORT}/#toxic-smash-lab"
    try:
        server = Server(("127.0.0.1", PORT), partial(Handler, directory=ROOT))
    except OSError:
        print(f"Cong {PORT} dang ban. Co the editor da mo san: {url}")
        sys.exit(1)
    print(f"Editor: {url}\nMoi lan bam Luu se ghi vao {FILE}\nDong cua so nay de tat.")
    if "--no-open" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
