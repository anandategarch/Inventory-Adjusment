"""
ui_app.py — tampilan aplikasi Import IA (v5.9, pasangan accurate_bot.py v4.12).
Tab: Otomasi | Database COA & Keterangan | Download Draft IA | Download SJ GIS | Screen Shot Power BI.

v5.9: HONEST EXIT CODE pipeline Download Draft IA. Bug: log popup menampilkan
  'SELESAI (kode 0) — OK 0, GAGAL 0' padahal unduh_xls_loop.py gagal total
  (exit 1, '0 transaksi terbaca') — exit code script TIDAK PERNAH
  dipropagasikan (dl_done selalu 0 kecuali user STOP). Fix:
  1. _dl_worker simpan exit code tahap [UNDUH] → dl_done pakai kode ASLI.
  2. Pasangan unduh_xls_loop.py v7.4 sekarang emit marker yang cocok dengan
     parser lama UI: 'SIKLUS i/n' (progress bar), 'SIKLUS SELESAI' (counter
     OK), '[ERROR] E_XXX :' (counter GAGAL), 'Berhasil diunduh : N' +
     'Gagal   : N' (rekap akhir). Dulu format script tidak pernah match
     parser → counter OK/GAGAL selalu 0/0 walau 12/12 sukses.

v5.8: TRACE PEMINDAHAN DOKUMEN — "tampilkan riwayat mereka beneran dipindah ke
  folder mana, jangan ada silent error". v5.7 cuma log path RELATIF + hitungan
  akhir; non-file (folder/symlink) di-skip DIAM-DIAM tanpa log → celah silent
  error. v5.8 menutup celah:
  1. LOG PATH ABSOLUT: setiap file log "[PINDAH] <src_file>" lalu "        →
     <target_file>" — path lengkap, bisa di-copy ke Explorer untuk verifikasi.
  2. POST-MOVE VERIFICATION: setelah shutil.move, cek (a) file tujuan ADA dan
     (b) file sumber HILANG. Kalau salah satu tidak → [FAIL-VERIFY] (silent
     error catcher — move klaim sukses tapi state inkonsisten).
  3. NO SILENT SKIP: listdir diperiksa SEMUA entri. Non-file (folder/symlink)
     dipisah dan di-log eksplisit "[INFO] Non-file/symlink di-skip" — tidak
  ada lagi entri yang hilang tanpa jejak.
  4. RECONCILIATION: total_sumber_file == dipindah + skip-ada + skip-nama +
     gagal + gagal-verify. Selisih != 0 → "[PERHATIAN] N file TIDAK TERCATAT".
  5. RIWAYAT SECTION: akhir log muncul tabel "NO | STATUS | FILENAME | PATH
     TUJUAN" untuk SEMUA file (pindah/skip/gagal) — user bisa trace 1-per-1.
  6. HISTORY FILE: trace lengkap + ringkasan ditulis ke
     <app>/move_history/sj_move_YYYYMMDD_HHMMSS.log — persist di disk, bisa
     dibuka ulang setelah app ditutup. Path di-echo ke UI log.

v5.7: FITUR BARU tab Download SJ GIS — 'Pindahkan ke Folder Induk': pindahkan
  hasil dokumen (IT.YYYY.MM.NNNNN_DD-MM-YYYY_B.xxxx.RESTO.ext) ke struktur
  [ALAMAT_INDUK]/RESTO/TAHUN/MM.BULAN/HARI/ otomatis — alamat lengkap sudah
  tersimpan di nama file, tinggal parse. Tombol terpisah: 'Simpan Alamat
  Induk' + 'Pilih Folder Sumber' + 'Pindahkan ke Folder Induk'. Folder tujuan
  dibuat otomatis (tahun/bulan kadang 'random tidak ada' → program pastikan);
  tanggal folder TANPA leading zero (1..31); konflik → SKIP (tidak ditimpa);
  nama tidak match pola → SKIP + alasan. Kedua path persist di
  ui_settings.json. Log jujur per file + ringkasan akhir.

v5.6: bump pasangan accurate_bot.py v4.12 — FIX KRITIS 'Gagal upload: module
  selenium.webdriver.support has no attribute expected_conditions' (bug proxy
  EC lazy-import v4.10/v4.11; reproduksi + bukti fix pakai Selenium asli +
  Chromium asli attach port 9222). Tidak ada perubahan logika UI lain.

v5.5: FIX "Chrome 9222 tidak terdeteksi padahal sudah klik tombol Buka Chrome":
  ROOT CAUSE (deep): Chrome TIDAK PERNAH error kalau gagal bind port debug —
  jendela tetap terbuka normal, tapi DevTools tidak pernah aktif. Gagal bind
  terjadi kalau: (a) port 9222 dipegang PROSES LAIN (bukti dari log user:
  cek socket v8.13 bilang port TERBUKA, tapi chromedriver bilang 'chrome not
  reachable' → yang listen bukan Chrome yang sehat); atau (b) policy
  perusahaan DevToolsRemoteDebuggingAllowed=0 memblokir debugging total.
  v5.3/v5.4 hanya bunuh chrome lama + relaunch — tidak menyelesaikan (a)/(b).
  PERBAIKAN:
  1. DIAGNOSIS JUJUR: port_owner(port) — netstat -ano + tasklist → log persis
     NAMA PROSES + PID yang duduk di tiap kandidat port. User akhirnya tahu
     'deep ada apa' di port 9222-nya.
  2. AUTO PORT-SWITCH: kalau 9222 dipakai proses lain → Chrome debug otomatis
     diluncurkan di port bebas berikutnya (9223/9224/9225). Port tersimpan di
     ui_settings.json, disinkronkan ke: label UI, os.environ['IA_DEBUG_PORT']
     (semua subprocess: download_sj_gis.py / unduh_xls_loop.py /
     filter_pembuat_data.py mewarisi), dan bot.DEBUG_PORT (tab Otomasi).
  3. _sj_check_chrome() MULTI-PORT: cek port tersimpan dulu, lalu semua
     kandidat — Chrome hidup di port mana pun tetap terdeteksi.
  4. [FAIL] jujur lengkap: cetak pemilik port + perintah reg query utk cek
     policy DevToolsRemoteDebuggingAllowed + perintah launch manual utk
     melihat error Chrome langsung.
  5. Tombol diganti nama 'Buka Chrome Debug' (port aktual tampil di label).

v5.4: FIX "MULAI.bat lama banget / UI tak muncul-muncul":
  1. [BUG KRITIS v5.3] REQUIRED_BOT_VERSION masih "4.8" padahal accurate_bot
     sudah v4.9+ → check versi GAGAL → dialog error + SystemExit → UI TIDAK
     PERNAH muncul. Sekarang "4.10" (dan accurate_bot v4.10).
  2. FAST STARTUP — selenium tidak lagi di-import saat startup:
       - ui_app.py: `from selenium import webdriver` / `Options` dihapus dari
         level atas; di-import LOKAL di _run_worker (satu-satunya pemakai).
       - accurate_bot.py v4.10: import selenium jadi LAZY (proxy _LazySelenium)
         → import accurate_bot < 0.5s.
     Import selenium itu BERAT (2-10 detik cold start Windows — ribuan file
     .py discan Windows Defender, apalagi setelah git pull/update). Dulu UI
     baru muncul setelah selenium selesai di-import.
  3. _load_db() ditunda via after() — baca database Excel (openpyxl) bisa
     makan 1-2s; jangan blok first paint. Window ter-paint dulu, DB menyusul.
  4. _sj_check_chrome() startup ditunda via after(300) — cek jaringan (2s
     timeout kalau ada zombie di port 9222) tidak lagi blok pembangunan UI.
  5. MULAI.bat: gerbang `pause >nul` DIHAPUS — dulu wajib tekan ENTER dulu
     (klik mouse tidak ngaruh!) → terasa 'UI tak muncul-muncul'. Sekarang
     klik MULAI.bat = langsung load UI.

v5.3: FIX "cannot connect to chrome at 127.0.0.1:9222 / chrome not reachable"
  yang TETAP muncul meski tombol 'Buka Chrome 9222' diklik — SEMUA cek Chrome
  sekarang JUJUR + tombol launch jadi ROBUST:
  1. _sj_check_chrome(): cek DevTools ASLI http://127.0.0.1:9222/json/version
     (bukan socket TCP mentah — port kebuka ≠ Chrome hidup: proses lain di
     9222 / Chrome zombie lolos cek socket, lalu chromedriver gagal).
     Label sekarang menampilkan versi Chrome ASLI, mis. "Chrome 9222: ✓ 140.0...".
  2. _sj_launch_chrome() ROBUST — root cause tombol lama gagal mengaktifkan
     port: kalau chrome.exe SUDAH jalan dengan profil C:\\ChromeDebugProfile
     TANPA port 9222 (sisa session lama / Chrome relaunch setelah update),
     perintah launch baru cuma DITERUSKAN ke instance lama lalu exit →
     port TIDAK PERNAH aktif. Fix berurutan:
       (a) kalau DevTools sudah hidup → TIDAK relaunch (session login aman);
       (b) tutup dulu chrome.exe lama dengan profil debug (surgical via
           PowerShell — Chrome PRIBADI tidak disentuh);
       (c) launch + flag --no-first-run --no-default-browser-check
           --hide-crash-restore-bubble;
       (d) poll /json/version maks 30s + log versi Chrome — gagal = pesan
           jujur + langkah perbaikan (bukan 'tunggu lalu klik lagi' tanpa akhir).
  3. UNIFIKASI profil debug: tab Otomasi (accurate_bot.py v4.9) dulu pakai
     %TEMP%\\ChromeDebug_Accurate, tab SJ GIS pakai C:\\ChromeDebugProfile —
     DUA profil berebut port 9222 (hanya satu yang bind; koneksi bisa
     nyasar). Sekarang semua pakai C:\\ChromeDebugProfile: login Accurate
     cukup SEKALI, semua tab pakai Chrome yang sama.
  4. _start_sj_download(): pesan pre-check jujur (menyebut /json/version).

v5.2: Professional log formatting across all 3 tool scripts (unduh_xls_loop.py,
  filter_pembuat_data.py, download_sj_gis.py, app.py) + UI cleanup. Removed
  "Cek Chrome" button from SJ GIS tab (auto-check 3s after launch + auto-check
  on Mulai Download is sufficient). Removed "Deteksi Ulang" button from SJ GIS
  tab (auto-detect on startup sufficient). Updated SJ GIS worker log parser to
  detect new ✅ Selesai success marker (in addition to legacy [DONE]).

v5.1: Chrome anti-throttle flags di _sj_launch_chrome
  (--disable-background-timer-throttling,
   --disable-backgrounding-occluded-windows,
   --disable-renderer-backgrounding) — user boleh switch ke app lain selama
  tool berjalan tanpa Chrome mem-throttle JS timers / rendering. README di-
  update dengan guidance "stay on Chrome" + anti-throttle flags.

v5.0: MAJOR REFACTOR — ganti inline log Text widgets (dl_text/sj_text/ss_text)
yang 0px/invisible (lines di-insert via _drain_queue tapi widget tinggi 0px,
tak kelihatan — root cause: grid layout gives 0px to log row on sebagian
DPI/resolution combo) dengan popup log windows berbasis SimpleLogPopup
class (tk.Toplevel — pola proven-VISIBLE dari Otomasi tab's ProcessLogWindow).

Changes:
  1. SimpleLogPopup class — popup dgn Text + scrollbar + Bersihkan btn, hidden
     by default, shown via _show_*_logwin atau auto-open di _start_*.
  2. 3 popup instances (dl_logwin, sj_logwin, ss_logwin) via _ensure pattern.
  3. Card 3 (inline log) DIHAPUS dari DL, SJ, SS tabs (was 0px invisible).
  4. 'Log Proses' button di-Card 2 tiap tab (open popup).
  5. _drain_queue route dl_log/sj_log/ss_log -> popup.append() (bukan inline
     Text insert); dl_done/sj_done/ss_done -> popup.append('Selesai').
  6. Auto-open popup + clear saat klik 'Mulai' (_start_download/_start_sj_download/_start_ss).
  7. _dl_clear/_sj_clear/_ss_clear -> popup.clear(); _ss_test_log -> popup.append.
  8. _dl_text_wheel/_sj_log_wheel/_ss_text_wheel DIHAPUS (no inline Text utk
     scroll). _sj_text_wheel DIPERTAHANKAN (scroll sj_kodes_text input box,
     BUKAN log — penamaan misleading tapi bindingnya ke input box).
  9. Card 4 'Kode Gagal' (SJ tab, sj_failed_text) TIDAK diubah — terpisah
     dari log, hanya display kode yg gagal.
 10. Fix folder detection: _detect_dl_folder sekarang cari folder dgn SUBSTRING
     match 'Download Draft IA' (akomodasi prefix '1. ' dll) — sebelumnya
     exact-name match terhadap DL_FOLDER_NAME='Download Draft IA' GAGAL karena
     folder sebenarnya bernama '1. Download Draft IA'.
 11. _on_close destroy popup windows (dl_logwin, sj_logwin, ss_logwin).
 12. Buka Folder Unduhan (SJ) + Buka Output (SS) dipindah ke Card 2 button row
     (sebelumnya di Card 3 log button row yg dihapus).

Root cause of inline Text 0px: grid layout gives 0px to log row on some
DPI/resolution combos. v4.17-v4.19 tried pack, pack_propagate, grid minsize
— none worked reliably. Popup window (tk.Toplevel) is ALWAYS visible
(independent of tab grid layout) — same pattern as the proven-working
ProcessLogWindow (Otomasi tab, sejak v3.x).
v4.19: FIX log Text widgets (sj_text, ss_text, dl_text) yang 0px/invisible.
Root cause: grid rowconfigure(N, weight=1) TANPA minsize memungkinkan row
di-shrink ke 0px bila parent layout tidak mengalokasikan ruang cukup. Lines
tetap di-insert via _drain_queue tapi Text widget tinggi 0px -> invisible.
Fix: tambah minsize=300 ke log CARD rowconfigure(1) + minsize=280 ke log WRAP
rowconfigure(0) untuk ketiga tab (SJ GIS + SS + DL). Tambahan minsize=300 ke
parent view rowconfigure(1) (sjview/ssview/dlview) sebagai defensive layer.
minsize = HARD floor — grid tidak bisa shrink row di bawah 300px. Text widget
sticky=nsew akan mengisi 300px -> visible + scrollable. Tidak mengubah Text
widget creation atau _drain_queue.
v4.18: REVERT SS tab Card 3 (Log Screenshot) ke grid layout. v4.17 pakai
pack_propagate(False) + pack() + height=15 untuk ss_text, tapi ini bikin
ss_log_wrap Frame stuck di 0px (pack_propagate mencegah child men-size parent,
grid luar tidak mengalokasikan ruang cukup). Text widget menerima lines via
_drain_queue tapi invisible. Fix: revert ke grid layout EXACTLY match pattern
WORKING SJ GIS tab sj_text — columnconfigure(0, weight=1) +
rowconfigure(0, weight=1) + sticky=nsew, NO pack_propagate, NO explicit
height. Keep: Test Log button, wheel scroll (MouseWheel + Button-4/5),
ss_log_card.rowconfigure(1, weight=1). Sj_text TIDAK diubah (working).
v4.17: redesign Card 3 (Log Screenshot) di tab Screen Shot — Text widget
sebelumnya pakai grid tanpa explicit height, jadi pada sebagian DPI / theme
combo ukurannya jadi mendekati 0px (lines tetap diinsert via _drain_queue,
tapi tak terlihat). Sekarang: pack-based layout + pack_propagate(False) +
height=15 explicit + scrollbar pack fill-y. Tambahan tombol "Test Log" di
baris tombol Card 3 (sebelah Bersihkan + Buka Output) — push 8 dummy lines
via jalur yang sama (_ss_log_line -> ui_queue -> _drain_queue) buat
verifikasi widget. Kalau Test Log keliatan = widget OK, masalah ada di
_ss_worker/subprocess; kalau Test Log kosong = widget/drain_queue bermasalah.
"Buka Output" dipindah dari ss_ctl_card ke baris tombol Card 3 (sebelah
Test Log + Bersihkan). Sj_text (tab Download SJ GIS) TIDAK diubah — layout
mirip tapi sudah ada wheel scroll dan user tidak report issue, jangan
break working code. .bat encoding fix: em dash (U+2014) di MULAI.bat +
SETUP.bat diganti hyphen-minus biasa (CMD gak parse Unicode em dash ->
"'—' is not recognized" errors). UI Python tetap Unicode (Tkinter handle
em dash + emoji OK).
v4.14: tab kelima "Screen Shot Power BI" — menjalankan app.py (folder
'4. Screen Shot Power BI') sebagai subprocess `app.py --cli`. 3 cards:
(1) Konfigurasi: Power BI URL + Pages + Output folder + Format (PNG/PDF);
(2) Resto & Opsi: Text multi-utk daftar resto + 5 V16 checkboxes (sequential
nav / reuse screenshot / merge stability / light recovery /
force-click Next Page) + tombol Mulai / Hentikan / Buka Output + progressbar
+ status label; (3) Log terminal-style + scrollbar + Bersihkan. UI baca +
tulis config.json di folder 4 (sumber kebenaran). _ss_worker menjalankan
subprocess, parse stdout line-by-line; marker 'PROGRESS: cur/total label'
-> progress bar, 'DONE: success=N failed=N' -> status, sisanya -> log
widget. Auto-detect path app.py via _ss_detect_script (relatif ke file ini).
Playwright + Chromium wajib terpasang (dipasang otomatis oleh launch.bat di
folder 4, atau oleh ensure_playwright() di app.py saat runtime).
v4.13: Card 4 "Kode Gagal" di tab Download SJ GIS (row 2, di bawah Log card,
compact fixed-height). Pasangan download_sj_gis.py v8.13. Worker parse
marker 'SJ_RESULT_FAIL: <kodes>' dari stdout subprocess, push ke ui_queue
tag 'sj_failed'. _drain_queue handle 'sj_failed' -> _sj_set_failed_kodes
populate Text widget (red if ada gagal, gray placeholder 'Tidak ada kode
gagal' jika 0). Title label update count: '4. Kode Gagal (N)'. 3 tombol:
Copy (clipboard), Pindahkan ke Input (replace input box utk retry), Bersihkan.
_start_sj_download clear failed list on new run.
v4.12: tombol "Buka Chrome 9222" di Card 2 (Kontrol) tab Download SJ GIS —
meluncurkan chrome.exe dengan --remote-debugging-port=9222 +
--user-data-dir=C:\\ChromeDebugProfile lalu buka https://accurate.id.
Auto-finds chrome.exe (Program Files / x86 / LOCALAPPDATA / PATH). Setelah
launch: tunggu 3s + auto re-check port 9222 via _sj_check_chrome(). Non-blocking
(subprocess.Popen). Tidak simpan password — user login manual sekali, sesi
persist di C:\\ChromeDebugProfile.
v4.11: tab keempat "Download SJ GIS" — menjalankan download_sj_gis.py (v8.12,
folder 3. Download SJ GIS) sebagai subprocess. Kode SJ dikirim via env var
SJ_GIS_KODES (string dipisah koma). Stdout direplay ke widget log terminal
style + progress bar (parse [X/Y] pattern dari output say()).
v4.10: pipeline Download = [FILTER] lalu [UNDUH]; nama cabang tersimpan di ui_settings.json.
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

# v5.4: import selenium DIHAPUS dari level atas (dulu di sini:
# `from selenium import webdriver` + `Options`) — selenium itu BERAT
# (2-10 detik cold start Windows) dan cuma dipakai _run_worker.
# Sekarang di-import lokal di _run_worker → UI muncul cepat.

# v4.15: merged main.py — ui_app.py sekarang entry point langsung.
# import accurate_bot + version check di-wrap try/except (preserve nice error dialog
# dari main.py lama). Kalau import/version gagal -> messagebox dialog (bukan traceback).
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
# v5.8: folder history pemindahan dokumen — 1 file per run, persist di disk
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
# PORT DEBUG CHROME (v5.5: multi-port + diagnosis + auto-switch)
# ============================================================
# Chrome TIDAK error kalau gagal bind port debug (port dipakai proses lain /
# diblokir policy) — jendela tetap terbuka normal, DevTools tidak pernah
# aktif. Karena itu kandidat port disiapkan lebih dari satu: kalau 9222
# dipakai proses lain, Chrome debug otomatis diluncurkan di port bebas
# berikutnya. Semua tool (UI + subprocess + bot) disinkronkan lewat
# IA_DEBUG_PORT / bot.DEBUG_PORT — lihat _sj_apply_debug_port.
DEBUG_PORT_CANDIDATES = (9222, 9223, 9224, 9225)

def devtools_probe(port, timeout=2.0):
    """(ok, info) — True hanya kalau Chrome DevTools di `port` BETUL-BETUL
    menjawab /json/version dengan JSON berisi "Chrome/...". Ini satu-satunya
    cek yang jujur: port TCP kebuka ≠ Chrome hidup (proses lain di port itu
    lolos cek socket → chromedriver gagal 'chrome not reachable')."""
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
    """(pid, nama_proses) yang LISTEN di `port`, atau None. Windows:
    netstat -ano + tasklist. Dipakai untuk DIAGNOSIS JUJUR — menjawab 'deep
    ada apa di port 9222': nama program + PID yang menumpang port itu."""
    if sys.platform != "win32":
        return None
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"],
                             capture_output=True, text=True, timeout=10).stdout or ""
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
                            capture_output=True, text=True, timeout=10).stdout or ""
        for line in tl.splitlines():
            tokens = line.split()
            if len(tokens) >= 2 and tokens[1] == pid:
                return pid, tokens[0]
        return pid, "?"
    except Exception:
        return None


# ============================================================
# PEMINDAHAN DOKUMEN SJ → FOLDER INDUK (v5.8 — FULL TRACE + post-move verify)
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
    """Pindahkan SEMUA file SJ valid dari src_dir ke struktur folder induk.

    v5.8 — FULL TRACE + post-move verification (tutup celah silent error):
      - listdir diperiksa SEMUA entri. Non-file (folder/symlink) dipisah dan
        di-log eksplisit — tidak ada lagi entri hilang tanpa jejak.
      - Setiap file: log PATH ABSOLUT sumber + PATH ABSOLUT tujuan.
      - Setelah shutil.move: VERIFY (a) file tujuan ADA, (b) file sumber
        HILANG. Kalau salah satu tidak konsisten → [FAIL-VERIFY] (silent
        error catcher — move klaim sukses tapi state tidak sesuai).
      - Reconciliation: total_sumber == dipindah + skip-ada + skip-nama +
        gagal + gagal-verify. Selisih != 0 → [PERHATIAN] silent error.
      - res['trace'] berisi list tuple (filename, status, target_path,
        catatan) — dipakai worker utk RIWAYAT section + history file.

    Aturan lama tetap (disepakati user):
      - Folder target dibuat otomatis (resto/tahun/MM.BULAN/hari).
      - File sudah ada di tujuan → SKIP, tidak ditimpa.
      - Nama tidak match pola → SKIP + alasan.
    """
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
    """Tulis trace pemindahan ke file persist (v5.8). Dipanggil worker setelah
    sj_move_documents selesai. Return path file history (atau None kalau gagal).

    Isi: header (waktu, sumber, induk) + tabel trace (NO|STATUS|FILENAME|PATH
    TUJUAN|CATATAN) + ringkasan kategori + reconciliation. Format text polos
    supaya bisa dibuka Notepad / di-copy ke Excel / chat.
    """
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
    """Popup log window (proven visible — unlike inline Text which gets 0px).
    One instance per tab (DL, SJ, SS). Hidden by default, shown via button or
    auto-open. Reusable (withdraw on close, deiconify on show — NOT destroyed).

    v5.0: replaces the broken inline log Text widgets (dl_text/sj_text/ss_text)
    which had 0px height on some DPI/resolution combos. Pattern is identical to
    the proven-working ProcessLogWindow (Otomasi tab) — tk.Toplevel is ALWAYS
    visible, independent of the parent tab's grid layout.
    """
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

        # ---- Download SJ GIS (tab keempat, v4.11) ----
        self.sj_running = False
        self.sj_stop = threading.Event()
        self.sj_proc = None
        self.sj_kodes = []
        self.sj_script_path = None
        # v4.13: list kode yg GAGAL di run terakhir (diparse dari marker
        # 'SJ_RESULT_FAIL:' line by _sj_worker). Di-populate ke Card 4
        # 'Kode Gagal' via _sj_set_failed_kodes. Reset tiap _start_sj_download.
        self.sj_failed_kodes = []

        # ---- Screen Shot Power BI (tab kelima, v4.14) ----
        # app.py di folder '4. Screen Shot Power BI' (berdampingan dgn folder
        # '2. Import IA' ini). Dijalankan sebagai subprocess `app.py --cli`.
        # Lihat _ss_worker + _ss_detect_script + _ss_load_config + _ss_save_config.
        self.ss_running = False
        self.ss_stop = threading.Event()
        self.ss_proc = None
        self.ss_script_path = None

        # v5.0: popup log windows — one per tab (DL, SJ, SS). Lazy-init via
        # _ensure_*_logwin (mirrors _ensure_logwin utk Otomasi tab). Hidden by
        # default, shown via 'Log Proses' button or auto-opened when 'Mulai'
        # clicked (clear+show in _start_download/_start_sj_download/_start_ss).
        # Replaces broken inline dl_text/sj_text/ss_text (0px invisible).
        self.dl_logwin = None
        self.sj_logwin = None
        self.ss_logwin = None

        self._setup_style()
        self._build_ui()
        self._apply_settings()
        # v5.4: _load_db (baca database Excel via openpyxl, bisa 1-2s)
        # DITUNDA sampai window ter-paint — jangan blok first paint.
        # Defensive defaults supaya handler yang jalan sebelum DB termuat
        # tidak crash.
        self.db_map = {}
        self.db_meta = {"files": [], "total_rows": 0}
        self.after(150, lambda: self._load_db(silent=True))
        self._detect_dl_folder()
        # v5.5: sinkronkan port debug tersimpan → env IA_DEBUG_PORT (semua
        # subprocess UI mewarisi env) + bot.DEBUG_PORT (tab Otomasi).
        # _sj_check_chrome()/_sj_launch_chrome() bisa ganti port otomatis
        # nanti; setiap pergantian lewat _sj_apply_debug_port().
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
        self.stop_btn = ttk.Button(footer, text="■  HENTIKAN", style="Danger.TButton",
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
        tab_ss = ttk.Frame(self.notebook)
        self.notebook.add(tab_auto, text="  Otomasi  ")
        self.notebook.add(tab_db, text="  Database COA & Keterangan  ")
        self.notebook.add(tab_dl, text="  Download Draft IA  ")
        self.notebook.add(tab_sj, text="  Download SJ GIS  ")
        self.notebook.add(tab_ss, text="  Screen Shot Power BI  ")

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
        self.start_approve_btn = ttk.Button(btn_row, text="▶  Simpan Approve", style="Success.TButton",
                                            command=lambda: self.start_automation(bot.MODE_APPROVE))
        self.start_approve_btn.pack(side="left", padx=(0, 8))
        self.start_draft_btn = ttk.Button(btn_row, text="▶  Simpan Draft", style="Primary.TButton",
                                          command=lambda: self.start_automation(bot.MODE_DRAFT))
        self.start_draft_btn.pack(side="left", padx=(0, 8))
        self.start_import_btn = ttk.Button(btn_row, text="▶  Hanya Import", style="Warn.TButton",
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
        self.tree_ctx_menu.add_command(label="✏  Set COA & Keterangan Manual", command=self._set_manual_coa_ket)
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
        # v5.0: row 1 (Card 3 log) removed — popup log window replaces inline
        # Text. No rowconfigure(1, weight=1, minsize=300) needed anymore.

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
        self.dl_start_btn = ttk.Button(dl_btns, text="▶  Mulai Unduh XLS", style="Success.TButton",
                                       command=self._start_download)
        self.dl_start_btn.pack(side="left", padx=(0, 8))
        self.dl_stop_btn = ttk.Button(dl_btns, text="■  Hentikan", style="Danger.TButton",
                                      command=self._stop_download, state="disabled")
        self.dl_stop_btn.pack(side="left", padx=(0, 8))
        # v5.0: 'Log Proses' button — opens popup log window (replaces inline
        # dl_text which was 0px invisible on some DPI/resolution combos).
        ttk.Button(dl_btns, text="📋  Log Proses",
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

        # v5.0: Card 3 (Log Download) DIHAPUS — diganti popup log window
        # (SimpleLogPopup, buka via 'Log Proses' button di Card 2 atas, atau
        # auto-open saat klik 'Mulai Unduh XLS'). Inline dl_text Text widget
        # 0px invisible pada sebagian DPI/resolution combo — root cause gagal
        # diperbaiki oleh v4.17/v4.18/v4.19 (pack/grid/minsize — none worked
        # reliably). Popup window (tk.Toplevel) selalu visible independent of
        # tab grid layout. Lihat _ensure_dl_logwin + _show_dl_logwin +
        # _drain_queue dl_log handler.

        # ================= TAB DOWNLOAD SJ GIS (v4.11) =================
        sjview = ttk.Frame(tab_sj, style="TFrame")
        sjview.pack(fill="both", expand=True, padx=18, pady=16)
        sjview.columnconfigure(0, weight=1)
        sjview.columnconfigure(1, weight=1)
        # v5.0: row 1 (Card 3 log) removed — popup log window replaces sj_text.
        # Card 4 (Kode Gagal) sekarang di row 1 (sebelumnya row 2).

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
        # v5.5: nama tidak lagi mengunci '9222' — kalau 9222 dipakai proses lain,
        # tombol ini otomatis pakai port bebas berikutnya (port tampil di label).
        ttk.Button(sj_ctl_btns, text="🌐  Buka Chrome Debug",
                   style="Success.TButton",
                   command=self._sj_launch_chrome).pack(side="left", padx=(0, 8))
        # v5.2: "Deteksi Ulang" + "Cek Chrome" buttons removed — auto-detect
        # on startup + auto-check 3s after "Buka Chrome 9222" + auto-check on
        # "Mulai Download" is sufficient (less clutter, same functionality).

        sj_run_btns = tk.Frame(sj_ctl_card, bg=C_CARD)
        sj_run_btns.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 6))
        self.sj_start_btn = ttk.Button(sj_run_btns, text="▶  Mulai Download",
                                       style="Success.TButton",
                                       command=self._start_sj_download)
        self.sj_start_btn.pack(side="left", padx=(0, 8))
        self.sj_stop_btn = ttk.Button(sj_run_btns, text="■  Hentikan",
                                      style="Danger.TButton", state="disabled",
                                      command=self._stop_sj_download)
        self.sj_stop_btn.pack(side="left", padx=(0, 8))
        # v5.0: 'Log Proses' + 'Buka Folder Unduhan' (dipindah dari Card 3 log
        # button row yang dihapus). Popup log window replaces inline sj_text.
        ttk.Button(sj_run_btns, text="📋  Log Proses",
                   command=self._show_sj_logwin).pack(side="left", padx=(0, 8))
        ttk.Button(sj_run_btns, text="📂  Buka Folder Unduhan",
                   command=self._sj_open_folder).pack(side="left")

        # ---- v5.7: Pemindahan Dokumen ke Folder Induk ----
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
        ttk.Button(sj_move_btns, text="📁  Simpan Alamat Induk",
                   command=self._sj_pick_induk).pack(side="left", padx=(0, 6))
        ttk.Button(sj_move_btns, text="📂  Pilih Folder Sumber",
                   command=self._sj_pick_docsrc).pack(side="left", padx=(0, 6))
        self.sj_move_btn = ttk.Button(sj_move_btns, text="📦  Pindahkan ke Folder Induk",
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

        # v5.0: Card 3 (Log Download SJ) DIHAPUS — diganti popup log window
        # (SimpleLogPopup, buka via 'Log Proses' button di Card 2 atas, atau
        # auto-open saat klik 'Mulai Download'). Inline sj_text Text widget
        # 0px invisible — popup window selalu visible. Lihat _ensure_sj_logwin
        # + _show_sj_logwin + _drain_queue sj_log handler. 'Buka Folder
        # Unduhan' button dipindah ke Card 2 sj_run_btns.

        # ---- Card 4: Kode Gagal (v4.13, v5.0: moved to row 1, col 0+1, compact fixed height) ----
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
        ttk.Button(sj_fail_btns, text="\U0001f4cb Copy",
                   command=self._sj_copy_failed).pack(side="left", padx=(0, 8))
        ttk.Button(sj_fail_btns, text="\u21a9 Pindahkan ke Input",
                   command=self._sj_move_failed_to_input).pack(side="left", padx=(0, 8))
        ttk.Button(sj_fail_btns, text="Bersihkan",
                   command=self._sj_clear_failed).pack(side="left")
        # Initial populate (shows placeholder 'Tidak ada kode gagal').
        self._sj_set_failed_kodes([])

        # ---- Inisialisasi indikator SJ (auto-detect script + cek chrome + load kodes) ----
        self._sj_detect_script()
        # v5.5: port debug tersimpan dari run terakhir (bisa berubah otomatis
        # kalau 9222 dipakai proses lain). _load_sj_settings() membacanya.
        self.sj_debug_port = 9222
        # v5.7: path pemindahan dokumen (persist di ui_settings.json).
        self.sj_doc_induk = ""
        self.sj_doc_src = ""
        self.sj_moving = False
        # v5.4: cek Chrome DITUNDA via after(300) — ini cek jaringan (urllib,
        # timeout 2s kalau ada zombie di 9222); jangan blok pembangunan UI.
        self.after(300, self._sj_check_chrome)
        self._load_sj_settings()

        # ================= TAB SCREEN SHOT POWER BI (v4.14) =================
        # Menjalankan app.py (folder '4. Screen Shot Power BI') sebagai
        # subprocess `app.py --cli`. Stdout diparse di _ss_worker:
        #   PROGRESS: <cur>/<total> <label>   -> progressbar
        #   DONE: success=<N> failed=<N>      -> status label
        #   sisanya                           -> log widget
        ssview = ttk.Frame(tab_ss, style="TFrame")
        ssview.pack(fill="both", expand=True, padx=18, pady=16)
        ssview.columnconfigure(0, weight=1)
        ssview.columnconfigure(1, weight=1)
        # v5.0: row 1 (Card 3 log) removed — popup log window replaces ss_text.

        # ---- Card 1: Konfigurasi ----
        ss_cfg_card = self._card(ssview, "1. Konfigurasi")
        ss_cfg_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 8))
        ss_cfg_card.columnconfigure(1, weight=1)

        # Power BI URL
        tk.Label(ss_cfg_card, text="Power BI URL", bg=C_CARD, fg="#64748b",
                 font=F_BODY).grid(row=1, column=0, sticky="w", padx=(14, 8), pady=(6, 4))
        self.ss_url_var = tk.StringVar()
        ttk.Entry(ss_cfg_card, textvariable=self.ss_url_var).grid(
            row=1, column=1, columnspan=2, sticky="ew", padx=(0, 14), pady=(6, 4))

        # Pages
        tk.Label(ss_cfg_card, text="Pages", bg=C_CARD, fg="#64748b",
                 font=F_BODY).grid(row=2, column=0, sticky="w", padx=(14, 8), pady=(0, 4))
        self.ss_pages_var = tk.StringVar()
        ttk.Entry(ss_cfg_card, textvariable=self.ss_pages_var, width=22).grid(
            row=2, column=1, sticky="w", padx=(0, 8), pady=(0, 4))
        tk.Label(ss_cfg_card, text="Contoh: 19,20,21,22 atau 19-22",
                 bg=C_CARD, fg="#94a3b8", font=F_HINT, anchor="w").grid(
            row=3, column=1, sticky="w", padx=(0, 8), pady=(0, 4))

        # Output Folder
        tk.Label(ss_cfg_card, text="Output Folder", bg=C_CARD, fg="#64748b",
                 font=F_BODY).grid(row=4, column=0, sticky="w", padx=(14, 8), pady=(0, 4))
        self.ss_output_var = tk.StringVar()
        ttk.Entry(ss_cfg_card, textvariable=self.ss_output_var).grid(
            row=4, column=1, sticky="ew", padx=(0, 4), pady=(0, 4))
        ttk.Button(ss_cfg_card, text="Ubah...",
                   command=self._ss_change_output).grid(
            row=4, column=2, padx=(0, 14), pady=(0, 4))

        # Format
        tk.Label(ss_cfg_card, text="Format", bg=C_CARD, fg="#64748b",
                 font=F_BODY).grid(row=5, column=0, sticky="w", padx=(14, 8), pady=(0, 12))
        self.ss_format_var = tk.StringVar(value="PNG")
        self.ss_format_combo = ttk.Combobox(
            ss_cfg_card, textvariable=self.ss_format_var,
            values=("PNG", "PDF"), state="readonly", width=8)
        self.ss_format_combo.grid(row=5, column=1, sticky="w", padx=(0, 8), pady=(0, 12))

        # ---- Card 2: Resto & Opsi ----
        ss_ctl_card = self._card(ssview, "2. Resto & Opsi")
        ss_ctl_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 8))
        ss_ctl_card.columnconfigure(0, weight=1)

        tk.Label(ss_ctl_card, text="Daftar Resto (satu per baris):",
                 bg=C_CARD, fg="#475569", font=F_BODY, anchor="w"
                 ).grid(row=1, column=0, sticky="ew", padx=14, pady=(6, 2))
        ss_txt_wrap = tk.Frame(ss_ctl_card, bg=C_TERM_BG)
        ss_txt_wrap.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 6))
        ss_txt_wrap.columnconfigure(0, weight=1)
        ss_txt_wrap.rowconfigure(0, weight=1)
        ss_ctl_card.rowconfigure(2, weight=1)
        self.ss_restos_text = tk.Text(ss_txt_wrap, bg=C_TERM_BG, fg="#dbeafe",
                                      insertbackground="white", relief="flat",
                                      font=F_LOG, wrap="word", height=8, undo=True)
        self.ss_restos_text.grid(row=0, column=0, sticky="nsew")
        ss_txt_sb = ttk.Scrollbar(ss_txt_wrap, orient="vertical",
                                  command=self.ss_restos_text.yview)
        ss_txt_sb.grid(row=0, column=1, sticky="ns")
        self.ss_restos_text.configure(yscrollcommand=ss_txt_sb.set)
        self.ss_restos_text.bind("<MouseWheel>", self._ss_restos_wheel)
        self.ss_restos_text.bind("<Button-4>", self._ss_restos_wheel)
        self.ss_restos_text.bind("<Button-5>", self._ss_restos_wheel)

        # V16 Optimizations frame
        ss_opt = ttk.LabelFrame(ss_ctl_card, text="V16 Optimizations", padding=8)
        ss_opt.grid(row=3, column=0, sticky="ew", padx=14, pady=(0, 6))
        self.ss_opt_sequential = tk.BooleanVar(value=True)
        self.ss_opt_reuse = tk.BooleanVar(value=True)
        self.ss_opt_merge = tk.BooleanVar(value=True)
        self.ss_opt_light = tk.BooleanVar(value=True)
        self.ss_opt_force = tk.BooleanVar(value=True)
        ss_row1 = tk.Frame(ss_opt, bg=C_CARD); ss_row1.pack(fill="x", pady=(0, 4))
        ttk.Checkbutton(ss_row1, text="Sequential page nav",
                       variable=self.ss_opt_sequential).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(ss_row1, text="Reuse stable screenshot",
                       variable=self.ss_opt_reuse).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(ss_row1, text="Merge final stability check",
                       variable=self.ss_opt_merge).pack(side="left")
        ss_row2 = tk.Frame(ss_opt, bg=C_CARD); ss_row2.pack(fill="x")
        ttk.Checkbutton(ss_row2, text="Light recovery (clear, no reload)",
                       variable=self.ss_opt_light).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(ss_row2, text="Force-click Next Page fallback",
                       variable=self.ss_opt_force).pack(side="left")

        # Run/Stop buttons (v5.0: 'Buka Output' moved back here from Card 3 log
        # button row (Card 3 dihapus); 'Log Proses' button added utk open popup
        # log window. Mulai + Hentikan + Log Proses + Buka Output in one row.)
        ss_run_btns = tk.Frame(ss_ctl_card, bg=C_CARD)
        ss_run_btns.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 6))
        self.ss_start_btn = ttk.Button(ss_run_btns, text="\u25b6  Mulai Screenshot",
                                       style="Success.TButton",
                                       command=self._start_ss)
        self.ss_start_btn.pack(side="left", padx=(0, 8))
        self.ss_stop_btn = ttk.Button(ss_run_btns, text="\u25a0  Hentikan",
                                     style="Danger.TButton", state="disabled",
                                     command=self._stop_ss)
        self.ss_stop_btn.pack(side="left", padx=(0, 8))
        ttk.Button(ss_run_btns, text="📋  Log Proses",
                   command=self._show_ss_logwin).pack(side="left", padx=(0, 8))
        ttk.Button(ss_run_btns, text="📂  Buka Output",
                   command=self._ss_open_output).pack(side="left")

        # Progress bar + counter
        ss_prog = tk.Frame(ss_ctl_card, bg=C_CARD)
        ss_prog.grid(row=5, column=0, sticky="ew", padx=14, pady=(0, 4))
        ss_prog.columnconfigure(0, weight=1)
        self.ss_progress = ttk.Progressbar(ss_prog, mode="determinate")
        self.ss_progress.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.ss_counter_lbl = tk.Label(ss_prog, text="0 / 0", bg=C_CARD,
                                       fg="#475569", font=F_BODY)
        self.ss_counter_lbl.grid(row=0, column=1)

        # Status label
        self.ss_status_lbl = tk.Label(ss_ctl_card, text="Siap. (Playwright + Chromium wajib terpasang)",
                                      justify="left", anchor="w", bg=C_INFO_BG,
                                      fg="#334155", padx=12, pady=8, font=F_BODY)
        self.ss_status_lbl.grid(row=6, column=0, sticky="ew", padx=14, pady=(0, 10))

        # v5.0: Card 3 (Log Screenshot) DIHAPUS — diganti popup log window
        # (SimpleLogPopup, buka via 'Log Proses' button di Card 2 atas, atau
        # auto-open saat klik 'Mulai Screenshot'). Inline ss_text Text widget
        # 0px invisible pada sebagian DPI/resolution combo — root cause gagal
        # diperbaiki oleh v4.17/v4.18/v4.19 (pack/grid/minsize — none worked
        # reliably). Popup window (tk.Toplevel) selalu visible independent of
        # tab grid layout. Lihat _ensure_ss_logwin + _show_ss_logwin +
        # _drain_queue ss_log handler. 'Buka Output' button dipindah ke Card 2
        # ss_run_btns (sebelumnya di Card 3 log button row).
        #
        # v4.17 'Test Log' button juga dihapus (sebelumnya di Card 3 log button
        # row). Test functionality tersisa di method _ss_test_log (utk
        # diagnostic jika dipanggil manual), tapi tidak ada UI button lagi —
        # user verify popup via 'Log Proses' button +Mulai Screenshot run.

        # ---- Inisialisasi indikator SS (auto-detect app.py + load config.json) ----
        self._ss_detect_script()
        self._ss_load_config()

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
        # v5.0: NOTE — this method name is misleading. It scrolls sj_kodes_text
        # (the INPUT box in Card 1, NOT the log). The log Text widget (sj_text)
        # was removed in v5.0 — its wheel handler was _sj_log_wheel (also removed).
        # KEPT here because sj_kodes_text input box still binds to it (lines in
        # Card 1 sj_in_card block). Removing this would break input box scroll.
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
        # v5.0: substring match — folder mungkin bernama '1. Download Draft IA'
        # (prefixed dgn angka urutan) atau varian lain. Sebelumnya (v4.x)
        # pakai exact-name match terhadap DL_FOLDER_NAME='Download Draft IA' ->
        # GAGAL karena folder sebenarnya bernama '1. Download Draft IA'.
        # Sekarang scan parent ATAU app_dir utk folder yg namanya mengandung
        # substring 'Download Draft IA' (case-sensitive — match exactly as in
        # DL_FOLDER_NAME). Exact-name match tetap dicoba dulu (utk kompatibilitas
        # backward bila folder tanpa prefix).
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
    # v5.0: _dl_log_line append directly ke popup (main-thread only — called
    # from _start_download + _drain_queue dl_done/dl_error handlers, semuanya
    # main thread). Worker thread (_dl_worker) pakai ui_queue.put(('dl_log',
    # line)) -> _drain_queue routes ke popup.append (handler dl_log).
    def _dl_log_line(self, line):
        """Append line to DL log popup (main-thread only — direct append)."""
        self._ensure_dl_logwin().append(line)

    def _dl_clear(self):
        self._ensure_dl_logwin().clear()

    # ================= DOWNLOAD SJ GIS (v4.11) =================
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
        """v5.5: SATU SUMBER KEBENARAN port debug Chrome. Setiap kali port
        berubah (dimuat dari settings / ketemu Chrome hidup di port lain /
        auto-switch karena 9222 dipakai proses lain), panggil ini — sinkron ke:
          - self.sj_debug_port (label & pre-check UI)
          - os.environ['IA_DEBUG_PORT'] (SEMUA subprocess UI mewarisi env:
            download_sj_gis.py / unduh_xls_loop.py / filter_pembuat_data.py)
          - bot.DEBUG_PORT (tab Otomasi, dipakai in-process)
          - ui_settings.json (persist, supaya run berikutnya langsung benar)"""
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
        """Check Chrome DevTools — HONEST + MULTI-PORT (v5.5): cek port
        tersimpan dulu, lalu semua kandidat (9222/9223/9224/9225). Chrome
        hidup di port mana pun tetap terdeteksi. Port kebuka saja TIDAK cukup:
        Chrome harus menjawab /json/version (proses lain di port debug =
        penyebab klasik 'chrome not reachable' mengejut)."""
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
        """Launch Chrome debug — ROBUST + HONEST + AUTO-PORT (v5.5).
        ROOT CAUSE 'Chrome 9222 tidak terdeteksi padahal Chrome kebuka':
        Chrome TIDAK PERNAH error kalau gagal bind port debug — jendela tetap
        terbuka normal tapi DevTools tidak pernah aktif (port dipakai proses
        lain / diblokir policy perusahaan). Urutan baru:
          1. DevTools sudah hidup (port mana pun)? → tidak relaunch.
          2. DIAGNOSIS jujur: netstat+tasklist → log proses apa + PID yang
             duduk di tiap kandidat port (menjawab 'deep ada apa di 9222').
          3. Tutup chrome.exe debug lama (profil sama tanpa port = launch baru
             diteruskan ke instance lama → port tidak pernah aktif).
          4. Pilih port BEBAS pertama (9222→9225); 9222 dipakai proses lain →
             otomatis pindah port + log jelas.
          5. Launch + poll /json/version 30s di port terpilih; gagal = [FAIL]
             lengkap: pemilik port + reg query (policy) + perintah manual."""
        # 1) Sudah hidup di port mana pun? Jangan relaunch (session login aman).
        if self._sj_check_chrome():
            self._sj_log_line(f"[OK] Chrome debug sudah aktif di port {self.sj_debug_port} — tidak diluncurkan ulang.")
            self.sj_status_lbl.configure(text=f"Chrome {self.sj_debug_port} siap. Klik Mulai Download.")
            return
        # 2) DIAGNOSIS jujur — siapa yang duduk di kandidat port? Ini jawaban
        #    'deep ada apa': nama proses + PID ditampilkan apa adanya.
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
                capture_output=True, timeout=15)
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
                # FAIL — diagnosis lengkap & jujur (bukan 'coba lagi' tanpa arah).
                owner = port_owner(chosen)
                owner_msg = (f"yang duduk di port {chosen}: {owner[1]} (PID {owner[0]})"
                             if owner else "tidak ada yang listen di port itu (Chrome gagal bind / tidak jalan)")
                self._sj_log_line(
                    f"[FAIL] Chrome TIDAK menjawab http://127.0.0.1:{chosen}/json/version "
                    f"dalam 30 detik ({last_err}); {owner_msg}.\n"
                    f"  → Cek manual: buka http://127.0.0.1:{chosen}/json/version di browser "
                    "(harus tampil JSON berisi \"Chrome/...\").\n"
                    "  → Kalau Chrome kebuka tapi JSON tidak muncul:\n"
                    "     (1) tutup SEMUA Chrome (Task Manager → end task chrome.exe), "
                    "klik 'Buka Chrome Debug' lagi;\n"
                    "     (2) cek policy yang memblokir remote debugging (laptop kantor sering "
                    "memasang ini) — jalankan di CMD:\n"
                    "       reg query HKLM\\SOFTWARE\\Policies\\Google\\Chrome /v DevToolsRemoteDebuggingAllowed\n"
                    "     kalau nilainya 0 → debugging DIBLOKIR IT/admin — itu sebabnya port "
                    "tidak pernah aktif;\n"
                    "     (3) jalankan manual dan lihat error Chrome langsung:\n"
                    f"       chrome.exe --remote-debugging-port={chosen} --user-data-dir=\"C:\\ChromeDebugProfile\"")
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
        # v5.0: clear popup log window (replaces sj_text inline Text deletion).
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

    # ================= PEMINDAHAN DOKUMEN → FOLDER INDUK (v5.7) =================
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
        """Validasi → konfirmasi (jujur: hitung dulu file yang match) → thread."""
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
        self._sj_log_line(f"──── Pindah ke Folder Induk: {len(valid)} file (v5.8 trace) ────")
        threading.Thread(target=self._sj_move_worker, args=(src, induk),
                         daemon=True).start()

    def _sj_move_worker(self, src, induk):
        """v5.8: full trace + RIWAYAT section + history file. Jalan di thread.
        UI update via ui_queue ('sj_move_done') — TIDAK menyentuh widget dari
        thread."""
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

    # ================= KODE GAGAL CARD (v4.13) =================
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
                f"Chrome debugging TIDAK menjawab http://127.0.0.1:{p}/json/version.\n"
                "(cek jujur v5.5 — port kebuka saja tidak cukup, Chrome harus\n"
                " benar-benar merespon DevTools.)\n\n"
                "Klik tombol 'Buka Chrome Debug' — tombol sekarang: menutup dulu\n"
                "instance Chrome lama tanpa port, MENDIAGNOSIS siapa pemilik\n"
                "port (netstat), dan OTOMATIS pindah ke port bebas lain\n"
                "kalau 9222 dipakai proses lain.\n\n"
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
        # v4.13: clear previous failed list (a new run replaces last run's
        # failures; populated again when worker parses SJ_RESULT_FAIL marker).
        self._sj_set_failed_kodes([])
        # v5.0: auto-open popup log window + clear (replace inline sj_text).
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
               "IA_DEBUG_PORT": str(getattr(self, "sj_debug_port", 9222)),  # v5.5: port aktual (auto-switch)
               "PYTHONIOENCODING": "utf-8"}
        try:
            proc = subprocess.Popen(
                [sys.executable, self.sj_script_path],
                cwd=os.path.dirname(self.sj_script_path),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                env=env,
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
            # v4.13: parse machine-readable marker lines emitted by
            # download_sj_gis.py v8.13 at the end of main():
            #   'SJ_RESULT_OK: IT.2026.09.19805'
            #   'SJ_RESULT_FAIL: IT.2026.09.20451, IT.2026.09.20447'
            # Empty payload after the colon = none (e.g. 'SJ_RESULT_FAIL: ').
            # Only SJ_RESULT_FAIL is consumed by the UI (to populate Card 4).
            if line.startswith("SJ_RESULT_FAIL:"):
                fail_str = line[len("SJ_RESULT_FAIL:"):].strip()
                if fail_str:
                    failed = [k.strip() for k in fail_str.split(",") if k.strip()]
                else:
                    failed = []
                self.ui_queue.put(("sj_failed", failed))
            # parse [DONE] / [OK] / [FAIL] / [ERROR]
            # v5.2: detect new professional format (✅ Selesai / ❌) in addition
            # to legacy markers ([DONE] / [OK] / [FAIL] / [ERROR]).
            if "[DONE]" in line or "✅ Selesai" in line or " [OK] " in line or line.strip().endswith("[OK]"):
                self.ui_queue.put(("sj_ok", line))
            elif "[FAIL]" in line or "[ERROR]" in line or "❌" in line:
                self.ui_queue.put(("sj_fail", line))
        proc.wait()
        self.ui_queue.put(("sj_done", (None, total)))

    def _save_sj_settings(self):
        """Save last kodes + port debug ke ui_settings.json (merge)."""
        data = load_settings()
        data["sj_kodes"] = ", ".join(self.sj_kodes)
        data["sj_debug_port"] = getattr(self, "sj_debug_port", 9222)  # v5.5
        data["sj_doc_induk"] = getattr(self, "sj_doc_induk", "")    # v5.7
        data["sj_doc_src"] = getattr(self, "sj_doc_src", "")          # v5.7
        if not save_settings(data):
            self.log("Gagal menyimpan sj_kodes ke ui_settings.json.", "WARN")

    def _load_sj_settings(self):
        """Load last kodes + port debug + path pemindahan dokumen (v5.7)."""
        data = load_settings()
        # v5.5: port debug tersimpan (hasil auto-switch run terakhir).
        try:
            self.sj_debug_port = int(data.get("sj_debug_port") or 9222)
        except Exception:
            self.sj_debug_port = 9222
        # v5.7: path pemindahan dokumen (kosong = belum pernah diset).
        self.sj_doc_induk = (data.get("sj_doc_induk") or "").strip()
        self.sj_doc_src = (data.get("sj_doc_src") or "").strip()
        if hasattr(self, "sj_doc_induk_lbl"):
            self._sj_refresh_doc_lbls()
        kodes = (data.get("sj_kodes") or "").strip()
        if kodes:
            self.sj_kodes_text.delete("1.0", "end")
            self.sj_kodes_text.insert("1.0", kodes)
            self._sj_count_kodes()

    # ================= SCREEN SHOT POWER BI (v4.14) =================
    def _ss_detect_script(self):
        """Auto-detect app.py path: ../4. Screen Shot Power BI/ relative to this file.

        Returns True if app.py is found, False otherwise. Sets self.ss_script_path.
        """
        base = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.join(base, "..", "4. Screen Shot Power BI", "app.py"),
            os.path.join(base, "4. Screen Shot Power BI", "app.py"),
            os.path.join(base, "app.py"),
        ]
        for c in candidates:
            c = os.path.normpath(c)
            if os.path.isfile(c):
                self.ss_script_path = c
                return True
        self.ss_script_path = None
        return False

    def _ss_load_config(self):
        """Load config.json from app.py folder, populate form fields.

        Called at end of _build_ui() after _ss_detect_script(). If script not
        detected, leaves form fields at their defaults (empty / 'PNG').
        """
        if not self.ss_script_path:
            # leave defaults; user can fill manually
            self.ss_format_var.set("PNG")
            self.ss_output_var.set("")
            return
        cfg_path = os.path.join(os.path.dirname(self.ss_script_path), "config.json")
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception as e:
            self._ss_log_line(f"[WARNING] Gagal load config.json: {e}")
            return
        self.ss_url_var.set(cfg.get("powerbi_url", ""))
        self.ss_pages_var.set(cfg.get("page", "19,20,21,22"))
        # output_dir default = folder 'output' di sebelah app.py
        default_out = os.path.join(os.path.dirname(self.ss_script_path), "output")
        self.ss_output_var.set(cfg.get("output_dir", default_out) or default_out)
        self.ss_format_var.set(str(cfg.get("output_format", "PNG")).upper())
        self.ss_restos_text.delete("1.0", "end")
        self.ss_restos_text.insert("1.0", cfg.get("restos", "4217\nDPKLIM\nMTR\nBSD"))
        self.ss_opt_sequential.set(bool(cfg.get("opt_sequential_page_nav", True)))
        self.ss_opt_reuse.set(bool(cfg.get("opt_reuse_stable_screenshot", True)))
        self.ss_opt_merge.set(bool(cfg.get("opt_merge_final_stability", True)))
        self.ss_opt_light.set(bool(cfg.get("opt_light_recovery", True)))
        self.ss_opt_force.set(bool(cfg.get("opt_force_click_next_page", True)))

    def _ss_save_config(self):
        """Save form values to config.json (in app.py folder) before running.

        Merges with existing keys (preserves viewport / timing / etc).
        """
        if not self.ss_script_path:
            return
        cfg_path = os.path.join(os.path.dirname(self.ss_script_path), "config.json")
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        cfg["powerbi_url"] = self.ss_url_var.get().strip()
        cfg["page"] = self.ss_pages_var.get().strip()
        cfg["output_dir"] = self.ss_output_var.get().strip()
        cfg["output_format"] = self.ss_format_var.get().strip().upper()
        cfg["restos"] = self.ss_restos_text.get("1.0", "end").strip()
        cfg["opt_sequential_page_nav"] = bool(self.ss_opt_sequential.get())
        cfg["opt_reuse_stable_screenshot"] = bool(self.ss_opt_reuse.get())
        cfg["opt_merge_final_stability"] = bool(self.ss_opt_merge.get())
        cfg["opt_light_recovery"] = bool(self.ss_opt_light.get())
        cfg["opt_force_click_next_page"] = bool(self.ss_opt_force.get())
        try:
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self._ss_log_line(f"[WARNING] Gagal simpan config.json: {e}")

    def _ss_change_output(self):
        """Browse for output folder."""
        initial = self.ss_output_var.get().strip()
        if not initial or not os.path.isdir(initial):
            initial = (os.path.dirname(self.ss_script_path)
                       if self.ss_script_path else os.getcwd())
        folder = filedialog.askdirectory(
            title="Pilih folder output", initialdir=initial)
        if folder:
            self.ss_output_var.set(folder)

    def _ss_open_output(self):
        """Open output folder in OS file explorer. Creates folder if not exists."""
        folder = self.ss_output_var.get().strip()
        if not folder:
            messagebox.showwarning(APP_TITLE, "Folder output belum diatur.", parent=self)
            return
        if not os.path.isdir(folder):
            try:
                os.makedirs(folder, exist_ok=True)
            except Exception as e:
                messagebox.showwarning(APP_TITLE, f"Tidak bisa membuat folder output:\n{folder}\n{e}", parent=self)
                return
        try:
            if sys.platform == "win32":
                try:
                    os.startfile(folder)
                except Exception:
                    subprocess.Popen(["explorer", folder])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception:
            pass

    def _ss_clear(self):
        # v5.0: clear popup log window (replaces ss_text inline Text deletion).
        self._ensure_ss_logwin().clear()

    def _ss_log_line(self, line):
        """Append a line to the SS log popup (thread-safe via ui_queue ->
        _drain_queue ss_log handler -> popup.append)."""
        self.ui_queue.put(("ss_log", line))

    def _ss_test_log(self):
        """Test: push 8 dummy lines to verify the SS log popup works.

        v5.0: 'Test Log' button dihapus dari UI (sebelumnya di Card 3 log
        button row). Method ini dipertahankan utk diagnostic manual (call via
        console/script). Routes directly ke popup (bukan via ui_queue) utk
        immediate feedback. show()+clear() utk mulai fresh.
        """
        win = self._ensure_ss_logwin()
        win.show()
        win.clear()
        win.append("===== TEST LOG: verifikasi widget log =====")
        for i in range(1, 6):
            win.append(
                f"[TEST {i}/5] Log widget test line - jika ini keliatan, log jalan.")
        win.append(
            "[TEST] Jika 6 baris di atas keliatan, masalahnya di subprocess (app.py --cli).")
        win.append(
            "[TEST] Kalau nggak keliatan, masalahnya di ss_logwin popup atau _drain_queue.")

    def _ss_restos_wheel(self, e):
        steps = _wheel_steps(e)
        if steps:
            try:
                self.ss_restos_text.yview_scroll(steps, "units")
            except Exception:
                pass

    # v5.0: _ss_text_wheel DIHAPUS — scrolled ss_text inline log widget yang
    # sudah dihapus (Card 3 removed). Wheel scroll utk popup Text widget
    # sudah ditangani oleh lambda binding di SimpleLogPopup.__init__.

    def _start_ss(self):
        """Validate form + save config + launch `app.py --cli` subprocess."""
        if self.ss_running:
            return
        if not self._ss_detect_script():
            messagebox.showwarning(
                APP_TITLE,
                "app.py tidak ditemukan di folder '4. Screen Shot Power BI'.\n"
                "Pastikan folder berdampingan dengan '2. Import IA'.",
                parent=self)
            return
        if not self.ss_url_var.get().strip():
            messagebox.showwarning(APP_TITLE, "Power BI URL belum diisi.", parent=self)
            return
        if not self.ss_pages_var.get().strip():
            messagebox.showwarning(
                APP_TITLE, "Pages belum diisi (mis. 19,20,21,22).", parent=self)
            return
        restos = [r.strip() for r in self.ss_restos_text.get("1.0", "end").splitlines()
                  if r.strip()]
        if not restos:
            messagebox.showwarning(APP_TITLE, "Daftar resto masih kosong.", parent=self)
            return
        # save config.json before launching (so subprocess reads latest values)
        self._ss_save_config()
        self.ss_running = True
        self.ss_stop.clear()
        self.ss_start_btn.configure(state="disabled")
        self.ss_stop_btn.configure(state="normal")
        self.ss_progress["value"] = 0
        self.ss_progress["maximum"] = 1
        self.ss_counter_lbl.configure(text="0 / 0")
        self.ss_status_lbl.configure(
            text=f"Berjalan — {len(restos)} resto × pages {self.ss_pages_var.get()}")
        # v5.0: auto-open popup log window + clear (replace inline ss_text).
        self._ensure_ss_logwin().clear()
        self._ensure_ss_logwin().show()
        self._ss_log_line(
            f"===== Mulai Screen Shot Power BI: pages={self.ss_pages_var.get()} "
            f"| resto={len(restos)} =====")
        threading.Thread(target=self._ss_worker, daemon=True).start()

    def _stop_ss(self):
        """Request stop: set threading.Event + terminate subprocess gracefully."""
        if not self.ss_running:
            return
        self.ss_stop.set()
        self.ss_stop_btn.configure(state="disabled")
        self.ss_status_lbl.configure(text="Menghentikan...")
        proc = self.ss_proc

        def _graceful():
            try:
                if proc is not None and proc.poll() is None:
                    proc.terminate()
            except Exception:
                pass
        threading.Thread(target=_graceful, daemon=True).start()

    def _ss_worker(self):
        """Run app.py --cli as subprocess, read stdout, push to ui_queue.

        Parses machine-readable markers emitted by run_cli() in app.py:
          'PROGRESS: <cur>/<total> <label>' -> ('ss_progress', (cur, tot, label))
          'DONE: success=<N> failed=<N>'    -> ('ss_done', (success, failed))
          any other line                    -> ('ss_log', line)
        """
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        # Track whether app.py emitted a DONE marker so we can detect crashes.
        self._ss_done_seen = False
        try:
            proc = subprocess.Popen(
                [sys.executable, self.ss_script_path, "--cli"],
                cwd=os.path.dirname(self.ss_script_path),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                env=env,
            )
        except Exception as e:
            self.ui_queue.put(("ss_log", f"[ERROR] Gagal menjalankan app.py: {e}"))
            self.ui_queue.put(("ss_done", (0, 0)))
            return
        self.ss_proc = proc
        for line in proc.stdout:
            line = line.rstrip("\r\n")
            self.ui_queue.put(("ss_log", line))
            if line.startswith("PROGRESS:"):
                m = re.search(r"PROGRESS:\s*(\d+)/(\d+)\s*(.*)", line)
                if m:
                    cur = int(m.group(1))
                    tot = int(m.group(2))
                    label = m.group(3)
                    self.ui_queue.put(("ss_progress", (cur, tot, label)))
            elif line.startswith("DONE:"):
                m = re.search(r"DONE:\s*success=(\d+)\s*failed=(\d+)", line)
                if m:
                    success = int(m.group(1))
                    failed = int(m.group(2))
                    self._ss_done_seen = True
                    self.ui_queue.put(("ss_done", (success, failed)))
            # Check stop between lines (best-effort; subprocess terminate
            # is the real stop mechanism in _stop_ss).
            if self.ss_stop.is_set():
                try:
                    proc.terminate()
                except Exception:
                    pass
                break
        proc.wait()
        exit_code = proc.returncode
        # If process crashed (non-zero exit) and no DONE marker was seen,
        # surface the failure in the log so the user sees the traceback.
        if exit_code != 0 and not self._ss_done_seen:
            self.ui_queue.put(("ss_log", f"[ERROR] app.py exited with code {exit_code}. Lihat log di atas untuk traceback."))
        # Always emit a final ss_done (None, None) if no DONE marker was seen,
        # so the UI re-enables the Start button.
        self.ui_queue.put(("ss_done", (None, None)))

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
        # v5.0: auto-open popup log window + clear (replace inline dl_text).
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
        unduh_code = None  # v5.9: exit code ASLI tahap [UNDUH]
        env = {**os.environ, "IA_UI_MODE": "1", "IA_FILTER_BRANCHES": self.dl_branches, "PYTHONIOENCODING": "utf-8"}
        for path, prefix in stages:
            self.ui_queue.put(("dl_log", f"{prefix} Menjalankan: {os.path.basename(path)}"))
            try:
                proc = subprocess.Popen(
                    [sys.executable, path],
                    cwd=os.path.dirname(path),
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", bufsize=1,
                    env=env,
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
            # v5.9: PROPAGASI exit code tahap [UNDUH]. Dulu 'dl_done' selalu
            # kode 0 (overall_ok cuma false kalau user STOP) → log popup
            # menampilkan 'SELESAI (kode 0) — OK 0, GAGAL 0' padahal script
            # gagal total ('0 transaksi terbaca' exit 1). Sekarang kode yang
            # ditampilkan = kode exit script unduh yang sebenarnya.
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
        # v5.9: kalau tahap [UNDUH] exit != 0 tapi counter line tidak terparse,
        # tampilkan minimal kode error yang jujur (bukan 'kode 0').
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

    # v5.0: popup log windows untuk DL, SJ, SS tabs. Lazy-init pattern sama
    # seperti _ensure_logwin (Otomasi tab, ProcessLogWindow). Hidden by default
    # (withdraw in __init__), shown via _show_*_logwin (button click) atau
    # auto-open di _start_download/_start_sj_download/_start_ss. Reusable
    # (withdraw on close, deiconify on show — NOT destroyed).
    def _ensure_dl_logwin(self):
        if self.dl_logwin is None or not self.dl_logwin.winfo_exists():
            self.dl_logwin = SimpleLogPopup(self, "Log Download Draft IA")
        return self.dl_logwin

    def _ensure_sj_logwin(self):
        if self.sj_logwin is None or not self.sj_logwin.winfo_exists():
            self.sj_logwin = SimpleLogPopup(self, "Log Download SJ GIS")
        return self.sj_logwin

    def _ensure_ss_logwin(self):
        if self.ss_logwin is None or not self.ss_logwin.winfo_exists():
            self.ss_logwin = SimpleLogPopup(self, "Log Screen Shot Power BI")
        return self.ss_logwin

    def _show_dl_logwin(self):
        self._ensure_dl_logwin().show()

    def _show_sj_logwin(self):
        self._ensure_sj_logwin().show()

    def _show_ss_logwin(self):
        self._ensure_ss_logwin().show()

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
                    # v5.0: route ke popup log window (replaces inline dl_text
                    # which was 0px invisible).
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
                    # v5.0: append 'Selesai' ke popup (replaces inline dl_text).
                    self._ensure_dl_logwin().append(f"===== SELESAI (kode {code}) — OK {succ}, GAGAL {fail} =====")
                elif a == "dl_error":
                    self.dl_running = False
                    self.dl_start_btn.configure(state="normal")
                    self.dl_stop_btn.configure(state="disabled")
                    self.dl_skip_cb.configure(state="normal")
                    self._detect_dl_folder_state_only()
                    self.dl_status_lbl.configure(text="Gagal. Lihat log popup.")
                    # v5.0: append error ke popup (replaces inline dl_text).
                    self._ensure_dl_logwin().append(f"!!!!! {item[1]}")
                # ---- Download SJ GIS (v4.11) ----
                elif a == "sj_log":
                    # v5.0: route ke popup log window (replaces inline sj_text).
                    self._ensure_sj_logwin().append(item[1])
                elif a == "sj_move_done":
                    # v5.7: pemindahan dokumen selesai — aktifkan lagi tombol +
                    # tampilkan ringkasan di status label.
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
                    # v4.13: payload = list of failed kode strings (diparse dari
                    # marker 'SJ_RESULT_FAIL:' line oleh _sj_worker). Populate
                    # Card 4 'Kode Gagal'. Empty list -> placeholder text.
                    failed_list = item[1]
                    self._sj_set_failed_kodes(failed_list)
                elif a == "sj_done":
                    _, total = item[1]
                    self.sj_running = False
                    self.sj_start_btn.configure(state="normal")
                    self.sj_stop_btn.configure(state="disabled")
                    self.sj_progress["value"] = total if total else 0
                    self.sj_status_lbl.configure(text="Selesai — lihat log popup untuk detail")
                    # v5.0: append 'Selesai' ke popup (replaces inline sj_text).
                    self._ensure_sj_logwin().append("===== Selesai =====")
                # ---- Screen Shot Power BI (v4.14) ----
                elif a == "ss_log":
                    # v5.0: route ke popup log window (replaces inline ss_text).
                    self._ensure_ss_logwin().append(item[1])
                elif a == "ss_progress":
                    cur, tot, label = item[1]
                    self.ss_progress["maximum"] = max(tot, 1)
                    self.ss_progress["value"] = cur
                    self.ss_counter_lbl.configure(text=f"{cur} / {tot}")
                    self.ss_status_lbl.configure(text=f"{cur}/{tot} — {label}")
                elif a == "ss_done":
                    success, failed = item[1]
                    self.ss_running = False
                    self.ss_start_btn.configure(state="normal")
                    self.ss_stop_btn.configure(state="disabled")
                    if success is not None:
                        self.ss_status_lbl.configure(
                            text=f"Selesai — {success} berhasil, {failed} gagal. Lihat log popup.")
                        # v5.0: append 'Selesai' ke popup (replaces inline ss_text).
                        self._ensure_ss_logwin().append(
                            f"===== Selesai: {success} berhasil, {failed} gagal =====")
                    else:
                        # No DONE marker seen (subprocess terminated early or
                        # crashed without emitting DONE). Show 'Dihentikan'.
                        self.ss_status_lbl.configure(text="Dihentikan")
                        # v5.0: surface di popup juga (supaya user tau kenapa
                        # ga ada 'Selesai' line).
                        self._ensure_ss_logwin().append("===== Dihentikan =====")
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
        self.ss_stop.set()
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
        try:
            if self.ss_proc is not None and self.ss_proc.poll() is None:
                self.ss_proc.terminate()
        except Exception:
            pass
        # v5.0: destroy popup log windows (DL, SJ, SS). Reusable popups withdraw
        # on hide() — but on app close, destroy them so tidak ada dangling
        # Toplevel references after main Tk window destroyed.
        for win in (self.dl_logwin, self.sj_logwin, self.ss_logwin):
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
        # v5.4: selenium di-import LOKAL di sini (bukan di level atas file) —
        # import selenium itu BERAT (2-10 detik cold start Windows); UI harus
        # muncul cepat saat MULAI.bat dijalankan. Ini satu-satunya pemakai
        # webdriver/Options di ui_app.py.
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
    print(f"=== {APP_TITLE} — ui_app.py v5.7 (pasangan accurate_bot.py v4.12) ===")
    app = AutoImportApp()
    app.mainloop()