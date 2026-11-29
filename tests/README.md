# tests/ — Bukti End-to-End fix v7.4 (Download Draft IA)

Folder ini berisi **reproduksi + bukti perbaikan** bug unduh_xls_loop.py yang
dilaporkan user:

```
[UNDUH] ⚠ 0 transaksi terbaca — refresh list (reset grid dari filter)...
[UNDUH] Refresh............................ FAIL (no such element: btnRefresh)
[UNDUH] Refresh (toggle)................... FAIL (no such element: btnToggleList)
[UNDUH] ❌ Gagal: tidak ada transaksi terbaca di grid (bahkan setelah refresh).
```

## Akar masalah (3 bug bertumpuk — bukan satu)

1. **`find_list_frame` lama cuma scan window handle AKTIF + iframe LEVEL-1.**
   Kalau tab aktif Chrome bukan tab Accurate (multi-tab: sisa filter / print
   preview) atau grid nested lebih dalam (Accurate membungkus list page dalam
   iframe bertingkat) → grid tidak pernah ketemu → `0 transaksi terbaca`.
   `filter_pembuat_data.py` (modul yang jalan) punya `find_list_tab()` iterasi
   semua window handle — modul unduh tidak punya.
2. **`hard_reset_list` lama cari tombol via `driver.find_element()` di top
   document saja.** Tombol `btnRefresh`/`btnToggleList` di Accurate hidup DI
   DALAM iframe — bukti: `accurate_bot.py` harus pakai JS `findByName()` yang
   recursing ke iframe untuk menemukannya. Hasil: `no such element` → refresh
   gagal → pipeline mati.
3. **Bug cross-realm `instanceof` di `JS_VIS`** — `el instanceof Element`
   mengacu ke constructor `Element` milik window yang menjalankan script
   (top document). Elemen di dalam iframe punya realm sendiri → `instanceof`
   selalu `false` → `vis()` selalu `false` untuk SEMUA elemen iframe → semua
   JS scan yang recursing ke iframe (termasuk deep-scan tombol refresh)
   gagal diam-diam. (Ditemukan + dibuktikan via E2E ini — `vis(btnRefresh)`
   return `false` padahal `rect=108x28, display=block`.)

Plus satu bug pelaporan: UI menampilkan `SELESAI (kode 0) — OK 0, GAGAL 0`
padahal script exit 1 — exit code tidak pernah dipropagasikan + format output
script tidak pernah match parser UI.

## Isi folder

- `mock_accurate/server.py` — mock Accurate Online (http://127.0.0.1:8765).
- `mock_accurate/pages/app_top.html` — shell SPA (tab detail, form, #btnPrint,
  dropdown menu, print overlay #print-preview-excel) — selector mengikuti
  bukti RECORDER.js + accurate_bot.py di repo ini.
- `mock_accurate/pages/frame_outer.html` — iframe LEVEL-1 berisi
  `button[name='btnToggleList']` (bukan di top doc — seperti Accurate asli).
- `mock_accurate/pages/frame_list.html` — iframe LEVEL-2: list page dengan
  `button[name='btnRefresh']` + grid SlickGrid-like (`.slick-viewport`,
  `.slick-row`, `.slick-cell`, `.slick-header-column`).
- `mock_accurate/pages/decoy.html` — tab pengganggu (bukan Accurate) —
  mensimulasikan Chrome multi-tab dengan tab aktif yang salah.
- `run_e2e.py` — harness 3 fase (lihat bawah). Endpoint `/save` mock menulis
  file `.xls` ke folder Downloads — mensimulasikan download Chrome.

## Cara menjalankan (bukti)

Butuh: Python 3.8+, `pip install selenium`, Chrome (Selenium Manager
otomatis men-download chromedriver/ChromeForTesting kalau tidak ada).

```
python tests/run_e2e.py
```

3 fase, satu Chrome debug (port 9223 — persis log user):

| Fase | Yang dijalankan | Hasil yang DIJANJIKAN |
|---|---|---|
| 1. REPRO | `unduh_xls_loop.py` versi SEBELUM fix (diambil dari git `--old-rev`, default `8831694`) | gagal PERSIS seperti log user: `0 transaksi terbaca` + `no such element: btnRefresh/btnToggleList`, exit 1, 0 file |
| 2. BUKTI | `unduh_xls_loop.py` v7.4 (file yang diperbaiki) | 12/12 transaksi ditemukan & diunduh (grid di tab lain + iframe level-2), file di-rename dengan suffix Keterangan (grid + jalur detail + sanitasi karakter), refresh terjadwal (#4) klik btnRefresh via deep-scan, exit 0 |
| 3. JUJUR | v7.4 dengan grid kosong (`?empty=1`) | gagal JUJUR: `grid ADA tapi 0 transaksi terbaca` + saran cek filter Pembuat Data (bukan pesan menyesatkan lama), exit 1 |

Opsi: `--only old|new|empty`, `--old-rev <rev>` (rev pre-fix apa pun).

Mock sengaja menempatkan grid DI DALAM iframe bertingkat dan tombol refresh
di DALAM iframe list — struktur inilah yang membuat skrip lama error — jadi
fase 2 membuktikan perbaikan pada struktur yang SAMA, bukan pada mock yang
"dipermudah".

## Catatan mock vs produksi

- Virtual-scroll SlickGrid direpresentasikan dengan canvas scrollable +
  semua baris dirender (SlickGrid asli juga merender semua baris untuk list
  pendek). Loop scroll `collect_nomor_list` (logika produksi, tidak diubah
  di v7.4) tetap teruji: viewport 264px / baris 44px → scroll + bottom-break
  tetap terjadi.
- Di headless, Chrome men-defer event `scroll` pada tab background
  (`document.hidden` → rendering step di-suspend). Di produksi (tab
  foreground) event scroll jalan normal. Mock tidak bergantung pada event
  scroll supaya E2E deterministik.
