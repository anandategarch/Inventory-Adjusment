"""
server.py — MOCK Accurate Online (untuk E2E test unduh_xls_loop.py).

Mereplikasi struktur DOM Accurate Online yang RELEVAN untuk unduh_xls_loop.py,
berdasarkan bukti di repo ini sendiri:
  - Top document (app_top.html): shell SPA — tab detail (.form-tab-title +
    i.icon-cancel-2), form detail (input nomor, textarea keterangan),
    #btnPrint (icon), .dropdown-menu dengan <a data-bind="click: click">#
    Penyesuaian Persediaan</a>, print overlay #print-preview-excel +
    #print-preview-close.
  - iframe LEVEL-1 (frame_outer.html): toolbar dengan
    <button name="btnToggleList" data-bind="click: toggleList"> (bukti:
    accurate_bot.py harus recursing ke iframe buat ketemu tombol ini).
  - iframe LEVEL-2 (frame_list.html): list page dengan
    <button name="btnRefresh"> + grid SlickGrid-like (.slick-viewport,
    .slick-row, .slick-cell, .slick-header-column, virtual scroll).

Endpont /save?name=... menulis file .xls ke folder download (default
~/Downloads) — mensimulasikan selesainya download Chrome.

Jalankan: python tests/mock_accurate/server.py [port]
Default port 8765. MOCK_DL_DIR env utk override folder tujuan file .xls.
"""
import os
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PAGES = os.path.join(HERE, "pages")
MOCK_DL_DIR = os.environ.get("MOCK_DL_DIR",
                             os.path.join(os.path.expanduser("~"), "Downloads"))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quiet
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path
        if route == "/save":
            qs = urllib.parse.parse_qs(parsed.query)
            name = (qs.get("name") or ["file.xls"])[0]
            # Sanitasi: basename + wajib .xls — jangan pernah tulis di luar dir.
            name = os.path.basename(name)
            if not name.lower().endswith(".xls"):
                name += ".xls"
            os.makedirs(MOCK_DL_DIR, exist_ok=True)
            content = ("MOCK-ACCURATE-XLS\n"
                       "Penyesuaian Persediaan (mock export)\n"
                       "generated: %s\n" % time.strftime("%Y-%m-%d %H:%M:%S")).encode()
            content += b"x" * 2048  # ~2KB — size-stable utk wait_new_download
            with open(os.path.join(MOCK_DL_DIR, name), "wb") as f:
                f.write(content)
            self._send(200, '{"ok":true}', "application/json")
            return
        fname = {
            "/": "app_top.html",
            "/app_top.html": "app_top.html",
            "/frame_outer.html": "frame_outer.html",
            "/frame_list.html": "frame_list.html",
            "/decoy.html": "decoy.html",
        }.get(route)
        if not fname:
            self._send(404, "not found", "text/plain")
            return
        try:
            with open(os.path.join(PAGES, fname), "r", encoding="utf-8") as f:
                self._send(200, f.read())
        except FileNotFoundError:
            self._send(404, "missing page", "text/plain")

    def do_POST(self):
        self.do_GET()  # /save hanya dipanggil via GET di mock


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    os.makedirs(MOCK_DL_DIR, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"[mock-accurate] http://127.0.0.1:{port}/app_top.html "
          f"(dl dir: {MOCK_DL_DIR})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
