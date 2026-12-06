from __future__ import annotations
import hashlib, json, os, re, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

SITE = "https://stroy-garant1.ru"
CSS_PATH = "css/service-pages.css"
HEADER_PATH = "site-header.php"
OLD_CSS_SHA = "b8dec74288d460c53446888eee4f03bda20869138841395feb2f248feabd0b1a"
OLD_HEADER_SHA = "8dde6442b90e105fe6564a7f25c7475325ea9a7d4ee40fc406a1b5e7b50c982d"
OLD_CACHE = "service-pages.css?v=20261207-request-heading-contrast1"
NEW_CACHE = "service-pages.css?v=20261207-request-copy-contrast1"
MARKER = "SG_REQUEST_VISUAL_PARAGRAPH_CONTRAST_20261207"
PHRASE = "Обсудим задачу, условия объекта и подходящий состав работ — без лишних операций в смете."
SELECTOR = ".sg-service-main .sg-service-request .sg-service-request__visual-copy p"

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

api = SiteFilesApiClient.from_environment()

# Fresh read-only preflight immediately before the first write.
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if not isinstance(features, dict):
    features = {}
handler_caps = handler.get("capabilities", {}) if isinstance(handler, dict) else {}
handler_meta = handler_caps.get("handler", {}) if isinstance(handler_caps, dict) else {}
db_state = {"configured": features.get("database") is True, "checked": False, "connected": None}
if db_state["configured"]:
    db_ping = api.db_ping()
    db_state.update({"checked": True, "connected": db_ping.get("connected") is True})
if not isinstance(ping, dict) or not isinstance(caps, dict):
    raise RuntimeError("Site Handler preflight failed.")
if "resumable_upload" not in features:
    raise RuntimeError("Site Handler does not advertise resumable_upload.")

# Read exact current versions and enforce compare-and-swap against the audited state.
css_before = api.read_bytes(CSS_PATH)
header_before = api.read_bytes(HEADER_PATH)
css_sha_before = sha(css_before)
header_sha_before = sha(header_before)
if css_sha_before != OLD_CSS_SHA:
    raise RuntimeError("CSS changed since the audited state; refusing to overwrite unexpected content.")
if header_sha_before != OLD_HEADER_SHA:
    raise RuntimeError("Header changed since the audited state; refusing to overwrite unexpected content.")

css_text = css_before.decode("utf-8-sig")
header_text = header_before.decode("utf-8-sig")
if MARKER in css_text:
    raise RuntimeError("The paragraph contrast rule is already present; no duplicate write was made.")
if OLD_CACHE not in header_text or header_text.count(OLD_CACHE) != 1:
    raise RuntimeError("The expected CSS cache-buster was not found exactly once in site-header.php.")
if css_text.count(".sg-service-request__visual-copy p") < 1:
    raise RuntimeError("The shared request paragraph selector is missing from service-pages.css.")
if "color: rgba(255,255,255,.9);" not in css_text:
    raise RuntimeError("The expected semi-transparent paragraph color has changed; refusing blind replacement.")

css_text = css_text.replace("color: rgba(255,255,255,.9);", "color: #fff;", 1)
css_text += (
    "\n\n/* " + MARKER + " */\n"
    "/* Force solid-white copy in the shared request panel on every service page. */\n"
    + SELECTOR + " {\n"
    "  color: #fff !important;\n"
    "  -webkit-text-fill-color: #fff !important;\n"
    "}\n"
)
header_text = header_text.replace(OLD_CACHE, NEW_CACHE, 1)
css_after = css_text.encode("utf-8")
header_after = header_text.encode("utf-8")

stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
css_backup = f"private-backups/css_service-pages.css.{stamp}.{css_sha_before[:10]}.bak"
header_backup = f"private-backups/site-header.php.{stamp}.{header_sha_before[:10]}.bak"
backup_css_result = api.copy(CSS_PATH, css_backup)
backup_header_result = api.copy(HEADER_PATH, header_backup)
backup_css_sha = api.hash(css_backup).get("sha256")
backup_header_sha = api.hash(header_backup).get("sha256")
if backup_css_sha != css_sha_before or backup_header_sha != header_sha_before:
    raise RuntimeError("Backup verification failed; no website files were changed.")

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
css_local = out / "service-pages.css.new"
header_local = out / "site-header.php.new"
css_local.write_bytes(css_after)
header_local.write_bytes(header_after)

# Upload with target-SHA compare-and-swap to avoid overwriting concurrent edits.
css_write = api.upload_file(
    CSS_PATH, css_local, overwrite=True,
    expected_target_sha256=css_sha_before, create_parents=False
)
try:
    header_write = api.upload_file(
        HEADER_PATH, header_local, overwrite=True,
        expected_target_sha256=header_sha_before, create_parents=False
    )
except Exception:
    # Roll back CSS only if the cache-buster file update failed.
    current_css_sha = api.hash(CSS_PATH).get("sha256")
    rollback_local = out / "service-pages.css.rollback"
    rollback_local.write_bytes(css_before)
    api.upload_file(
        CSS_PATH, rollback_local, overwrite=True,
        expected_target_sha256=current_css_sha, create_parents=False
    )
    raise

# Verify exact readback and active cache version.
css_readback = api.read_bytes(CSS_PATH)
header_readback = api.read_bytes(HEADER_PATH)
css_sha_after = sha(css_readback)
header_sha_after = sha(header_readback)
if css_sha_after != sha(css_after) or header_sha_after != sha(header_after):
    raise RuntimeError("Site Handler readback SHA-256 does not match the uploaded files.")
if MARKER.encode("utf-8") not in css_readback or NEW_CACHE.encode("utf-8") not in header_readback:
    raise RuntimeError("Readback verification did not find the new rule/cache-buster.")

urls = json.loads(Path("input/service-pages.json").read_text(encoding="utf-8"))
if not isinstance(urls, list) or len(urls) != 159:
    raise RuntimeError(f"Expected 159 service page URLs, received {len(urls) if isinstance(urls,list) else 'invalid'}.")

browser_results = {"desktop": [], "mobile": []}
page_errors = []
screenshots = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    for mode, viewport in (("desktop", {"width": 1440, "height": 1050}),
                           ("mobile", {"width": 390, "height": 844})):
        context = browser.new_context(viewport=viewport, device_scale_factor=1)
        page = context.new_page()
        page.set_default_timeout(7000)
        for url in urls:
            record = {"url": url, "http": None, "found": False, "visible": False,
                      "color": None, "textFill": None, "cssVersion": None,
                      "requestCount": None, "issue": None}
            try:
                response = page.goto(url, wait_until="domcontentloaded", timeout=20000)
                record["http"] = response.status if response else None
                page.wait_for_function(
                    """({selector, phrase}) => {
                      const el = document.querySelector(selector);
                      return !!el && el.textContent.trim() === phrase;
                    }""",
                    arg={"selector": SELECTOR, "phrase": PHRASE},
                    timeout=7000
                )
                state = page.locator(SELECTOR).first.evaluate(
                    """el => ({
                      text: el.textContent.trim(),
                      visible: !!(el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden'),
                      color: getComputedStyle(el).color,
                      textFill: getComputedStyle(el).webkitTextFillColor,
                      cssVersion: Array.from(document.querySelectorAll('link[rel="stylesheet"]'))
                        .map(x => x.href).find(x => x.includes('service-pages.css')) || null,
                      requestCount: document.querySelectorAll('.sg-service-request').length
                    })"""
                )
                record.update({
                    "found": state["text"] == PHRASE,
                    "visible": state["visible"],
                    "color": state["color"],
                    "textFill": state["textFill"],
                    "cssVersion": state["cssVersion"],
                    "requestCount": state["requestCount"]
                })
                if record["http"] != 200:
                    record["issue"] = "http_not_200"
                elif not record["found"] or not record["visible"]:
                    record["issue"] = "paragraph_missing_or_hidden"
                elif record["color"] != "rgb(255, 255, 255)" or record["textFill"] != "rgb(255, 255, 255)":
                    record["issue"] = "paragraph_not_solid_white"
                elif not record["cssVersion"] or NEW_CACHE not in record["cssVersion"]:
                    record["issue"] = "new_css_version_not_loaded"
                elif record["requestCount"] != 1:
                    record["issue"] = "request_panel_count_not_one"
                if record["issue"]:
                    page_errors.append({"mode": mode, **record})
                if mode == "desktop" and url.endswith("/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukhod-za-gazonom/"):
                    path = out / "request-copy-after-desktop.png"
                    page.screenshot(path=str(path), full_page=False)
                    screenshots.append(str(path.name))
                if mode == "mobile" and url.endswith("/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukhod-za-gazonom/"):
                    path = out / "request-copy-after-mobile.png"
                    page.screenshot(path=str(path), full_page=False)
                    screenshots.append(str(path.name))
            except PlaywrightTimeoutError as exc:
                record["issue"] = "playwright_timeout"
                page_errors.append({"mode": mode, **record})
            except Exception as exc:
                record["issue"] = type(exc).__name__ + ": " + str(exc)[:180]
                page_errors.append({"mode": mode, **record})
            browser_results[mode].append(record)
        context.close()
    browser.close()

passed = sum(1 for mode in browser_results.values() for x in mode if not x["issue"])
total = sum(len(x) for x in browser_results.values())
report = {
 "status": "success" if passed == total == 318 else "validation_failed",
 "site": SITE,
 "task": "Make the shared request-panel paragraph solid white on every registered service page",
 "paragraph": PHRASE,
 "selector": SELECTOR,
 "styles": {"color": "#fff !important", "-webkit-text-fill-color": "#fff !important"},
 "preflight": {
   "handler_version": handler_meta.get("version") if isinstance(handler_meta,dict) else None,
   "site_files_api_reachable": True, "credentials_emitted": False,
   "database": db_state, "database_modified": False
 },
 "changed_files": [
   {"path": CSS_PATH, "bytes_before": len(css_before), "bytes_after": len(css_after),
    "sha256_before": css_sha_before, "sha256_after": css_sha_after,
    "write_result": css_write},
   {"path": HEADER_PATH, "bytes_before": len(header_before), "bytes_after": len(header_after),
    "sha256_before": header_sha_before, "sha256_after": header_sha_after,
    "write_result": header_write}
 ],
 "backups": {
   CSS_PATH: {"path": css_backup, "sha256_verified": backup_css_sha},
   HEADER_PATH: {"path": header_backup, "sha256_verified": backup_header_sha}
 },
 "verification": {
   "write_readback_verified": True,
   "registered_service_pages": len(urls),
   "desktop_passed": sum(1 for x in browser_results["desktop"] if not x["issue"]),
   "desktop_total": len(browser_results["desktop"]),
   "mobile_passed": sum(1 for x in browser_results["mobile"] if not x["issue"]),
   "mobile_total": len(browser_results["mobile"]),
   "all_318_checks_passed": passed == total == 318,
   "failures": page_errors[:100],
   "screenshot_files": screenshots
 },
 "browser_desktop": browser_results["desktop"],
 "browser_mobile": browser_results["mobile"],
 "database_modified": False,
 "sitemap_modified": False
}
(out / "request-copy-global-fix-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("REQUEST_COPY_GLOBAL_FIX=" + report["status"].upper())
print(json.dumps({
 "status":report["status"],"preflight":report["preflight"],
 "changed_files":report["changed_files"],"backups":report["backups"],
 "verification":report["verification"],"database_modified":False
},ensure_ascii=False,indent=2))
if report["status"] != "success":
    raise RuntimeError(f"Global request-copy visual QA failed: {passed}/{total} checks passed.")
