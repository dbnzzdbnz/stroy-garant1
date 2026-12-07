from __future__ import annotations
import hashlib, json, os, re, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()

# Read-only Site Handler preflight before touching the site.
handler_caps = api.handler_capabilities()
site_ping = api.ping()
capabilities = api.capabilities(refresh=True)
features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
database = {"configured": features.get("database") is True, "checked": False, "connected": None}
if database["configured"]:
    db_ping = api.db_ping()
    database.update({"checked": True, "connected": db_ping.get("connected") is True})
if not isinstance(handler_caps, dict) or not isinstance(site_ping, dict):
    raise RuntimeError("Site Handler preflight did not return valid responses.")
if database["configured"] and not database["connected"]:
    raise RuntimeError("Read-only database connectivity check failed; no site changes made.")
if features.get("resumable_upload") is not True:
    raise RuntimeError("Site Handler does not advertise resumable_upload; no site changes made.")

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

page_path = "site-page-router.php"
original = api.read_bytes(page_path)
original_sha = digest(original)
remote_sha = api.hash(page_path).get("sha256")
if remote_sha != original_sha:
    raise RuntimeError("Remote file hash did not match the bytes returned by Site Handler.")
source = original.decode("utf-8-sig")

# Replace only the three visible text glyphs inside existing accessible controls.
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
        raise RuntimeError(f"Expected one exact gallery control to replace; found {count}. No site changes made.")
    source = source.replace(old, new, 1)

if any(glyph in source for glyph in ('>×</button>', '>‹</button>', '>›</button>')):
    raise RuntimeError("At least one legacy text control remains in the PHP source.")
if source.count('class="sg-portfolio__icon"') != 3:
    raise RuntimeError("Expected exactly three inline SVG icons in the PHP source.")

updated = source.encode("utf-8")
updated_sha = digest(updated)
if updated_sha == original_sha:
    raise RuntimeError("The replacement did not change the PHP file.")

artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
(artifacts / "site-page-router.php.before").write_bytes(original)
(artifacts / "site-page-router.php.after").write_bytes(updated)

stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
backup_path = f"private-backups/site-page-router.php.{stamp}.{original_sha[:10]}.bak"
api.copy(page_path, backup_path, create_parents=True)
if api.hash(backup_path).get("sha256") != original_sha:
    raise RuntimeError("PHP backup verification failed; no live file overwritten.")

uploaded = False
rollback = {"attempted": False, "succeeded": False}
qa = {"desktop": {}, "mobile": {}, "page_errors": [], "same_origin_failures": []}
try:
    with tempfile.TemporaryDirectory(prefix="sg-gallery-svg-") as temp_dir:
        candidate = Path(temp_dir) / "site-page-router.php"
        candidate.write_bytes(updated)
        result = api.upload_file(
            page_path, candidate, overwrite=True,
            expected_target_sha256=original_sha, create_parents=False
        )
    uploaded = True
    if result.get("sha256") != updated_sha or api.hash(page_path).get("sha256") != updated_sha:
        raise RuntimeError("Uploaded PHP SHA-256 verification failed.")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page.on("pageerror", lambda exc: qa["page_errors"].append(str(exc)))
        page.on("requestfailed", lambda req: qa["same_origin_failures"].append({"url": req.url, "failure": req.failure}) if "stroy-garant1.ru" in req.url else None)
        response = page.goto("https://stroy-garant1.ru/raboty/", wait_until="networkidle", timeout=60000)
        if response is None or response.status != 200:
            raise RuntimeError(f"Desktop gallery page returned {response.status if response else 'no response'}.")
        page.locator("[data-portfolio-item]").first.click()
        dialog = page.locator("[data-portfolio-dialog]")
        if not dialog.evaluate("(el) => el.open"):
            raise RuntimeError("Gallery viewer did not open.")
        controls = {
            "close": "[data-portfolio-close]",
            "previous": "[data-portfolio-prev]",
            "next": "[data-portfolio-next]",
        }
        icon_counts = {}
        icon_geometry = {}
        for label, selector in controls.items():
            button = page.locator(selector)
            icon_counts[label] = button.locator("svg.sg-portfolio__icon").count()
            icon_geometry[label] = button.locator("svg").evaluate("(el) => { const r = el.getBoundingClientRect(); return {width:r.width,height:r.height,stroke:getComputedStyle(el).stroke}; }")
        if any(value != 1 for value in icon_counts.values()):
            raise RuntimeError("Not every viewer control contains exactly one inline SVG.")
        if any(geometry["width"] < 18 or geometry["height"] < 18 for geometry in icon_geometry.values()):
            raise RuntimeError("One of the inline SVG icons has zero or undersized rendered dimensions.")
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "1 / 27":
            raise RuntimeError("Unexpected initial gallery counter.")
        page.locator("[data-portfolio-next]").click()
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "2 / 27":
            raise RuntimeError("Next SVG control did not advance the gallery.")
        page.locator("[data-portfolio-prev]").click()
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "1 / 27":
            raise RuntimeError("Previous SVG control did not return to the first photo.")
        page.keyboard.press("ArrowRight")
        if page.locator("[data-portfolio-counter]").inner_text().strip() != "2 / 27":
            raise RuntimeError("Keyboard navigation no longer works.")
        page.locator("[data-portfolio-close]").click()
        if dialog.evaluate("(el) => el.open"):
            raise RuntimeError("SVG close control did not close the viewer.")
        qa["desktop"] = {
            "http_status": response.status,
            "gallery_items": page.locator("[data-portfolio-item]").count(),
            "svg_counts": icon_counts,
            "svg_geometry": icon_geometry,
            "next_previous_keyboard_close": "passed",
        }

        page.set_viewport_size({"width": 390, "height": 844})
        page.reload(wait_until="networkidle", timeout=60000)
        page.locator("[data-portfolio-item]").first.click()
        mobile_dims = {}
        for label, selector in controls.items():
            mobile_dims[label] = page.locator(selector).locator("svg").evaluate("(el) => { const r=el.getBoundingClientRect(); return {width:r.width,height:r.height}; }")
        if any(value["width"] < 18 or value["height"] < 18 for value in mobile_dims.values()):
            raise RuntimeError("One of the SVG icons is not visible at the mobile viewport.")
        page.locator("[data-portfolio-close]").click()
        qa["mobile"] = {"viewport": "390x844", "svg_geometry": mobile_dims, "open_and_close": "passed"}
        browser.close()

    if qa["page_errors"]:
        raise RuntimeError("Browser reported JavaScript errors: " + "; ".join(qa["page_errors"]))
    if qa["same_origin_failures"]:
        raise RuntimeError("Same-origin requests failed during browser QA: " + json.dumps(qa["same_origin_failures"], ensure_ascii=False))
except Exception:
    if uploaded:
        rollback["attempted"] = True
        try:
            with tempfile.TemporaryDirectory(prefix="sg-gallery-svg-rollback-") as temp_dir:
                restore = Path(temp_dir) / "site-page-router.php"
                restore.write_bytes(original)
                api.upload_file(
                    page_path, restore, overwrite=True,
                    expected_target_sha256=updated_sha, create_parents=False
                )
            rollback["succeeded"] = api.hash(page_path).get("sha256") == original_sha
        except Exception as rollback_error:
            rollback["error_type"] = type(rollback_error).__name__
        if rollback["succeeded"] is not True:
            raise RuntimeError("SVG update or QA failed and automatic rollback could not be verified.")
    raise

final_sha = api.hash(page_path).get("sha256")
if final_sha != updated_sha:
    raise RuntimeError("Final live PHP hash does not match the prepared SVG version.")

report = {
    "status": "success",
    "site": "https://stroy-garant1.ru/raboty/",
    "repository": "dbnzzdbnz/stroy-garant1",
    "file": page_path,
    "backup": backup_path,
    "original_sha256": original_sha,
    "updated_sha256": updated_sha,
    "svg_icons": {
        "close": "inline SVG X path",
        "previous": "inline SVG left arrow",
        "next": "inline SVG right arrow",
        "count": 3,
        "accessible_button_labels_preserved": True,
    },
    "preflight": {
        "handler_capabilities": "passed",
        "site_ping": "passed",
        "capabilities_refresh": "passed",
        "database": database,
    },
    "browser_qa": qa,
    "rollback": rollback,
    "database_modified": False,
}
(artifacts / "svg-gallery-deployment-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
print("TASK_FINISHED")
