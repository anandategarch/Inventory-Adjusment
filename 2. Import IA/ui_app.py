"""
ui_app.py — UI terpadu Inventory Adjustment (v6.0, pasangan accurate_bot.py v4.12).

Tab: Otomasi | Database COA & Keterangan | Download Draft IA | Download SJ GIS.

Pipeline Download Draft IA menjalankan filter_pembuat_data.py lalu
unduh_xls_loop.py sebagai subprocess; exit code tahap UNDUH dipropagasikan
ke ringkasan akhir. Download SJ GIS menjalankan download_sj_gis.py dengan
kode dari input pengguna (env SJ_GIS_KODES) plus fitur pemindahan dokumen
ke Folder Induk dengan trace + riwayat di move_history/.
"""
import os
import re
import sys
import json
import queue
import threading
import time
import subprocess
import urllib.request
from datetime import datetime, date

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# import selenium dilakukan lokal di _run_worker (import-nya berat di cold
# start Windows; UI harus muncul cepat).

# pythonw (windowless) support: sys.stdout/stderr is None saat dijalankan
# dengan pythonw.exe. print() akan raise AttributeError → arahkan ke devnull.
for _s in ("stdout", "stderr"):
    if getattr(sys, _s, None) is None:
        try:
            setattr(sys, _s, open(os.devnull, "w"))
        except Exception:
            pass

# Flag subprocess: cegah jendela CMD muncul sekejap saat UI (pythonw) spawn
# subprocess console (netstat/tasklist/powershell/tool python).
_NO_WINDOW = (subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)

# Import accurate_bot + cek versi di-wrap try/except: kalau gagal, tampilkan
# dialog error (bukan traceback mentah).
try:
    import accurate_bot as bot
    REQUIRED_BOT_VERSION = "4.12"
    if getattr(bot, "BOT_VERSION", None) != REQUIRED_BOT_VERSION:
        raise RuntimeError(
            "Versi file TIDAK SEPASANG.\n\n"
            f"ui_app.py ini butuh accurate_bot.py versi {REQUIRED_BOT_VERSION},\n"
            f"tapi terdeteksi versi: {getattr(bot, 'BOT_VERSION', 'LAMA')}.\n\n"
            "Salin ulang kedua file dari paket yang sama, lalu hapus copy lama."
        )
except Exception as e:
    _root = tk.Tk()
    _root.withdraw()
    messagebox.showerror("Import IA — Error Startup", str(e))
    raise SystemExit(1)

APP_TITLE = "Import IA"
DL_FOLDER_NAME = "Download Draft IA"
DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Downloads")
DEFAULT_BRANCHES = "RESTO.PWKTAM, RESTO.KWGGAL"
SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui_settings.json")
# supaya user bisa trace ulang setelah app ditutup. Dibuat on-demand.
SJ_HISTORY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "move_history")

_FONT = "Segoe UI"
_MONO = "Consolas"
F_APP_TITLE = (_FONT, 16, "bold")
F_CARD      = (_FONT, 11, "bold")
F_BODY      = (_FONT, 10)
F_HINT      = (_FONT, 9)
F_LOG       = (_MONO, 10)
F_POP_FILE  = (_FONT, 11, "bold")

C_BG      = "#eef2f7"
C_CARD    = "#ffffff"
C_HEADER  = "#172033"
C_FOOTER  = "#e2e8f0"
C_INFO_BG = "#f8fafc"
C_TERM_BG = "#0b1220"

# ============================================================
# PORT DEBUG CHROME (kandidat multi-port + auto-switch)
# ============================================================
# Jika 9222 dipakai proses lain, Chrome debug otomatis diluncurkan di port
# bebas berikutnya. Semua tool disinkronkan lewat IA_DEBUG_PORT /
# bot.DEBUG_PORT (lihat _sj_apply_debug_port).
DEBUG_PORT_CANDIDATES = (9222, 9223, 9224, 9225)

def devtools_probe(port, timeout=2.0):
    """Cek Chrome DevTools: True hanya kalau `port` menjawab /json/version
    dengan JSON berisi "Chrome/..." (port TCP terbuka saja tidak cukup)."""
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/json/version", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        browser = str(data.get("Browser", ""))
        if "Chrome" in browser:
            return True, browser
        return False, f"yang menjawab bukan Chrome ({browser!r})"
    except Exception as e:
        return False, type(e).__name__

def port_owner(port):
    """(pid, nama_proses) yang LISTEN di `port`, atau None (Windows:
    netstat + tasklist)."""
    if sys.platform != "win32":
        return None
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"],
                             capture_output=True, text=True, timeout=10,
                             creationflags=_NO_WINDOW).stdout or ""
        pid = None
        for line in out.splitlines():
            parts = line.split()
            # kolom: Proto Local Foreign State PID — cek baris LISTENING saja,
            # dan hanya alamat LOKAL (bukan kolom Foreign Address).
            if len(parts) >= 5 and parts[3] == "LISTENING" \
                    and parts[1].rstrip("]").endswith(f":{port}"):
                pid = parts[4]
                break
        if not pid:
            return None
        tl = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"],
                            capture_output=True, text=True, timeout=10,
                            creationflags=_NO_WINDOW).stdout or ""
        for line in tl.splitlines():
            tokens = line.split()
            if len(tokens) >= 2 and tokens[1] == pid:
                return pid, tokens[0]
        return pid, "?"
    except Exception:
        return None

# ============================================================
# PEMINDAHAN DOKUMEN SJ → FOLDER INDUK (trace + verifikasi setelah move)
# Nama file output download_sj_gis.py sudah menyimpan "alamat":
#   IT.2026.10.00510_01-10-2026_B.1001.MLGPAR.pdf
#   └─ kode SJ         └ DD-MM-YYYY  └ cabang → resto = segmen terakhir
# Target: [ALAMAT_INDUK]/MLGPAR/2026/10.OKTOBER/1/<file>
# Folder dibuat otomatis (user: tahun/bulan "kadang ada kadang tidak" →
# program yang memastikan ada). Tanggal folder TANPA leading zero (1..31).
# ============================================================
SJ_BULAN_MAP = {
    "01": "01.JANUARI", "02": "02.FEBRUARI", "03": "03.MARET", "04": "04.APRIL",
    "05": "05.MEI", "06": "06.JUNI", "07": "07.JULI", "08": "08.AGUSTUS",
    "09": "09.SEPTEMBER", "10": "10.OKTOBER", "11": "11.NOVEMBER", "12": "12.DESEMBER",
}
SJ_MOVE_RE = re.compile(r"^IT\.\d{4}\.\d{2}\.\d+_(\d{2})-(\d{2})-(\d{4})_.+$")

def sj_parse_move_target(filename, induk_dir):
    """(target_dir, None) kalau nama valid, atau (None, alasan) kalau tidak.

    Contoh: IT.2026.10.00510_01-10-2026_B.1001.MLGPAR.pdf
      → induk_dir/MLGPAR/2026/10.OKTOBER/1
    """
    m = SJ_MOVE_RE.match(filename)
    if not m:
        return None, "nama tidak match pola IT.TAHUN.BULAN.NOMOR_DD-MM-YYYY_CABANG"
    dd, mm, yyyy = m.group(1), m.group(2), m.group(3)
    try:
        hari = int(dd)
    except ValueError:
        return None, f"tanggal tidak valid: {dd}"
    if not (1 <= hari <= 31):
        return None, f"tanggal di luar 1-31: {dd}"
    bulan = SJ_BULAN_MAP.get(mm)
    if not bulan:
        return None, f"bulan tidak dikenal: {mm}"
    stem = os.path.splitext(filename)[0]
    resto = stem.rsplit("_", 1)[-1].split(".")[-1].strip()
    if not resto:
        return None, "kode resto kosong (segmen terakhir nama)"
    return os.path.join(induk_dir, resto, yyyy, bulan, str(hari)), None

def sj_move_documents(src_dir, induk_dir, log):
    """Pindahkan file SJ valid dari src_dir ke struktur folder induk
    (resto/tahun/bulan/hari). Setiap file di-log lengkap (sumber, tujuan),
    diverifikasi setelah move, dan dihitung ulang di akhir (reconciliation).
    File yang sudah ada di tujuan di-skip, nama yang tidak match pola
    di-skip dengan alasan. res['trace'] dipakai untuk tabel riwayat +
    file history."""
    import shutil
    res = {"moved": [], "skipped_exist": [], "skipped_name": [],
           "failed": [], "failed_verify": [], "non_file": [], "trace": []}
    log(f"[INFO] Sumber  : {src_dir}")
    log(f"[INFO] Induk   : {induk_dir}")
    try:
        all_entries = os.listdir(src_dir)
    except Exception as e:
        log(f"[ERROR] Tidak bisa membaca folder sumber: {e}")
        return res
    # Pisah: file reguler vs non-file (folder / symlink / special). Non-file
    # TIDAK diproses tapi HARUS di-log — kalau tidak, itu silent skip.
    names = []
    for n in all_entries:
        full = os.path.join(src_dir, n)
        if os.path.islink(full):
            res["non_file"].append(n)
        elif os.path.isfile(full):
            names.append(n)
        else:
            res["non_file"].append(n)
    log(f"[INFO] Total entri di sumber: {len(all_entries)} "
        f"(file reguler: {len(names)}, non-file/symlink: {len(res['non_file'])})")
    if res["non_file"]:
        log(f"[INFO] Non-file/symlink di-skip (tidak diproses): "
            + ", ".join(res["non_file"]))
    for name in sorted(names):
        target_dir, err = sj_parse_move_target(name, induk_dir)
        if err:
            res["skipped_name"].append(name)
            log(f"[SKIP-NAMA] {name} — {err}")
            res["trace"].append((name, "SKIP-NAMA", "", err))
            continue
        try:
            os.makedirs(target_dir, exist_ok=True)
            target_file = os.path.join(target_dir, name)
            src_file = os.path.join(src_dir, name)
            if os.path.exists(target_file):
                res["skipped_exist"].append(name)
                log(f"[SKIP-ADA]  {name} — sudah ada di tujuan")
                log(f"           tujuan: {target_file}")
                res["trace"].append((name, "SKIP-ADA", target_file, "sudah ada"))
                continue
            log(f"[PINDAH]   {src_file}")
            log(f"        → {target_file}")
            shutil.move(src_file, target_file)
            # POST-MOVE VERIFICATION — silent error catcher.
            dst_ok = os.path.isfile(target_file)
            src_gone = not os.path.exists(src_file)
            if dst_ok and src_gone:
                res["moved"].append(name)
                res["trace"].append((name, "OK", target_file, ""))
            else:
                # move klaim sukses tapi state inkonsisten → silent error!
                detail = []
                if not dst_ok:
                    detail.append(f"file tujuan TIDAK ada: {target_file}")
                if not src_gone:
                    detail.append(f"file sumber MASIH ada: {src_file}")
                msg = "; ".join(detail)
                res["failed_verify"].append(name)
                log(f"[FAIL-VERIFY] {name} — {msg}")
                res["trace"].append((name, "FAIL-VERIFY", target_file, msg))
        except Exception as e:
            res["failed"].append(name)
            log(f"[FAIL] {name} — {type(e).__name__}: {e}")
            res["trace"].append((name, "FAIL", "", f"{type(e).__name__}: {e}"))
    # RECONCILIATION — total sumber harus == total terproses.
    processed = (len(res["moved"]) + len(res["skipped_exist"])
                 + len(res["skipped_name"]) + len(res["failed"])
                 + len(res["failed_verify"]))
    delta = len(names) - processed
    log(f"[INFO] Reconciliation: sumber {len(names)} file — "
        f"terproses {processed} (selisih {delta:+d})")
    if delta != 0:
        log(f"[PERHATIAN] {abs(delta)} file TIDAK TERCATAT — silent error! "
            f"Cek listdir sumber vs trace.")
    return res

def sj_write_history_file(res, src_dir, induk_dir, started_at, history_dir):
    """Tulis trace pemindahan ke file log persist. Return path file (atau
    None jika gagal). Format teks polos."""
    try:
        os.makedirs(history_dir, exist_ok=True)
    except Exception:
        return None
    fname = started_at.strftime("sj_move_%Y%m%d_%H%M%S.log")
    path = os.path.join(history_dir, fname)
    lines = []
    lines.append("=" * 72)
    lines.append(f"RIWAYAT PEMINDAHAN DOKUMEN SJ — {started_at:%Y-%m-%d %H:%M:%S}")
    lines.append("=" * 72)
    lines.append(f"Sumber : {src_dir}")
    lines.append(f"Induk  : {induk_dir}")
    lines.append("")
    lines.append("Ringkasan:")
    lines.append(f"  Dipindah       : {len(res['moved'])}")
    lines.append(f"  Skip (sudah ada): {len(res['skipped_exist'])}")
    lines.append(f"  Skip (nama)    : {len(res['skipped_name'])}")
    lines.append(f"  Gagal (move)   : {len(res['failed'])}")
    lines.append(f"  Gagal (verify) : {len(res['failed_verify'])}")
    if res.get("non_file"):
        lines.append(f"  Non-file/symlink: {len(res['non_file'])}")
    lines.append("")
    lines.append("Trace per file (NO | STATUS | FILENAME | PATH TUJUAN | CATATAN):")
    lines.append("-" * 72)
    for i, (fn, status, tgt, note) in enumerate(res["trace"], 1):
        lines.append(f"{i:>3} | {status:<11} | {fn} | {tgt} | {note}")
    if not res["trace"]:
        lines.append("(tidak ada file diproses)")
    lines.append("-" * 72)
    processed = (len(res["moved"]) + len(res["skipped_exist"])
                 + len(res["skipped_name"]) + len(res["failed"])
                 + len(res["failed_verify"]))
    lines.append(f"Reconciliation: {len(res['trace'])} trace / {processed} terproses")
    if res["failed"]:
        lines.append("")
        lines.append("File GAGAL (move exception): " + ", ".join(res["failed"]))
    if res["failed_verify"]:
        lines.append("")
        lines.append("File FAIL-VERIFY (silent error): "
                     + ", ".join(res["failed_verify"]))
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return path
    except Exception:
        return None

# ============================================================
# PENGATURAN TERSIMPAN
# ============================================================
def load_settings():
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def save_settings(data):
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

def _wheel_steps(e):
    if getattr(e, "delta", 0):
        return -1 * int(e.delta / 120)
    if getattr(e, "num", 0) == 4:
        return -1
    if getattr(e, "num", 0) == 5:
        return 1
    return 0

class ScrollableBody(ttk.Frame):
    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self.canvas = tk.Canvas(self, bg=C_BG, highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, style="TFrame")
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", self._inner_conf)
        self.canvas.bind("<Configure>", self._canvas_conf)
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Button-4>", self._on_wheel)
        self.bind_all("<Button-5>", self._on_wheel)
        self.bind("<Destroy>", self._on_destroy, add="+")

    def _inner_conf(self, e):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _canvas_conf(self, e):
        self.canvas.itemconfig(self._win, width=e.width)

    def _ok_target(self, w):
        cur = w
        while cur is not None:
            if not hasattr(cur, "winfo_class"):
                return False
            cls = cur.winfo_class()
            if cls in ("Text", "Listbox", "Treeview", "Entry", "Combobox", "TEntry", "TCombobox"):
                return False
            if cur is self.inner or cur is self.canvas or cur is self:
                return True
            cur = getattr(cur, "master", None)
        return False

    def _on_wheel(self, e):
        w = getattr(e, "widget", None)
        if w is None or not hasattr(w, "winfo_class"):
            return
        if not self._ok_target(w):
            return
        steps = _wheel_steps(e)
        if not steps:
            return
        if self.canvas.yview() == (0.0, 1.0):
            return
        self.canvas.yview_scroll(steps, "units")

    def _on_destroy(self, e):
        if e.widget is self:
            for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                try:
                    self.unbind_all(seq)
                except Exception:
                    pass

class ProcessLogWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title(f"Log Proses — {APP_TITLE}")
        self.geometry("820x500")
        self.minsize(560, 320)
        self.configure(bg=C_TERM_BG)
        self.protocol("WM_DELETE_WINDOW", self.hide)

        head = tk.Frame(self, bg=C_TERM_BG)
        head.pack(fill="x", padx=14, pady=(12, 6))
        self.file_lbl = tk.Label(head, text="Menunggu proses...", bg=C_TERM_BG,
                                 fg="#38bdf8", font=F_POP_FILE, anchor="w")
        self.file_lbl.pack(fill="x")
        self.step_lbl = tk.Label(head, text="", bg=C_TERM_BG, fg="#e2e8f0",
                                 font=F_BODY, anchor="w", justify="left", wraplength=780)
        self.step_lbl.pack(fill="x", pady=(2, 6))

        prog_wrap = tk.Frame(self, bg=C_TERM_BG)
        prog_wrap.pack(fill="x", padx=14, pady=(0, 8))
        self.progress = ttk.Progressbar(prog_wrap, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True)
        self.counter_lbl = tk.Label(prog_wrap, text="0 / 0", bg=C_TERM_BG, fg="#94a3b8", font=F_BODY)
        self.counter_lbl.pack(side="left", padx=(10, 0))

        body = tk.Frame(self, bg=C_TERM_BG)
        body.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        self.text = tk.Text(body, bg=C_TERM_BG, fg="#dbeafe", insertbackground="white",
                            relief="flat", font=F_LOG, wrap="word", state="disabled")
        self.text.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.text.yview)
        scroll.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=scroll.set)
        self.text.bind("<MouseWheel>", self._text_wheel)
        self.text.bind("<Button-4>", self._text_wheel)
        self.text.bind("<Button-5>", self._text_wheel)
        for tag, color in (("SUCCESS", "#4ade80"), ("ERROR", "#f87171"),
                           ("WARN", "#fbbf24"), ("FILE", "#38bdf8"), ("INFO", "#dbeafe")):
            self.text.tag_config(tag, foreground=color)

        foot = tk.Frame(self, bg=C_TERM_BG)
        foot.pack(fill="x", padx=14, pady=(0, 12))
        self.topmost_var = tk.BooleanVar(value=True)
        tk.Checkbutton(foot, text="Selalu di atas", variable=self.topmost_var,
                       bg=C_TERM_BG, fg="#94a3b8", selectcolor="#1e293b",
                       activebackground=C_TERM_BG, activeforeground="#e2e8f0",
                       font=F_BODY, command=self._apply_topmost).pack(side="left")
        ttk.Button(foot, text="Bersihkan", command=self.clear).pack(side="right", padx=(8, 0))
        ttk.Button(foot, text="Tutup", command=self.hide).pack(side="right")
        self._apply_topmost()

    def _text_wheel(self, e):
        steps = _wheel_steps(e)
        if steps:
            self.text.yview_scroll(steps, "units")

    def _apply_topmost(self):
        try:
            self.attributes("-topmost", bool(self.topmost_var.get()))
        except Exception:
            pass

    def show(self):
        self.deiconify()
        self.lift()
        self._apply_topmost()

    def hide(self):
        self.withdraw()

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def set_file(self, text):
        self.file_lbl.configure(text=text)

    def set_step(self, text, color="#e2e8f0"):
        self.step_lbl.configure(text=text, fg=color)

    def set_progress(self, done, total):
        self.progress["maximum"] = max(total, 1)
        self.progress["value"] = done
        self.counter_lbl.configure(text=f"{done} / {total}")

    def append(self, line, kind="INFO"):
        self.text.configure(state="normal")
        self.text.insert("end", line, kind)
        self.text.see("end")
        self.text.configure(state="disabled")

    def finish(self, success, fail, skipped):
        self.set_step(f"SELESAI — berhasil {success}, gagal {fail}, dilewati {skipped}",
                      "#4ade80" if fail == 0 else "#fbbf24")
        try:
            self.attributes("-topmost", False)
        except Exception:
            pass
        self.lift()

class SimpleLogPopup(tk.Toplevel):
    """Popup log window per tab (DL, SJ). Hidden by default; shown via button
    or auto-open. Reusable (withdraw on close, deiconify on show)."""
    def __init__(self, master, title="Log"):
        super().__init__(master)
        self.title(title)
        self.geometry("900x550")
        self.minsize(600, 300)
        # Text + scrollbar
        wrap = tk.Frame(self, bg=C_TERM_BG)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        self.text = tk.Text(wrap, bg=C_TERM_BG, fg="#dbeafe", insertbackground="white",
                            relief="flat", font=F_LOG, wrap="word", state="disabled")
        self.text.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.text.yview)
        sb.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=sb.set)
        # Wheel scroll (Linux Button-4/5 = up/down; Windows/Mac = MouseWheel)
        self.text.bind("<MouseWheel>", lambda e: self.text.yview_scroll(_wheel_steps(e), "units"))
        self.text.bind("<Button-4>", lambda e: self.text.yview_scroll(_wheel_steps(e), "units"))
        self.text.bind("<Button-5>", lambda e: self.text.yview_scroll(_wheel_steps(e), "units"))
        # Clear button
        btn_frame = tk.Frame(self, bg=C_FOOTER)
        btn_frame.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Button(btn_frame, text="Bersihkan", command=self.clear).pack(side="right")
        # Hidden by default (call .show() to deiconify)
        self.withdraw()
        self.protocol("WM_DELETE_WINDOW", self.hide)

    def append(self, line):
        """Thread-safe: called from _drain_queue (main thread) or directly from
        main-thread methods. Append line + auto-scroll to end."""
        try:
            self.text.configure(state="normal")
            self.text.insert("end", str(line) + "\n")
            self.text.see("end")
            self.text.configure(state="disabled")
        except Exception:
            pass

    def clear(self):
        try:
            self.text.configure(state="normal")
            self.text.delete("1.0", "end")
            self.text.configure(state="disabled")
        except Exception:
            pass

    def show(self):
        """Show + raise popup (topmost briefly to lift above main window)."""
        try:
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.after(200, lambda: self.attributes("-topmost", False))
        except Exception:
            pass

    def hide(self):
        """Withdraw (hide) — don't destroy (reusable via .show())."""
        try:
            self.withdraw()
        except Exception:
            pass

class AutoImportApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1320x860")
        self.minsize(1000, 660)
        self.configure(bg=C_BG)

        self.db_folder = ""
        self.db_map = {}
        self.db_meta = {}
        self.root_folder = ""
        self.folders, self.files, self.plan = [], [], []
        self.manual_mappings = {}  # keyword -> {coa, memo_template} — persists across re-scans
        self._load_manual_mappings()  # load from manual_mapping.json
        self.stop_requested = threading.Event()
        self.ui_queue = queue.Queue()
        self.running, self.worker_thread = False, None
        self.run_date = ""
        self.run_mode = bot.MODE_DRAFT
        self.logwin = None
        self.log_buffer = []

        self.dl_folder = ""
        self.unduh_path = ""
        self.filter_path = ""
        self.dl_running = False
        self.dl_stop = threading.Event()
        self.dl_proc = None
        self.dl_branches = ""

        # ---- Download SJ GIS ----
        self.sj_running = False
        self.sj_stop = threading.Event()
        self.sj_proc = None
        self.sj_kodes = []
        self.sj_script_path = None
        self.sj_failed_kodes = []

        # Popup log windows (DL, SJ) — lazy-init, hidden by default, shown via
        # 'Log Proses' button or auto-opened when 'Mulai' is clicked.
        self.dl_logwin = None
        self.sj_logwin = None

        self._setup_style()
        self._build_ui()
        self._apply_settings()
        self.db_map = {}
        self.db_meta = {"files": [], "total_rows": 0}
        self.after(150, lambda: self._load_db(silent=True))
        self._detect_dl_folder()
        if getattr(self, "sj_debug_port", None):
            self._sj_apply_debug_port(self.sj_debug_port, persist=False)
        self.after(100, self._drain_queue)
        self.after(500, self._refresh_summary_loop)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ================= STYLE =================
    def _setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background=C_BG)
        style.configure("Card.TFrame", background=C_CARD)
        style.configure("TLabel", background=C_CARD, foreground="#1f2937", font=F_BODY)
        style.configure("TButton", font=(_FONT, 10, "bold"), padding=(14, 9))
        style.configure("Success.TButton", background="#16a34a", foreground="#ffffff")
        style.map("Success.TButton", background=[("active", "#15803d"), ("disabled", "#86efac")])
        style.configure("Primary.TButton", background="#2563eb", foreground="#ffffff")
        style.map("Primary.TButton", background=[("active", "#1d4ed8"), ("disabled", "#93c5fd")])
        style.configure("Warn.TButton", background="#d97706", foreground="#ffffff")
        style.map("Warn.TButton", background=[("active", "#b45309"), ("disabled", "#fcd34d")])
        style.configure("Danger.TButton", background="#dc2626", foreground="#ffffff")
        style.map("Danger.TButton", background=[("active", "#b91c1c"), ("disabled", "#fca5a5")])
        style.configure("Treeview", font=(_FONT, 9), rowheight=26)
        style.configure("Treeview.Heading", font=(_FONT, 9, "bold"))
        style.configure("TCombobox", font=F_BODY, padding=(6, 6))
        style.configure("TEntry", font=F_BODY)
        style.configure("TNotebook.Tab", font=(_FONT, 10, "bold"), padding=(14, 6))

    # ================= BUILD UI =================
    def _build_ui(self):
        header = tk.Frame(self, bg=C_HEADER)
        header.pack(fill="x")
        tk.Label(header, text=APP_TITLE, bg=C_HEADER, fg="white",
                 font=F_APP_TITLE).pack(anchor="w", padx=24, pady=(16, 14))

        footer = tk.Frame(self, bg=C_FOOTER)
        footer.pack(fill="x", side="bottom")
        self.stop_btn = ttk.Button(footer, text="Hentikan", style="Danger.TButton",
                                   command=self.stop_automation, state="disabled")
        self.stop_btn.pack(side="left", padx=(20, 8), pady=14)
        ttk.Button(footer, text="Log Proses", command=self._show_logwin).pack(side="left", padx=8, pady=14)
        ttk.Button(footer, text="Refresh File", command=self.refresh_files).pack(side="right", padx=(8, 20), pady=14)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)
        tab_auto = ttk.Frame(self.notebook)
        tab_db = ttk.Frame(self.notebook)
        tab_dl = ttk.Frame(self.notebook)
        tab_sj = ttk.Frame(self.notebook)
        self.notebook.add(tab_auto, text="  Otomasi  ")
        self.notebook.add(tab_db, text="  Database COA & Keterangan  ")
        self.notebook.add(tab_dl, text="  Download Draft IA  ")
        self.notebook.add(tab_sj, text="  Download SJ GIS  ")

        # ================= TAB OTOMASI =================
        self.scroller = ScrollableBody(tab_auto)
        self.scroller.pack(fill="both", expand=True)
        body = self.scroller.inner
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)

        db_card = self._card(body, "1. Database COA & Keterangan")
        db_card.grid(row=0, column=0, sticky="nsew", padx=(18, 6), pady=(16, 8))
        db_card.columnconfigure(0, weight=1)
        self.db_info = tk.Label(db_card, text="Memuat database...", justify="left", anchor="w",
                                bg=C_INFO_BG, fg="#475569", padx=12, pady=8, font=F_BODY)
        self.db_info.grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 6))
        ttk.Button(db_card, text="Muat Ulang", command=self._reload_db).grid(row=1, column=1, padx=(6, 14), pady=(4, 6))

        folder_card = self._card(body, "2. Folder Induk")
        folder_card.grid(row=0, column=1, sticky="nsew", padx=(6, 18), pady=(16, 8))
        folder_card.columnconfigure(1, weight=1)
        self.folder_var = tk.StringVar()
        self._path_row(folder_card, 1, "Folder", self.folder_var, self.pick_folder)
        self.folder_summary = tk.Label(folder_card, text="Belum ada folder dipilih.", justify="left", anchor="w",
                                       bg=C_INFO_BG, fg="#475569", padx=12, pady=8, font=F_BODY)
        self.folder_summary.grid(row=2, column=0, columnspan=3, sticky="ew", padx=14, pady=(4, 12))

        date_card = self._card(body, "3. Tanggal Transaksi")
        date_card.grid(row=1, column=0, sticky="nsew", padx=(18, 6), pady=(0, 8))
        date_row = tk.Frame(date_card, bg=C_CARD)
        date_row.grid(row=1, column=0, sticky="w", padx=14, pady=8)
        today = date.today()
        tk.Label(date_row, text="Tanggal", bg=C_CARD, fg="#64748b", font=F_BODY).pack(side="left", padx=(0, 6))
        self.date_day = ttk.Combobox(date_row, values=[f"{i:02d}" for i in range(1, 32)], width=4, state="readonly")
        self.date_day.pack(side="left", padx=(0, 12))
        self.date_day.set(f"{today.day:02d}")
        tk.Label(date_row, text="Bulan", bg=C_CARD, fg="#64748b", font=F_BODY).pack(side="left", padx=(0, 6))
        self.date_month = ttk.Combobox(date_row, values=[f"{i:02d}" for i in range(1, 13)], width=4, state="readonly")
        self.date_month.pack(side="left", padx=(0, 12))
        self.date_month.set(f"{today.month:02d}")
        tk.Label(date_row, text="Tahun", bg=C_CARD, fg="#64748b", font=F_BODY).pack(side="left", padx=(0, 6))
        self.date_year = ttk.Combobox(date_row, values=[str(y) for y in range(today.year - 5, today.year + 6)], width=6, state="readonly")
        self.date_year.pack(side="left", padx=(0, 14))
        self.date_year.set(str(today.year))
        ttk.Button(date_row, text="Hari Ini", command=self.set_today).pack(side="left")

        sum_card = self._card(body, "4. Ringkasan")
        sum_card.grid(row=1, column=1, sticky="nsew", padx=(6, 18), pady=(0, 8))
        sum_card.columnconfigure(0, weight=1)
        self.chrome_lbl = tk.Label(sum_card, text="● Memeriksa Chrome...", bg=C_CARD, fg="#f59e0b",
                                   font=(_FONT, 10, "bold"), anchor="w")
        self.chrome_lbl.grid(row=1, column=0, sticky="ew", padx=14, pady=(6, 4))
        self.summary_lbl = tk.Label(sum_card, text="Memuat ringkasan...", justify="left", anchor="w",
                                    bg=C_INFO_BG, fg="#334155", padx=12, pady=8, font=F_BODY)
        self.summary_lbl.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 12))

        mode_card = self._card(body, "5. Mode Penyimpanan")
        mode_card.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=18, pady=(0, 8))
        mode_card.columnconfigure(0, weight=1)

        # Skip keywords field (user-editable exclusion list)
        skip_row = tk.Frame(mode_card, bg=C_CARD)
        skip_row.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        tk.Label(skip_row, text="Kata Pengecualian:", bg=C_CARD, fg="#64748b", font=F_BODY).pack(side="left", padx=(0, 6))
        self.skip_keywords_var = tk.StringVar(value="Raw Material, Deviasi")
        skip_entry = ttk.Entry(skip_row, textvariable=self.skip_keywords_var, width=40)
        skip_entry.pack(side="left", padx=(0, 4))
        skip_entry.bind("<Return>", lambda e: self._rebuild_plan())
        ttk.Button(skip_row, text="Terapkan", width=8, command=self._rebuild_plan).pack(side="left", padx=(0, 6))
        tk.Label(skip_row, text="(pisahkan koma — tekan Enter atau klik Terapkan)", bg=C_CARD, fg="#94a3b8", font=(_FONT, 8)).pack(side="left")

        btn_row = tk.Frame(mode_card, bg=C_CARD)
        btn_row.grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 10))
        self.start_approve_btn = ttk.Button(btn_row, text="Simpan Approve", style="Success.TButton",
                                            command=lambda: self.start_automation(bot.MODE_APPROVE))
        self.start_approve_btn.pack(side="left", padx=(0, 8))
        self.start_draft_btn = ttk.Button(btn_row, text="Simpan Draft", style="Primary.TButton",
                                          command=lambda: self.start_automation(bot.MODE_DRAFT))
        self.start_draft_btn.pack(side="left", padx=(0, 8))
        self.start_import_btn = ttk.Button(btn_row, text="Hanya Import", style="Warn.TButton",
                                           command=lambda: self.start_automation(bot.MODE_IMPORT))
        self.start_import_btn.pack(side="left")
        self.start_buttons = [self.start_approve_btn, self.start_draft_btn, self.start_import_btn]

        files_card = self._card(body, "6. Preview Mapping")
        files_card.grid(row=3, column=0, columnspan=2, sticky="nsew", padx=18, pady=(0, 18))
        files_card.columnconfigure(0, weight=1)
        files_card.rowconfigure(2, weight=1)
        self.match_lbl = tk.Label(files_card, text="Belum ada data.",
                                  bg=C_INFO_BG, fg="#475569", padx=12, pady=6,
                                  font=(_FONT, 10, "bold"), anchor="w", justify="left")
        self.match_lbl.grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 6))
        tree_wrap = ttk.Frame(files_card)
        tree_wrap.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 12))
        tree_wrap.columnconfigure(0, weight=1)
        tree_wrap.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(tree_wrap, columns=("no", "folder", "file", "cabang", "coa", "ket", "status"),
                                 show="headings", height=8)
        self.tree.heading("no", text="#")
        self.tree.heading("folder", text="Folder")
        self.tree.heading("file", text="File Excel")
        self.tree.heading("cabang", text="Cabang")
        self.tree.heading("coa", text="COA")
        self.tree.heading("ket", text="Keterangan / Alasan")
        self.tree.heading("status", text="Status")
        self.tree.column("no", width=40, anchor="center", stretch=False)
        self.tree.column("folder", width=130)
        self.tree.column("file", width=250)
        self.tree.column("cabang", width=70, anchor="center")
        self.tree.column("coa", width=90, anchor="center")
        self.tree.column("ket", width=420)
        self.tree.column("status", width=90, anchor="center")
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<MouseWheel>", self._tree_wheel)
        self.tree.bind("<Button-4>", self._tree_wheel)
        self.tree.bind("<Button-5>", self._tree_wheel)
        self.tree.tag_configure("OK", foreground="#15803d")
        self.tree.tag_configure("DILEWATI", foreground="#9ca3af")
        self.tree.tag_configure("TIDAK COCOK", foreground="#dc2626")
        self.tree.tag_configure("MENUNGGU DB", foreground="#b45309")

        # Right-click context menu for manual COA + Keterangan override
        self.tree_ctx_menu = tk.Menu(self.tree, tearoff=0)
        self.tree_ctx_menu.add_command(label="Set COA & Keterangan Manual", command=self._set_manual_coa_ket)
        self.tree.bind("<Button-3>", self._show_tree_ctx_menu)

        # ================= TAB DATABASE =================
        dbview = ttk.Frame(tab_db, style="TFrame")
        dbview.pack(fill="both", expand=True, padx=18, pady=16)
        dbview.columnconfigure(0, weight=1)
        dbview.rowconfigure(1, weight=1)

        top = tk.Frame(dbview, bg=C_BG)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top.columnconfigure(0, weight=1)
        self.db_summary_lbl = tk.Label(top, text="Memuat...", bg=C_INFO_BG, fg="#334155",
                                       padx=12, pady=8, font=(_FONT, 10, "bold"), anchor="w", justify="left")
        self.db_summary_lbl.pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="Muat Ulang", command=self._reload_db).pack(side="right", padx=(8, 0))

        db_tree_wrap = ttk.Frame(dbview, style="TFrame")
        db_tree_wrap.grid(row=1, column=0, sticky="nsew")
        db_tree_wrap.columnconfigure(0, weight=1)
        db_tree_wrap.rowconfigure(0, weight=1)
        self.db_tree = ttk.Treeview(db_tree_wrap, columns=("sumber", "cabang", "coa", "ket"),
                                    show="headings", height=18)
        self.db_tree.heading("sumber", text="Sumber (File | Sheet)")
        self.db_tree.heading("cabang", text="Cabang")
        self.db_tree.heading("coa", text="COA")
        self.db_tree.heading("ket", text="Keterangan")
        self.db_tree.column("sumber", width=260)
        self.db_tree.column("cabang", width=90, anchor="center")
        self.db_tree.column("coa", width=110, anchor="center")
        self.db_tree.column("ket", width=620)
        self.db_tree.grid(row=0, column=0, sticky="nsew")
        db_sb = ttk.Scrollbar(db_tree_wrap, orient="vertical", command=self.db_tree.yview)
        db_sb.grid(row=0, column=1, sticky="ns")
        self.db_tree.configure(yscrollcommand=db_sb.set)
        self.db_tree.bind("<MouseWheel>", self._db_tree_wheel)
        self.db_tree.bind("<Button-4>", self._db_tree_wheel)
        self.db_tree.bind("<Button-5>", self._db_tree_wheel)

        # ================= TAB DOWNLOAD DRAFT IA =================
        dlview = ttk.Frame(tab_dl, style="TFrame")
        dlview.pack(fill="both", expand=True, padx=18, pady=16)
        dlview.columnconfigure(0, weight=1)
        dlview.columnconfigure(1, weight=1)

        src_card = self._card(dlview, "1. Sumber & Lokasi")
        src_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 8))
        src_card.columnconfigure(0, weight=1)
        self.dl_folder_lbl = tk.Label(src_card, text="Folder : -", justify="left", anchor="w",
                                      bg=C_INFO_BG, fg="#475569", padx=12, pady=8, font=F_BODY)
        self.dl_folder_lbl.grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 6))
        src_btns = tk.Frame(src_card, bg=C_CARD)
        src_btns.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 10))
        ttk.Button(src_btns, text="Deteksi Ulang", command=self._detect_dl_folder).pack(side="left", padx=(0, 8))
        ttk.Button(src_btns, text="Buka Folder Unduhan", command=self._open_download_dir).pack(side="left")

        ctl_card = self._card(dlview, "2. Kontrol & Filter")
        ctl_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 8))
        ctl_card.columnconfigure(0, weight=1)

        br_row = tk.Frame(ctl_card, bg=C_CARD)
        br_row.grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 4))
        br_row.columnconfigure(1, weight=1)
        tk.Label(br_row, text="Nama Cabang / Pembuat Data", bg=C_CARD, fg="#64748b",
                 font=F_BODY).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.dl_branches_var = tk.StringVar(value=DEFAULT_BRANCHES)
        ttk.Entry(br_row, textvariable=self.dl_branches_var).grid(row=0, column=1, sticky="ew")
        tk.Label(ctl_card, text="Pisahkan dengan koma. Nilai tersimpan otomatis saat Mulai / tutup aplikasi.",
                 bg=C_CARD, fg="#94a3b8", font=F_HINT, anchor="w").grid(row=2, column=0, sticky="w", padx=14)

        self.dl_skip_filter_var = tk.BooleanVar(value=False)
        self.dl_skip_cb = ttk.Checkbutton(ctl_card, text="Lewati tahap filter (list sudah difilter manual)",
                                          variable=self.dl_skip_filter_var)
        self.dl_skip_cb.grid(row=3, column=0, sticky="w", padx=14, pady=(4, 4))

        dl_btns = tk.Frame(ctl_card, bg=C_CARD)
        dl_btns.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 6))
        self.dl_start_btn = ttk.Button(dl_btns, text="Mulai Unduh XLS", style="Success.TButton",
                                       command=self._start_download)
        self.dl_start_btn.pack(side="left", padx=(0, 8))
        self.dl_stop_btn = ttk.Button(dl_btns, text="Hentikan", style="Danger.TButton",
                                      command=self._stop_download, state="disabled")
        self.dl_stop_btn.pack(side="left", padx=(0, 8))
        ttk.Button(dl_btns, text="Log Proses",
                   command=self._show_dl_logwin).pack(side="left")

        dl_prog = tk.Frame(ctl_card, bg=C_CARD)
        dl_prog.grid(row=5, column=0, sticky="ew", padx=14, pady=(0, 4))
        dl_prog.columnconfigure(0, weight=1)
        self.dl_progress = ttk.Progressbar(dl_prog, mode="determinate")
        self.dl_progress.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.dl_counter_lbl = tk.Label(dl_prog, text="0 / 0", bg=C_CARD, fg="#475569", font=F_BODY)
        self.dl_counter_lbl.grid(row=0, column=1)

        self.dl_status_lbl = tk.Label(ctl_card, text="Siap.", justify="left", anchor="w",
                                      bg=C_INFO_BG, fg="#334155", padx=12, pady=8, font=F_BODY)
        self.dl_status_lbl.grid(row=6, column=0, sticky="ew", padx=14, pady=(0, 10))

        # ================= TAB DOWNLOAD SJ GIS =================
        sjview = ttk.Frame(tab_sj, style="TFrame")
        sjview.pack(fill="both", expand=True, padx=18, pady=16)
        sjview.columnconfigure(0, weight=1)
        sjview.columnconfigure(1, weight=1)

        # ---- Card 1: Input Kode SJ ----
        sj_in_card = self._card(sjview, "1. Input Kode SJ")
        sj_in_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 8))
        sj_in_card.columnconfigure(0, weight=1)
        tk.Label(sj_in_card, text="Masukkan kode SJ (pisahkan dgn koma atau baris baru):",
                 bg=C_CARD, fg="#475569", font=F_BODY, anchor="w"
                 ).grid(row=1, column=0, sticky="ew", padx=14, pady=(6, 2))
        sj_txt_wrap = tk.Frame(sj_in_card, bg=C_TERM_BG)
        sj_txt_wrap.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 6))
        sj_txt_wrap.columnconfigure(0, weight=1)
        sj_txt_wrap.rowconfigure(0, weight=1)
        self.sj_kodes_text = tk.Text(sj_txt_wrap, bg=C_TERM_BG, fg="#dbeafe", insertbackground="white",
                                     relief="flat", font=F_LOG, wrap="word", height=6,
                                     undo=True)
        self.sj_kodes_text.grid(row=0, column=0, sticky="nsew")
        sj_txt_sb = ttk.Scrollbar(sj_txt_wrap, orient="vertical", command=self.sj_kodes_text.yview)
        sj_txt_sb.grid(row=0, column=1, sticky="ns")
        self.sj_kodes_text.configure(yscrollcommand=sj_txt_sb.set)
        self.sj_kodes_text.bind("<KeyRelease>", self._sj_count_kodes)
        self.sj_kodes_text.bind("<MouseWheel>", self._sj_text_wheel)
        self.sj_kodes_text.bind("<Button-4>", self._sj_text_wheel)
        self.sj_kodes_text.bind("<Button-5>", self._sj_text_wheel)
        self.sj_count_lbl = tk.Label(sj_in_card, text="0 kode terdeteksi",
                                     bg=C_INFO_BG, fg="#475569", padx=12, pady=6,
                                     font=(_FONT, 10, "bold"), anchor="w")
        self.sj_count_lbl.grid(row=3, column=0, sticky="ew", padx=14, pady=(0, 10))

        # ---- Card 2: Kontrol ----
        sj_ctl_card = self._card(sjview, "2. Kontrol")
        sj_ctl_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 8))
        sj_ctl_card.columnconfigure(0, weight=1)

        self.sj_script_lbl = tk.Label(sj_ctl_card, text="Script: download_sj_gis.py — memeriksa...",
                                      justify="left", anchor="w", bg=C_INFO_BG, fg="#475569",
                                      padx=12, pady=8, font=F_BODY)
        self.sj_script_lbl.grid(row=1, column=0, sticky="ew", padx=14, pady=(6, 4))
        self.sj_chrome_lbl = tk.Label(sj_ctl_card, text="Chrome debug: memeriksa...",
                                     justify="left", anchor="w", bg=C_INFO_BG, fg="#475569",
                                     padx=12, pady=8, font=F_BODY)
        self.sj_chrome_lbl.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 6))

        sj_ctl_btns = tk.Frame(sj_ctl_card, bg=C_CARD)
        sj_ctl_btns.grid(row=3, column=0, sticky="ew", padx=14, pady=(0, 6))
        # "Buka Chrome Debug" tombol paling menonjol (paling sering dipakai utk mulai kerja).
        ttk.Button(sj_ctl_btns, text="Buka Chrome Debug",
                   style="Success.TButton",
                   command=self._sj_launch_chrome).pack(side="left", padx=(0, 8))

        sj_run_btns = tk.Frame(sj_ctl_card, bg=C_CARD)
        sj_run_btns.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 6))
        self.sj_start_btn = ttk.Button(sj_run_btns, text="Mulai Download",
                                       style="Success.TButton",
                                       command=self._start_sj_download)
        self.sj_start_btn.pack(side="left", padx=(0, 8))
        self.sj_stop_btn = ttk.Button(sj_run_btns, text="Hentikan",
                                      style="Danger.TButton", state="disabled",
                                      command=self._stop_sj_download)
        self.sj_stop_btn.pack(side="left", padx=(0, 8))
        ttk.Button(sj_run_btns, text="Log Proses",
                   command=self._show_sj_logwin).pack(side="left", padx=(0, 8))
        ttk.Button(sj_run_btns, text="Buka Folder Unduhan",
                   command=self._sj_open_folder).pack(side="left")

        # ---- Pemindahan Dokumen ke Folder Induk ----
        # Nama file hasil download sudah menyimpan alamat lengkap
        # (IT.2026.10.00510_01-10-2026_B.1001.MLGPAR.pdf →
        #  MLGPAR/2026/10.OKTOBER/1/) — fitur ini tinggal parse + pindah.
        tk.Label(sj_ctl_card, text="Pindah dokumen ke Folder Induk:",
                 bg=C_CARD, fg="#111827", font=(_FONT, 10, "bold"), anchor="w"
                 ).grid(row=5, column=0, sticky="ew", padx=14, pady=(10, 2))
        self.sj_doc_induk_lbl = tk.Label(sj_ctl_card, text="Folder induk : belum diset",
                                         justify="left", anchor="w", bg=C_INFO_BG, fg="#475569",
                                         padx=12, pady=6, font=F_BODY, wraplength=430)
        self.sj_doc_induk_lbl.grid(row=6, column=0, sticky="ew", padx=14, pady=(0, 2))
        self.sj_doc_src_lbl = tk.Label(sj_ctl_card, text="Folder sumber: belum diset",
                                       justify="left", anchor="w", bg=C_INFO_BG, fg="#475569",
                                       padx=12, pady=6, font=F_BODY, wraplength=430)
        self.sj_doc_src_lbl.grid(row=7, column=0, sticky="ew", padx=14, pady=(0, 6))
        sj_move_btns = tk.Frame(sj_ctl_card, bg=C_CARD)
        sj_move_btns.grid(row=8, column=0, sticky="ew", padx=14, pady=(0, 6))
        ttk.Button(sj_move_btns, text="Simpan Alamat Induk",
                   command=self._sj_pick_induk).pack(side="left", padx=(0, 6))
        ttk.Button(sj_move_btns, text="Pilih Folder Sumber",
                   command=self._sj_pick_docsrc).pack(side="left", padx=(0, 6))
        self.sj_move_btn = ttk.Button(sj_move_btns, text="Pindahkan ke Folder Induk",
                                      style="Success.TButton",
                                      command=self._start_sj_move)
        self.sj_move_btn.pack(side="left")

        sj_prog = tk.Frame(sj_ctl_card, bg=C_CARD)
        sj_prog.grid(row=9, column=0, sticky="ew", padx=14, pady=(0, 4))
        sj_prog.columnconfigure(0, weight=1)
        self.sj_progress = ttk.Progressbar(sj_prog, mode="determinate")
        self.sj_progress.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.sj_counter_lbl = tk.Label(sj_prog, text="0 / 0", bg=C_CARD, fg="#475569", font=F_BODY)
        self.sj_counter_lbl.grid(row=0, column=1)

        self.sj_status_lbl = tk.Label(sj_ctl_card, text="Siap.", justify="left", anchor="w",
                                      bg=C_INFO_BG, fg="#334155", padx=12, pady=8, font=F_BODY)
        self.sj_status_lbl.grid(row=10, column=0, sticky="ew", padx=14, pady=(0, 10))

        # ---- Card 4: Kode Gagal ----
        # Built manually (NOT via _card() helper) so we can keep a reference to
        # the title Label and update its text with the failed-count later
        # (e.g. '4. Kode Gagal (2)').
        sj_fail_card = ttk.Frame(sjview, style="Card.TFrame", padding=0)
        sj_fail_card.grid(row=1, column=0, columnspan=2, sticky="ew", padx=0, pady=(8, 0))
        sj_fail_card.columnconfigure(0, weight=1)
        self.sj_fail_title_lbl = tk.Label(sj_fail_card, text="4. Kode Gagal (0)",
                                         bg=C_CARD, fg="#111827",
                                         font=F_CARD, anchor="w")
        self.sj_fail_title_lbl.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))
        # Text widget (read-only, height 3) — shows failed kodes comma-separated.
        # Red text on light bg when failures, gray placeholder when none.
        sj_fail_wrap = tk.Frame(sj_fail_card, bg=C_INFO_BG)
        sj_fail_wrap.grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 4))
        sj_fail_wrap.columnconfigure(0, weight=1)
        self.sj_failed_text = tk.Text(sj_fail_wrap, height=3, bg=C_INFO_BG, fg="#94a3b8",
                                     font=F_LOG, wrap="word", relief="flat",
                                     state="disabled", padx=8, pady=6)
        self.sj_failed_text.grid(row=0, column=0, sticky="ew")
        # No scrollbar (compact). The text is usually short.
        # Buttons row.
        sj_fail_btns = tk.Frame(sj_fail_card, bg=C_CARD)
        sj_fail_btns.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 10))
        ttk.Button(sj_fail_btns, text="Copy",
                   command=self._sj_copy_failed).pack(side="left", padx=(0, 8))
        ttk.Button(sj_fail_btns, text="Pindahkan ke Input",
                   command=self._sj_move_failed_to_input).pack(side="left", padx=(0, 8))
        ttk.Button(sj_fail_btns, text="Bersihkan",
                   command=self._sj_clear_failed).pack(side="left")
        # Initial populate (shows placeholder 'Tidak ada kode gagal').
        self._sj_set_failed_kodes([])

        # ---- Inisialisasi indikator SJ (auto-detect script + cek chrome + load kodes) ----
        self._sj_detect_script()
        self.sj_debug_port = 9222
        self.sj_doc_induk = ""
        self.sj_doc_src = ""
        self.sj_moving = False
        self.after(300, self._sj_check_chrome)
        self._load_sj_settings()

    # ================= HELPERS =================
    def _db_tree_wheel(self, e):
        steps = _wheel_steps(e)
        if steps:
            self.db_tree.yview_scroll(steps, "units")

    def _tree_wheel(self, e):
        steps = _wheel_steps(e)
        if steps:
            self.tree.yview_scroll(steps, "units")

    def _sj_text_wheel(self, e):
        steps = _wheel_steps(e)
        if steps:
            try:
                self.sj_kodes_text.yview_scroll(steps, "units")
            except Exception:
                pass

    def _card(self, parent, title):
        outer = ttk.Frame(parent, style="Card.TFrame", padding=0)
        tk.Label(outer, text=title, bg=C_CARD, fg="#111827", font=F_CARD, anchor="w").grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))
        return outer

    def _path_row(self, parent, row, label, variable, command):
        tk.Label(parent, text=label, bg=C_CARD, fg="#64748b", font=F_BODY).grid(row=row, column=0, padx=(14, 8), pady=6, sticky="w")
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", padx=4, pady=6)
        ttk.Button(parent, text="Pilih", command=command).grid(row=row, column=2, padx=(6, 14), pady=6)

    # ================= SETTINGS =================
    def _apply_settings(self):
        st = load_settings()
        saved = (st.get("dl_branches") or "").strip()
        if saved:
            self.dl_branches_var.set(saved)

    def _save_settings(self):
        ok = save_settings({"dl_branches": self.dl_branches_var.get().strip()})
        if not ok:
            self.log("Gagal menyimpan pengaturan ke ui_settings.json.", "WARN")
        return ok

    # ================= DATABASE =================
    def _load_db(self, silent=False):
        self.db_folder = bot.get_db_folder()
        db_map, meta = bot.load_database_folder(self.db_folder)
        self.db_map = db_map
        self.db_meta = meta
        if meta.get("created"):
            self.db_info.configure(text=f"Folder : {self.db_folder}\nFolder database baru dibuat otomatis.\nLetakkan file .xlsx/.xls di dalamnya, lalu klik Muat Ulang.")
        elif meta["files"]:
            self.db_info.configure(text=f"Folder : {self.db_folder}\nFile terbaca : {', '.join(meta['files'])}\nTotal baris COA : {meta['total_rows']}")
        else:
            self.db_info.configure(text=f"Folder : {self.db_folder}\nBelum ada file Excel database.\nLetakkan file .xlsx/.xls di folder tersebut, lalu klik Muat Ulang.")
        self._rebuild_db_tree()
        self._rebuild_plan()
        if not silent:
            if meta["files"]:
                self.log(f"Database dimuat: {meta['total_rows']} baris dari {len(meta['files'])} file.", "SUCCESS")
            else:
                self.log("Folder database kosong; belum ada mapping dimuat.", "WARN")

    def _reload_db(self):
        self._load_db(silent=False)

    def _rebuild_db_tree(self):
        for i in self.db_tree.get_children():
            self.db_tree.delete(i)
        n = 0
        for key, d in self.db_map.items():
            for r in d["rows"]:
                n += 1
                self.db_tree.insert("", "end", values=(key, d.get("cabang_db") or "-", r["coa"], r["memo"]))
        self.db_summary_lbl.configure(
            text=f"Total baris mapping : {n}   |   Sumber : {len(self.db_meta.get('files', []))} file   |   Folder : {self.db_folder}")

    # ================= DETEKSI FOLDER DOWNLOAD =================
    def _detect_dl_folder(self):
        app_dir = os.path.dirname(os.path.abspath(__file__))
        parent = os.path.dirname(app_dir)
        cands = []
        for base in (parent, app_dir):
            cands.append(os.path.join(base, DL_FOLDER_NAME))  # exact-name fallback
            try:
                for name in os.listdir(base):
                    if (DL_FOLDER_NAME in name
                            and os.path.isdir(os.path.join(base, name))):
                        cands.append(os.path.join(base, name))
            except Exception:
                pass
        self.dl_folder = next((c for c in cands if os.path.isdir(c)), "")
        self.unduh_path = os.path.join(self.dl_folder, "unduh_xls_loop.py") if self.dl_folder else ""
        self.filter_path = os.path.join(self.dl_folder, "filter_pembuat_data.py") if self.dl_folder else ""

        if not self.dl_folder:
            self.dl_folder_lbl.configure(text=f"Folder '{DL_FOLDER_NAME}' tidak ditemukan di sebelah folder aplikasi.\nLetakkan folder tersebut berdampingan dengan folder Import IA, lalu klik Deteksi Ulang.")
            self.dl_start_btn.configure(state="disabled")
            self.dl_status_lbl.configure(text="Sumber belum tersedia.")
            return

        ok_unduh = os.path.isfile(self.unduh_path)
        ok_filter = os.path.isfile(self.filter_path)
        lines = [f"Folder : {self.dl_folder}",
                 f"unduh_xls_loop.py : {'ADA' if ok_unduh else 'TIDAK ADA'}",
                 f"filter_pembuat_data.py : {'ADA' if ok_filter else 'TIDAK ADA (tahap filter akan gagal)'}",
                 f"Output unduhan : {DOWNLOAD_DIR}"]
        self.dl_folder_lbl.configure(text="\n".join(lines))
        self.dl_start_btn.configure(state="normal" if ok_unduh else "disabled")
        self.dl_status_lbl.configure(text="Siap." if ok_unduh else "Script unduh tidak ditemukan.")

    def _open_download_dir(self):
        try:
            os.startfile(DOWNLOAD_DIR)
        except Exception as e:
            messagebox.showwarning(APP_TITLE, f"Tidak bisa membuka folder unduhan:\n{e}", parent=self)

    # ================= LOG DOWNLOAD =================
    def _dl_log_line(self, line):
        """Append line to DL log popup (main-thread only — direct append)."""
        self._ensure_dl_logwin().append(line)

    def _dl_clear(self):
        self._ensure_dl_logwin().clear()

    # ================= DOWNLOAD SJ GIS =================
    def _sj_detect_script(self):
        """Auto-detect download_sj_gis.py path: ../3. Download SJ GIS/ relative to this file."""
        base = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.join(base, "..", "3. Download SJ GIS", "download_sj_gis.py"),
            os.path.join(base, "3. Download SJ GIS", "download_sj_gis.py"),
            os.path.join(base, "download_sj_gis.py"),
        ]
        for c in candidates:
            c = os.path.normpath(c)
            if os.path.isfile(c):
                self.sj_script_path = c
                self.sj_script_lbl.configure(
                    text=f"Script: {os.path.basename(c)} — ✓ terdeteksi", fg="#16a34a")
                return True
        self.sj_script_path = None
        self.sj_script_lbl.configure(
            text="Script: download_sj_gis.py — ✗ tidak ditemukan", fg="#dc2626")
        return False

    def _sj_apply_debug_port(self, port, persist=True):
        """Sinkronkan port debug Chrome ke label UI, env IA_DEBUG_PORT
        (diwarisi semua subprocess), bot.DEBUG_PORT, dan ui_settings.json."""
        try:
            self.sj_debug_port = int(port)
        except Exception:
            return
        os.environ["IA_DEBUG_PORT"] = str(self.sj_debug_port)
        try:
            bot.DEBUG_PORT = self.sj_debug_port
        except Exception:
            pass
        if persist:
            try:
                data = load_settings()
                data["sj_debug_port"] = self.sj_debug_port
                save_settings(data)
            except Exception:
                pass

    def _sj_check_chrome(self):
        """Cek Chrome DevTools di port tersimpan + semua port kandidat.
        Chrome harus menjawab /json/version (bukan sekadar port terbuka)."""
        ports = []
        for p in [getattr(self, "sj_debug_port", None)] + list(DEBUG_PORT_CANDIDATES):
            if p and p not in ports:
                ports.append(p)
        for port in ports:
            ok, info = devtools_probe(port)
            if ok:
                if port != getattr(self, "sj_debug_port", None):
                    self._sj_apply_debug_port(port)
                ver = info.split("/")[-1].strip()
                self.sj_chrome_lbl.configure(
                    text=f"Chrome {port}: ✓ {ver}", fg="#16a34a")
                return True
        cur = getattr(self, "sj_debug_port", 9222)
        self.sj_chrome_lbl.configure(text=f"Chrome {cur}: ✗ belum aktif", fg="#dc2626")
        return False

    def _sj_launch_chrome(self):
        """Launch Chrome debug dengan port otomatis (9222-9225):
          1. Jika DevTools sudah aktif, tidak relaunch (session login aman).
          2. Tutup dulu instance Chrome debug lama tanpa port.
          3. Pilih port bebas pertama.
          4. Launch + tunggu /json/version maks 30 detik."""
        # 1) Sudah hidup di port mana pun? Jangan relaunch (session login aman).
        if self._sj_check_chrome():
            self._sj_log_line(f"[OK] Chrome debug sudah aktif di port {self.sj_debug_port} — tidak diluncurkan ulang.")
            self.sj_status_lbl.configure(text=f"Chrome {self.sj_debug_port} siap. Klik Mulai Download.")
            return
        # 2) Diagnosa: proses + PID mana yang duduk di kandidat port.
        for p in DEBUG_PORT_CANDIDATES:
            owner = port_owner(p)
            if owner:
                self._sj_log_line(f"[DIAG] Port {p} dipakai proses lain: {owner[1]} (PID {owner[0]})")
        # 3) Tutup instance Chrome debug lama (profil ChromeDebugProfile /
        #    warisan ChromeDebug_Accurate). Tanpa langkah ini, launch baru
        #    diteruskan ke instance lama yang TANPA port → port tidak aktif.
        try:
            self._sj_log_line("[INFO] Menutup Chrome debug lama (instance tanpa port debug)...")
            subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Get-CimInstance Win32_Process -Filter 'Name=''chrome.exe''' | "
                 "Where-Object { $_.CommandLine -like '*ChromeDebugProfile*' -or "
                 "$_.CommandLine -like '*ChromeDebug_Accurate*' } | "
                 "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                capture_output=True, timeout=15, creationflags=_NO_WINDOW)
            time.sleep(1)
        except Exception as e:
            self._sj_log_line(f"[WARNING] Gagal menutup Chrome lama: {e}")
        # 4) Pilih port BEBAS pertama — kalau 9222 dipakai proses lain,
        #    Chrome debug otomatis pindah ke port berikutnya (9223/9224/9225).
        chosen = None
        for p in DEBUG_PORT_CANDIDATES:
            if port_owner(p) is None:
                chosen = p
                break
        if chosen is None:
            chosen = DEBUG_PORT_CANDIDATES[0]
            self._sj_log_line(f"[WARN] Semua port {DEBUG_PORT_CANDIDATES} dipakai proses lain — "
                              f"tetap coba port {chosen}.")
        elif chosen != 9222:
            self._sj_log_line(f"[INFO] Port 9222 dipakai proses lain → otomatis pakai port {chosen}.")
        # 5) Cari chrome.exe di lokasi umum (Program Files / x86 / LOCALAPPDATA / PATH).
        chrome_paths = [
            os.path.join(os.environ.get("PROGRAMFILES", "C:\\Program Files"),
                         "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(os.environ.get("PROGRAMFILES(X86)", "C:\\Program Files (x86)"),
                         "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""),
                         "Google", "Chrome", "Application", "chrome.exe"),
        ]
        chrome_path = None
        for p in chrome_paths:
            if p and os.path.isfile(p):
                chrome_path = p
                break
        if not chrome_path:
            # Fallback: cari di PATH sistem.
            try:
                import shutil
                chrome_path = shutil.which("chrome") or shutil.which("chrome.exe")
            except Exception:
                chrome_path = None
        if not chrome_path:
            messagebox.showwarning(
                APP_TITLE,
                "chrome.exe tidak ditemukan.\n"
                "Cari manual di:\n"
                "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
                parent=self)
            return
        try:
            subprocess.Popen([
                chrome_path,
                f"--remote-debugging-port={chosen}",
                "--user-data-dir=C:\\ChromeDebugProfile",
                "--no-first-run",
                "--no-default-browser-check",
                "--hide-crash-restore-bubble",
                "--disable-background-timer-throttling",        # JS timers full speed when backgrounded
                "--disable-backgrounding-occluded-windows",      # don't deprioritize occluded windows
                "--disable-renderer-backgrounding",              # keep rendering priority high
                "https://accurate.id",
            ])
            self._sj_log_line(f"[INFO] Chrome diluncurkan dengan port debug {chosen} — menunggu DevTools menjawab (maks 30s)...")
            self.sj_status_lbl.configure(text=f"Chrome launching (port {chosen})...")
            # 6) Poll /json/version di PORT TERPILIH (bukan cuma cek socket).
            def _wait_devtools():
                deadline = time.time() + 30
                last_err = ""
                while time.time() < deadline:
                    ok, info = devtools_probe(chosen)
                    if ok:
                        self._sj_apply_debug_port(chosen)  # persist + env + bot + label
                        self._sj_check_chrome()            # refresh label (tampil versi)
                        self._sj_log_line(f"[OK] Chrome {chosen} hidup — {info}. Siap download.")
                        self.sj_status_lbl.configure(text=f"Chrome {chosen} siap. Klik Mulai Download.")
                        return
                    last_err = info
                    time.sleep(1)
                # FAIL — tampilkan langkah perbaikan yang konkret.
                owner = port_owner(chosen)
                owner_msg = (f"yang duduk di port {chosen}: {owner[1]} (PID {owner[0]})"
                             if owner else "tidak ada yang listen di port itu (Chrome gagal bind / tidak jalan)")
                self._sj_log_line(
                    f"[FAIL] Chrome tidak menjawab http://127.0.0.1:{chosen}/json/version "
                    f"dalam 30 detik ({last_err}); {owner_msg}.\n"
                    f"  1. Tutup semua Chrome (Task Manager), lalu klik 'Buka Chrome Debug' lagi.\n"
                    "  2. Jika dikunci policy kantor, cek:\n"
                    "     reg query HKLM\\SOFTWARE\\Policies\\Google\\Chrome /v DevToolsRemoteDebuggingAllowed\n"
                    f"  3. Atau jalankan manual:\n"
                    f"     chrome.exe --remote-debugging-port={chosen} --user-data-dir=\"C:\\ChromeDebugProfile\"")
                self.sj_status_lbl.configure(text=f"Chrome {chosen} GAGAL — lihat log proses.")
                self.sj_chrome_lbl.configure(text=f"Chrome {chosen}: ✗ gagal", fg="#dc2626")
            threading.Thread(target=_wait_devtools, daemon=True).start()
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"Gagal meluncurkan Chrome: {e}", parent=self)

    def _sj_open_folder(self):
        """Open ~/Downloads folder."""
        try:
            if sys.platform == "win32":
                try:
                    os.startfile(DOWNLOAD_DIR)
                except Exception:
                    subprocess.Popen(["explorer", DOWNLOAD_DIR])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", DOWNLOAD_DIR])
            else:
                subprocess.Popen(["xdg-open", DOWNLOAD_DIR])
        except Exception as e:
            messagebox.showwarning(APP_TITLE, f"Tidak bisa membuka folder unduhan:\n{e}", parent=self)

    def _sj_clear(self):
        self._ensure_sj_logwin().clear()

    def _sj_log_line(self, line):
        """Append a line to the SJ log popup (thread-safe via ui_queue ->
        _drain_queue sj_log handler -> popup.append)."""
        self.ui_queue.put(("sj_log", line))

    def _sj_count_kodes(self, event=None):
        """Parse the Text widget, count valid kode patterns."""
        text = self.sj_kodes_text.get("1.0", "end").strip()
        parts = re.split(r"[,\n]+", text)
        kodes = [p.strip() for p in parts if p.strip()]
        valid = [k for k in kodes if re.match(r"IT\.\d{4}\.\d{2}\.\d+", k)]
        self.sj_count_lbl.configure(text=f"{len(valid)} kode terdeteksi")
        self.sj_kodes = valid

    # ================= PEMINDAHAN DOKUMEN → FOLDER INDUK =================
    def _sj_short_path(self, p, maxlen=46):
        """Path pendek utk label sempit: …<ekor path> (full tetap di log)."""
        if not p:
            return "belum diset"
        if len(p) <= maxlen:
            return p
        return "…" + p[-(maxlen - 1):]

    def _sj_refresh_doc_lbls(self):
        self.sj_doc_induk_lbl.configure(
            text=f"Folder induk : {self._sj_short_path(getattr(self, 'sj_doc_induk', ''))}")
        self.sj_doc_src_lbl.configure(
            text=f"Folder sumber: {self._sj_short_path(getattr(self, 'sj_doc_src', ''))}")

    def _sj_pick_induk(self):
        """Simpan ALAMAT INDUK — folder berisi folder2 resto (MLGPAR, BKSSUD, ...).
        Persist di ui_settings.json supaya run berikutnya langsung terisi."""
        d = filedialog.askdirectory(
            title="Pilih ALAMAT INDUK — folder yang berisi folder resto (MLGPAR, BKSSUD, ...)",
            parent=self)
        if not d:
            return
        self.sj_doc_induk = os.path.normpath(d)
        data = load_settings()
        data["sj_doc_induk"] = self.sj_doc_induk
        save_settings(data)
        self._sj_refresh_doc_lbls()
        self._sj_log_line(f"[INFO] Alamat induk disimpan: {self.sj_doc_induk}")

    def _sj_pick_docsrc(self):
        """Pilih FOLDER SUMBER — folder berisi file hasil download SJ."""
        d = filedialog.askdirectory(
            title="Pilih FOLDER SUMBER — folder berisi file hasil download SJ",
            parent=self)
        if not d:
            return
        self.sj_doc_src = os.path.normpath(d)
        data = load_settings()
        data["sj_doc_src"] = self.sj_doc_src
        save_settings(data)
        self._sj_refresh_doc_lbls()
        self._sj_log_line(f"[INFO] Folder sumber disimpan: {self.sj_doc_src}")

    def _start_sj_move(self):
        """Validasi → konfirmasi (hitung dulu file yang match) → thread."""
        if getattr(self, "sj_moving", False):
            return
        induk = getattr(self, "sj_doc_induk", "")
        src = getattr(self, "sj_doc_src", "")
        if not induk or not os.path.isdir(induk):
            messagebox.showwarning(APP_TITLE,
                "Alamat induk belum diset (atau foldernya sudah tidak ada).\n"
                "Klik 'Simpan Alamat Induk' dulu.", parent=self)
            return
        if not src or not os.path.isdir(src):
            messagebox.showwarning(APP_TITLE,
                "Folder sumber belum diset (atau foldernya sudah tidak ada).\n"
                "Klik 'Pilih Folder Sumber' dulu.", parent=self)
            return
        try:
            names = [n for n in os.listdir(src)
                     if os.path.isfile(os.path.join(src, n))]
        except Exception as e:
            messagebox.showerror(APP_TITLE,
                f"Tidak bisa membaca folder sumber:\n{e}", parent=self)
            return
        valid = [n for n in names if SJ_MOVE_RE.match(n)]
        if not valid:
            messagebox.showinfo(APP_TITLE,
                f"Tidak ada file dengan pola nama SJ\n"
                f"(IT.TAHUN.BULAN.NOMOR_DD-MM-YYYY_CABANG) di:\n{src}\n\n"
                f"Total {len(names)} file diperiksa.", parent=self)
            return
        if not messagebox.askyesno(APP_TITLE,
                f"{len(valid)} file SJ siap dipindah ke:\n{induk}\n\n"
                f"Folder tujuan dibuat otomatis (resto/tahun/bulan/tanggal).\n"
                f"File yang sudah ada di tujuan akan di-SKIP (tidak ditimpa).\n\nLanjutkan?",
                parent=self):
            return
        self.sj_moving = True
        self.sj_move_btn.configure(state="disabled")
        self._ensure_sj_logwin()
        self._sj_log_line(f"──── Pindah ke Folder Induk: {len(valid)} file ────")
        threading.Thread(target=self._sj_move_worker, args=(src, induk),
                         daemon=True).start()

    def _sj_move_worker(self, src, induk):
        """Pindahkan file di thread; UI update via ui_queue ('sj_move_done').
        Tidak menyentuh widget dari thread."""
        started_at = datetime.now()
        res = sj_move_documents(src, induk, self._sj_log_line)
        # RIWAYAT SECTION — tabel NO | STATUS | FILENAME | PATH TUJUAN
        # supaya user bisa trace 1-per-1 di log UI.
        self._sj_log_line("──── RIWAYAT PEMINDAHAN ────")
        if not res["trace"]:
            self._sj_log_line("(tidak ada file diproses)")
        for i, (fn, status, tgt, note) in enumerate(res["trace"], 1):
            if tgt:
                self._sj_log_line(f"{i:>3} | {status:<11} | {fn} | {tgt} | {note}")
            else:
                self._sj_log_line(f"{i:>3} | {status:<11} | {fn} | (tidak ada) | {note}")
        # Ringkasan kategori dengan daftar nama — bukan cuma hitungan.
        summary = (f"Ringkasan: {len(res['moved'])} dipindah, "
                   f"{len(res['skipped_exist'])} skip (sudah ada), "
                   f"{len(res['skipped_name'])} skip (nama tidak match), "
                   f"{len(res['failed'])} gagal, "
                   f"{len(res['failed_verify'])} gagal-verify (silent error!)")
        self._sj_log_line("──── " + summary + " ────")
        if res["failed"]:
            self._sj_log_line("[PERHATIAN] File gagal (move exception): "
                             + ", ".join(res["failed"]))
        if res["failed_verify"]:
            self._sj_log_line("[PERHATIAN] File FAIL-VERIFY (silent error — "
                             "move klaim sukses tapi state inkonsisten): "
                             + ", ".join(res["failed_verify"]))
        # HISTORY FILE — tulis trace ke disk supaya bisa dibuka ulang.
        hist_path = sj_write_history_file(res, src, induk, started_at,
                                          SJ_HISTORY_DIR)
        if hist_path:
            self._sj_log_line(f"[INFO] Riwayat lengkap ditulis ke file: {hist_path}")
        else:
            self._sj_log_line("[WARNING] Gagal menulis file riwayat ke disk.")
        self.ui_queue.put(("sj_move_done", summary))

    # ================= KODE GAGAL CARD =================
    def _sj_set_failed_kodes(self, kodes_list):
        """Populate the 'Kode Gagal' card with failed kodes.

        Called from _drain_queue (tag 'sj_failed') after _sj_worker parses the
        'SJ_RESULT_FAIL: <kodes>' marker line emitted by download_sj_gis.py
        v8.13. Also called directly from _start_sj_download (with []) to clear
        the card before a new run, and from _sj_clear_failed.
        """
        self.sj_failed_kodes = list(kodes_list)
        # Update title with count.
        self.sj_fail_title_lbl.configure(text=f"4. Kode Gagal ({len(self.sj_failed_kodes)})")
        # Update text widget.
        self.sj_failed_text.configure(state="normal")
        self.sj_failed_text.delete("1.0", "end")
        if self.sj_failed_kodes:
            self.sj_failed_text.insert("1.0", ", ".join(self.sj_failed_kodes))
            self.sj_failed_text.configure(fg="#dc2626")  # red
        else:
            # Gray placeholder — indicate no failures.
            self.sj_failed_text.insert("1.0", "Tidak ada kode gagal \u2713")
            self.sj_failed_text.configure(fg="#94a3b8")  # slate-400
        self.sj_failed_text.configure(state="disabled")

    def _sj_copy_failed(self):
        """Copy failed kodes (comma-separated) to system clipboard."""
        if not self.sj_failed_kodes:
            messagebox.showinfo(APP_TITLE, "Tidak ada kode gagal untuk di-copy.",
                                parent=self)
            return
        text = ", ".join(self.sj_failed_kodes)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()  # ensure clipboard is set on X11
        self._sj_log_line(
            f"[INFO] {len(self.sj_failed_kodes)} kode gagal disalin ke clipboard.")
        messagebox.showinfo(
            APP_TITLE,
            f"{len(self.sj_failed_kodes)} kode gagal disalin ke clipboard:\n"
            f"{text[:200]}",
            parent=self)

    def _sj_move_failed_to_input(self):
        """Move failed kodes into the Input Kode SJ text box (replace content).

        Enables quick retry: user clicks 'Pindahkan ke Input' then 'Mulai
        Download' again. Only the failed subset is re-run.
        """
        if not self.sj_failed_kodes:
            messagebox.showinfo(APP_TITLE, "Tidak ada kode gagal untuk di-retry.",
                                parent=self)
            return
        text = ", ".join(self.sj_failed_kodes)
        self.sj_kodes_text.delete("1.0", "end")
        self.sj_kodes_text.insert("1.0", text)
        self._sj_count_kodes()  # update count + re-parse self.sj_kodes
        self._sj_log_line(
            f"[INFO] {len(self.sj_failed_kodes)} kode gagal dipindahkan ke input. "
            "Klik 'Mulai Download' untuk retry.")
        messagebox.showinfo(
            APP_TITLE,
            f"{len(self.sj_failed_kodes)} kode gagal dipindahkan ke input.\n"
            "Klik 'Mulai Download' untuk retry.",
            parent=self)

    def _sj_clear_failed(self):
        """Clear the failed-kodes list + reset the card to placeholder."""
        self._sj_set_failed_kodes([])
        self._sj_log_line("[INFO] List kode gagal dibersihkan.")

    def _start_sj_download(self):
        if self.sj_running:
            return
        if not self._sj_detect_script():
            messagebox.showwarning(
                APP_TITLE,
                "download_sj_gis.py tidak ditemukan.\n"
                "Pastikan file ada di folder '3. Download SJ GIS' "
                "berdampingan dengan folder '2. Import IA'.",
                parent=self)
            return
        self._sj_count_kodes()  # parse latest
        if not self.sj_kodes:
            messagebox.showwarning(
                APP_TITLE,
                "Masukkan minimal 1 kode SJ (format: IT.2026.09.19805).\n"
                "Pisahkan multi-kode dengan koma atau baris baru.",
                parent=self)
            return
        if not self._sj_check_chrome():
            p = getattr(self, "sj_debug_port", 9222)
            messagebox.showwarning(
                APP_TITLE,
                f"Chrome debug belum aktif (port {p} tidak merespon DevTools).\n\n"
                "Klik 'Buka Chrome Debug' terlebih dahulu, login ke Accurate,\n"
                "lalu coba lagi.\n\n"
                "Atau jalankan manual:\n"
                f"  chrome.exe --remote-debugging-port={p} "
                "--user-data-dir=\"C:\\ChromeDebugProfile\"",
                parent=self)
            return
        # save kodes to settings
        self._save_sj_settings()
        self.sj_running = True
        self.sj_stop.clear()
        self.sj_start_btn.configure(state="disabled")
        self.sj_stop_btn.configure(state="normal")
        self.sj_progress["value"] = 0
        self.sj_progress["maximum"] = max(len(self.sj_kodes), 1)
        self.sj_counter_lbl.configure(text=f"0 / {len(self.sj_kodes)}")
        self.sj_status_lbl.configure(text=f"Berjalan — {len(self.sj_kodes)} kode")
        self._sj_set_failed_kodes([])
        self._ensure_sj_logwin().clear()
        self._ensure_sj_logwin().show()
        self._sj_log_line(f"===== Mulai Download SJ GIS: {len(self.sj_kodes)} kode =====")
        for k in self.sj_kodes:
            self._sj_log_line(f"  - {k}")
        threading.Thread(target=self._sj_worker, daemon=True).start()

    def _stop_sj_download(self):
        if not self.sj_running:
            return
        self.sj_stop.set()
        self.sj_stop_btn.configure(state="disabled")
        self.sj_status_lbl.configure(text="Menghentikan...")
        proc = self.sj_proc

        def _graceful():
            try:
                if proc is not None and proc.poll() is None:
                    proc.terminate()
            except Exception:
                pass
        threading.Thread(target=_graceful, daemon=True).start()

    def _sj_worker(self):
        """Run download_sj_gis.py as subprocess, read stdout, push to ui_queue."""
        kodes_str = ", ".join(self.sj_kodes)
        env = {**os.environ,
               "SJ_GIS_KODES": kodes_str,
               "IA_UI_MODE": "1",
               "IA_DEBUG_PORT": str(getattr(self, "sj_debug_port", 9222)),
               "PYTHONIOENCODING": "utf-8"}
        try:
            proc = subprocess.Popen(
                [sys.executable, self.sj_script_path],
                cwd=os.path.dirname(self.sj_script_path),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                env=env, creationflags=_NO_WINDOW,
            )
        except Exception as e:
            self.ui_queue.put(("sj_log", f"[ERROR] Gagal menjalankan: {e}"))
            self.ui_queue.put(("sj_done", (0, len(self.sj_kodes))))
            return
        self.sj_proc = proc
        total = len(self.sj_kodes)
        for line in proc.stdout:
            line = line.rstrip("\r\n")
            if not line:
                continue
            self.ui_queue.put(("sj_log", line))
            # parse progress: [X/Y] pattern (dari output "  [i/total] kode")
            m = re.search(r"\[(\d+)/(\d+)\]", line)
            if m:
                cur = int(m.group(1))
                tot = int(m.group(2))
                self.ui_queue.put(("sj_progress", (cur, tot)))
            if line.startswith("SJ_RESULT_FAIL:"):
                fail_str = line[len("SJ_RESULT_FAIL:"):].strip()
                if fail_str:
                    failed = [k.strip() for k in fail_str.split(",") if k.strip()]
                else:
                    failed = []
                self.ui_queue.put(("sj_failed", failed))
            # parse [DONE] / [OK] / [FAIL] / [ERROR]
            if "[DONE]" in line or " [OK] " in line or line.strip().endswith("[OK]"):
                self.ui_queue.put(("sj_ok", line))
            elif "[FAIL]" in line or "[ERROR]" in line:
                self.ui_queue.put(("sj_fail", line))
        proc.wait()
        self.ui_queue.put(("sj_done", (None, total)))

    def _save_sj_settings(self):
        """Save last kodes + port debug ke ui_settings.json (merge)."""
        data = load_settings()
        data["sj_kodes"] = ", ".join(self.sj_kodes)
        data["sj_debug_port"] = getattr(self, "sj_debug_port", 9222)
        data["sj_doc_induk"] = getattr(self, "sj_doc_induk", "")
        data["sj_doc_src"] = getattr(self, "sj_doc_src", "")
        if not save_settings(data):
            self.log("Gagal menyimpan sj_kodes ke ui_settings.json.", "WARN")

    def _load_sj_settings(self):
        """Load kodes + port debug + path pemindahan dokumen tersimpan."""
        data = load_settings()
        try:
            self.sj_debug_port = int(data.get("sj_debug_port") or 9222)
        except Exception:
            self.sj_debug_port = 9222
        self.sj_doc_induk = (data.get("sj_doc_induk") or "").strip()
        self.sj_doc_src = (data.get("sj_doc_src") or "").strip()
        if hasattr(self, "sj_doc_induk_lbl"):
            self._sj_refresh_doc_lbls()
        kodes = (data.get("sj_kodes") or "").strip()
        if kodes:
            self.sj_kodes_text.delete("1.0", "end")
            self.sj_kodes_text.insert("1.0", kodes)
            self._sj_count_kodes()

    def _parse_branches(self):
        raw = self.dl_branches_var.get()
        return [x.strip() for x in re.split(r"[,;]", raw) if x.strip()]

    # ================= MULAI / STOP DOWNLOAD =================
    def _start_download(self):
        if self.dl_running:
            return
        if not self.unduh_path or not os.path.isfile(self.unduh_path):
            messagebox.showwarning(APP_TITLE, "Script unduh_xls_loop.py tidak ditemukan.\nKlik Deteksi Ulang setelah folder disiapkan.", parent=self)
            return
        branches = self._parse_branches()
        if not branches:
            messagebox.showwarning(APP_TITLE, "Isi dahulu Nama Cabang / Pembuat Data\n(pisahkan dengan koma bila lebih dari satu).", parent=self)
            return
        self.dl_branches = ", ".join(branches)
        self._save_settings()

        stages = []
        if not self.dl_skip_filter_var.get():
            if not self.filter_path or not os.path.isfile(self.filter_path):
                messagebox.showerror(
                    APP_TITLE,
                    "filter_pembuat_data.py tidak ditemukan di:\n" + (self.dl_folder or "-") +
                    "\n\nSimpan file filter tersebut ke folder Download Draft IA,\n"
                    "atau centang 'Lewati tahap filter' bila list sudah difilter manual.",
                    parent=self)
                return
            stages.append((self.filter_path, "[FILTER]"))
        stages.append((self.unduh_path, "[UNDUH]"))

        self.dl_running = True
        self.dl_stop.clear()
        self.dl_start_btn.configure(state="disabled")
        self.dl_skip_cb.configure(state="disabled")
        self.dl_stop_btn.configure(state="normal")
        self.dl_progress["value"] = 0
        self.dl_counter_lbl.configure(text="0 / 0")
        urutan = " -> ".join(s[1] for s in stages)
        self.dl_status_lbl.configure(text=f"Berjalan ({urutan}) — cabang: {self.dl_branches}")
        self._ensure_dl_logwin().clear()
        self._ensure_dl_logwin().show()
        self._dl_log_line(f"===== Pipeline: {urutan} | Cabang: {self.dl_branches} =====")
        threading.Thread(target=self._dl_worker, args=(stages,), daemon=True).start()

    def _stop_download(self):
        if not self.dl_running:
            return
        self.dl_stop.set()
        self.dl_stop_btn.configure(state="disabled")
        self.dl_status_lbl.configure(text="Menghentikan...")
        proc = self.dl_proc

        def _graceful():
            try:
                if proc is not None and proc.poll() is None:
                    try:
                        proc.stdin.write("\n")
                        proc.stdin.flush()
                    except Exception:
                        pass
                    try:
                        proc.wait(timeout=4)
                    except Exception:
                        if proc.poll() is None:
                            proc.terminate()
            except Exception:
                pass
        threading.Thread(target=_graceful, daemon=True).start()

    def _dl_worker(self, stages):
        final_success = final_fail = None
        overall_ok = True
        unduh_code = None
        env = {**os.environ, "IA_UI_MODE": "1", "IA_FILTER_BRANCHES": self.dl_branches, "PYTHONIOENCODING": "utf-8"}
        for path, prefix in stages:
            self.ui_queue.put(("dl_log", f"{prefix} Menjalankan: {os.path.basename(path)}"))
            try:
                proc = subprocess.Popen(
                    [sys.executable, path],
                    cwd=os.path.dirname(path),
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", bufsize=1,
                    env=env, creationflags=_NO_WINDOW,
                )
            except Exception as e:
                self.ui_queue.put(("dl_error", f"Gagal menjalankan {os.path.basename(path)}: {e}"))
                return
            self.dl_proc = proc
            succ = fail = 0
            for line in proc.stdout:
                line = line.rstrip("\n")
                if not line.strip():
                    continue
                self.ui_queue.put(("dl_log", f"{prefix} {line}"))
                m = re.search(r"SIKLUS (\d+)/(\d+)", line)
                if m:
                    self.ui_queue.put(("dl_progress", int(m.group(1)), int(m.group(2))))
                if "SIKLUS SELESAI" in line:
                    succ += 1
                    self.ui_queue.put(("dl_count", succ, fail))
                if re.search(r"\[ERROR\]\s+(E_[A-Z_]+|FATAL-LOOP)\s*:", line):
                    fail += 1
                    self.ui_queue.put(("dl_count", succ, fail))
                ms = re.search(r"Berhasil diunduh\s*:\s*(\d+)", line)
                if ms:
                    final_success = int(ms.group(1))
                mf = re.search(r"^\s*Gagal\s*:\s*(\d+)", line)
                if mf:
                    final_fail = int(mf.group(1))
                if "Tekan Enter untuk keluar" in line:
                    try:
                        proc.stdin.write("\n")
                        proc.stdin.flush()
                    except Exception:
                        pass
            code = proc.wait()
            self.dl_proc = None
            if prefix == "[FILTER]" and code != 0:
                self.ui_queue.put(("dl_error", f"Tahap filter berhenti dengan kode {code}. Pipeline dihentikan."))
                return
            if prefix == "[UNDUH]":
                unduh_code = code
                if code != 0:
                    overall_ok = False
            if self.dl_stop.is_set():
                self.ui_queue.put(("dl_log", f"{prefix} Dihentikan oleh pengguna."))
                overall_ok = False
                break
        if final_success is not None:
            succ = final_success
        if final_fail is not None:
            fail = final_fail
        done_code = unduh_code if unduh_code is not None else (0 if overall_ok else 1)
        self.ui_queue.put(("dl_done", done_code, succ, fail))

    # ================= LAIN-LAIN =================
    def set_today(self):
        t = date.today()
        self.date_day.set(f"{t.day:02d}")
        self.date_month.set(f"{t.month:02d}")
        self.date_year.set(str(t.year))

    def get_date_str(self):
        try:
            d, m, y = int(self.date_day.get()), int(self.date_month.get()), int(self.date_year.get())
            return date(y, m, d).strftime("%d/%m/%Y")
        except (ValueError, tk.TclError):
            raise ValueError("Tanggal tidak valid.")

    def _ensure_logwin(self):
        if self.logwin is None or not self.logwin.winfo_exists():
            self.logwin = ProcessLogWindow(self)
            for line, kind in self.log_buffer:
                self.logwin.append(line, kind)
        return self.logwin

    def _show_logwin(self):
        self._ensure_logwin().show()

    # Popup log windows (DL, SJ) — lazy-init, reusable.
    def _ensure_dl_logwin(self):
        if self.dl_logwin is None or not self.dl_logwin.winfo_exists():
            self.dl_logwin = SimpleLogPopup(self, "Log Download Draft IA")
        return self.dl_logwin

    def _ensure_sj_logwin(self):
        if self.sj_logwin is None or not self.sj_logwin.winfo_exists():
            self.sj_logwin = SimpleLogPopup(self, "Log Download SJ GIS")
        return self.sj_logwin

    def _show_dl_logwin(self):
        self._ensure_dl_logwin().show()

    def _show_sj_logwin(self):
        self._ensure_sj_logwin().show()

    def log(self, message, kind="INFO"):
        stamp = datetime.now().strftime("%H:%M:%S")
        prefix = {"SUCCESS": "[OK]", "ERROR": "[GAGAL]", "WARN": "[PERHATIAN]", "FILE": "[FILE]"}.get(kind, "[INFO]")
        line = f"{stamp} {prefix} {message}\n"
        self.log_buffer.append((line, kind))
        if len(self.log_buffer) > 3000:
            del self.log_buffer[:1000]
        if self.logwin is not None and self.logwin.winfo_exists():
            self.logwin.append(line, kind)
            if kind == "FILE":
                self.logwin.set_file(message.strip("─ ").strip())
                self.logwin.set_step("Memproses file...")
            else:
                color = {"SUCCESS": "#4ade80", "ERROR": "#f87171", "WARN": "#fbbf24"}.get(kind, "#e2e8f0")
                self.logwin.set_step(message, color)

    def _queue_log(self, message, kind="INFO"):
        self.ui_queue.put(("log", message, kind))

    def pick_folder(self):
        path = filedialog.askdirectory(title="Pilih Folder Induk")
        if not path:
            return
        self.root_folder = path
        self.folder_var.set(path)
        self.refresh_files()

    def refresh_files(self):
        if not self.root_folder:
            self.folder_summary.configure(text="Belum ada folder dipilih.")
            self._rebuild_plan()
            return
        folders, total_files = bot.collect_excel_files(self.root_folder)
        self.folders = folders
        self.files = [p for f in folders for p in f["files"]]
        self.log(f"Scan folder: {len(folders)} folder, {total_files} file.")
        self._rebuild_plan()

    def _rebuild_plan(self):
        # Parse user's skip keywords (comma-separated, uppercased)
        raw_kw = self.skip_keywords_var.get().strip()
        skip_kw = tuple(s.strip().upper() for s in raw_kw.split(",") if s.strip()) if raw_kw else ()
        self.plan = bot.build_file_plan(self.db_map, self.files, skip_keywords=skip_kw)
        # Apply manual mappings (global overrides — keyword → COA + keterangan template)
        for p in self.plan:
            kw = (p.get("keyword") or "").upper()
            if kw in self.manual_mappings:
                m = self.manual_mappings[kw]
                p["coa"] = m["coa"]
                branch = p.get("branch") or ""
                p["memo"] = m["memo_template"].replace("{BRANCH}", branch)
                p["status"] = "OK"
                p["reason"] = "MANUAL"
        for item in self.tree.get_children():
            self.tree.delete(item)
        counts = {}
        no = 1
        for p in self.plan:
            counts[p["status"]] = counts.get(p["status"], 0) + 1
            ket_display = (p["memo"] or "-")[:70] if p["status"] == "OK" else p["reason"]
            status_display = "OK (MANUAL)" if p.get("reason") == "MANUAL" else p["status"]
            self.tree.insert("", "end", tags=(p["status"],), values=(
                no, p["folder"], p["filename"], p["branch"] or "-",
                p["coa"] or "-", ket_display, status_display))
            no += 1
        ok = counts.get("OK", 0)
        skip = counts.get("DILEWATI", 0)
        bad = counts.get("TIDAK COCOK", 0)
        wait = counts.get("MENUNGGU DB", 0)

        if not self.plan:
            self.match_lbl.configure(text="Belum ada data.", fg="#475569")
        else:
            txt = f"Cocok: {ok}   |   Dilewati: {skip}   |   Tidak Cocok: {bad}"
            if wait:
                txt += f"   |   Menunggu DB: {wait}"
            self.match_lbl.configure(text=txt,
                                     fg="#15803d" if (ok and not bad) else ("#dc2626" if bad else "#b45309"))

        self.folder_summary.configure(
            text=f"Folder : {len(self.folders)}\n"
                 f"File      : {len(self.files)}\n"
                 f"Siap     : {ok}\n"
                 f"Dilewati : {skip}\n"
                 f"Tidak cocok : {bad}")

    def _load_manual_mappings(self):
        """Load manual mappings from manual_mapping.json (persists across re-scans)."""
        try:
            import json
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual_mapping.json")
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    self.manual_mappings = json.load(f)
        except Exception:
            self.manual_mappings = {}

    def _save_manual_mappings(self):
        """Save manual mappings to manual_mapping.json."""
        try:
            import json
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual_mapping.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.manual_mappings, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _show_tree_ctx_menu(self, event):
        """Show right-click context menu on the preview tree."""
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            self.tree_ctx_menu.tk_popup(event.x_root, event.y_root)

    def _set_manual_coa_ket(self):
        """Dialog to manually set COA + Keterangan for a file (override database match).
        Option to apply globally (all files with same keyword + branch auto-substitute)."""
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        if not values:
            return
        no = int(values[0])
        if no < 1 or no > len(self.plan):
            return
        plan_item = self.plan[no - 1]
        filename = plan_item["filename"]
        keyword = plan_item.get("keyword") or ""
        branch = plan_item.get("branch") or ""

        # Dialog
        dlg = tk.Toplevel(self)
        dlg.title("Set COA & Keterangan Manual")
        dlg.geometry("600x280")
        dlg.transient(self)
        dlg.grab_set()
        dlg.resizable(True, False)

        tk.Label(dlg, text=f"File: {filename}", font=(_FONT, 10, "bold"),
                 fg="#334155").grid(row=0, column=0, columnspan=2, padx=14, pady=(14, 6), sticky="w")

        tk.Label(dlg, text="COA:").grid(row=1, column=0, padx=(14, 6), pady=6, sticky="e")
        coa_entry = ttk.Entry(dlg, width=35)
        coa_entry.grid(row=1, column=1, padx=6, pady=6, sticky="ew")
        coa_entry.insert(0, plan_item.get("coa") or "")
        coa_entry.focus_set()

        tk.Label(dlg, text="Keterangan:").grid(row=2, column=0, padx=(14, 6), pady=6, sticky="e")
        ket_entry = ttk.Entry(dlg, width=50)
        ket_entry.grid(row=2, column=1, padx=6, pady=6, sticky="ew")
        ket_entry.insert(0, plan_item.get("memo") or "")

        # Checkbox: apply to ALL files with same keyword (global + persist)
        apply_global = tk.BooleanVar(value=bool(keyword))
        cb_frame = tk.Frame(dlg)
        cb_frame.grid(row=3, column=0, columnspan=2, padx=14, pady=(4, 2), sticky="w")
        cb = ttk.Checkbutton(cb_frame, text=f"Apply to ALL files dengan keyword '{keyword}'",
                             variable=apply_global)
        cb.pack(side="left")
        tk.Label(cb_frame, text="(branch auto-substitute, tersimpan permanen)", fg="#94a3b8",
                 font=(_FONT, 8)).pack(side="left", padx=(6, 0))

        tk.Label(dlg, text="Catatan: kalau dicentang → tersimpan di manual_mapping.json (tidak hilang saat re-scan).",
                 fg="#94a3b8", font=(_FONT, 8)).grid(row=4, column=0, columnspan=2, padx=14, pady=(2, 6), sticky="w")

        dlg.columnconfigure(1, weight=1)

        def on_ok():
            coa = coa_entry.get().strip()
            ket = ket_entry.get().strip()
            if not coa or not ket:
                messagebox.showwarning("Set Manual", "COA dan Keterangan harus diisi.", parent=dlg)
                return
            if apply_global.get() and keyword:
                # Global: create memo_template — use regex to find ANY
                # 6-uppercase-letter word (resto code) in the keterangan and
                # replace with {BRANCH}. Pattern: (?<![A-Z])[A-Z]{6}(?![A-Z])
                # — 6 consecutive A-Z, NOT preceded/followed by A-Z.
                # \b doesn't work (underscore _ is a \w char, so _BDGUKU_ has
                # no word boundary). Lookbehind/lookahead avoids this.
                # All resto codes are 6 caps (PWKTAM, SBRTUP, BDGUKU, etc).
                # Non-matches: SEPTEMBER(9), DEVIASI(7), ADJUSTMENT(10), STOCK(5)
                import re as _re
                memo_template = _re.sub(r'(?<![A-Z])[A-Z]{6}(?![A-Z])', '{BRANCH}', ket)
                # If no 6-letter code found, use keterangan as-is (no {BRANCH})
                # Store in manual_mappings
                self.manual_mappings[keyword.upper()] = {
                    "coa": coa,
                    "memo_template": memo_template
                }
                self._save_manual_mappings()
                # Rebuild plan (applies the mapping to ALL files with that keyword)
                self._rebuild_plan()
                has_branch = "{BRANCH}" in memo_template
                self.log(f"Global manual override: keyword='{keyword}' → COA={coa}, template={memo_template[:60]}" +
                         (" (branch auto-substitute)" if has_branch else " (no branch pattern found)"), "INFO")
            else:
                # Per-file only
                plan_item["coa"] = coa
                plan_item["memo"] = ket
                plan_item["status"] = "OK"
                plan_item["reason"] = "MANUAL"
                self.tree.item(sel[0], tags=("OK",), values=(
                    no, plan_item["folder"], plan_item["filename"],
                    plan_item["branch"] or "-",
                    coa, ket[:70], "OK (MANUAL)"))
                self._update_match_label()
                self.log(f"Manual override: {filename} → COA={coa}, Ket={ket[:50]}", "INFO")
            dlg.destroy()

        def on_cancel():
            dlg.destroy()

        btn_row = tk.Frame(dlg)
        btn_row.grid(row=5, column=0, columnspan=2, pady=(6, 14))
        ttk.Button(btn_row, text="OK", command=on_ok).pack(side="left", padx=5)
        ttk.Button(btn_row, text="Batal", command=on_cancel).pack(side="left", padx=5)
        dlg.bind("<Return>", lambda e: on_ok())
        dlg.bind("<Escape>", lambda e: on_cancel())

    def _update_match_label(self):
        """Re-count plan statuses + update the match label (without rebuilding plan)."""
        counts = {}
        for p in self.plan:
            counts[p["status"]] = counts.get(p["status"], 0) + 1
        ok = counts.get("OK", 0)
        skip = counts.get("DILEWATI", 0)
        bad = counts.get("TIDAK COCOK", 0)
        wait = counts.get("MENUNGGU DB", 0)
        if not self.plan:
            self.match_lbl.configure(text="Belum ada data.", fg="#475569")
        else:
            txt = f"Cocok: {ok}   |   Dilewati: {skip}   |   Tidak Cocok: {bad}"
            if wait:
                txt += f"   |   Menunggu DB: {wait}"
            self.match_lbl.configure(text=txt,
                                     fg="#15803d" if (ok and not bad) else ("#dc2626" if bad else "#b45309"))
        self.folder_summary.configure(
            text=f"Folder : {len(self.folders)}\n"
                 f"File      : {len(self.files)}\n"
                 f"Siap     : {ok}\n"
                 f"Dilewati : {skip}\n"
                 f"Tidak cocok : {bad}")

    def _refresh_summary_loop(self):
        try:
            if bot.is_port_open(bot.DEBUG_PORT):
                self.chrome_lbl.configure(text="● Chrome : TERHUBUNG", fg="#16a34a")
            else:
                self.chrome_lbl.configure(text="● Chrome : BELUM TERHUBUNG", fg="#dc2626")
            lines = []
            lines.append(f"Database : {self.db_meta.get('total_rows', 0)} baris COA" if self.db_map else "Database : belum dimuat")
            try:
                lines.append(f"Tanggal  : {self.get_date_str()}")
            except Exception:
                lines.append("Tanggal  : -")
            ok = sum(1 for p in self.plan if p["status"] == "OK")
            lines.append(f"Siap        : {ok} file")
            self.summary_lbl.configure(text="\n".join(lines))
        except Exception:
            pass
        self.after(2000, self._refresh_summary_loop)

    def _drain_queue(self):
        try:
            while True:
                item = self.ui_queue.get_nowait()
                a = item[0]
                if a == "log":
                    self.log(item[1], item[2])
                elif a == "progress":
                    if self.logwin is not None and self.logwin.winfo_exists():
                        self.logwin.set_progress(item[1], item[2])
                elif a == "done":
                    success, fail, skipped = item[1], item[2], item[3]
                    self.running = False
                    for b in self.start_buttons:
                        b.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
                    if self.logwin is not None and self.logwin.winfo_exists():
                        self.logwin.finish(success, fail, skipped)
                    messagebox.showinfo(APP_TITLE, f"Otomasi selesai.\n\nBerhasil : {success}\nGagal    : {fail}\nDilewati : {skipped}", parent=self)
                elif a == "error":
                    self.running = False
                    for b in self.start_buttons:
                        b.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
                    if self.logwin is not None and self.logwin.winfo_exists():
                        self.logwin.set_step("TERJADI ERROR — lihat detail di log", "#f87171")
                    messagebox.showerror(APP_TITLE, item[1], parent=self)
                elif a == "dl_log":
                    self._ensure_dl_logwin().append(item[1])
                elif a == "dl_progress":
                    self.dl_progress["maximum"] = max(item[2], 1)
                    self.dl_progress["value"] = item[1]
                    self.dl_counter_lbl.configure(text=f"{item[1]} / {item[2]}")
                elif a == "dl_count":
                    self.dl_counter_lbl.configure(text=f"{item[1]} / ?  (OK {item[1]}, GAGAL {item[2]})")
                elif a == "dl_done":
                    code, succ, fail = item[1], item[2], item[3]
                    self.dl_running = False
                    self.dl_start_btn.configure(state="normal")
                    self.dl_stop_btn.configure(state="disabled")
                    self.dl_skip_cb.configure(state="normal")
                    self._detect_dl_folder_state_only()
                    self.dl_status_lbl.configure(text=f"Selesai (kode {code}) — OK {succ}, GAGAL {fail}. Lihat log popup utk detail.")
                    self._ensure_dl_logwin().append(f"===== SELESAI (kode {code}) — OK {succ}, GAGAL {fail} =====")
                elif a == "dl_error":
                    self.dl_running = False
                    self.dl_start_btn.configure(state="normal")
                    self.dl_stop_btn.configure(state="disabled")
                    self.dl_skip_cb.configure(state="normal")
                    self._detect_dl_folder_state_only()
                    self.dl_status_lbl.configure(text="Gagal. Lihat log popup.")
                    self._ensure_dl_logwin().append(f"!!!!! {item[1]}")
                # ---- Download SJ GIS ----
                elif a == "sj_log":
                    self._ensure_sj_logwin().append(item[1])
                elif a == "sj_move_done":
                    self.sj_moving = False
                    self.sj_move_btn.configure(state="normal")
                    self.sj_status_lbl.configure(text=item[1])
                elif a == "sj_progress":
                    cur, tot = item[1]
                    self.sj_progress["maximum"] = max(tot, 1)
                    self.sj_progress["value"] = cur
                    self.sj_counter_lbl.configure(text=f"{cur} / {tot}")
                elif a == "sj_ok":
                    # optional: bisa color-code baris log hijau; dikosongkan utk sekarang
                    pass
                elif a == "sj_fail":
                    # optional: bisa color-code baris log merah; dikosongkan utk sekarang
                    pass
                elif a == "sj_failed":
                    failed_list = item[1]
                    self._sj_set_failed_kodes(failed_list)
                elif a == "sj_done":
                    _, total = item[1]
                    self.sj_running = False
                    self.sj_start_btn.configure(state="normal")
                    self.sj_stop_btn.configure(state="disabled")
                    self.sj_progress["value"] = total if total else 0
                    self.sj_status_lbl.configure(text="Selesai — lihat log popup untuk detail")
                    self._ensure_sj_logwin().append("===== Selesai =====")
        except queue.Empty:
            pass
        self.after(100, self._drain_queue)

    def _detect_dl_folder_state_only(self):
        ok_unduh = bool(self.unduh_path) and os.path.isfile(self.unduh_path)
        self.dl_start_btn.configure(state="normal" if ok_unduh else "disabled")

    def _on_close(self):
        try:
            self._save_settings()
        except Exception:
            pass
        try:
            self._save_sj_settings()
        except Exception:
            pass
        self.stop_requested.set()
        self.dl_stop.set()
        self.sj_stop.set()
        try:
            if self.dl_proc is not None and self.dl_proc.poll() is None:
                self.dl_proc.terminate()
        except Exception:
            pass
        try:
            if self.sj_proc is not None and self.sj_proc.poll() is None:
                self.sj_proc.terminate()
        except Exception:
            pass
        for win in (self.dl_logwin, self.sj_logwin):
            try:
                if win is not None and win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
        self.destroy()

    # ================= OTOMASI IMPORT =================
    def start_automation(self, mode):
        if self.running:
            return
        if not self.db_map:
            messagebox.showwarning(APP_TITLE, "Database belum dimuat.\nLetakkan file Excel di folder 'Database COA&Keterangan' lalu klik Muat Ulang.", parent=self)
            return
        if not self.root_folder or not self.files:
            messagebox.showwarning(APP_TITLE, "Pilih Folder Induk terlebih dahulu.", parent=self)
            return
        ok_items = [p for p in self.plan if p["status"] == "OK"]
        if not ok_items:
            messagebox.showwarning(APP_TITLE, "Tidak ada file berstatus Cocok di preview.", parent=self)
            return
        try:
            self.run_date = self.get_date_str()
        except ValueError as e:
            messagebox.showwarning(APP_TITLE, str(e), parent=self)
            return

        # Confirmation dialog before starting automation
        mode_label = {"DRAFT": "Simpan Draf", "APPROVE": "Approve (Simpan Final)", "IMPORT": "Import Saja"}.get(mode, mode)
        if not messagebox.askokcancel(APP_TITLE,
                f"Import pada tanggal {self.run_date}?\n\n"
                f"Mode  : {mode_label}\n"
                f"File  : {len(ok_items)} siap diproses\n\n"
                f"Klik OK untuk mulai, atau Batal untuk batal.",
                parent=self):
            self.log("Dibatalkan oleh pengguna (tidak jalan).", "WARN")
            return

        self.run_mode = mode
        self.running = True
        self.stop_requested.clear()
        for b in self.start_buttons:
            b.configure(state="disabled")
        self.stop_btn.configure(state="normal")

        win = self._ensure_logwin()
        win.clear()
        self.log_buffer.clear()
        win.set_file("Bersiap...")
        win.set_step(f"Mode: {mode} — menghubungkan ke Chrome...", "#fbbf24")
        win.set_progress(0, len(ok_items))
        win.show()

        self.log(f"Memulai otomasi. Mode: {mode}. Tanggal: {self.run_date}. File siap: {len(ok_items)}.")
        self.worker_thread = threading.Thread(target=self._run_worker, daemon=True)
        self.worker_thread.start()

    def stop_automation(self):
        if self.running:
            self.stop_requested.set()
            self.stop_btn.configure(state="disabled")
            self.log("Permintaan berhenti dikirim.", "WARN")

    def _run_worker(self):
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        driver = None
        success_count, fail_count, skipped_count, global_idx = 0, 0, 0, 0
        fail_list = []
        mode_break = False
        try:
            if not bot.is_port_open(bot.DEBUG_PORT):
                self._queue_log("Chrome belum aktif, membuka Chrome...", "WARN")
                bot.launch_chrome_silent()
                for _ in range(15):
                    time.sleep(1)
                    if bot.is_port_open(bot.DEBUG_PORT):
                        break
                if not bot.is_port_open(bot.DEBUG_PORT):
                    raise RuntimeError("Gagal membuka Chrome debugging — tidak menjawab "
                                       f"http://127.0.0.1:{bot.DEBUG_PORT}/json/version.\n"
                                       "Klik tombol 'Buka Chrome Debug' di tab Download SJ GIS, "
                                       "login ke Accurate, lalu coba lagi.\n"
                                       "Kalau tetap gagal: tutup SEMUA Chrome (Task Manager), "
                                       "lalu klik tombol itu lagi.")

            opt = Options()
            opt.add_experimental_option("debuggerAddress", f"127.0.0.1:{bot.DEBUG_PORT}")
            try:
                driver = webdriver.Chrome(options=opt)
            except Exception as e:
                raise RuntimeError("Chrome Debugging belum aktif.\nJalankan MULAI.bat (di root folder), login ke Accurate, buka Penyesuaian Persediaan.\nAtau klik 'Buka Chrome Debug' di tab Download SJ GIS.\nDetail: " + str(e))

            self._queue_log("Terhubung ke Chrome.", "SUCCESS")
            self._queue_log("Mencari tab Penyesuaian Persediaan...")
            detect = bot.smart_detect_accurate_tab(driver, total_timeout=25)
            if not detect["found"]:
                raise RuntimeError(detect["message"])
            tab = detect["tab"]
            self._queue_log(f"Tab ditemukan: {tab['title'][:50]}", "SUCCESS")
            try:
                driver.switch_to.window(tab["handle"])
                driver.switch_to.default_content()
            except Exception:
                pass

            total_files = sum(1 for p in self.plan if p["status"] == "OK")
            for p in self.plan:
                if self.stop_requested.is_set():
                    self._queue_log("Proses dihentikan pengguna.", "WARN")
                    break
                if p["status"] != "OK":
                    skipped_count += 1
                    self._queue_log(f"Dilewati ({p['status']} — {p['reason']}): {p['filename']}", "WARN")
                    continue
                global_idx += 1
                item = {"account": p["coa"], "memo": p["memo"], "branch": p["branch"]}
                ok = bot.process_single_file(driver, p["path"], global_idx, total_files, item, self.run_date, self.run_mode, self._queue_log)
                if ok:
                    success_count += 1
                else:
                    fail_count += 1
                    fail_list.append(p["filename"])
                    # Recovery: close the dirty tab + open a new blank form →
                    # prevents cascade failure + data numpuk (stacking). Without
                    # this, the next file fills the SAME dirty form (failed file's
                    # imported data still there) → potential data mixing or rejection.
                    if global_idx < total_files and not self.stop_requested.is_set():
                        bot.recover_after_failure(driver, self._queue_log)
                self.ui_queue.put(("progress", global_idx, total_files))

                if self.run_mode == bot.MODE_IMPORT:
                    remaining = total_files - global_idx
                    if remaining > 0:
                        skipped_count += remaining
                        self._queue_log(f"Mode Hanya Import: {remaining} file sisanya dilewati.", "WARN")
                    mode_break = True
                    break

            if not mode_break and not self.stop_requested.is_set():
                self._queue_log(f"Selesai. Berhasil: {success_count} | Gagal: {fail_count} | Dilewati: {skipped_count}",
                                "SUCCESS" if fail_count == 0 else "WARN")
            if fail_list:
                self._queue_log("File gagal: " + ", ".join(fail_list), "ERROR")
            self.ui_queue.put(("done", success_count, fail_count, skipped_count))
        except Exception as e:
            self._queue_log(str(e), "ERROR")
            self.ui_queue.put(("error", str(e)))
        finally:
            if driver is not None:
                try:
                    driver.switch_to.default_content()
                except Exception:
                    pass

if __name__ == "__main__":
    try:
        print(f"=== {APP_TITLE} — ui_app.py v6.0 (pasangan accurate_bot.py v4.12) ===")
    except Exception:
        pass
    app = AutoImportApp()
    app.mainloop()