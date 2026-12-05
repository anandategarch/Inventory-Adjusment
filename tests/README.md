# tests/ — E2E Test Download Draft IA

E2E test untuk `unduh_xls_loop.py`: reproduksi bug lama + verifikasi fix.

Bug yang direproduksi (log produksi):

```
[UNDUH] ⚠ 0 transaksi terbaca — refresh list (reset grid dari filter)...
[UNDUH] Refresh............................ FAIL (no such element: btnRefresh)
[UNDUH] Refresh (toggle)................... FAIL (no such element: btnToggleList)
[UNDUH] ❌ Gagal: tidak ada transaksi terbaca di grid (bahkan setelah refresh).
```

## Akar masalah

1. `find_list_frame` lama cuma scan window handle aktif + iframe level-1.
   Kalau tab aktif Chrome bukan tab Accurate (multi-tab) atau grid nested
   lebih dalam → grid tidak pernah ketemu → `0 transaksi terbaca`.
2. `hard_reset_list` lama cari tombol via `driver.find_element()` di top
   document saja — `btnRefresh`/`btnToggleList` hidup di dalam iframe →
   `no such element`.
3. Bug cross-realm `instanceof` di `JS_VIS`: elemen iframe selalu dianggap
   invisible oleh scan JS yang recursing ke iframe.

Plus bug pelaporan: UI menampilkan `SELESAI (kode 0)` padahal script exit 1
(exit code tidak dipropagasikan + format output tidak match parser UI).

## Isi folder

- `mock_accurate/server.py` — mock Accurate Online (http://127.0.0.1:8765).
- `mock_accurate/pages/app_top.html` — shell SPA (tab detail, form, #btnPrint,
  dropdown menu, print overlay #print-preview-excel).
- `mock_accurate/pages/frame_outer.html` — iframe level-1 berisi
  `button[name='btnToggleList']`.
- `mock_accurate/pages/frame_list.html` — iframe level-2: list page dengan
  `button[name='btnRefresh']` + grid SlickGrid-like (`.slick-viewport`,
  `.slick-row`, `.slick-cell`).
- `mock_accurate/pages/decoy.html` — tab pengganggu (bukan Accurate).
- `run_e2e.py` — harness 3 fase. Endpoint `/save` mock menulis file `.xls`
  ke folder Downloads (mensimulasikan download Chrome).

## Cara menjalankan

Butuh: Python 3.8+, `pip install selenium`, Chrome (Selenium Manager
otomatis men-download chromedriver/ChromeForTesting kalau tidak ada).

```
python tests/run_e2e.py
```

| Fase | Yang dijalankan | Hasil yang diharapkan |
|---|---|---|
| 1. REPRO | versi pre-fix (git `--old-rev`, default `8831694`) | gagal: `0 transaksi terbaca` + `no such element: btnRefresh/btnToggleList`, exit 1 |
| 2. FIX | versi fix | 12/12 transaksi ditemukan & diunduh, rename suffix Keterangan, refresh terjadwal jalan, exit 0 |
| 3. EMPTY | grid kosong (`?empty=1`) | gagal jujur: `grid ADA tapi 0 transaksi terbaca` + saran cek filter, exit 1 |

Opsi: `--only old|new|empty`, `--old-rev <rev>`.

Mock sengaja menempatkan grid di iframe bertingkat dan tombol refresh di
dalam iframe list — struktur yang membuat skrip lama error — jadi fase 2
membuktikan fix pada struktur yang sama, bukan pada mock yang dipermudah.

## Catatan mock vs produksi

- Virtual-scroll SlickGrid direpresentasikan dengan canvas scrollable +
  semua baris dirender. Loop scroll `collect_nomor_list` tetap teruji:
  viewport 264px / baris 44px → scroll + bottom-break tetap terjadi.
- Di headless, Chrome men-defer event `scroll` pada tab background. Di
  produksi (tab foreground) event scroll jalan normal. Mock tidak bergantung
  pada event scroll supaya E2E deterministik.
