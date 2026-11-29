# Inventory Adjusment Tools

Kumpulan tool otomatisasi untuk **Accurate Online** + **Power BI**. Dijalankan dari satu UI terpadu.

## Cara Pakai

### 1. Setup (sekali saja)
Jalankan `SETUP.bat` di root folder. Ini install semua dependencies:
- selenium, openpyxl, xlrd (Accurate automation + Excel)
- playwright + Chromium browser (Power BI screenshot)
- Pillow (image processing)

### 2. Jalankan (setiap kali)
Jalankan `MULAI.bat` di root folder. UI kebuka dengan 5 tab:

| Tab | Tool | Fungsi |
|-----|------|--------|
| Otomasi | Import IA | Import Inventory Adjustment ke Accurate (UI Tkinter + Selenium) |
| Database COA & Keterangan | View DB Excel | Lihat/muat database COA + Keterangan |
| Download Draft IA | unduh_xls_loop.py | Download draf IA per transaksi (filter + unduh XLS) |
| Download SJ GIS | download_sj_gis.py | Download Surat Jalan dari Pemindahan Barang (search kode → klik → download + rename) |
| Screen Shot Power BI | app.py V16 | Screenshot dashboard Power BI per page × per resto |

## Struktur Folder

```
Inventory-Adjusment/
├── MULAI.bat              ← ENTRY POINT (buka UI 5 tab)
├── SETUP.bat              ← One-time install dependencies
├── README.md
├── 1. Download Draft IA/  ← Tool 1: filter + unduh XLS draf IA
│   ├── unduh_xls_loop.py
│   └── filter_pembuat_data.py
├── 2. Import IA/           ← Tool 2: UI utama + Import IA bot
│   ├── ui_app.py           (UI 5 tab — v4.15, entry point langsung)
│   ├── accurate_bot.py     (Import IA logic)
│   └── ui_settings.json    (saved settings)
├── 3. Download SJ GIS/     ← Tool 3: download SJ dari Pemindahan Barang
│   ├── download_sj_gis.py  (v8.13 — env var support)
│   ├── DETEKSI_HALAMAN.py  (diagnostic)
│   ├── DETEKSI_HALAMAN.js  (diagnostic — paste to console)
│   └── JALANKAN_DETEKSI.bat (diagnostic launcher)
└── 4. Screen Shot Power BI/ ← Tool 4: screenshot Power BI dashboard
    ├── app.py              (V16 — + --cli mode for UI subprocess)
    ├── config.json         (Power BI URL, pages, restos, options)
    ├── requirements.txt    (playwright, Pillow)
    ├── README_V16.txt
    └── build_exe.bat       (packaging to .exe — niche)
```

Plus `tests/` — bukti end-to-end fix (mock Accurate + harness 3 fase:
reproduksi bug dengan script lama → bukti fix 12/12 unduhan → diagnostik
grid kosong). Jalankan `python tests/run_e2e.py` (lihat `tests/README.md`).

## Tool Details

### 1. Download Draft IA
Download file Excel draf Penyesuaian Persediaan per transaksi dari Accurate Online, dengan filter "Pembuat Data". Pakai Selenium + Chrome Remote Debugging.
- **Via UI:** Tab "Download Draft IA" → setup cabang → Mulai
- **Standalone (optional):** `python unduh_xls_loop.py` (perlu Chrome debugging — port auto-detect 9222-9225)

### 2. Import IA
Import Inventory Adjustment ke Accurate Online. UI Tkinter + Selenium, dengan mapping COA & Keterangan dari database Excel.
- **Via UI:** Tab "Otomasi" → pilih database + folder + tanggal → pilih mode (Simpan Approve / Draft / Hanya Import)

### 3. Download SJ GIS
Download Surat Jalan dari modul Pemindahan Barang Accurate Online. Search kode SJ → klik baris → buka detail → download dokumen + rename ke `{kode}_{tanggal}_{cabang}.ext`.
- **Via UI:** Tab "Download SJ GIS" → paste kodes → Mulai
- **Standalone (optional):** `python download_sj_gis.py` (prompts for kodes via stdin)
- **Pindah ke Folder Induk (v5.7):** setelah download, klik "Simpan Alamat Induk" (folder berisi folder resto: MLGPAR, BKSSUD, ...) + "Pilih Folder Sumber" → "Pindahkan ke Folder Induk". Nama file sudah menyimpan alamat lengkap: `IT.2026.10.00510_01-10-2026_B.1001.MLGPAR.pdf` → `[induk]/MLGPAR/2026/10.OKTOBER/1/`. Folder tujuan dibuat otomatis; file yang sudah ada di tujuan di-SKIP (tidak ditimpa); nama yang tidak match pola di-SKIP + alasan. Kedua path persist di `ui_settings.json`.

### 4. Screen Shot Power BI
Screenshot dashboard Power BI per page × per resto. Pakai Playwright (headless Chromium). Output PNG/PDF di folder output.
- **Via UI:** Tab "Screen Shot Power BI" → isi Power BI URL + pages + restos → Mulai
- **Standalone (optional):** `python app.py` (original Tk UI standalone)
- **Setup Playwright:** `SETUP.bat` handles install. Atau manual: `pip install playwright && playwright install chromium`

## Persyaratan Umum

- **Python 3.10+**
- **Google Chrome** terpasang (untuk tool 1, 2, 3)
- **Chromium** (auto-install via Playwright untuk tool 4)
- Jalankan `SETUP.bat` sekali untuk install semua dependencies

## Chrome Remote Debugging (Tool 1, 3)

Tool 1 (Download Draft IA) dan Tool 3 (Download SJ GIS) butuh Chrome dengan remote debugging.

**PENTING:** Selama tool berjalan, JANGAN:
- Close Chrome debugging window
- Navigate away dari halaman Accurate
- Minimize Chrome (jika tanpa anti-throttle flags)

**Dengan anti-throttle flags (v5.1+):** Chrome debugging window aman di-background
(switch ke app lain OK). Flags: `--disable-background-timer-throttling`
`--disable-backgrounding-occluded-windows` `--disable-renderer-backgrounding`

```
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\ChromeDebugProfile" ^
  --disable-background-timer-throttling ^
  --disable-backgrounding-occluded-windows ^
  --disable-renderer-backgrounding ^
  "https://accurate.id"
```
Login Accurate sekali di Chrome tersebut (session persist di `C:\ChromeDebugProfile`). Setelah itu, tool auto-attach ke Chrome yang sudah login.

**Port 9222 dipakai proses lain?** (UI menampilkan "Chrome 9222: ✗" padahal jendela
Chrome kebuka) — UI v5.5 otomatis meluncurkan Chrome debug di port bebas
berikutnya (9223/9224/9225), dan SEMUA tool mengikuti port itu: Import IA
(bot.DEBUG_PORT), Download Draft IA + Download SJ GIS (env IA_DEBUG_PORT).
Port tersimpan di `ui_settings.json` dan ditampilkan di label Chrome.
Script standalone juga auto-detect (scan 9222-9225).

**Tip:** Tab "Download SJ GIS" di UI punya tombol "Buka Chrome Debug" yang
launch Chrome otomatis dengan anti-throttle flags + pemilihan port bebas.

## Shortcut Sekali Klik - Buka Chrome Debug (tanpa buka aplikasi)

Tidak mau buka `MULAI.bat` cuma untuk nyalakan Chrome debugging?
Double-click saja **`BUKA_CHROME_DEBUG.bat`** (di folder utama repo).
Script ini replika persis tombol "Buka Chrome Debug" di UI, dan **STANDALONE 100%** —
tidak butuh `chrome_debug.ps1`, tidak butuh Python, tidak butuh PowerShell script-file
(aman dari blokir execution policy laptop kantor):

1. Chrome debug sudah hidup di 9222-9225? → tidak di-launch ulang (session login aman).
2. Cari `chrome.exe` otomatis (Program Files / x86 / LOCALAPPDATA / PATH).
3. Tutup instance `ChromeDebugProfile` lama yang tanpa port (penyebab klasik "port tidak pernah aktif").
4. Pilih port bebas pertama (9222 → 9223 → 9224 → 9225, auto-switch kalau 9222 dipakai proses lain).
5. Launch Chrome + anti-throttle flags + buka `https://accurate.id`.
6. Cek `/json/version` sampai 30 detik → `[OK]` atau `[FAIL]` + diagnosis lengkap.
7. Port tersimpan ke `ui_settings.json` (opsional, kalau PowerShell tidak diblokir) → UI ikut port itu.

**Biar makin sekali klik:** klik kanan `BUKA_CHROME_DEBUG.bat` → **Send to → Desktop (create shortcut)**.
Chrome debug jadi bisa dinyalakan langsung dari desktop, tanpa buka aplikasi sama sekali.

**Chrome tidak terbuka saat double-click?** Cek urut ini:

1. **SmartScreen** — muncul "Windows protected your PC"? Klik **More info → Run anyway**,
   atau klik kanan file → **Properties** → centang **Unblock** → OK (cukup sekali).
2. **Jangan jalankan dari dalam ZIP** — ekstrak dulu ke folder biasa
   (mis. `C:\Inventory-Adjusment\`), baru double-click .bat-nya.
3. **Window hitam sekarang TIDAK tutup sendiri saat error** — baca pesannya:
   - `chrome.exe TIDAK DITEMUKAN` → Chrome tidak ada di lokasi standar (pakai shortcut manual di bawah, cek path via `chrome://version`).
   - `[FAIL] Chrome TIDAK menjawab...` → ikuti solusi yang tampil di layar (paling sering: tutup SEMUA Chrome lalu klik lagi; atau policy kantor memblokir debugging).
4. Kalau tetap gagal, screenshot pesan di window hitam itu dan laporkan.

(`chrome_debug.ps1` tetap ada sebagai versi PowerShell ber-diagnosis-detail — opsional, tidak diperlukan .bat.)

**Alternatif ultra-simpel (port fix 9223):** buat shortcut manual ke Chrome dengan argumen:

```
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9223 --user-data-dir="C:\ChromeDebugProfile" --no-first-run --no-default-browser-check --hide-crash-restore-bubble --disable-background-timer-throttling --disable-backgrounding-occluded-windows --disable-renderer-backgrounding "https://accurate.id"
```

(Klik kanan desktop → New → Shortcut → paste baris di atas → beri nama "Chrome Debug".
Kalau shortcut tidak bereaksi sama sekali, path chrome.exe salah — cek lokasi asli di
`chrome://version` kolom "Executable Path" lalu sesuaikan. Kekurangan: port fix 9223 tanpa
auto-detect & tanpa diagnosis — kalau 9223 dipakai proses lain, pakai `BUKA_CHROME_DEBUG.bat`.)

## Cara Download & Update

1. Download ZIP repo: https://github.com/anandategarch/Inventory-Adjusment/archive/refs/heads/main.zip
2. Ekstrak
3. Jalankan `SETUP.bat` (sekali)
4. Jalankan `MULAI.bat` (setiap kali)

## Changelog

- **v7.4 / ui v5.9 / tests/** (unduh_xls_loop / ui_app / E2E proof): FIX bug "Download Draft IA — 0 transaksi terbaca + no such element: btnRefresh/btnToggleList". Akar masalah GANDA: (1) `find_list_frame` cuma scan window handle aktif + iframe level-1 (grid di tab lain / iframe bertingkat tidak pernah ketemu — padahal `filter_pembuat_data.py` sudah punya `find_list_tab()` iterasi semua handle); (2) `hard_reset_list` cari tombol via `find_element` di top document saja, padahal `btnRefresh`/`btnToggleList` hidup DI DALAM iframe (bukti: accurate_bot.py harus pakai JS recursing-iframe); (3) bug cross-realm `instanceof` di `JS_VIS` — elemen iframe selalu dianggap invisible → semua JS scan iframe gagal diam-diam; (4) UI tampil "SELESAI (kode 0)" padahal exit 1 + counter OK/GAGAL selalu 0/0 (exit code tidak dipropagasikan + format output tidak match parser UI). Fix: `JS_LOCATE_GRID` (scan rekursif depth≤4) + `find_list_frame` multi-tab; `hard_reset_list` 3-layer (deep-scan tombol refresh → btnToggleList → reload tab last resort); pesan error jujur (bedakan "grid ADA tapi 0 baris" vs "grid tidak ditemukan" + dump diagnostik semua tab); `JS_VIS` cross-realm fix; marker `SIKLUS i/n` / `SIKLUS SELESAI` / `[ERROR] E_XXX :` / `Berhasil diunduh : N` (parser UI kini jalan); UI v5.9 propagasi exit code asli. **BUKTI: `tests/run_e2e.py` — 20/20 PASS** (FASE 1 reproduksi error user persis dengan script lama; FASE 2 script baru 12/12 transaksi diunduh + rename suffix di mock Accurate grid-iframe-bertingkat + tab pengganggu; FASE 3 grid kosong gagal jujur exit 1). Lihat `tests/README.md`.
- **Shortcut** (BUKA_CHROME_DEBUG.bat + chrome_debug.ps1): Chrome debugging SEKALI KLIK tanpa buka aplikasi — replika tombol "Buka Chrome Debug" (auto-port 9222-9225, anti-throttle flags, tutup instance lama tanpa port, cek /json/version 30s + diagnosis, sinkron port ke ui_settings.json tanpa BOM). Lihat bagian "Shortcut Sekali Klik".
- **v5.7** (ui_app.py): FITUR BARU tab Download SJ GIS — "Pindahkan ke Folder Induk": parse alamat dari nama file (`IT.YYYY.MM.NNNNN_DD-MM-YYYY_B.xxxx.RESTO.ext` → `[induk]/RESTO/TAHUN/MM.BULAN/HARI/`), tombol Simpan Alamat Induk + Pilih Folder Sumber + Pindahkan, folder dibuat otomatis, konflik skip (tidak menimpa), nama tidak match skip + alasan, log per file + ringkasan. Terbukti dengan uji parser + pemindahan file nyata + uji konflik run-2.
- **v4.12/ui v5.6** (accurate_bot/ui_app): fix kritis 'Gagal upload: module selenium.webdriver.support has no attribute expected_conditions' (bug proxy EC lazy-import; terbukti dengan Selenium asli + Chromium asli attach port 9222).
- **v9.4 / v7.3 / v8.17 / DETEKSI v2.1** (filter_pembuat_data / unduh_xls_loop / download_sj_gis / DETEKSI_HALAMAN): standalone AUTO-DETECT PORT 9222-9225 — Chrome yang hidup di 9223 tetap ketemu walau script dijalankan tanpa UI. Hint error kini menampilkan port aktual + nama tombol baru ('Buka Chrome Debug').
- **v5.5** (ui_app.py): deep diagnosis port (netstat+tasklist di log — menjawab "ada apa di 9222") + AUTO PORT-SWITCH: kalau 9222 dipegang proses lain, Chrome debug diluncurkan di 9223/9224/9225. Port disinkronkan ke semua tab & subprocess (Import IA, Draft IA, SJ GIS) + persist di `ui_settings.json`.
- **v5.1** (ui_app.py): Chrome anti-throttle flags di `_sj_launch_chrome` (`--disable-background-timer-throttling`, `--disable-backgrounding-occluded-windows`, `--disable-renderer-backgrounding`). Chrome aman di-background selama tool berjalan. README update "stay on Chrome" guidance.
- **v7** (unduh_xls_loop.py): `HARD_RESET_EVERY_N` 8→4 (E_ROW bisa terjadi di #5/#7 sebelum reset #8). Failure-triggered hard reset — setiap transaksi gagal (E_ROW, E_PRINT, dll) di-reset grid sebelum lanjut ke transaksi berikutnya.
- **v4.14** (ui_app.py): 5 tab unified UI (Otomasi + Database + Download Draft IA + Download SJ GIS + Screen Shot Power BI)
- **v8.13** (download_sj_gis.py): env var support + Kode Gagal retry feature
- **V16** (app.py): reliability fix + --cli mode for UI subprocess
