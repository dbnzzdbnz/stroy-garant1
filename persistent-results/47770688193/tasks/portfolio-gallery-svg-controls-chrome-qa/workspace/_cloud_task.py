from __future__ import annotations
import hashlib, json, os, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED_ORIGINAL = "d2b7b735f7a0714523335e6cd081d0fdf2a8a989ef7a7ee2ff4b7dc21b567766"
EXPECTED_SVG = "44f073c12579c196983445e3c532ecf782a3227c509e735b64eca1a540a3962c"
PHP_PATH = "site-page-router.php"
CHROME_PATH = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

api = SiteFilesApiClient.from_environment()
handler_caps = api.handler_capabilities()
site_ping = api.ping()
capabilities = api.capabilities(refresh=True)
features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
database = {"configured": features.get("database") is True, "checked": False, "connected": None}
if database["configured"]:
    db_ping = api.db_ping()
    database.update({"checked": True, "connected": db_ping.get("connected") is True})
if not isinstance(handler_caps, dict) or not isinstance(site_ping, dict):
    raise RuntimeError("Site Handler preflight failed.")
if database["configured"] and not database["connected"]:
    raise RuntimeError("Read-only database connectivity check failed.")
if features.get("resumable_upload") is not True:
    raise RuntimeError("Site Handler does not advertise resumable_upload.")
if not CHROME_PATH.is_file():
    raise RuntimeError("The runner's installed Chrome executable was not found.")

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

current_sha = api.hash(PHP_PATH).get("sha256")
backup_path = None
changed_this_task = False
rollback = {"attempted": False, "succeeded": False}
if current_sha == EXPECTED_ORIGINAL:
    original = api.read_bytes(PHP_PATH)
    if sha(original) != EXPECTED_ORIGINAL:
        raise RuntimeError("The PHP file bytes do not match the previously verified original hash.")
    source = original.decode("utf-8-sig")
    replacements = [
        (
            '<button class="sg-portfolio__close" type="button" data-portfolio-close aria-label="Закрыть просмотр">×</button>',
            '<button class="sg-portfolio__close" type="button" data-portfolio-close aria-label="Закрыть просмотр"><svg class="sg-portfolio__icon" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M18 6 6 18M6 6l12 12"/></svg></button>'
        ),
        (
            '<button class="sg-portfolio__arrow sg-portfolio__arrow--prev" type="button" data-portfolio-prev aria-label="Предыдущая фотография">‹</button>',
            '<button class="sg-portfolio__arrow sg-portfolio__arrow--prev" type="button" data-portfolio-prev aria-label="Предыдущая фотография"><svg class="sg-portfolio__icon" width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M19 12H5M12 19l-7-7 7-7"/></svg></button>'
        ),
        (
            '<button class="sg-portfolio__arrow sg-portfolio__arrow--next" type="button" data-portfolio-next aria-label="Следующая фотография">›</button>',
            '<button class="sg-portfolio__arrow sg-portfolio__arrow--next" type="button" data-portfolio-next aria-label="Следующая фотография"><svg class="sg-portfolio__icon" width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M5 12h14m-7-7 7 7-7 7"/></svg></button>'
        ),
    ]
    for old, new in replacements:
        count = source.count(old)
        if count != 1:
            raise RuntimeError(f"Cannot safely patch one gallery control; found {count}.")
        source = source.replace(old, new, 1)
    if source.count('class="sg-portfolio__icon"') != 3:
        raise RuntimeError("Inline SVG icon count is not exactly three.")
    updated = source.encode("utf-8")
    if sha(updated) != EXPECTED_SVG:
        raise RuntimeError("Prepared PHP content does not match the previously verified SVG SHA-256.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = f"private-backups/site-page-router.php.svg-retry.{stamp}.{EXPECTED_ORIGINAL[:10]}.bak"
    api.copy(PHP_PATH, backup_path, create_parents=True)
    if api.hash(backup_path).get("sha256") != EXPECTED_ORIGINAL:
        raise RuntimeError("Backup hash validation failed.")
    with tempfile.TemporaryDirectory(prefix="sg-gallery-svg-retry-") as temp_dir:
        candidate = Path(temp_dir) / "site-page-router.php"
        candidate.write_bytes(updated)
        result = api.upload_file(
            PHP_PATH, candidate, overwrite=True,
            expected_target_sha256=EXPECTED_ORIGINAL, create_parents=False
        )
    if result.get("sha256") != EXPECTED_SVG or api.hash(PHP_PATH).get("sha256") != EXPECTED_SVG:
        raise RuntimeError("SVG PHP upload could not be verified.")
    current_sha = EXPECTED_SVG
    changed_this_task = True
elif current_sha != EXPECTED_SVG:
    raise RuntimeError("Site PHP hash is neither the verified original nor the expected SVG version; refusing to overwrite.")

artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
qa = {"desktop": {}, "mobile": {}, "page_errors": [], "same_origin_failures": []}
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(CHROME_PATH), headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page.on("pageerror", lambda exc: qa["page_errors"].append(str(exc)))
        page.on("requestfailed", lambda req: qa["same_origin_failures"].append({"url": req.url, "failure": req.failure}) if "stroy-garant1.ru" in req.url else None)
        response = page.goto("https://stroy-garant1.ru/raboty/", wait_until="domcontentloaded", timeout=60000)
        if response is None or response.status != 200:
            raise RuntimeError(f"Gallery page returned HTTP {response.status if response else 'no response'}.")
        page.wait_for_selector("[data-portfolio-item]", timeout=30000)
        page.locator("[data-portfolio-item]").first.click()
        dialog = page.locator("[data-portfolio-dialog]")
        if not dialog.evaluate("(el) => el.open"):
            raise RuntimeError("The image viewer did not open.")
        controls = {
            "close": "[data-portfolio-close]",
            "previous": "[data-portfolio-prev]",
            "next": "[data-portfolio-next]",
        }
        icon_geometry = {}
        for label, selector in controls.items():
            button = page.locator(selector)
            if button.locator("svg.sg-portfolio__icon").count() != 1:
                raise RuntimeError(f"The {label} control does not contain one inline SVG.")
            icon_geometry[label] = button.locator("svg").evaluate("(el) => { const r=el.getBoundingClientRect(); return {width:r.width,height:r.height,stroke:getComputedStyle(el).stroke}; }")
        if any(value["width"] < 18 or value["height"] < 18 for value in icon_geometry.values()):
            raise RuntimeError("At least one SVG icon is not visibly rendered.")
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "1 / 27":
            raise RuntimeError("Unexpected initial gallery counter.")
        page.locator("[data-portfolio-next]").click()
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "2 / 27":
            raise RuntimeError("The next SVG control did not advance to photo 2.")
        page.locator("[data-portfolio-prev]").click()
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "1 / 27":
            raise RuntimeError("The previous SVG control did not return to photo 1.")
        page.keyboard.press("ArrowRight")
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "2 / 27":
            raise RuntimeError("Keyboard navigation failed.")
        page.locator("[data-portfolio-close]").click()
        if dialog.evaluate("(el) => el.open"):
            raise RuntimeError("The SVG close control did not close the viewer.")
        qa["desktop"] = {
            "http_status": response.status,
            "gallery_items": page.locator("[data-portfolio-item]").count(),
            "inline_svg_controls": 3,
            "svg_geometry": icon_geometry,
            "arrow_navigation_keyboard_and_close": "passed",
        }
        page.set_viewport_size({"width": 390, "height": 844})
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("[data-portfolio-item]", timeout=30000)
        page.locator("[data-portfolio-item]").first.click()
        mobile_geometry = {}
        for label, selector in controls.items():
            mobile_geometry[label] = page.locator(selector).locator("svg").evaluate("(el) => { const r=el.getBoundingClientRect(); return {width:r.width,height:r.height}; }")
        if any(value["width"] < 18 or value["height"] < 18 for value in mobile_geometry.values()):
            raise RuntimeError("At least one SVG icon is not visibly rendered on mobile.")
        page.locator("[data-portfolio-close]").click()
        qa["mobile"] = {"viewport": "390x844", "svg_geometry": mobile_geometry, "open_and_close": "passed"}
        browser.close()
    if qa["page_errors"]:
        raise RuntimeError("Browser JavaScript errors: " + "; ".join(qa["page_errors"]))
    if qa["same_origin_failures"]:
        raise RuntimeError("Same-origin failed requests: " + json.dumps(qa["same_origin_failures"], ensure_ascii=False))
except Exception:
    if changed_this_task:
        rollback["attempted"] = True
        try:
            with tempfile.TemporaryDirectory(prefix="sg-gallery-svg-retry-rollback-") as temp_dir:
                restore = Path(temp_dir) / "site-page-router.php"
                restore.write_bytes(original)
                api.upload_file(PHP_PATH, restore, overwrite=True, expected_target_sha256=EXPECTED_SVG, create_parents=False)
            rollback["succeeded"] = api.hash(PHP_PATH).get("sha256") == EXPECTED_ORIGINAL
        except Exception as rollback_error:
            rollback["error_type"] = type(rollback_error).__name__
        if rollback["succeeded"] is not True:
            raise RuntimeError("SVG QA failed and the retry task could not verify rollback.")
    raise

final_sha = api.hash(PHP_PATH).get("sha256")
if final_sha != EXPECTED_SVG:
    raise RuntimeError("Final site-page-router.php hash does not match expected SVG version.")
report = {
    "status": "success",
    "site": "https://stroy-garant1.ru/raboty/",
    "repository": "dbnzzdbnz/stroy-garant1",
    "file": PHP_PATH,
    "backup": backup_path,
    "original_sha256": EXPECTED_ORIGINAL,
    "final_sha256": final_sha,
    "svg_icon_count": 3,
    "icons": ["close X", "previous arrow", "next arrow"],
    "inline_svg": True,
    "accessible_aria_labels_preserved": True,
    "preflight": {"handler_capabilities": "passed", "site_ping": "passed", "capabilities_refresh": "passed", "database": database},
    "browser_qa": qa,
    "database_modified": False,
    "rollback": rollback,
}
(artifacts / "svg-gallery-verification-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
print("TASK_FINISHED")
