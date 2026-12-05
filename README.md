# Inventory Adjusment Tools

Kumpulan tool otomatisasi untuk **Accurate Online**, dijalankan dari satu UI terpadu (4 tab).

## Cara Pakai

### 1. Setup (sekali saja)
Jalankan `SETUP.bat` di root folder. Ini menginstall dependencies:
- selenium, openpyxl, xlrd

### 2. Jalankan (setiap kali)
Jalankan `MULAI.bat` — UI langsung terbuka **tanpa jendela CMD** (memakai `pythonw`).
Bila `pythonw` tidak tersedia, otomatis fallback ke `python` biasa.

| Tab | Tool | Fungsi |
|-----|------|--------|
| Otomasi | Import IA | Import Inventory Adjustment ke Accurate (UI Tkinter + Selenium) |
| Database COA & Keterangan | View DB Excel | Lihat/muat database COA + Keterangan |
| Download Draft IA | unduh_xls_loop.py | Download draf IA per transaksi (filter + unduh XLS) |
| Download SJ GIS | download_sj_gis.py | Download Surat Jalan dari Pemindahan Barang (search kode → download + rename) |

## Struktur Folder

```
Inventory-Adjusment/
├── MULAI.bat              ← ENTRY POINT (buka UI 4 tab, tanpa jendela CMD)
├── SETUP.bat              ← Install dependencies (sekali saja)
├── BUKA_CHROME_DEBUG.bat  ← Nyalakan Chrome debugging tanpa buka aplikasi
├── README.md
├── 1. Download Draft IA/  ← Tool 1: filter + unduh XLS draf IA
│   ├── unduh_xls_loop.py
│   └── filter_pembuat_data.py
├── 2. Import IA/           ← Tool 2: UI utama + Import IA bot
│   ├── ui_app.py           (UI 4 tab — entry point)
│   ├── accurate_bot.py     (Import IA logic)
│   └── ui_settings.json    (saved settings)
├── 3. Download SJ GIS/     ← Tool 3: download SJ dari Pemindahan Barang
│   ├── download_sj_gis.py
│   ├── DETEKSI_HALAMAN.py  (diagnostic)
│   ├── DETEKSI_HALAMAN.js  (diagnostic — paste ke console)
│   └── JALANKAN_DETEKSI.bat
└── tests/                  ← E2E test (mock Accurate + Chrome headless)
```

## Tool Details

### 1. Download Draft IA
Download file Excel draf Penyesuaian Persediaan per transaksi dari Accurate Online, dengan filter "Pembuat Data". Pakai Selenium + Chrome Remote Debugging.
- **Via UI:** Tab "Download Draft IA" → isi cabang → Mulai
- **Standalone (opsional):** `python unduh_xls_loop.py` (Chrome debug auto-detect port 9222-9225)

### 2. Import IA
Import Inventory Adjustment ke Accurate Online. UI Tkinter + Selenium, dengan mapping COA & Keterangan dari database Excel.
- **Via UI:** Tab "Otomasi" → pilih database + folder + tanggal → pilih mode (Simpan Approve / Draft / Hanya Import)

### 3. Download SJ GIS
Download Surat Jalan dari modul Pemindahan Barang Accurate Online. Search kode SJ → buka detail → download dokumen → rename ke `{kode}_{tanggal}_{cabang}.ext`. Log proses menampilkan progres "Sudah download ke-N dari M" untuk setiap file.
- **Via UI:** Tab "Download SJ GIS" → paste kodes → Mulai
- **Standalone (opsional):** `python download_sj_gis.py` (kode diminta via prompt)
- **Pindah ke Folder Induk:** setelah download, klik "Simpan Alamat Induk" (folder berisi folder resto: MLGPAR, BKSSUD, ...) + "Pilih Folder Sumber" → "Pindahkan ke Folder Induk". Nama file sudah menyimpan alamat lengkap: `IT.2026.10.00510_01-10-2026_B.1001.MLGPAR.pdf` → `[induk]/MLGPAR/2026/10.OKTOBER/1/`. Folder tujuan dibuat otomatis; file yang sudah ada di tujuan di-skip (tidak ditimpa); nama yang tidak match pola di-skip dengan alasan. Kedua path persist di `ui_settings.json`; riwayat pemindahan tersimpan di `move_history/`.

## Persyaratan Umum

- **Python 3.10+**
- **Google Chrome** terpasang

## Chrome Remote Debugging (Tool 1, 3)

Tool 1 (Download Draft IA) dan Tool 3 (Download SJ GIS) butuh Chrome dengan remote debugging.

**PENTING:** Selama tool berjalan, JANGAN:
- Menutup jendela Chrome debugging
- Berpindah dari halaman Accurate
- Meminimize Chrome (jika tanpa anti-throttle flags)

**Dengan anti-throttle flags:** jendela Chrome debug aman di-background (switch ke app lain OK). Flags: `--disable-background-timer-throttling` `--disable-backgrounding-occluded-windows` `--disable-renderer-backgrounding`

```
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\ChromeDebugProfile" ^
  --disable-background-timer-throttling ^
  --disable-backgrounding-occluded-windows ^
  --disable-renderer-backgrounding ^
  "https://accurate.id"
```
Login Accurate sekali di Chrome tersebut (session persist di `C:\ChromeDebugProfile`). Setelah itu, tool auto-attach ke Chrome yang sudah login.

**Port 9222 dipakai proses lain?** UI otomatis meluncurkan Chrome debug di port bebas berikutnya (9223/9224/9225), dan semua tool mengikuti port itu: Import IA (`bot.DEBUG_PORT`), Download Draft IA + Download SJ GIS (env `IA_DEBUG_PORT`). Port tersimpan di `ui_settings.json` dan ditampilkan di label Chrome. Script standalone juga auto-detect (scan 9222-9225).

**Tip:** Tab "Download SJ GIS" di UI punya tombol "Buka Chrome Debug" yang launch Chrome otomatis dengan anti-throttle flags + pemilihan port bebas.

## Shortcut Sekali Klik - Buka Chrome Debug (tanpa buka aplikasi)

Double-click **`BUKA_CHROME_DEBUG.bat`** (di folder utama repo) — replika tombol "Buka Chrome Debug" di UI, standalone (tidak butuh Python / PowerShell script-file):

1. Chrome debug sudah hidup di 9222-9225? → tidak di-launch ulang (session login aman).
2. Cari `chrome.exe` otomatis (Program Files / x86 / LOCALAPPDATA / PATH).
3. Tutup instance `ChromeDebugProfile` lama yang tanpa port.
4. Pilih port bebas pertama (9222 → 9225, auto-switch kalau 9222 dipakai proses lain).
5. Launch Chrome + anti-throttle flags + buka `https://accurate.id`.
6. Cek `/json/version` sampai 30 detik → `[OK]` atau `[FAIL]` + langkah perbaikan.

Klik kanan `BUKA_CHROME_DEBUG.bat` → **Send to → Desktop (create shortcut)** untuk akses dari desktop.

**Chrome tidak terbuka saat double-click?** Cek urut ini:

1. **SmartScreen** — muncul "Windows protected your PC"? Klik **More info → Run anyway**, atau klik kanan file → **Properties** → centang **Unblock** → OK.
2. **Jangan jalankan dari dalam ZIP** — ekstrak dulu ke folder biasa, baru double-click .bat-nya.
3. Baca pesan error di jendela yang muncul (chrome tidak ditemukan / Chrome tidak menjawab).

**Alternatif manual (port fix 9223):** buat shortcut ke Chrome dengan argumen:

```
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9223 --user-data-dir="C:\ChromeDebugProfile" --no-first-run --no-default-browser-check --hide-crash-restore-bubble "https://accurate.id"
```

## Tests

`tests/` berisi E2E test (mock Accurate + Chrome headless): reproduksi bug lama, verifikasi 12/12 unduhan, dan diagnostik grid kosong. Jalankan `python tests/run_e2e.py` (lihat `tests/README.md`). CI GitHub Actions menjalankan test ini setiap push.

## Cara Download & Update

1. Download ZIP repo: https://github.com/anandategarch/Inventory-Adjusment/archive/refs/heads/main.zip
2. Ekstrak
3. Jalankan `SETUP.bat` (sekali)
4. Jalankan `MULAI.bat` (setiap kali)
