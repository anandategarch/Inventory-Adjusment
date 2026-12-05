#!/usr/bin/env python3
"""
run_e2e.py — BUKTI END-TO-END fix v7.4 unduh_xls_loop.py (Download Draft IA).

Reproduksi lingkungan produksi user SETIA-SETIANYA:
  1. Launch Chrome (debug port 9223 — persis log user) + mock Accurate Online
     (tests/mock_accurate): grid list hidup DI DALAM iframe BERTINGKAT
     (level-2), tombol btnRefresh di iframe list, btnToggleList di iframe
     outer — struktur yang dibuktikan accurate_bot.py (repo ini).
  2. Buka 2 tab: tab Accurate + tab DECOY (bukan Accurate), decoy dibuat
     tab AKTIF — replikasi Chrome multi-tab user.
  3. FASE 1 (OLD): jalankan versi unduh_xls_loop.py SEBELUM fix (dari git,
     --old-rev, default 8831694). HARUS gagal persis seperti log user:
     '0 transaksi terbaca' + 'no such element: btnRefresh' +
     'no such element: btnToggleList' + exit 1.
  4. FASE 2 (NEW): jalankan unduh_xls_loop.py v7.4 (file yang diperbaiki).
     HARUS: menemukan grid di tab Accurate (multi-tab + deep-iframe),
     membaca 12 transaksi, mendownload 12 file XLS (dengan suffix
     Keterangan dari grid + dari detail), exit 0.
  5. FASE 3 (EMPTY): jalankan v7.4 dengan grid KOSONG (?empty=1). HARUS
     gagal dengan pesan 'grid ADA tapi 0 transaksi terbaca', exit 1.

FASE DOWNLOAD SJ GIS (v8.18 download_sj_gis.py — modul Pemindahan Barang):
  6. FASE SJ-HAPPY: tab Accurate diarahkan ke sj_top.html — list Pemindahan
     Barang hidup di iframe LEVEL-2 (top > sj_outer > sj_list) DAN ada tab
     decoy aktif. Jalankan download_sj_gis.py dengan 2 kode
     (IT.2026.12.00374, IT.2026.12.00266). HARUS: find_list_frame menemukan
     frame list (multi-tab + deep-iframe + skoring), 2 file PDF terdownload
     dan di-rename {kode}_{tanggal}_{cabang}.pdf, exit 0.
  7. FASE SJ-FAIL: tab Accurate diarahkan ke sj_wrong.html (Dashboard
     TANPA grid/keyword — list tidak terbuka, kondisi user). HARUS:
     'Frame list' FAIL + dump diagnostik [DIAG] tiap tab + exit 1
     (honest exit code), tanpa file terdownload.

Cara pakai:
  python tests/run_e2e.py                # semua fase
  python tests/run_e2e.py --only old     # satu fase: old|new|empty|sj-happy|sj-fail
  python tests/run_e2e.py --old-rev <gitrev>   # rev script lama (pre-fix)

Butuh: selenium (pip install selenium), Chrome + chromedriver (otomatis
di-download Selenium Manager), port 8765 + 9223 bebas.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "1. Download Draft IA", "unduh_xls_loop.py")
SJ_SCRIPT = os.path.join(REPO, "3. Download SJ GIS", "download_sj_gis.py")
MOCK_DIR = os.path.join(REPO, "tests", "mock_accurate")
DEFAULT_OLD_REV = "8831694"  # commit terakhir SEBELUM fix v7.4 (log user)
MOCK_PORT = 8765
MOCK_BASE = f"http://127.0.0.1:{MOCK_PORT}"
CHROME_DEBUG_PORT = 9223   # persis log user: "terhubung (port 9223)"
DL_DIR = os.path.join(os.path.expanduser("~"), "Downloads")
MOCK_FILE_GLOB = "Penyesuaian Persediaan *"  # file yang dihasilkan mock (Draft IA)
# SJ GIS (v8.18): 2 kode dari log user + pola file hasil rename
# {kode}_{tanggal}_{cabang}.pdf (tanggal/cabang dari mock sj_top.html).
SJ_KODES = "IT.2026.12.00374, IT.2026.12.00266"
SJ_FILE_GLOB = "IT.2026.12.*"
SJ_RAW_GLOB = "Dokumen SJ *"  # nama sebelum rename (jika script gagal tengah jalan)

PASS, FAIL = "[PASS]", "[FAIL]"
results = []


def log(msg):
    print(msg, flush=True)


def check(label, cond, detail=""):
    results.append((label, bool(cond)))
    log(f"  {PASS if cond else FAIL} {label}" + (f"  → {detail}" if detail and not cond else ""))


def find_chrome():
    """Cari binary Chrome: Selenium Manager cache → PATH → error."""
    home = os.path.expanduser("~")
    for pat in (os.path.join(home, ".cache", "selenium", "chrome", "**", "chrome"),
                "/usr/bin/google-chrome*", "/usr/bin/chromium*"):
        for p in glob.glob(pat, recursive=True):
            if os.path.isfile(p) and os.access(p, os.X_OK):
                return p
    for p in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        w = shutil.which(p)
        if w:
            return w
    raise RuntimeError("Chrome tidak ketemu — install chrome / jalankan selenium sekali "
                       "agar Selenium Manager men-download ChromeForTesting")


def wait_http(url, timeout=20):
    import urllib.request
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


class Env:
    """Chrome debug + mock server. Context manager — otomatis dibersihkan."""

    def __init__(self):
        self.chrome_bin = find_chrome()
        self.chrome_proc = None
        self.server_proc = None
        self.profile = tempfile.mkdtemp(prefix="mock_chrome_profile_")
        self.old_script = None

    def __enter__(self):
        log(f"\n=== SETUP: Chrome ({self.chrome_bin}) + mock server + 2 tab ===")
        # 1) mock server
        self.server_proc = subprocess.Popen(
            [sys.executable, os.path.join(MOCK_DIR, "server.py"), str(MOCK_PORT)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not wait_http(f"http://127.0.0.1:{MOCK_PORT}/app_top.html"):
            raise RuntimeError("mock server tidak jalan di "
                               f"http://127.0.0.1:{MOCK_PORT}")
        # 2) Chrome debug — port 9223 (persis log user)
        self.chrome_proc = subprocess.Popen([
            self.chrome_bin,
            f"--remote-debugging-port={CHROME_DEBUG_PORT}",
            f"--user-data-dir={self.profile}",
            "--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
            "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--window-size=1400,900",
            "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not wait_http(f"http://127.0.0.1:{CHROME_DEBUG_PORT}/json/version", 25):
            raise RuntimeError("Chrome debug port 9223 tidak menjawab /json/version")
        # 3) buka tab: pakai tab awal utk Accurate, window.open utk decoy,
        #    lalu jadikan DECOY tab aktif (replikasi user: tab aktif ≠ Accurate).
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        opt = Options()
        opt.add_experimental_option("debuggerAddress", f"127.0.0.1:{CHROME_DEBUG_PORT}")
        d = webdriver.Chrome(options=opt)
        try:
            d.get(f"http://127.0.0.1:{MOCK_PORT}/app_top.html")
            time.sleep(0.4)
            # buka tab decoy via API Selenium (window.open bisa diblokir popup)
            d.switch_to.new_window("tab")
            d.get(f"http://127.0.0.1:{MOCK_PORT}/decoy.html")
            time.sleep(0.4)
            acc = None
            decoy = None
            for h in d.window_handles:
                d.switch_to.window(h)
                if "decoy" in (d.current_url or ""):
                    decoy = h
                else:
                    acc = h
            if decoy:
                d.switch_to.window(decoy)  # decoy jadi tab AKTIF
            log(f"  tab Accurate: {acc}")
            log(f"  tab decoy   : {decoy} (AKTIF — bukan tab Accurate, seperti log user)")
            if not acc:
                raise RuntimeError("tab Accurate tidak kebuka")
        finally:
            d.quit()  # detach saja — Chrome tetap hidup (pola produksi BUKA_CHROME_DEBUG)
        return self

    def __exit__(self, *exc):
        log("\n=== TEARDOWN ===")
        for p in (self.chrome_proc, self.server_proc):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=8)
                except Exception:
                    p.kill()
        shutil.rmtree(self.profile, ignore_errors=True)
        if self.old_script and os.path.exists(self.old_script):
            os.remove(self.old_script)
        return False

    def navigate_acc(self, page):
        """Arahkan tab Accurate (bukan decoy) ke <page> (nama file mock).
        Dipakai fase SJ untuk pindah antar sj_top.html / sj_wrong.html."""
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        opt = Options()
        opt.add_experimental_option("debuggerAddress", f"127.0.0.1:{CHROME_DEBUG_PORT}")
        d = webdriver.Chrome(options=opt)
        try:
            for h in d.window_handles:
                d.switch_to.window(h)
                u = d.current_url or ""
                if "decoy" not in u:
                    d.get(f"{MOCK_BASE}/{page}")
                    time.sleep(0.8)
                    return True
        finally:
            d.quit()
        return False

    def prepare_old_script(self, rev):
        """Ambil versi PRE-FIX unduh_xls_loop.py dari git."""
        out = os.path.join(tempfile.mkdtemp(prefix="old_script_"), "unduh_xls_loop_old.py")
        r = subprocess.run(["git", "-C", REPO, "show", f"{rev}:1. Download Draft IA/unduh_xls_loop.py"],
                           capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(f"git show {rev} gagal: {r.stderr.decode()[:200]}")
        with open(out, "wb") as f:
            f.write(r.stdout)
        self.old_script = out
        return out

    def load_empty_grid(self):
        """Reload tab Accurate dengan ?empty=1 (grid ADA, 0 baris)."""
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        opt = Options()
        opt.add_experimental_option("debuggerAddress", f"127.0.0.1:{CHROME_DEBUG_PORT}")
        d = webdriver.Chrome(options=opt)
        try:
            for h in d.window_handles:
                d.switch_to.window(h)
                u = d.current_url or ""
                if "app_top" in u:
                    d.get(u.split("?")[0] + "?empty=1")
                    time.sleep(0.8)
                    return True
        finally:
            d.quit()
        return False

    def restore_grid(self):
        """Reload tab Accurate normal (tanpa empty)."""
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        opt = Options()
        opt.add_experimental_option("debuggerAddress", f"127.0.0.1:{CHROME_DEBUG_PORT}")
        d = webdriver.Chrome(options=opt)
        try:
            for h in d.window_handles:
                d.switch_to.window(h)
                u = d.current_url or ""
                if "app_top" in u:
                    d.get(u.split("?")[0])
                    time.sleep(0.8)
                    return True
        finally:
            d.quit()
        return False


def clean_mock_downloads(patterns=None):
    patterns = patterns or [MOCK_FILE_GLOB]
    os.makedirs(DL_DIR, exist_ok=True)
    n = 0
    for pat in patterns:
        for p in glob.glob(os.path.join(DL_DIR, pat)):
            os.remove(p)
            n += 1
    return n


def clean_sj_downloads():
    return clean_mock_downloads([SJ_FILE_GLOB, SJ_RAW_GLOB])


def run_script(path, timeout=420, extra_env=None):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if extra_env:
        env.update(extra_env)
    t0 = time.time()
    p = subprocess.run([sys.executable, path], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env)
    dt = time.time() - t0
    out = (p.stdout or "") + "\n" + (p.stderr or "")
    return p.returncode, out, dt


def phase_old(env, old_rev):
    log(f"\n{'='*72}\n=== FASE 1 — REPRODUKSI BUG (script LAMA, rev {old_rev}) ===\n{'='*72}")
    old = env.prepare_old_script(old_rev)
    cleaned = clean_mock_downloads()
    code, out, dt = run_script(old)
    log(out.rstrip())
    log(f"\n--- FASE 1 selesai: exit {code}, {dt:.1f}s (dibersihkan {cleaned} file mock lama) ---")
    check("F1: script LAMA exit 1 (gagal — sesuai log user)", code == 1, f"exit={code}")
    check("F1: '0 transaksi terbaca' muncul (error user)", "0 transaksi terbaca" in out)
    check("F1: 'no such element: btnRefresh' muncul (error user)",
          "btnRefresh" in out and "no such element" in out)
    check("F1: 'btnToggleList' no such element muncul (error user)",
          "btnToggleList" in out and "no such element" in out)
    check("F1: tidak ada file terdownload oleh script lama",
          not glob.glob(os.path.join(DL_DIR, MOCK_FILE_GLOB)))


def phase_new(env):
    log(f"\n{'='*72}\n=== FASE 2 — BUKTI FIX (unduh_xls_loop.py v7.4) ===\n{'='*72}")
    clean_mock_downloads()
    code, out, dt = run_script(SCRIPT)
    log(out.rstrip())
    log(f"\n--- FASE 2 selesai: exit {code}, {dt:.1f}s ---")
    files = sorted(glob.glob(os.path.join(DL_DIR, MOCK_FILE_GLOB)))
    log(f"\n  File di {DL_DIR}:")
    for f in files:
        log(f"    - {os.path.basename(f)} ({os.path.getsize(f)} B)")

    check("F2: script BARU exit 0 (sukses)", code == 0, f"exit={code}")
    check("F2: 12 transaksi ditemukan ('Transaksi: 12 ditemukan')",
          "Transaksi: 12 ditemukan" in out)
    check("F2: 12 file XLS terdownload", len(files) == 12, f"{len(files)} file")
    check("F2: 12x 'SIKLUS SELESAI' (marker UI)", out.count("SIKLUS SELESAI") == 12,
          f"{out.count('SIKLUS SELESAI')}x")
    check("F2: rekap 'Berhasil diunduh : 12' (marker UI)",
          "Berhasil diunduh : 12" in out)
    check("F2: '[ERROR] ' tidak muncul (tidak ada transaksi gagal)",
          "[ERROR]" not in out)
    check("F2: refresh terjadwal jalan (reset #4 — klik btnRefresh via deep-scan + grid OK)",
          "Klik refresh (deep-scan): btnRefresh" in out
          and re.search(r"Refresh \(deep-scan\)\.+ OK", out) is not None)

    # verifikasi suffix keterangan (rename_with_suffix) — grid & jalur detail
    def has_file(substr):
        return any(substr in os.path.basename(f) for f in files)

    check("F2: suffix Keterangan dari GRID (DFT.10001 → 'Stok opname gudang 2')",
          has_file("DFT.10001_Stok opname gudang 2"))
    check("F2: karakter invalid disanitasi (DFT.10005 'Rusak/pecah 12:30' → 'Rusak_pecah 12_30')",
          has_file("DFT.10005_Rusak_pecah 12_30"))
    check("F2: suffix dari DETAIL utk baris tanpa keterangan grid (DFT.10003 → 'Selisih fisik vs sistem')",
          has_file("DFT.10003_Selisih fisik vs sistem"))
    check("F2: nomor IA (bukan DFT) ikut terproses (IA.2026.01.001)",
          has_file("IA.2026.01.001_Koreksi harga beli"))
    check("F2: baris virtual-scroll semua kebaca (DFT.10010 — baris terakhir)",
          has_file("DFT.10010_Susut transport"))


def phase_empty(env):
    log(f"\n{'='*72}\n=== FASE 3 — DIAGNOSTIK GRID KOSONG (grid ADA tapi 0 baris) ===\n{'='*72}")
    if not env.load_empty_grid():
        check("F3: tab Accurate bisa di-reload mode empty", False)
        return
    clean_mock_downloads()
    code, out, dt = run_script(SCRIPT, timeout=180)
    log(out.rstrip())
    log(f"\n--- FASE 3 selesai: exit {code}, {dt:.1f}s ---")
    check("F3: exit 1 (gagal sesuai harapan)", code == 1, f"exit={code}")
    check("F3: pesan 'grid ADA tapi 0 transaksi terbaca'",
          "grid ADA tapi 0 transaksi terbaca" in out)
    check("F3: saran soal filter 'Pembuat Data' actionable",
          "Pembuat Data" in out)
    env.restore_grid()


SJ_ENV_COMMON = {
    "SJ_GIS_KODES": SJ_KODES,
    "IA_UI_MODE": "1",              # skip input() pause di akhir
    "IA_DEBUG_PORT": str(CHROME_DEBUG_PORT),
}


def phase_sj_happy(env):
    log(f"\n{'='*72}\n=== FASE 4 — DOWNLOAD SJ GIS (v8.18) HAPPY PATH: "
        f"multi-tab + deep-iframe ===\n{'='*72}")
    # Tab Accurate → halaman modul PEMINDAHAN BARANG (list di iframe level-2,
    # btnToggleList di level-1 — struktur nested persis akar masalah user).
    if not env.navigate_acc("sj_top.html"):
        check("SJ-F1: tab Accurate bisa diarahkan ke sj_top.html", False)
        return
    clean_sj_downloads()
    code, out, dt = run_script(SJ_SCRIPT, timeout=300, extra_env=SJ_ENV_COMMON)
    log(out.rstrip())
    log(f"\n--- FASE 4 selesai: exit {code}, {dt:.1f}s ---")
    files = sorted(glob.glob(os.path.join(DL_DIR, SJ_FILE_GLOB)))
    names = [os.path.basename(f) for f in files]
    log(f"\n  File di {DL_DIR}:")
    for n in names:
        log(f"    - {n} ({os.path.getsize(os.path.join(DL_DIR, n))} B)")

    check("SJ-F1: script SJ exit 0 (sukses)", code == 0, f"exit={code}")
    check("SJ-F1: 'Frame list' OK (multi-tab + deep-iframe + skoring)",
          re.search(r"Frame list\.+ OK", out) is not None)
    check("SJ-F1: kedua kode sukses (SJ_RESULT_OK lengkap)",
          "SJ_RESULT_OK: IT.2026.12.00374, IT.2026.12.00266" in out)
    check("SJ-F1: SJ_RESULT_FAIL kosong",
          re.search(r"SJ_RESULT_FAIL:\s*$", out, re.M) is not None)
    check("SJ-F1: 'Klik Dokumen' OK (btnCommentAttachment deep-scan)",
          re.search(r"Klik Dokumen/Komentar\.+\s*OK", out) is not None)
    check("SJ-F1: 'Klik dropdown' OK (ul.drop-left 'Dokumen (1) *')",
          re.search(r"Klik dropdown Dokumen\.+\s*OK", out) is not None)
    check("SJ-F1: 'Tunggu file tersimpan' OK (download via /save)",
          re.search(r"Tunggu file tersimpan\.+\s*OK", out) is not None)
    check("SJ-F1: 2 file terdownload & di-rename {kode}_{tanggal}_{cabang}.pdf",
          "IT.2026.12.00374_06-12-2026_Gudang Utama.pdf" in names
          and "IT.2026.12.00266_05-12-2026_Gudang Utama.pdf" in names,
          str(names))
    check("SJ-F1: 'List ready' OK setelah tutup detail (cek rekursif, bukan WARN)",
          re.search(r"List ready\.+ OK", out) is not None)
    check("SJ-F1: ringkasan '2/2 berhasil'", "2/2 berhasil" in out)
    check("SJ-F1: tidak ada dump diagnostik [DIAG] (tidak ada kegagalan)",
          "[DIAG]" not in out)


def phase_sj_fail(env):
    log(f"\n{'='*72}\n=== FASE 5 — DOWNLOAD SJ GIS FAIL PATH: halaman SALAH "
        f"(honest exit code) ===\n{'='*72}")
    # Tab Accurate → Dashboard TANPA grid/keyword (reproduksi kondisi user:
    # LIST Pemindahan Barang tidak terbuka). HARUS gagal jujur dengan dump
    # diagnostik tiap tab + exit 1.
    if not env.navigate_acc("sj_wrong.html"):
        check("SJ-F2: tab Accurate bisa diarahkan ke sj_wrong.html", False)
        return
    clean_sj_downloads()
    code, out, dt = run_script(SJ_SCRIPT, timeout=120, extra_env=SJ_ENV_COMMON)
    log(out.rstrip())
    log(f"\n--- FASE 5 selesai: exit {code}, {dt:.1f}s ---")
    check("SJ-F2: exit 1 (honest exit code — bukan 0 saat gagal)", code == 1,
          f"exit={code}")
    check("SJ-F2: 'Frame list' FAIL tampil",
          re.search(r"Frame list\.+ FAIL", out) is not None)
    check("SJ-F2: dump diagnostik [DIAG] per tab tampil (actionable)",
          "[DIAG]" in out and "tab terbuka" in out)
    check("SJ-F2: tidak ada kode diproses (gagal SEBELUM loop)",
          "SJ_RESULT_OK" not in out and "SJ_RESULT_FAIL" not in out)
    check("SJ-F2: tidak ada file terdownload",
          not glob.glob(os.path.join(DL_DIR, SJ_FILE_GLOB))
          and not glob.glob(os.path.join(DL_DIR, SJ_RAW_GLOB)))
    # pulihkan tab ke halaman SJ (biar fase berikutnya / re-run bersih)
    env.navigate_acc("sj_top.html")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["old", "new", "empty", "sj-happy", "sj-fail"],
                    default=None)
    ap.add_argument("--old-rev", default=DEFAULT_OLD_REV,
                    help=f"git rev script lama (default: {DEFAULT_OLD_REV} = pre-fix)")
    args = ap.parse_args()

    os.makedirs(DL_DIR, exist_ok=True)
    phases = {"old": phase_old, "new": phase_new, "empty": phase_empty,
              "sj-happy": phase_sj_happy, "sj-fail": phase_sj_fail}
    ordered = [p for p in ("old", "new", "empty", "sj-happy", "sj-fail")
               if not args.only or p == args.only]

    with Env() as env:
        if "old" in ordered:
            phase_old(env, args.old_rev)
        if "new" in ordered:
            phase_new(env)
        if "empty" in ordered:
            phase_empty(env)
        if "sj-happy" in ordered:
            phase_sj_happy(env)
        if "sj-fail" in ordered:
            phase_sj_fail(env)

    log(f"\n{'='*72}\n=== HASIL E2E ===\n{'='*72}")
    npass = sum(1 for _, ok in results if ok)
    for label, ok in results:
        log(f"  {PASS if ok else FAIL} {label}")
    log(f"\n  TOTAL: {npass}/{len(results)} PASS")
    sys.exit(0 if npass == len(results) else 1)


if __name__ == "__main__":
    main()
