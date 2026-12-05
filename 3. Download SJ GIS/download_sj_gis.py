"""
download_sj_gis.py — Download Surat Jalan (SJ) dari modul PEMINDAHAN BARANG
Accurate Online (database GiS).

Cara pakai:
  1. Chrome debug aktif (port 9222-9225, auto-detect) + login Accurate,
     modul Pemindahan Barang (halaman LIST) terbuka.
  2. Jalankan via UI (tab Download SJ GIS) atau standalone:
     python download_sj_gis.py  (kode bisa multi, dipisah koma)

Flow per kode (berdasarkan recording manual — selector persis):
  1. Search kode (input[name=keyword] + button.btn-search)
  2. Single-click cell baris kode -> detail terbuka (AJAX)
  3. Klik i#btnCommentAttachment
  4. Klik <a> "Dokumen *" di dropdown -> panel attachment terbuka
  5. Klik i.icon-download-2 -> file terdownload
  6. Tutup overlay -> baca Cabang + Tanggal (tab Info Lainnya) -> rename
     file jadi {kode}_{tanggal}_{cabang}.{ext}
  7. Tutup tab detail

Marker untuk UI (ui_app.py): baris "SJ_RESULT_FAIL: ..." di akhir berisi
daftar kode yang gagal.

v8.18 — FIX "Frame list FAIL" (log user 21:54:18, 2 kode gagal):
  - find_list_frame LAMA cuma scan top document + iframe LEVEL-1 dari tab
    AKTIF — kalau LIST Pemindahan Barang hidup di iframe level-2+ ATAU di
    tab lain, grid tak pernah ketemu (persis akar masalah Draft IA yang
    sudah dibukukan fix v7.4 di unduh_xls_loop.py).
  - Sekarang: iterasi SEMUA window handle (tab) + JS rekursif kedalaman 5
    (JS_LOCATE_SJ_LIST) + skoring (keyword input, slick-viewport, teks
    'Pemindahan Barang') → pilih frame dengan skor tertinggi.
  - reframe() window-aware: deskriptor "win|<handle>|<i.j.k>".
  - SEMUA pencarian elemen penting jadi deep-scan rekursif (dropdown,
    panel attachment, tombol close, tab 'Info lainnya', Cabang, Tanggal,
    btnToggleList) — elemen bisa hidup di iframe level berapa pun.
  - Gagal 'Frame list' → dump diagnostik SEMUA tab ([DIAG]) supaya user
    tahu Chrome ada di halaman apa.
  - Exit code JUJUR: ada kode gagal → exit 1 (UI tetap parse marker).
"""
import os
import sys
import time
import socket
import re
import json
import traceback
import urllib.request
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    WebDriverException, StaleElementReferenceException, ElementClickInterceptedException,
    TimeoutException,
)

# ============================================================
# CONFIG
# ============================================================
DEBUG_PORT_CANDIDATES = (9222, 9223, 9224, 9225)

def _resolve_debug_port():
    env = os.environ.get("IA_DEBUG_PORT", "").strip()
    if env:
        try:
            return int(env)  # disuntik UI v5.5 — port aktual (auto port-switch)
        except ValueError:
            pass
    for p in DEBUG_PORT_CANDIDATES:
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{p}/json/version", timeout=1.0) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            if "Chrome" in str(data.get("Browser", "")):
                print(f"[INFO] Chrome debug terdeteksi di port {p} (auto-detect standalone).")
                return p
        except Exception:
            continue
    return DEBUG_PORT_CANDIDATES[0]

DEBUG_PORT = _resolve_debug_port()
DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Downloads")
KODE_RE = re.compile(r"IT\.\d{4}\.\d{2}\.\d+")
DL_EXTS = (".pdf", ".xls", ".xlsx", ".doc", ".docx", ".png", ".jpg", ".jpeg")

def say(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"{ts} {msg}"); sys.stdout.flush()

def say_marker(msg):
    """Print a machine-readable marker line WITHOUT timestamp (for UI parsing)."""
    print(msg); sys.stdout.flush()

def say_section(title):
    """Print a major section header (clean style, no === separators)."""
    say(f"── {title} ──")

def say_trans_header(seq, total, kode):
    """Print a per-transaction header."""
    say("-- [" + str(seq) + "/" + str(total) + "] " + str(kode) + " " + "-" * max(0, 40 - len(f"[{seq}/{total}] {kode}")))

def say_step(label, status="OK"):
    """Print a step with aligned label + status."""
    dots = max(2, 35 - len(label))
    say("  " + label + ("." * dots) + " " + status)

def say_summary_box(lines):
    """Print a summary (clean style, no === box)."""
    say("── RINGKASAN ──")
    for line in lines:
        say(f" {line}")

# ============================================================
# CHROME CONNECTION (v8.15: HONEST — cek DevTools asli, bukan cuma port TCP)
# ============================================================
def devtools_version(timeout=2.0):
    """(ok, info) — True hanya kalau Chrome DevTools BETUL-BETUL menjawab
    http://127.0.0.1:{DEBUG_PORT}/json/version dengan JSON berisi "Chrome/...".
    Cek socket TCP saja tidak cukup: proses lain bisa duduk di port, atau
    Chrome zombie (port listen tapi DevTools tidak merespon)."""
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{DEBUG_PORT}/json/version", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        browser = str(data.get("Browser", ""))
        if "Chrome" in browser:
            return True, browser
        return False, f"yang listen port {DEBUG_PORT} bukan Chrome ({browser!r})"
    except Exception as e:
        return False, f"{type(e).__name__}"

def connect_chrome(retries=3, delay=5.0):
    """Connect ke Chrome debug port:
    1. Cek /json/version (Chrome hidup?) — retry 3x.
    2. webdriver.Chrome() — retry 3x.
    3. Verify session hidup (baca driver.title)."""
    for attempt in range(1, retries + 1):
        ok, info = devtools_version()
        if ok:
            say_step(f"Connect Chrome {DEBUG_PORT} [{info}]", "OK")
            break
        say(f"  [WARNING] Chrome {DEBUG_PORT} tidak merespon /json/version "
            f"(coba {attempt}/{retries}): {info}")
        if attempt < retries:
            say(f"    retry dalam {delay:.0f}s ...")
            time.sleep(delay)
    else:
        say(f"  [ERROR] Chrome debugging port {DEBUG_PORT} TIDAK aktif.")
        say(f"     Yang dicek bukan sekadar port — Chrome harus menjawab:")
        say(f"       http://127.0.0.1:{DEBUG_PORT}/json/version")
        say(f"     → Klik 'Buka Chrome Debug' lagi (tombol UI menutup instance")
        say(f"       lama tanpa port sebelum launch), ATAU jalankan manual:")
        say(f"       chrome.exe --remote-debugging-port={DEBUG_PORT} --user-data-dir=\"C:\\ChromeDebugProfile\"")
        say(f"     → Kalau jendela Chrome kebuka tapi JSON tidak muncul: tutup")
        say(f"       SEMUA Chrome (Task Manager → end task chrome.exe), coba lagi.")
        sys.exit(1)

    opt = Options()
    opt.add_experimental_option("debuggerAddress", f"127.0.0.1:{DEBUG_PORT}")
    last_err = None
    for attempt in range(1, 4):
        try:
            driver = webdriver.Chrome(options=opt)
            _ = driver.title  # verify: session BETUL-BETUL hidup (round-trip asli)
            say_step(f"Chromedriver session (coba {attempt})", "OK")
            return driver
        except Exception as e:
            last_err = e
            say(f"  [WARNING] webdriver.Chrome() gagal (coba {attempt}/3): {type(e).__name__}")
            if str(e):
                say(f"    {str(e).splitlines()[0]}")
            ok, info = devtools_version()
            if not ok:
                say(f"  [ERROR] Chrome {DEBUG_PORT} MATI saat chromedriver mencoba connect: {info}")
                say(f"     → Chrome mati/relaunch DI TENGAH proses (unduh chromedriver")
                say(f"       bisa ±1 menit setelah update Chrome).")
                say(f"     → JANGAN tutup jendela Chrome debug selama tool berjalan.")
                say(f"     → Klik 'Buka Chrome Debug' lagi, lalu jalankan ulang tool.")
                sys.exit(1)
            time.sleep(3)
    say(f"  [ERROR] Gagal create chromedriver session setelah 3x: "
        f"{type(last_err).__name__}")
    if str(last_err):
        say(f"     {str(last_err).splitlines()[0]}")
    say(f"     → Kemungkinan versi chromedriver ≠ versi Chrome.")
    say(f"     → Cek versi Chrome di http://127.0.0.1:{DEBUG_PORT}/json/version,")
    say(f"       update Chrome, lalu jalankan ulang (Selenium Manager akan")
    say(f"       unduh chromedriver yang cocok secara otomatis).")
    sys.exit(1)

def switch_top(driver):
    try: driver.switch_to.default_content()
    except: pass

# ------------------------------------------------------------
# v8.18 — JS locator LIST page Pemindahan Barang: REKURSIF (depth<=5)
# + skoring. Akar masalah "Frame list FAIL" (log user 21:54:18):
#   - find_list_frame LAMA hanya scan top document + iframe LEVEL-1,
#     TIDAK PERNAH iterasi window handle (tab). Kalau halaman LIST
#     hidup di tab lain / di iframe level-2+ (struktur Accurate yang
#     dibuktikan fix v7.4 di unduh_xls_loop.py), grid tidak akan
#     pernah ketemu — padahal halaman kebuka.
# Skoring: keyword input (paling spesifik LIST) = 3, slick-viewport = 2,
# teks "Pemindahan Barang" di dokumen itu = +5 — supaya kalau user
# juga buka list module lain (mis. Penyesuaian Persediaan), tool tetap
# memilih tab/frame LIST Pemindahan Barang, bukan grid module lain.
# ------------------------------------------------------------
JS_LOCATE_SJ_LIST = """
return (function(){
  function findList(doc, path, depth){
    if (depth > 5) return null;
    var kw = null, vp = null, rows = 0;
    try { kw = doc.querySelector("input[name='keyword']"); } catch(e){}
    try { vp = doc.querySelector('.slick-viewport'); } catch(e){}
    try { rows = doc.querySelectorAll('.slick-row').length; } catch(e){}
    if (kw || vp){
      var t = '';
      try { t = (doc.title || '') + ' ' + (((doc.body && doc.body.innerText) || '')).slice(0, 2000); } catch(e){}
      var pb = /pemindahan\\s*barang/i.test(t);
      var score = (kw ? 3 : 0) + (vp ? 2 : 0) + (pb ? 5 : 0);
      return {path: path, kw: !!kw, pb: pb, rows: rows, score: score};
    }
    var frs;
    try { frs = doc.querySelectorAll('iframe, frame'); } catch(e){ return null; }
    var best = null;
    for (var i=0;i<frs.length;i++){
      var d = null;
      try { d = frs[i].contentDocument; } catch(e){}
      if (!d) continue;
      var r = findList(d, path.concat([i]), depth+1);
      if (r && (!best || r.score > best.score)) best = r;
    }
    return best;
  }
  var hit = findList(document, [], 0);
  return {found: !!hit, path: hit ? hit.path : null, kw: hit ? hit.kw : false,
          pb: hit ? hit.pb : false, rows: hit ? hit.rows : 0,
          score: hit ? hit.score : 0};
})()
"""

def find_list_frame(driver, timeout=15):
    """v8.18: cari frame DOM yang berisi LIST Pemindahan Barang. Iterasi
    SEMUA window handle (tab) + scan iframe bertingkat (rekursif, depth<=5)
    — port dari fix v7.4 unduh_xls_loop.py (akar masalah sama). Pilih
    kandidat dengan skor tertinggi; leave context DI DALAM frame list
    (window handle + iframe path). Return deskriptor frame:
      "win|<handle>|<i.j.k>"  (v8.18 — window + iframe path)
      "top" / "iframe[N]"     (format lama, kompatibilitas) — tidak
                              dipakai lagi oleh fungsi ini.
    atau None kalau tidak ketemu (context dipulihkan ke kondisi awal)."""
    start = time.time()
    orig_handle = None
    try: orig_handle = driver.current_window_handle
    except Exception: pass
    while time.time() - start < timeout:
        cur = None
        try: cur = driver.current_window_handle
        except Exception: pass
        handles = []
        try: handles = driver.window_handles
        except Exception: pass
        ordered = ([h for h in handles if h == cur] if cur else []) + \
                  [h for h in handles if h != cur]
        best = None  # (score, handle, path)
        for h in ordered:
            if h == cur:
                try: driver.switch_to.default_content()
                except Exception: pass
            else:
                try: driver.switch_to.window(h)
                except Exception: continue  # tab tertutup di tengah scan
            try:
                loc = driver.execute_script(JS_LOCATE_SJ_LIST)
            except Exception:
                loc = None
            if loc and loc.get("found"):
                score = int(loc.get("score") or 0)
                if score >= 2 and (best is None or score > best[0]):
                    best = (score, h, loc.get("path") or [])
        if best:
            score, h, path = best
            try: driver.switch_to.window(h)
            except Exception: pass
            if switch_path(driver, path):
                return f"win|{h}|" + ".".join(str(i) for i in (path or []))
        time.sleep(0.25)
    # Gagal — pulihkan context ke kondisi awal (jangan tinggalkan driver di tab acak)
    try:
        if orig_handle: driver.switch_to.window(orig_handle)
        driver.switch_to.default_content()
    except Exception: pass
    return None

def reframe(driver, fr):
    """v8.18: masuk kembali ke context frame list. Mendukung deskriptor baru
    "win|<handle>|<i.j.k>" (switch window handle + walk iframe path) dan
    format lama ("top" / "iframe[N]") demi kompatibilitas."""
    try:
        switch_top(driver)
        if not fr or fr == "top":
            return
        if fr.startswith("win|"):
            parts = fr.split("|")
            if len(parts) >= 3:
                handle = parts[1]
                path = [int(x) for x in parts[2].split(".") if x != ""]
                cur = None
                try: cur = driver.current_window_handle
                except Exception: pass
                if handle and handle != cur:
                    try:
                        if handle in driver.window_handles:
                            driver.switch_to.window(handle)
                    except Exception: pass
                for i in path:
                    frames = driver.find_elements(By.CSS_SELECTOR, "iframe, frame")
                    if 0 <= i < len(frames): driver.switch_to.frame(frames[i])
                    else: return
            return
        # format lama: "iframe[N]"
        idx = int(fr.split("[")[1].split("]")[0]) if "[" in fr else -1
        ifs = driver.find_elements(By.CSS_SELECTOR, "iframe, frame")
        if 0 <= idx < len(ifs): driver.switch_to.frame(ifs[idx])
    except Exception:
        pass

def switch_path(driver, path):
    switch_top(driver)
    for i in (path or []):
        frames = driver.find_elements(By.CSS_SELECTOR, "iframe, frame")
        if 0 <= i < len(frames): driver.switch_to.frame(frames[i])
        else: return False
    return True

def dump_tabs_diagnostic(driver):
    """v8.18: dump state SEMUA tab saat 'Frame list FAIL' — bikin error jadi
    actionable (port dari pelajaran v7.4 unduh_xls_loop.py). User dulu cuma
    lihat 'Frame list FAIL' tanpa tahu Chrome sebenernya ada di halaman apa."""
    try:
        handles = driver.window_handles
        say(f"  [DIAG] {len(handles)} tab terbuka di Chrome debug:")
        for h in handles:
            try:
                driver.switch_to.window(h)
                url = (driver.current_url or "")[:110]
                title = (driver.title or "")[:50]
                loc = None
                try:
                    driver.switch_to.default_content()
                    loc = driver.execute_script(JS_LOCATE_SJ_LIST)
                except Exception:
                    loc = None
                grid = "-"
                if loc and loc.get("found"):
                    grid = ("LIST ADA (keyword)" if loc.get("kw") else "grid ADA")
                    if loc.get("pb"): grid += " + teks 'Pemindahan Barang'"
                    grid += f", rows={loc.get('rows')}"
                say(f"    - [{title}] {url} | {grid}")
            except Exception:
                say("    - (tab tidak terbaca / sudah tertutup)")
    except Exception as e:
        say(f"  [DIAG] gagal dump tabs: {e}")
    finally:
        try: driver.switch_to.default_content()
        except Exception: pass

def smart_click(driver, el, retries=3):
    for _ in range(retries):
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            ActionChains(driver).move_to_element(el).click().perform()
            return "ACTIONCHAINS"
        except (StaleElementReferenceException, ElementClickInterceptedException, WebDriverException):
            time.sleep(0.3)
    try: el.click(); return "ELCLICK"
    except: pass
    try:
        driver.execute_script("arguments[0].click();", el); return "JSCLICK"
    except: return "GAGAL"

def find_marked_attr(driver, attr_val, timeout=3):
    end = time.time() + timeout
    while time.time() < end:
        try:
            els = driver.find_elements(By.CSS_SELECTOR, f'[data-fl-target="{attr_val}"]')
            for el in els:
                try:
                    if el.is_displayed(): return el
                except: continue
        except: pass
        time.sleep(0.2)
    # Fallback: ambil pertama walau hidden
    try:
        els = driver.find_elements(By.CSS_SELECTOR, f'[data-fl-target="{attr_val}"]')
        if els: return els[0]
    except: pass
    return None

def find_marked(driver, path, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        if switch_path(driver, path):
            for el in driver.find_elements(By.CSS_SELECTOR, '[data-fl-target="1"]'):
                try:
                    if el.is_displayed(): return el
                except: continue
        time.sleep(0.2)
    return None

def clear_mark(driver, path):
    try:
        if switch_path(driver, path):
            driver.execute_script(
              "document.querySelectorAll('[data-fl-target=\"1\"]')"
              ".forEach(e=>e.removeAttribute('data-fl-target'));")
    except: pass

# ============================================================
# JS HELPERS
# ============================================================
JS_VIS = """
function vis(el){
  if (!el || !(el instanceof Element)) return false;
  if (el.disabled) return false;
  const st = window.getComputedStyle(el);
  if (!st) return false;
  if (st.display==='none'||st.visibility==='hidden') return false;
  if (parseFloat(st.opacity)===0) return false;
  const r = el.getBoundingClientRect();
  return r.width>0 && r.height>0;
}
"""

JS_FIND_ROW_WITH_KODE = """
return (function(kode){
  var rows = document.querySelectorAll(".slick-row");
  for (var i=0;i<rows.length;i++){
    var t = rows[i].innerText || '';
    if (t.indexOf(kode) !== -1){
      rows[i].setAttribute('data-fl-target','1');
      var cells = rows[i].querySelectorAll('.slick-cell');
      var cellMarked = false;
      for (var j=0;j<cells.length;j++){
        var ct = (cells[j].innerText||'').trim();
        if (ct.indexOf(kode) !== -1){
          cells[j].setAttribute('data-fl-target','2');
          cellMarked = true;
          break;
        }
      }
      return {found:true, text:t.slice(0,80), cellMarked:cellMarked, cellCount:cells.length};
    }
  }
  return {found:false, count:rows.length};
})(arguments[0]);
"""

JS_DETAIL_OPEN = JS_VIS + """
return (function(nomor){
  function scan(doc){
    // cek i#btnCommentAttachment (marker detail form terbuka)
    var btn = doc.querySelector('#btnCommentAttachment');
    if (btn && vis(btn)) return true;
    // cek input value=kode (exclude search boxes)
    const inps = doc.querySelectorAll('input');
    for (const i of inps){
      if (i.name === 'keyword' || i.name === 'searchDetailItem' || i.name === 'warehouse'
          || i.name === 'referenceWarehouse' || i.name === 'transDate') continue;
      if ((i.value||'').trim()===nomor && vis(i)) return true;
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let i=0;i<fr.length;i++){ try{ const d=fr[i].contentDocument; if(d && scan(d)) return true; }catch(e){} }
    return false;
  }
  return scan(document);
})(arguments[0])
"""

JS_MARK_CLOSE = JS_VIS + """
return (function(nomor){
  const ATTR='data-fl-target';
  function scan(doc, path){
    const els = doc.querySelectorAll('li, a, div, span, button');
    for (const el of els){
      if (!vis(el)) continue;
      const t = (el.innerText||'').trim();
      if (!t || t.length>60) continue;
      if (!t.includes(nomor)) continue;
      let close = el.querySelector('i[class*="cancel"], i[class*="close"], i[class*="remove"], i.icon-cancel-2, .icon-cancel-2');
      if (close){
        close.setAttribute(ATTR,'1');
        return {path:path, text:t.slice(0,60)};
      }
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let i=0;i<fr.length;i++){
      try{ const d=fr[i].contentDocument; if(!d) continue; const r=scan(d, path.concat([i])); if(r) return r; }catch(e){}
    }
    return null;
  }
  return scan(document, []);
})(arguments[0])
"""

# ------------------------------------------------------------
# v8.18 — DEEP-SCAN JS HELPERS (rekursif ke dalam iframe).
# Pelajaran v7.4 (unduh_xls_loop.py): elemen Accurate (btnToggleList,
# dropdown, panel, tombol close) bisa hidup DI DALAM iframe bertingkat —
# scan top-document saja (cara lama) diam-diam gagal dan cuma
# menghasilkan warning "tidak ketemu". Semua helper di bawah scan
# rekursif (depth tak terbatas via contentDocument, same-origin).
# ------------------------------------------------------------

# Klik button[name='btnToggleList'] / data-bind toggleList — DI MANA PUN
# dia berada (top doc atau iframe level berapa pun). Dipakai cleanup +
# recover_to_list. (Bukti repos: btnToggleList hidup di iframe outer —
# accurate_bot.py & mock tests/mock_accurate/pages/frame_outer.html.)
JS_CLICK_TOGGLE_LIST_DEEP = JS_VIS + """
return (function(){
  function clickSeq(el){
    if (!el) return false;
    try { el.scrollIntoView({block:'center'}); } catch(e){}
    const init = {bubbles:true, cancelable:true, view:window, button:0, buttons:1, composed:true};
    for (const t of ['pointerdown','mousedown','pointerup','mouseup','click']){
      try { el.dispatchEvent(new MouseEvent(t, init)); } catch(e){}
    }
    return true;
  }
  function scan(doc){
    const btns = doc.querySelectorAll("button[name='btnToggleList'], button[data-bind*='toggleList']");
    for (let i=0;i<btns.length;i++){
      if (vis(btns[i])) return clickSeq(btns[i]);
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let j=0;j<fr.length;j++){
      try{ const d=fr[j].contentDocument; if(d && scan(d)) return true; }catch(e){}
    }
    return false;
  }
  return scan(document);
})()
"""

# Cari + tandai (data-fl-target=1) tombol #btnCommentAttachment / fallback
# i.icn-navigation-attachment — rekursif. Return {path, how} supaya
# find_marked(path) bisa mengambil elemennya untuk di-click via clickSeq.
JS_FIND_BTN_COMMENT = JS_VIS + """
return (function(){
  function scan(doc, path){
    const btn = doc.getElementById('btnCommentAttachment');
    if (btn && vis(btn)){
      btn.setAttribute('data-fl-target','1');
      return {path: path, how: 'id'};
    }
    const icns = doc.querySelectorAll('i.icn-navigation-attachment');
    for (let i=0;i<icns.length;i++){
      if (vis(icns[i])){
        icns[i].setAttribute('data-fl-target','1');
        return {path: path, how: 'class'};
      }
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let j=0;j<fr.length;j++){
      try{ const d=fr[j].contentDocument; if(!d) continue;
           const r=scan(d, path.concat([j])); if(r) return r; }catch(e){}
    }
    return null;
  }
  return scan(document, []);
})()
"""

# Tutup overlay attachment: cari button.btn-close DI DALAM window-overlay /
# window / metro-window / caption — rekursif, klik via native events.
JS_CLOSE_OVERLAY_DEEP = JS_VIS + """
return (function(){
  function clickSeq(el){
    if (!el) return false;
    try { el.scrollIntoView({block:'center'}); } catch(e){}
    const init = {bubbles:true, cancelable:true, view:window, button:0, buttons:1, composed:true};
    for (const t of ['pointerdown','mousedown','pointerup','mouseup','click']){
      try { el.dispatchEvent(new MouseEvent(t, init)); } catch(e){}
    }
    return true;
  }
  function scan(doc){
    const sels = ['div.window-overlay button.btn-close', '.window button.btn-close',
                  '.metro-window button.btn-close', 'div.caption button.btn-close'];
    for (let s=0;s<sels.length;s++){
      const btns = doc.querySelectorAll(sels[s]);
      for (let i=0;i<btns.length;i++){
        if (vis(btns[i])) return clickSeq(btns[i]);
      }
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let j=0;j<fr.length;j++){
      try{ const d=fr[j].contentDocument; if(d && scan(d)) return true; }catch(e){}
    }
    return false;
  }
  return scan(document);
})()
"""

# Cek panel attachment (div[id^='accurate__company__attachment']) visible —
# rekursif (dulu find_elements top-doc saja).
JS_ANY_PANEL_VISIBLE = JS_VIS + """
return (function(){
  function scan(doc){
    const panels = doc.querySelectorAll("div[id^='accurate__company__attachment']");
    for (let i=0;i<panels.length;i++){
      if (vis(panels[i])) return true;
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let j=0;j<fr.length;j++){
      try{ const d=fr[j].contentDocument; if(d && scan(d)) return true; }catch(e){}
    }
    return false;
  }
  return scan(document);
})()
"""

# Cek kode masih ada di tab strip (module-tab / form-tab-title) — rekursif
# (dulu find_elements top-doc saja). Dipakai verify close_detail_tab.
JS_KODE_IN_TABS = JS_VIS + """
return (function(kode){
  function scan(doc){
    const tabs = doc.querySelectorAll('div.module-tab, div.form-tab-title');
    for (let i=0;i<tabs.length;i++){
      if (!vis(tabs[i])) continue;
      if ((tabs[i].innerText || '').indexOf(kode) !== -1) return true;
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let j=0;j<fr.length;j++){
      try{ const d=fr[j].contentDocument; if(d && scan(d)) return true; }catch(e){}
    }
    return false;
  }
  return scan(document);
})(arguments[0])
"""

# v8.18: 'list ready' setelah close detail — REKURSIF (keyword input list
# bisa hidup di iframe level-2+, dulu find_elements top-doc saja → selalu
# WARN di setup nested-iframe).
JS_LIST_READY = """
return (function(){
  function scan(doc){
    var inps;
    try { inps = doc.querySelectorAll("input[name='keyword']"); } catch(e){ return false; }
    for (var i=0;i<inps.length;i++){
      try {
        var st = window.getComputedStyle(inps[i]);
        if (st.display!=='none' && st.visibility!=='hidden' && inps[i].offsetWidth>0) return true;
      } catch(e){}
    }
    var fr;
    try { fr = doc.querySelectorAll('iframe, frame'); } catch(e){ return false; }
    for (var f=0;f<fr.length;f++){
      try{ var d=fr[f].contentDocument; if(d && scan(d)) return true; }catch(e){}
    }
    return false;
  }
  return scan(document);
})()
"""

# ============================================================
# JS CLICK SEQUENCES — native MouseEvent dispatch (trigger SlickGrid onClick)
# ============================================================
# CRITICAL FIX v8.2: ActionChains.click() does NOT trigger SlickGrid's onClick handler
# (which opens the item-transfer detail via AJAX detail-item-transfer.do). Only native
# JS MouseEvent dispatch does (dibuktikan di v6).
# v8/v8.1 regressed to ActionChains.click() → detail never opens → "btnCommentAttachment
# tidak ditemukan". v8.2 restores the JS clickSeq approach as PRIMARY click method.
#
# Matches the manual recording: user single-clicked the cell (mousedown + click, no dblclick).

# JS clickSeq — 5 single-click events (pointerdown+mousedown+pointerup+mouseup+click).
# Matches recording exactly (user single-clicked cell, no dblclick). Triggers SlickGrid onClick.
JS_CLICK_SEQ = """
var el = arguments[0];
var init = {bubbles:true, cancelable:true, view:window, button:0, buttons:1};
['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(t){
  try { el.dispatchEvent(new MouseEvent(t, init)); } catch(e){}
});
return 'OK';
"""

# v6 full clickSeq + dblclick (proven to work in v6). Backup kalau single-click clickSeq
# alone does not trigger SlickGrid onClick for some reason.
JS_CLICK_SEQ_DBL = """
var el = arguments[0];
var init = {bubbles:true, cancelable:true, view:window, button:0, buttons:1};
['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(t){
  try { el.dispatchEvent(new MouseEvent(t, init)); } catch(e){}
});
try { el.dispatchEvent(new MouseEvent('dblclick', init)); } catch(e){}
return 'OK';
"""

JS_CLICK_SEQ_SINGLE = """
var el = arguments[0];
var init = {bubbles:true, cancelable:true, view:window, button:0, buttons:1};
['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(t){
  try { el.dispatchEvent(new MouseEvent(t, init)); } catch(e){}
});
return 'OK';
"""

# ============================================================
# STEP 1: SEARCH (proven)
# ============================================================
JS_SET_KEYWORD = """
return (function(kode){
  var el = document.querySelector("input[name='keyword']") || document.querySelector("input[type='text']");
  if (!el) return {ok:false, msg:'NO_INPUT'};
  el.focus(); el.click();
  try {
    var proto = Object.getPrototypeOf(el);
    var desc = Object.getOwnPropertyDescriptor(proto, 'value') || Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
    if (desc && desc.set) desc.set.call(el, kode); else el.value = kode;
  } catch(e) { el.value = kode; }
  el.dispatchEvent(new Event('input', {bubbles:true}));
  el.dispatchEvent(new Event('change', {bubbles:true}));
  el.dispatchEvent(new Event('keyup', {bubbles:true}));
  return {ok:true, value: el.value};
})(arguments[0]);
"""

# ============================================================
# DIAGNOSTIC HELPERS (v8.14) — capture state untuk debugging E_DROPDOWN
# ============================================================
# Purpose: kalau E_DROPDOWN terjadi, kita butuh data konkret buat root cause.
# Ditempatkan SETELAH JS_VIS definition (line 509) supaya JS_DIAG_STATE
# yang reference JS_VIS bisa di-evaluate di module load time.
# ============================================================
JS_DIAG_STATE = JS_VIS + """
return (function(){
  // v8.18: scan REKURSIF ke dalam iframe — state detail form bisa hidup
  // di frame level berapa pun (dulu top-document saja).
  var out = {btn:false, dropleft_total:0, dropleft_visible:0,
             mainTabTexts:[], subTabTexts:[], detailKode:null};
  function scan(doc){
    try {
      var btn = doc.querySelector('#btnCommentAttachment');
      if (btn && vis(btn)) out.btn = true;
    } catch(e){}
    try {
      var uls = doc.querySelectorAll('ul.drop-left');
      for (var i=0;i<uls.length;i++){
        out.dropleft_total++;
        if (vis(uls[i])) out.dropleft_visible++;
      }
    } catch(e){}
    // v8.14.1: MAIN module tab vs SUB-tab (detail SJ form).
    // MAIN tab (div.module-tab) = top-level nav e.g. "Pemindahan Barang". JANGAN di-close.
    // SUB-tab (div.form-tab-title) = detail SJ form e.g. "Data Baru", "IT.xxx". Boleh di-close.
    try {
      var mainTabs = doc.querySelectorAll('div.module-tab');
      for (var i=0;i<mainTabs.length;i++) {
        if (vis(mainTabs[i])) {
          var t = (mainTabs[i].innerText || '').trim();
          if (t && t.length < 80 && out.mainTabTexts.length < 5) out.mainTabTexts.push(t);
        }
      }
      var subTabs = doc.querySelectorAll('div.form-tab-title');
      for (var j=0;j<subTabs.length;j++) {
        if (vis(subTabs[j])) {
          var st = (subTabs[j].innerText || '').trim();
          if (st && st.length < 80 && out.subTabTexts.length < 5) out.subTabTexts.push(st);
        }
      }
    } catch(e){}
    try {
      var inps = doc.querySelectorAll('input');
      for (var k=0;k<inps.length;k++) {
        var v = (inps[k].value || '').trim();
        if (v.indexOf('IT.') === 0 && vis(inps[k])) {
          if (!out.detailKode) out.detailKode = v;
          break;
        }
      }
    } catch(e){}
    var fr;
    try { fr = doc.querySelectorAll('iframe, frame'); } catch(e){ return; }
    for (var f=0;f<fr.length;f++){
      try{ var d=fr[f].contentDocument; if(d) scan(d); }catch(e){}
    }
  }
  scan(document);
  return {
    btnCommentAttachment_visible: out.btn,
    dropleft_total: out.dropleft_total,
    dropleft_visible: out.dropleft_visible,
    main_tab_count: out.mainTabTexts.length,
    main_tab_texts: out.mainTabTexts,
    sub_tab_count: out.subTabTexts.length,
    sub_tab_texts: out.subTabTexts,
    detail_input_kode: out.detailKode
  };
})();
"""

def dump_state_snapshot(driver, label):
    """Dump state page untuk debugging. Label = konteks (e.g., 'PRE_CLEANUP', 'E_DROPDOWN_FAIL')."""
    try:
        switch_top(driver)
        state = driver.execute_script(JS_DIAG_STATE) or {}
        say(f"      [diag:{label}] btnCommentAttachment_visible={state.get('btnCommentAttachment_visible')}")
        say(f"      [diag:{label}] ul.drop-left total={state.get('dropleft_total',0)} visible={state.get('dropleft_visible',0)}")
        say(f"      [diag:{label}] MAIN_tab count={state.get('main_tab_count',0)} texts={state.get('main_tab_texts',[])}")
        say(f"      [diag:{label}] SUB_tab  count={state.get('sub_tab_count',0)} texts={state.get('sub_tab_texts',[])}")
        say(f"      [diag:{label}] detail_input_kode={state.get('detail_input_kode')}")
        return state
    except Exception as e:
        say(f"      [diag:{label}] error: {e}")
        return {}

def screenshot_fail(driver, kode, label):
    """Save screenshot untuk forensics. Filename: FAIL_{kode}_{label}.png di DOWNLOAD_DIR."""
    try:
        fname = f"FAIL_{kode}_{label}.png"
        path = os.path.join(DOWNLOAD_DIR, fname)
        driver.save_screenshot(path)
        say(f"      [screenshot] saved: {path}")
        return path
    except Exception as e:
        say(f"      [screenshot] failed: {e}")
        return None

# ============================================================
# ============================================================
JS_CLICK_FIRST_TAB_CLOSE = JS_VIS + """
return (function(){
  // v8.14.2 RE-DESIGN: close HANYA sub-tab dengan text pattern SJ.
  //
  // Pembelajaran dari v8.14.1 (gagal):
  //   - Asumsi `div.module-tab` = MAIN nav → SALAH
  //   - Di Accurate UI, `div.module-tab` = CONTAINER sub-tab strip (parent dari sub-tabs)
  //   - `div.form-tab-title` = individual sub-tab (child)
  //   - Layer 1 v8.14.1 skip SEMUA close button di dalam `div.module-tab` → akhirnya
  //     close 0 sub-tab → "Data Baru" leftover TETAP ADA → item 1 fail.
  //
  // Pembelajaran dari v8.14 attempt 2 (juga gagal):
  //   - Tanpa Layer 1, selector `i[class*="icon-cancel-2"]` kelebaran → match
  //     close button di tempat lain (modal/popup/main tab) → MENUTUP MENU UTAMA.
  //
  // v8.14.2 STRATEGY: pakai 2 layer yang tepat:
  //   Layer A: close button harus berada di dalam `div.form-tab-title` ancestor.
  //           Ini pastikan kita HANYA close individual sub-tab, BUKAN container/menu.
  //   Layer B: sub-tab ancestor text harus match pattern SJ:
  //           - starts with 'Data Baru' (placeholder unsaved SJ)
  //           - starts with 'IT.' (kode SJ)
  //           Kalau text kosong / beda pattern → SKIP (defensive).
  // v8.18: scan REKURSIF ke dalam iframe (sub-tab strip bisa hidup di frame).
  function scanDoc(doc){
    var btns = doc.querySelectorAll('i.icon-cancel-2.smaller, i[class*="icon-cancel-2"]');
    for (var i=0;i<btns.length;i++){
      var b = btns[i];
      if (!vis(b)) continue;

      // Layer A: cari ancestor sub-tab (form-tab-title).
      // Kalau TIDAK ada → ini bukan sub-tab close button → SKIP.
      var subAncestor = b.closest('div.form-tab-title, .form-tab, li.form-tab-title, .trans-detail-tab');
      if (!subAncestor) continue;

      // Layer B: cek text pattern sub-tab.
      var subText = (subAncestor.innerText || '').trim();
      if (!subText) continue;  // skip text kosong (defensive)
      // Hanya close sub-tab yang match pattern SJ:
      //   - 'Data Baru ...' (unlintil SJ, sering muncul saat user buka SJ baru tanpa save)
      //   - 'IT.xxxx' (kode SJ)
      var isSJPattern = (subText.indexOf('Data Baru') === 0) || (subText.indexOf('IT.') === 0);
      if (!isSJPattern) continue;  // skip — bukan SJ detail tab

      try {
        b.scrollIntoView({block:'center'});
        var init = {bubbles:true, cancelable:true, view:window, button:0, buttons:1};
        ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(t){
          try { b.dispatchEvent(new MouseEvent(t, init)); } catch(e){}
        });
        return true;  // success, close 1 sub-tab
      } catch(e) { continue; }
    }
    var fr;
    try { fr = doc.querySelectorAll('iframe, frame'); } catch(e){ return false; }
    for (var f=0;f<fr.length;f++){
      try{ var d=fr[f].contentDocument; if(d && scanDoc(d)) return true; }catch(e){}
    }
    return false;  // no more SJ-pattern sub-tab to close
  }
  return scanDoc(document);
})();
"""

def close_all_detail_tabs(driver, max_close=10):
    """Close SEMUA detail tab yang kebuka, regardless of kode.
    Dipanggil SEBELUM loop utk bersihin leftover tabs dari previous session.
    Returns: count of tabs closed."""
    closed_count = 0
    for _ in range(max_close):
        switch_top(driver)
        try:
            clicked = driver.execute_script(JS_CLICK_FIRST_TAB_CLOSE)
        except Exception as e:
            say(f"  [close_all_detail_tabs] JS error: {e}")
            break
        if not clicked:
            break  # no more visible close buttons
        closed_count += 1
        say(f"  [close_all_detail_tabs] closed tab #{closed_count}")
        time.sleep(1.5)  # wait for loading (user confirm: ada loading setelah close)
    return closed_count

def search_kode(driver, kode, fr):
    """Ketik kode + klik btn-search via JS. Return True kalau row kode muncul."""
    reframe(driver, fr)
    res = driver.execute_script(JS_SET_KEYWORD, kode)
    if not res or not res.get("ok"):
        say(f"    [ERROR] Search box tidak ditemukan.")
        return False
    time.sleep(0.3)
    driver.execute_script("""
        var b = document.querySelector("button.btn-search");
        if (b) b.click();
    """)
    end = time.time() + 12
    while time.time() < end:
        reframe(driver, fr)
        r = driver.execute_script(JS_FIND_ROW_WITH_KODE, kode)
        if r and r.get("found"):
            return True
        time.sleep(0.5)
    return False

# ============================================================
# STEP 2: SINGLE-CLICK CELL → OPEN DETAIL (BUKAN double-click!)
# ============================================================
# CRITICAL FIX v8.2: gunakan JS clickSeq (native MouseEvent dispatch) sebagai PRIMARY method.
# ActionChains.click() does NOT trigger SlickGrid's onClick handler — only native JS
# MouseEvent dispatch does (proven in v6: "Detail kebuka via DETAIL_INPUT"). v8/v8.1
# regressed to ActionChains.click() → detail never opens → "btnCommentAttachment tidak
# ditemukan". v8.2 restores JS clickSeq as PRIMARY, ActionChains only as last-resort fallback.
def click_cell_open_detail(driver, fr, kode):
    """Single-click cell di row berisi kode -> detail terbuka (AJAX).
    JS clickSeq native MouseEvent (dipakai SlickGrid) + fallback dblclick,
    ActionChains fallback terakhir. Return label metode atau None."""
    def find_cell():
        """Re-mark + cari cell (data-fl-target=2). Fallback ke row (data-fl-target=1)."""
        reframe(driver, fr)
        driver.execute_script(JS_FIND_ROW_WITH_KODE, kode)
        c = find_marked_attr(driver, "2", timeout=2)
        if not c:
            c = find_marked_attr(driver, "1", timeout=2)
        return c

    cell = find_cell()
    if not cell:
        say("    [WARNING] Cell/row tidak ditemukan setelah search.")
        return None

    def try_strategy(label, click_fn):
        """Coba 1 strategi click, cek detail kebuka dalam 4s. Return label kalau sukses, None kalau gagal."""
        c = find_cell()  # re-find (mungkin stale setelah strategi sebelumnya)
        if not c:
            say(f"    [{label}] cell hilang/stale")
            return None
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", c)
        except: pass
        try:
            click_fn(c)
        except Exception as e:
            say(f"    [{label}] exception: {e}")
            return None
        # Tunggu AJAX detail-item-transfer.do (max 4s per strategi)
        end = time.time() + 4
        while time.time() < end:
            try:
                switch_top(driver)
                if driver.execute_script(JS_DETAIL_OPEN, kode):
                    return label
            except: pass
            time.sleep(0.3)
        return None

    # 1. PRIMARY: JS clickSeq (native MouseEvent — pointerdown+mousedown+pointerup+mouseup+click)
    #    Matches recording: user single-clicked cell.
    say("    [1] JS clickSeq (native MouseEvent dispatch)...")
    r = try_strategy("JS_CLICK_SEQ", lambda t: driver.execute_script(JS_CLICK_SEQ, t))
    if r:
        say(f"    [OK] Detail kebuka via {r}")
        return r

    # 2. FALLBACK: v6 full clickSeq + dblclick (proven to work in v6)
    say("    [2] JS clickSeq + dblclick (v6 approach)...")
    r = try_strategy("JS_CLICK_SEQ_DBL", lambda t: driver.execute_script(JS_CLICK_SEQ_DBL, t))
    if r:
        say(f"    [OK] Detail kebuka via {r}")
        return r

    # 3. FALLBACK: simple element.click() via JS
    say("    [3] element.click() via JS...")
    r = try_strategy("JS_CLICK", lambda t: driver.execute_script("arguments[0].click();", t))
    if r:
        say(f"    [OK] Detail kebuka via {r}")
        return r

    # 4. FALLBACK: ActionChains double-click
    say("    [4] ActionChains double-click...")
    r = try_strategy("AC_DBLCLICK", lambda t: ActionChains(driver).move_to_element(t).double_click().perform())
    if r:
        say(f"    [OK] Detail kebuka via {r}")
        return r

    # 5. FALLBACK (terakhir): ActionChains single-click — least reliable for SlickGrid
    say("    [5] ActionChains single-click...")
    r = try_strategy("AC_CLICK", lambda t: ActionChains(driver).move_to_element(t).click().perform())
    if r:
        say(f"    [OK] Detail kebuka via {r}")
        return r

    say("    [WARNING] Semua strategi click gagal buka detail (per JS_DETAIL_OPEN).")
    say("    [INFO] Click dispatched via JS clickSeq. Lanjut — wait_detail_open(15s) di caller.")
    # Kembalikan label primary — process_one_kode akan panggil wait_detail_open(15s) buat
    # pastika detail benar-benar kebuka (mungkin JS_DETAIL_OPEN marker belum sempat render).
    return "JS_CLICK_SEQ_DISPATCHED"

def wait_detail_open(driver, kode, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        try:
            switch_top(driver)
            if driver.execute_script(JS_DETAIL_OPEN, kode): return True
        except: pass
        time.sleep(0.3)
    return False

# ============================================================
# STEP 3: CLICK i#btnCommentAttachment (tombol Komentar/Dokumen)
# ============================================================
def click_comment_attachment(driver):
    """Klik i#btnCommentAttachment via JS clickSeq (native MouseEvent) — ActionChains nggak reliable
    buat trigger jQuery dropdown handler Accurate (sama kayak cell click issue v8.1).
    v8.4: PRIMARY = JS clickSeq SINGLE (no dblclick — dblclick bisa toggle/close dropdown).
    v8.18: cari tombol via deep-scan REKURSIF (JS_FIND_BTN_COMMENT) — tombol bisa
    hidup di dalam iframe, dulu find_element(By.ID) top-doc saja."""
    try:
        switch_top(driver)
        loc = driver.execute_script(JS_FIND_BTN_COMMENT)
    except Exception as e:
        say(f"  [WARNING] deep-scan btnCommentAttachment gagal: {e}")
        loc = None
    if not loc:
        return None
    el = find_marked(driver, loc.get("path") or [], timeout=3)
    if not el:
        return None
    # v8.18.1 FIX: HAPUS mark setelah klik — kalau tidak, i#btnCommentAttachment
    # tetap membawa data-fl-target="1", dan find_marked() di
    # click_first_dropdown_item mengambil elemen PERTAMA ber-mark di document
    # order (btnCommentAttachment, BUKAN <a> dropdown yang baru ditandai) →
    # klik dropdown jatuh ke tombol lama → panel attachment tidak pernah
    # terbuka → E_DOWNLOAD_ICON. (Terbukti oleh E2E fase SJ-happy.)
    try:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
        driver.execute_script(JS_CLICK_SEQ_SINGLE, el)
        clear_mark(driver, loc.get("path") or [])
        return "JS_CLICKSEQ_" + str(loc.get("how", "?")).upper()
    except Exception as e:
        say(f"  [WARNING] JS clickSeq on btnCommentAttachment failed: {e}")
        clear_mark(driver, loc.get("path") or [])
    # Fallback: ActionChains (lama) — kalau JS clickSeq somehow gagal
    return smart_click(driver, el)

# ============================================================
# STEP 4: CLICK FIRST <a> IN DROPDOWN (.drop-left)
# ============================================================
# FIX v8.1: HANYA cari ul.drop-left (BUKAN ul generik) + track dropdown BARU
# (yg muncul setelah klik btnCommentAttachment). Ini cegah klik Dashboard link.
JS_COUNT_DROPLEFT = JS_VIS + """
return (function(){
  // v8.18: scan REKURSIF — dropdown bisa hidup di dalam iframe.
  var out = {total:0, visible:0};
  function scan(doc){
    var uls;
    try { uls = doc.querySelectorAll('ul.drop-left'); } catch(e){ return; }
    for (var i=0;i<uls.length;i++){
      out.total++;
      if (vis(uls[i])) out.visible++;
    }
    var fr;
    try { fr = doc.querySelectorAll('iframe, frame'); } catch(e){ return; }
    for (var f=0;f<fr.length;f++){
      try{ var d=fr[f].contentDocument; if(d) scan(d); }catch(e){}
    }
  }
  scan(document);
  return out;
})();
"""

JS_FIND_NEW_DROPDOWN_A = JS_VIS + """
return (function(beforeVisible){
  var ATTR='data-fl-target';
  // v8.18: scan REKURSIF + return PATH iframe tempat <a> ditemukan
  // (find_marked(path) di Python pakai path ini utk switch context).
  function scan(doc, path){
    var uls;
    try { uls = doc.querySelectorAll('ul.drop-left'); } catch(e){ return null; }
    for (var i=0;i<uls.length;i++){
      var ul = uls[i];
      if (!vis(ul)) continue;
      var r = ul.getBoundingClientRect();
      if (r.width<=0 || r.height<=0) continue;
      // Cari <a> pertama yg visible di dropdown ini
      var links = ul.querySelectorAll('a, li > a');
      for (var j=0;j<links.length;j++){
        var a = links[j];
        if (!vis(a)) continue;
        var t = (a.innerText||'').trim();
        if (!t || t.length > 40) continue;
        // EXCLUDE link Dashboard/main-menu (href #module-accurate__dashboard)
        var href = (a.getAttribute('href')||'');
        if (href.indexOf('dashboard') !== -1) continue;
        // v8.11: PREFER "Dokumen *" (asterisk = has document). Only return <a> with
        // text containing '*'. 'Dokumen' (no asterisk) -> skip -> null -> E_DROPDOWN
        // (honest, no document). User confirmed: 'Dokumen' (no asterisk) = no document,
        // no need to click, current E_DROPDOWN handling OK.
        if (t.indexOf('*') === -1) continue;  // skip 'Dokumen' (no asterisk) — no document
        a.setAttribute(ATTR,'1');
        return {text:t, href:href.slice(0,80), idx:i, path:path};
      }
    }
    var fr;
    try { fr = doc.querySelectorAll('iframe, frame'); } catch(e){ return null; }
    for (var f=0;f<fr.length;f++){
      try{ var d=fr[f].contentDocument; if(!d) continue;
           var res=scan(d, path.concat([f])); if(res) return res; }catch(e){}
    }
    return null;
  }
  return scan(document, []);
})(arguments[0]);
"""

def click_first_dropdown_item(driver, timeout=8):
    """Setelah btnCommentAttachment diklik, tunggu dropdown (ul.drop-left)
    baru muncul, lalu klik <a> pertama ("Dokumen *" = ada dokumen).
    Return metode click atau None."""
    switch_top(driver)
    time.sleep(1.5)
    # Catat jumlah dropdown visible sebelum (baseline)
    try:
        before = driver.execute_script(JS_COUNT_DROPLEFT) or {"visible":0}
    except:
        before = {"visible":0}
    say(f"      [baseline] ul.drop-left total:{before.get('total',0)} visible:{before.get('visible',0)}")
    end = time.time() + timeout
    while time.time() < end:
        switch_top(driver)
        # v8.18.1: bersihkan mark data-fl-target=1 BASI sebelum scan —
        # supaya find_marked() di bawah pasti mengambil <a> dropdown yang
        # BARU ditandai (bukan elemen lama yang lupa di-clear, mis. sisa
        # btnCommentAttachment). JS di bawah menandai ulang tiap iterasi.
        try: clear_mark(driver, [])
        except Exception: pass
        try:
            ux = driver.execute_script(JS_FIND_NEW_DROPDOWN_A, before.get("visible",0))
            if ux:
                say(f"      [found] dropdown <a>: text='{ux.get('text','')}' href='{ux.get('href','')[:40]}'")
                el = find_marked(driver, ux.get("path") or [], timeout=2)
                if el:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                    try:
                        driver.execute_script(JS_CLICK_SEQ_SINGLE, el)
                        clear_mark(driver, ux.get("path") or [])
                        return "JS_CLICKSEQ"
                    except Exception as e:
                        say(f"      [WARNING] JS clickSeq gagal: {e}, fallback ActionChains")
                        clear_mark(driver, ux.get("path") or [])
                        how = smart_click(driver, el)
                        clear_mark(driver, ux.get("path") or [])
                        return how
        except: pass
        time.sleep(0.4)
    return None

# ============================================================
# DIAGNOSTIC DUMP (v8.5) — dump ALL ul.drop-left + items + attachment panels
# ============================================================
# Purpose: lihat REAL DOM state di 2 titik kritikal:
#   - step 3.5 (after click_comment_attachment) — apakah btnCommentAttachment
#     click benar2 buka dropdown? Berapa ul.drop-left visible? Itemnya apa?
#   - step 4.5 (after click_first_dropdown_item) — apakah dropdown <a> click
#     benar2 buka attachment panel? Panel ada + visible?
# Dari dump ini, fix selector v8.6 ditulis berdasar data nyata (bukan tebakan).
# ============================================================
# STEP 5: WAIT ATTACHMENT PANEL + CLICK icon-download-2
# ============================================================
def wait_attachment_panel(driver, timeout=15):
    """Tunggu div[id^='accurate__company__attachment'] visible.
    v8.18: cek via deep-scan rekursif (dulu find_elements top-doc saja)."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            switch_top(driver)
            if driver.execute_script(JS_ANY_PANEL_VISIBLE):
                return True
        except: pass
        time.sleep(0.5)
    return False

# FIX v8.1: cari i.icon-download-2 HANYA di dalam attachment panel (div[id^='accurate__company__attachment'])
# (sebelumnya cari di seluruh dokumen -> bisa ketemu icon-download-2 di tempat lain)
JS_FIND_DOWNLOAD_ICON = JS_VIS + """
return (function(){
  var ATTR='data-fl-target';
  // v8.18: scan REKURSIF + return PATH iframe tempat <a> ditemukan.
  function scan(doc, path){
    var panels;
    try { panels = doc.querySelectorAll("div[id^='accurate__company__attachment']"); } catch(e){ return null; }
    for (var p=0;p<panels.length;p++){
      var panel = panels[p];
      if (!vis(panel)) continue;
      var icons = panel.querySelectorAll('i.icon-download-2, i[class*="icon-download"]');
      for (var i=0;i<icons.length;i++){
        var ic = icons[i];
        if (!vis(ic)) continue;
        var a = ic.closest('a');
        if (a && vis(a)){
          a.setAttribute(ATTR,'1');
          return {text:(a.innerText||'').trim().slice(0,40), href:(a.getAttribute('href')||'').slice(0,100), panel:panel.id, path:path};
        }
      }
    }
    var fr;
    try { fr = doc.querySelectorAll('iframe, frame'); } catch(e){ return null; }
    for (var f=0;f<fr.length;f++){
      try{ var d=fr[f].contentDocument; if(!d) continue;
           var res=scan(d, path.concat([f])); if(res) return res; }catch(e){}
    }
    return null;
  }
  return scan(document, []);
})();
"""

def click_download_icon(driver, timeout=10):
    """Cari i.icon-download-2 di dalam <a>, klik <a>-nya → download."""
    end = time.time() + timeout
    while time.time() < end:
        switch_top(driver)
        try:
            ux = driver.execute_script(JS_FIND_DOWNLOAD_ICON)
            if ux:
                el = find_marked(driver, ux.get("path") or [], timeout=2)
                if el:
                    how = smart_click(driver, el)
                    clear_mark(driver, ux.get("path") or [])
                    return how
        except: pass
        time.sleep(0.4)
    return None

# ============================================================
# CLEANUP: CLOSE ATTACHMENT OVERLAY + DETAIL TAB
# ============================================================
def close_attachment_overlay(driver, timeout=5):
    """Tutup overlay attachment. FIX v8.1: priority div.window-overlay button.btn-close
    (bukan btn-close generik yg bisa kena tombol lain).
    v8.18: cari + klik via deep-scan REKURSIF (overlay bisa hidup di dalam
    iframe — dulu find_elements top-doc saja)."""
    end = time.time() + timeout
    while time.time() < end:
        switch_top(driver)
        try:
            if driver.execute_script(JS_CLOSE_OVERLAY_DEEP):
                return True
        except: pass
        time.sleep(0.4)
    return False

def close_detail_tab(driver, kode, timeout=10):
    """Tutup tab detail (klik X i.icon-cancel-2.smaller di tab berisi kode).
    v8.8: VERIFY tab beneran hilang. Retry klik X max 3x. User confirm: ada loading
    setelah close, jadi perlu cek tab beneran gone sebelum return."""
    for attempt in range(3):
        switch_top(driver)
        try:
            cl = driver.execute_script(JS_MARK_CLOSE, kode)
            if not cl:
                # tab udah nggak ada (berisi kode) -> sudah close
                return True
            el = find_marked(driver, cl["path"], timeout=3)
            if el:
                smart_click(driver, el)
                clear_mark(driver, cl["path"])
                say(f"  [close_detail_tab] attempt {attempt+1}: klik X, tunggu loading...")
                time.sleep(1.5)  # user confirm: ada loading setelah close
            else:
                clear_mark(driver, cl["path"])
                # cek lagi apakah tab masih ada
                cl2 = driver.execute_script(JS_MARK_CLOSE, kode)
                if not cl2:
                    return True
        except Exception as e:
            say(f"  [close_detail_tab] attempt {attempt+1} error: {e}")
        # verify: cek tab (elemen berisi kode) masih ada?
        switch_top(driver)
        still_open = driver.execute_script(JS_DETAIL_OPEN, kode)  # JS_DETAIL_OPEN cek input value=kode / #btnCommentAttachment
        # also check: is the kode still in a tab element? (v8.18: deep-scan rekursif)
        try:
            kode_in_tab = bool(driver.execute_script(JS_KODE_IN_TABS, kode))
        except:
            kode_in_tab = False
        if not kode_in_tab and not still_open:
            return True  # tab beneran gone
    return False  # 3x retry masih ada

def recover_to_list(driver, kode):
    """Cleanup buat recovery ke list view: tutup overlay + tab detail.
    v8.18: klik btnToggleList via deep-scan REKURSIF — tombol ini hidup di
    dalam iframe (bukti: error user lama 'no such element: btnToggleList'
    di Draft IA, fix v7.4; struktur app sama)."""
    close_attachment_overlay(driver, timeout=3)
    close_detail_tab(driver, kode, timeout=3)
    # Klik btnToggleList buat pastikan di list view
    try:
        switch_top(driver)
        if driver.execute_script(JS_CLICK_TOGGLE_LIST_DEEP):
            time.sleep(1)
    except: pass

# ============================================================
# DOWNLOAD WAIT
# ============================================================
def snapshot_downloads():
    try: return set(os.listdir(DOWNLOAD_DIR))
    except: return set()

def wait_new_download(before, timeout=90):
    end = time.time() + timeout
    while time.time() < end:
        try: cur = set(os.listdir(DOWNLOAD_DIR))
        except: time.sleep(0.25); continue
        pending = [f for f in cur if f.endswith(('.crdownload', '.part', '.tmp'))]
        new = [f for f in (cur - before)
               if not f.endswith(('.crdownload', '.part', '.tmp'))
               and f.lower().endswith(DL_EXTS)]
        if new and not pending:
            cand = sorted(new, key=lambda f: os.path.getmtime(os.path.join(DOWNLOAD_DIR, f)))[-1]
            p = os.path.join(DOWNLOAD_DIR, cand)
            try:
                s1 = os.path.getsize(p); time.sleep(0.4); s2 = os.path.getsize(p)
                if s1 == s2 and s1 > 0: return cand
            except: pass
        time.sleep(0.25)
    return None

# ============================================================
# INFO LAINNYA TAB + CABANG EXTRACTION + RENAME FILE (v8.3)
# ============================================================
# Reuse pattern dari unduh_xls_loop.py (JS_CLICK_INFO_TAB — proven trigger Info lainnya tab).
# Cabang value dibaca via KO observable (vm.formData.branch().name) — pattern dari
# accurate_bot.py verify_form_observables(). Fallback: input.value + label 'Cabang' scan.
# Rename file ke {kode}_Tanggal_{cabang}.{ext} (sanitized: hilangkan \\ / : * ? " < > |,
# titik dipertahankan utk format cabang spt '1310.GRTSUM').

JS_CLICK_INFO_TAB = JS_VIS + """
return (function(){
  function clickSeq(el){
    if (!el) return;
    const init = {bubbles:true, cancelable:true, view:window, button:0, buttons:1};
    ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t=>{
      try{ el.dispatchEvent(new MouseEvent(t, init)); }catch(e){}
    });
  }
  function scan(doc){
    let el = doc.querySelector('a[title="Info lainnya"], a.left-tab[title="Info lainnya"], .icn-transaction-header');
    if (el && vis(el)) { clickSeq(el.closest('a') || el); return 'TITLE'; }
    const nodes = Array.from(doc.querySelectorAll('a, span, div, li, label')).filter(x=>{
      const t = (x.innerText || x.textContent || '').trim();
      return t === 'Info lainnya' && vis(x);
    });
    if (nodes.length){
      nodes.sort((a,b)=>(a.innerText||'').length-(b.innerText||'').length);
      clickSeq(nodes[0]);
      return 'TEXT';
    }
    const fr = doc.querySelectorAll('iframe, frame');
    for (let i=0;i<fr.length;i++){
      try{ const d=fr[i].contentDocument; if(d){ const r=scan(d); if(r) return r; } }catch(e){}
    }
    return null;
  }
  return scan(document);
})()
"""

JS_DUMP_INFO_LAINNYA = JS_VIS + """
return (function(){
  var out = {fields: []};
  // Cari semua elemen label/value di Info Lainnya panel.
  // Accurate forms: label di <label>/<div>/<span>, value di sibling <span>/<div>/<input>
  // Pattern 1: <div class="input-control..."><label>Cabang</label><input ...> or <div>value</div>
  // Pattern 2: <div><span>Cabang:</span><span>value</span></div>
  // Pattern 3: <label>Cabang</label> diikuti text/value

  // Cari semua <label> dan text-nya, plus sibling value
  var labels = document.querySelectorAll('label, .control-label, [class*="label"]');
  for (var i=0;i<labels.length && out.fields.length<40;i++){
    var lbl = labels[i];
    if (!vis(lbl)) continue;
    var lt = (lbl.innerText||lbl.textContent||'').trim();
    if (!lt || lt.length>40) continue;
    // Cari sibling value: next sibling, atau parent's next child
    var val = '';
    var sib = lbl.nextElementSibling;
    if (sib){
      val = (sib.innerText||sib.textContent||sib.value||'').trim();
    }
    if (!val){
      // cek parent's next sibling
      var psib = lbl.parentElement ? lbl.parentElement.nextElementSibling : null;
      if (psib) val = (psib.innerText||psib.textContent||'').trim();
    }
    if (!val){
      // cek kalau label parent punya input
      var par = lbl.parentElement;
      if (par){
        var inp = par.querySelector('input, select, textarea');
        if (inp) val = (inp.value||inp.innerText||'').trim();
      }
    }
    out.fields.push({label: lt.slice(0,30), value: val.slice(0,60), labelClass:(lbl.className||'').toString().slice(0,40)});
  }
  // Juga cari semua <input> dgn value (field values)
  var inps = document.querySelectorAll('input[type="text"], input:not([type]), input[readonly], select');
  for (var j=0;j<inps.length && out.fields.length<60;j++){
    var inp = inps[j];
    if (!vis(inp)) continue;
    var nm = inp.name||'';
    var val = (inp.value||'').trim();
    if (val && val.length<60){
      out.fields.push({label: 'INPUT:'+nm, value: val.slice(0,60), labelClass: (inp.className||'').toString().slice(0,40)});
    }
  }
  // Cari semua div/span berisi "Cabang" (case insensitive)
  var all = document.querySelectorAll('div, span, li, td');
  for (var k=0;k<all.length && out.fields.length<80;k++){
    var el = all[k];
    if (!vis(el)) continue;
    var t = (el.innerText||'').trim();
    if (!t || t.length>80) continue;
    var low = t.toLowerCase();
    if (low.indexOf('cabang') !== -1 || low.indexOf('branch') !== -1){
      out.fields.push({label: 'CONTAINS_CABANG:', value: t.slice(0,70), labelClass:(el.className||'').toString().slice(0,40)});
    }
  }
  return out;
})();
"""

JS_READ_CABANG = JS_VIS + """
return (function(){
  // v8.7: label-sibling (EXACT "Cabang" + nextElementSibling) jadi PRIMARY method.
  //       Pattern dari dump JS_DUMP_INFO_LAINNYA (label 'Cabang' + nextElementSibling).
  //       v8.6 salah baca 'Tanggal' karena label-sibling pakai 'parent children scan' (greedy)
  //       + match pakai startsWith('CABANG') (ke-match 'Cabang:' dll). v8.7: EXACT match +
  //       nextElementSibling (sama persis kayak dump). KO observable + input[name=branch] jadi
  //       fallback. return {value, method} supaya extract_cabang_value bisa log method yg match.
  function getVM(el){
    try { if (window.ko && ko.contextFor) return ko.contextFor(el).$data; } catch(e) {}
    try { if (window.ko && ko.dataFor) return ko.dataFor(el); } catch(e) {}
    return null;
  }
  function read(doc){
    // 1. PRIMARY (v8.7): label-sibling — EXACT "Cabang" label + nextElementSibling value.
    //    Pattern dari JS_DUMP_INFO_LAINNYA: label 'Cabang' + nextElementSibling
    //    class='indent-1 required' via lbl.nextElementSibling innerText. v8.6 salah karena
    //    pakai 'parent children scan' (greedy, ambil sibling pertama yg non-empty = 'Tanggal').
    //    v8.7: EXACT match (case-insensitive, bukan contains/startsWith — hindari 'Cabang:' /
    //    'Cabang Pengirim') + baca nextElementSibling innerText/textContent/value persis kayak
    //    dump. Fallback: parentElement.nextElementSibling innerText, lalu parent input value.
    try {
      let labels = Array.from(doc.querySelectorAll('label, .control-label, [class*="label"]'));
      for (let lbl of labels) {
        if (!vis(lbl)) continue;
        let lt = (lbl.innerText || lbl.textContent || '').trim();
        if (!lt) continue;
        if (lt.toUpperCase() !== 'CABANG') continue;  // EXACT match only (hindari 'Cabang:' / 'Cabang Pengirim')
        let val = '';
        // a. nextElementSibling innerText/textContent/value (SAME as dump)
        let sib = lbl.nextElementSibling;
        if (sib) {
          val = ((sib.innerText || sib.textContent || sib.value || '') + '').trim();
        }
        // b. parentElement.nextElementSibling innerText/textContent (SAME as dump fallback)
        if (!val) {
          let psib = lbl.parentElement ? lbl.parentElement.nextElementSibling : null;
          if (psib) val = ((psib.innerText || psib.textContent || '') + '').trim();
        }
        // c. parent input/select/textarea value (SAME as dump fallback)
        if (!val) {
          let par = lbl.parentElement;
          if (par) {
            let inp = par.querySelector('input, select, textarea');
            if (inp) val = ((inp.value || inp.innerText || '') + '').trim();
          }
        }
        if (val && val.length < 60) return {value: val, method: 'label sibling (exact "Cabang" + nextElementSibling)'};
      }
    } catch(e) {}

    // 2. FALLBACK: KO observable vm.formData.branch().name  (pattern dari accurate_bot.py)
    try {
      let inp = doc.querySelector('input[name="branch"]');
      if (inp && inp.isConnected && vis(inp)) {
        let vm = getVM(inp);
        if (vm && vm.formData) {
          if (typeof vm.formData.branch === 'function') {
            let b = vm.formData.branch();
            if (b && typeof b === 'object') {
              if (b.name) return {value: String(b.name).trim(), method: 'KO observable (formData.branch().name)'};
              if (b.no)  return {value: String(b.no).trim(),  method: 'KO observable (formData.branch().no)'};
            }
            if (typeof b === 'string' && b) return {value: b.trim(), method: 'KO observable (formData.branch() string)'};
          }
          if (typeof vm.formData.branchId === 'function') {
            let bid = vm.formData.branchId();
            if (bid) {
              try {
                if (window.acc && acc.staticData && typeof acc.staticData.branchListOption === 'function') {
                  let opts = acc.staticData.branchListOption() || [];
                  for (let i=0;i<opts.length;i++){
                    let o = opts[i] || {};
                    if (o && (o.id === bid || String(o.id) === String(bid))) {
                      if (o.name) return {value: String(o.name).trim(), method: 'KO observable (branchId+branchListOption.name)'};
                    }
                  }
                }
              } catch(e) {}
              return {value: String(bid).trim(), method: 'KO observable (branchId fallback)'};
            }
          }
        }
        // 2c. plain input.value (Accurate build sometimes set value langsung)
        if (inp.value && inp.value.trim()) return {value: inp.value.trim(), method: 'input branch (input[name=branch].value)'};
      }
    } catch(e) {}

    // 3. recursive iframe scan (detail form bisa ada di iframe)
    const fr = doc.querySelectorAll('iframe, frame');
    for (let i=0;i<fr.length;i++){
      try{ const d=fr[i].contentDocument; if(d){ const r=read(d); if(r && r.value) return r; } }catch(e){}
    }
    return null;
  }
  return read(document);
})()
"""

def click_info_lainnya_tab(driver, timeout=8):
    """Klik tab 'Info lainnya' di detail form.
    Return True kalau ketemu & di-klik (atau sudah aktif), False kalau nggak ketemu.
    Reuse JS_CLICK_INFO_TAB (proven pattern dari unduh_xls_loop.py JS_CLICK_INFO_TAB):
      - a[title="Info lainnya"], a.left-tab[title="Info lainnya"], .icn-transaction-header
      - fallback: elements dengan text persis 'Info lainnya'
      - recursive iframe scan (detail form bisa ada di iframe).
    """
    end = time.time() + timeout
    switch_top(driver)
    while time.time() < end:
        try:
            switch_top(driver)
            res = driver.execute_script(JS_CLICK_INFO_TAB)
            if res:  # 'TITLE' or 'TEXT'
                time.sleep(0.4)  # kasih waktu panel Info Lainnya render field Cabang
                return True
        except Exception:
            pass
        time.sleep(0.3)
    return False

def dump_info_lainnya_fields(driver):
    """Diagnostic: dump semua pasangan label+value di panel Info Lainnya."""
    switch_top(driver)
    try:
        st = driver.execute_script(JS_DUMP_INFO_LAINNYA)
    except Exception as e:
        say(f"    [DUMP ERR] {e}")
        return
    if not st or not isinstance(st, dict):
        tn = type(st).__name__ if st is not None else 'None'
        say(f"    [DUMP] no output (script returned {tn})")
        return
    fields = st.get('fields', []) or []
    say(f"\n    ===== DUMP: Info Lainnya fields ({len(fields)}) =====")
    for i, f in enumerate(fields):
        say(f"      [{i}] label='{f.get('label','')}' value='{f.get('value','')}' class='{f.get('labelClass','')}'")
    # Highlight any field whose label or value contains 'cabang' or 'branch' (case insensitive)
    cabang_candidates = [f for f in fields
                        if 'cabang' in (f.get('label','')+f.get('value','')).lower()
                        or 'branch' in (f.get('label','')+f.get('value','')).lower()]
    if cabang_candidates:
        say(f"      --- CABANG CANDIDATES ({len(cabang_candidates)}) ---")
        for c in cabang_candidates:
            say(f"        label='{c.get('label','')}' value='{c.get('value','')}'")
    else:
        say(f"      (no field with 'cabang'/'branch' in label or value)")
    say(f"    ===== END DUMP =====\n")

def extract_cabang_value(driver, timeout=10):
    """Baca value Cabang dari panel Info Lainnya. Urutan: KO observable
    formData.branch() -> branchId+branchListOption -> input branch ->
    label sibling -> recursive iframe. Return string atau None."""
    # DIAGNOSTIC: dump all fields first (one-shot snapshot, no retry biar nggak spam output)
    dump_info_lainnya_fields(driver)

    # Extraction attempt loop (kasih waktu panel render kalau field belum available)
    end = time.time() + timeout
    switch_top(driver)
    while time.time() < end:
        try:
            switch_top(driver)
            res = driver.execute_script(JS_READ_CABANG)
            if res and isinstance(res, dict):
                val = (res.get('value') or '').strip()
                if val:
                    say(f"    [method={res.get('method','?')}] cabang='{val}'")
                    return val
            elif res and isinstance(res, str):
                # legacy fallback (kalau JS lama belum di-update, return string) — strip + return
                val = res.strip()
                if val:
                    say(f"    [method=legacy string] cabang='{val}'")
                    return val
        except Exception:
            pass
        time.sleep(0.3)
    say(f"    [method=none] cabang tidak terbaca setelah {timeout}s -> fallback TanpaCabang")
    return None

def extract_tanggal_value(driver, timeout=5):
    """v8.9: baca value input[name='transDate'] dari detail form = tanggal transaksi.
    Dari v8.8 dump utk 20451: [14] INPUT:transDate value='24/09/2026'. Ini DATE VALUE
    sebenarnya (BUKAN literal 'Tanggal' yg dipake v8.3-v8.8 di filename).
    Return string tanggal (e.g. '24/09/2026') atau None kalau nggak ketemu.
    Caller (process_one_kode 7.6) replace '/' -> '-' jadi '24-09-2026' utk readability,
    lalu sanitize_for_filename strip sisa forbidden chars. Fallback literal 'Tanggal'
    kalau None (supaya filename tetap jalan)."""
    end = time.time() + timeout
    while time.time() < end:
        switch_top(driver)
        try:
            # v8.18: scan REKURSIF — transDate bisa hidup di dalam iframe.
            val = driver.execute_script("""
                function scan(doc){
                  var inp = doc.querySelector("input[name='transDate']");
                  if (inp && inp.value) return inp.value;
                  var fr = doc.querySelectorAll('iframe, frame');
                  for (var i=0;i<fr.length;i++){
                    try{ var d=fr[i].contentDocument; if(d){ var r=scan(d); if(r) return r; } }catch(e){}
                  }
                  return null;
                }
                return scan(document);
            """)
            if val:
                return val
        except: pass
        time.sleep(0.5)
    return None

def sanitize_for_filename(value):
    """Buang karakter Windows-forbidden + control chars (newline, tab, dll) utk filename.
    Titik DIPERTAHANKAN (format cabang spt '1310.GRTSUM' butuh titik utuh).
    v8.6: sebelumnya cuma strip \\ / : * ? " < > | — NEWLINE \\n \\r dan control chars
    (\\t, \\x00-\\x1f) SURVIVE, jadi value spt 'Dicetakemail\\nBelum cetakemail' lolot
    sanitization -> filename invalid -> rename gagal 3x. Sekarang strip control chars
    juga + collapse whitespace jadi single space + trim."""
    if not value:
        return ""
    # Strip control chars (\\x00-\\x1f includes \\n \\r \\t; \\x7f = DEL) + Windows-forbidden chars.
    # KEEP dots, letters, digits, spaces, dashes, parens, dll.
    value = re.sub(r'[\x00-\x1f\x7f\\/:*?"<>|]', '', str(value))
    # Collapse remaining whitespace (multiple spaces) jadi single space, lalu trim.
    value = re.sub(r'\s+', ' ', value).strip()
    return value

def rename_download_file(original_path, kode, tanggal, cabang):
    """Rename file ke {kode}_{tanggal}_{cabang}.{ext}. Kalau target sudah
    ada, tambah suffix _1/_2. Retry 3x (file bisa ter-lock Chrome).
    Return path baru, atau path asli kalau rename gagal."""
    if not original_path or not os.path.exists(original_path):
        return original_path
    ext = os.path.splitext(original_path)[1]
    safe_cabang = sanitize_for_filename(cabang) if cabang else ""
    if not safe_cabang:
        safe_cabang = "TanpaCabang"
    safe_tanggal = sanitize_for_filename(tanggal) if tanggal else ""
    if not safe_tanggal:
        safe_tanggal = "Tanggal"  # fallback literal (v8.3-v8.8 behavior)
    new_name = f"{kode}_{safe_tanggal}_{safe_cabang}{ext}"
    folder = os.path.dirname(original_path)
    new_path = os.path.join(folder, new_name)
    # Kalau target sudah ada, tambah suffix _1, _2, dst biar nggak overwrite
    if os.path.exists(new_path):
        i = 1
        while os.path.exists(new_path):
            new_path = os.path.join(folder, f"{kode}_{safe_tanggal}_{safe_cabang}_{i}{ext}")
            i += 1
    # Retry rename 3x (file mungkin masih locked oleh Chrome sesaat setelah download selesai)
    for attempt in range(3):
        try:
            os.rename(original_path, new_path)
            return new_path
        except OSError:
            time.sleep(0.5)
    # Kalau rename gagal 3x, kembalikan path asli (file tetap ada, cuma nggak ke-rename)
    say(f"    [WARNING] Rename gagal 3x (file locked?). Pakai nama asli: {os.path.basename(original_path)}")
    return original_path

# ============================================================
# MAIN — proses 1 atau lebih kode (loop)
# ============================================================
def process_one_kode(driver, kode, fr, seq, total):
    """Proses 1 kode: search → klik cell → detail → btnCommentAttachment → dropdown → attachment → download → cleanup."""
    t0 = time.time()
    say_trans_header(seq, total, kode)
    try:
        # 1. Search
        say_step("Search kode")
        if not search_kode(driver, kode, fr):
            say_step("Search kode", "FAIL")
            say(f"     → Kode tidak ditemukan (cek filter date — mungkin bukan transaksi hari ini)")
            return False, "E_SEARCH"
        say_step("Search", "OK")

        # 2. Single-click cell → detail
        say_step("Klik cell (buka detail)")
        how = click_cell_open_detail(driver, fr, kode)
        if not how:
            say_step("Klik cell", "FAIL")
            return False, "E_CLICK_CELL"
        say_step("Klik cell", "OK")
        if not wait_detail_open(driver, kode, timeout=15):
            say_step("Detail", "WARN")

        # 3. Click i#btnCommentAttachment
        say_step("Klik Dokumen/Komentar")
        how = click_comment_attachment(driver)
        if not how:
            say_step("Klik Dokumen", "FAIL")
            say(f"     \u2192 Detail mungkin belum kebuka. Coba jalankan ulang, atau cek manual.")
            recover_to_list(driver, kode)
            return False, "E_BTN_COMMENT"
        say_step("Klik Dokumen", "OK")

        # 4. Click first <a> di dropdown
        say_step("Klik dropdown Dokumen")
        how = click_first_dropdown_item(driver, timeout=8)
        if not how:
            say_step("Klik dropdown", "FAIL")
            say(f"     → Dropdown tidak ditemukan (8s). Mungkin SJ ini TANPA dokumen,")
            say(f"       atau btnCommentAttachment click nggak trigger jQuery dropdown handler.")
            dump_state_snapshot(driver, "E_DROPDOWN_FAIL")
            screenshot_fail(driver, kode, "E_DROPDOWN")
            recover_to_list(driver, kode)
            return False, "E_DROPDOWN"
        say_step("Klik dropdown", "OK")

        # 5. Wait attachment panel
        say_step("Tunggu attachment panel")
        if not wait_attachment_panel(driver, timeout=15):
            say_step("Attachment panel", "WARN")

        # 6. Click icon-download-2 → download
        say_step("Klik download")
        before = snapshot_downloads()
        how = click_download_icon(driver, timeout=10)
        if not how:
            say_step("Klik download", "FAIL")
            say(f"     → i.icon-download-2 tidak ditemukan. Mungkin belum ada dokumen yg di-upload utk SJ ini.")
            recover_to_list(driver, kode)
            return False, "E_DOWNLOAD_ICON"
        say_step("Klik download", "OK")

        # 7. Wait file
        say_step("Tunggu file tersimpan")
        fname = wait_new_download(before, timeout=90)
        if not fname:
            say_step("Tunggu file", "FAIL")
            say(f"     \u2192 Download tidak selesai 90s. Cek manual: {DOWNLOAD_DIR}")
            recover_to_list(driver, kode)
            return False, "E_DOWNLOAD_TIMEOUT"
        final = os.path.join(DOWNLOAD_DIR, fname)
        say(f"  File: {os.path.basename(final)}")

        # 7.5 Tutup attachment overlay DULU (supaya detail form accessible utk tab 'Info Lainnya').
        #     Tab 'Info Lainnya' ada di detail form (BUKAN di attachment overlay), jadi overlay
        #     harus ditutup dulu sebelum klik tab. (v8.3 — lihat catatan STEP 6 di docstring.)
        say_step("Tutup attachment overlay")
        close_attachment_overlay(driver, timeout=5)

        # 7.6 Klik tab 'Info Lainnya' + extract Cabang (v8.3) + extract Tanggal (v8.9)
        say_step("Baca Cabang + Tanggal")
        if click_info_lainnya_tab(driver, timeout=8):
            cabang = extract_cabang_value(driver, timeout=10)
            if cabang:
                cabang = sanitize_for_filename(cabang)
                say(f"    Cabang : {cabang}")
            else:
                cabang = "TanpaCabang"
                say(f"    Cabang : {cabang} (fallback)")
            tanggal_raw = extract_tanggal_value(driver, timeout=5)
            if tanggal_raw:
                tanggal = tanggal_raw.replace('/', '-')  # "24/09/2026" -> "24-09-2026"
                tanggal = sanitize_for_filename(tanggal)
                say(f"    Tanggal: {tanggal}")
            else:
                tanggal = "Tanggal"  # fallback literal (v8.3-v8.8 behavior)
                say(f"    Tanggal: {tanggal} (fallback)")
        else:
            cabang = "TanpaCabang"
            tanggal = "Tanggal"
            say_step("Baca Cabang+Tanggal", "WARN")

        # 7.7 Rename file: {kode}_{tanggal}_{cabang}.{ext}  (v8.9: tanggal = date value)
        say_step("Rename file")
        final = rename_download_file(final, kode, tanggal, cabang)
        fname = os.path.basename(final)
        say(f"    \u2192 {kode}_{tanggal}_{cabang}{os.path.splitext(final)[1]}")

        # 8. Tutup tab detail
        say_step("Tutup detail")
        close_detail_tab(driver, kode, timeout=10)
        say_step("Tunggu list ready")
        end = time.time() + 10
        list_ready = False
        while time.time() < end:
            try:
                switch_top(driver)
                # v8.18: cek REKURSIF — input keyword list bisa hidup di
                # dalam iframe bertingkat (setup nested-iframe Accurate).
                if driver.execute_script(JS_LIST_READY):
                    list_ready = True
                    break
            except: pass
            time.sleep(0.5)
        if list_ready:
            say_step("List ready", "OK")
        else:
            say_step("List ready", "WARN")

        dt = time.time() - t0
        say(f"  [OK] Selesai — {fname} ({dt:.1f}s)")
        say(f"  Sudah download ke-{seq} dari {total}")
        return True, fname

    except Exception as e:
        say(f"  [ERROR] {type(e).__name__}: {e}")
        traceback.print_exc()
        recover_to_list(driver, kode)
        return False, "E_UNEXPECTED"

def main():
    say_section("DOWNLOAD SJ GIS — PEMINDAHAN BARANG")
    say(f"  Folder  : {DOWNLOAD_DIR}")
    if not os.path.isdir(DOWNLOAD_DIR):
        say(f"  [ERROR] Folder Downloads tidak ditemukan: {DOWNLOAD_DIR}")
        sys.exit(1)

    raw = os.environ.get("SJ_GIS_KODES", "").strip()
    if raw:
        say(f"  Kode    : {raw[:80]} (dari UI)")
    else:
        raw = input("\nMasukkan kode SJ (1 kode, atau multi dipisah koma):\n  misal: IT.2026.09.19805\n  atau : IT.2026.09.19805, IT.2026.09.20451, IT.2026.09.20447\n\nKode: ").strip()
        if not raw:
            raw = "IT.2026.09.19805"
            say(f"  Kode    : {raw} (default)")
    # Parse multi-kode
    kodes = [k.strip() for k in raw.split(",") if k.strip()]
    kodes = [k for k in kodes if KODE_RE.match(k) or True]  # accept all non-empty
    say(f"  Total   : {len(kodes)} kode")

    driver = connect_chrome()

    say_step("Cari frame list")
    fr = find_list_frame(driver, timeout=12)
    if not fr:
        say_step("Frame list", "FAIL")
        # v8.18: dump diagnostik SEMUA tab — jangan cuma "FAIL" tanpa konteks
        # (log user lama: FAIL 13 detik tanpa tahu Chrome ada di halaman apa).
        dump_tabs_diagnostic(driver)
        say("     → Pastikan halaman LIST Pemindahan Barang terbuka & login aktif.")
        say("     → Baris [DIAG] di atas menunjukkan tiap tab yang terbuka dan")
        say("       apakah grid LIST-nya terdeteksi (keyword/slick-viewport).")
        sys.exit(1)
    say_step("Frame list", "OK")

    say_step("Cleanup state")
    try:
        # Dump pre-cleanup state utk verify hipotesis (ada berapa tab? btn visible?)
        dump_state_snapshot(driver, "PRE_CLEANUP")
        # Step 1: tutup attachment overlay (kalau ada)
        close_attachment_overlay(driver, timeout=3)
        # Step 2: close SEMUA detail tab (NEW v8.14 — replaces recover_to_list("INIT"))
        closed = close_all_detail_tabs(driver, max_close=10)
        say(f"  [cleanup] closed {closed} leftover detail tab(s)")
        # Step 3: click btnToggleList utk ensure list view active
        # (v8.18: deep-scan rekursif — tombol hidup di dalam iframe outer;
        #  dulu find_element top-doc saja → diam-diam gagal.)
        try:
            switch_top(driver)
            if driver.execute_script(JS_CLICK_TOGGLE_LIST_DEEP):
                time.sleep(1)
        except: pass
        say_step("Cleanup state", "OK")
        # Dump post-cleanup state utk verify cleanup berhasil
        dump_state_snapshot(driver, "POST_CLEANUP")
    except Exception as e:
        say_step("Cleanup state", f"WARN ({e})")

    # Loop proses tiap kode
    results = []
    for i, kode in enumerate(kodes, 1):
        ok, result = process_one_kode(driver, kode, fr, i, len(kodes))
        results.append((kode, ok, result))
        downloaded = sum(1 for _, o, _ in results if o)
        say(f"  Sudah download: {downloaded} dari {len(kodes)} kode")
        if i < len(kodes):
            say(f"  (cooldown 1s)")
            time.sleep(1)
            # re-find frame (mungkin berubah)
            fr2 = find_list_frame(driver, timeout=8)
            if fr2: fr = fr2

    # Summary
    say("")
    success = sum(1 for _, ok, _ in results if ok)
    summary = [f"Hasil   : {success}/{len(kodes)} berhasil ({100*success//len(kodes) if kodes else 0}%)"]
    summary.append("File diunduh:")
    for kode, ok, result in results:
        if ok:
            summary.append(f"  • {kode} → {result}")
        else:
            summary.append(f"  • {kode} → FAIL ({result})")
    summary.append(f"Folder  : {DOWNLOAD_DIR}")
    say_summary_box(summary)

    ok_kodes = [kode for kode, ok, result in results if ok]
    failed_kodes = [kode for kode, ok, result in results if not ok]
    say_marker(f"SJ_RESULT_OK: {', '.join(ok_kodes)}")
    say_marker(f"SJ_RESULT_FAIL: {', '.join(failed_kodes)}")
    # v8.18: exit code JUJUR — ada kode gagal → exit 1. UI (IA_UI_MODE)
    # tetap jalan normal (parse marker, bukan return code), tapi standalone
    # / bat / CI tahu proses ini gagal dari exit code.
    return 1 if failed_kodes else 0

if __name__ == "__main__":
    # v8.18: exit code JUJUR sampai ke OS —
    #   0 = semua kode sukses, 1 = ada kode gagal / frame list tidak ketemu /
    #       error fatal. SystemExit (sys.exit di main/connect_chrome) ditangkap
    #       agar pause 'Tekan Enter' standalone tetap jalan, lalu diteruskan.
    _exit_code = 0
    try:
        _exit_code = main()
    except SystemExit as e:
        _exit_code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except Exception as e:
        say(f"  [FATAL] {type(e).__name__}: {e}")
        traceback.print_exc()
        say("     → Simpan/copy pesan error ini bila perlu dilaporkan.")
        _exit_code = 1
    if not os.environ.get("SJ_GIS_KODES") and not os.environ.get("IA_UI_MODE"):
        input("\nTekan Enter untuk keluar...")
    sys.exit(_exit_code)
