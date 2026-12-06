from __future__ import annotations
import os, sys, json, hashlib, re, urllib.parse
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru/"
EXPECTED_SHA256 = "6d13cd0a364977837a1872df375b815a88f57f414ff36cc1ce0c443108e5ec7f"
MARKER = "SG_MENU_PHOTO_RIGHT_COMPACT_SUBCATS_2026_12_06"
IMAGE_SOURCES = [
    "assets/urban-service-parent-01-landscape-design-2026.png",
    "assets/urban-service-parent-02-landscape-works-2026.png",
    "assets/urban-service-parent-03-engineering-communications-2026.png",
    "assets/urban-service-parent-04-greening-2026.png",
    "assets/urban-service-parent-05-site-improvement-2026.png",
    "assets/urban-service-parent-06-cleanup-clearing-2026.png",
    "assets/urban-service-parent-07-demolition-2026.png",
    "assets/urban-service-parent-08-engineering-survey-2026.png",
]

api = SiteFilesApiClient.from_environment()
old_bytes = api.read_bytes("site-header.php")
old_sha = hashlib.sha256(old_bytes).hexdigest()
if old_sha != EXPECTED_SHA256:
    raise RuntimeError(
        "site-header.php не совпадает с последней проверенной версией; "
        "изменение остановлено, чтобы не перезаписать новые правки."
    )

source = old_bytes.decode("utf-8-sig")
required = [
    "SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06",
    "mega-menu__showcase",
    "mega-menu__photo-card",
    "mega-menu__subcategory-area",
    "mega-menu__subcategory",
    "sg-mobile-mega-layout",
]
missing = [x for x in required if x not in source]
if missing:
    raise RuntimeError("В текущем файле отсутствуют ожидаемые элементы меню: " + ", ".join(missing))
if MARKER in source:
    raise RuntimeError("Новый CSS-маркер уже присутствует; повторная вставка отменена.")

css = r"""
/* SG_MENU_PHOTO_RIGHT_COMPACT_SUBCATS_2026_12_06 */
@media screen and (min-width: 1200px) {
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__showcase {
    display: grid !important;
    grid-template-columns: minmax(0, 1.2fr) minmax(320px, .8fr) !important;
    gap: 18px !important;
    align-items: stretch !important;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__subcategory-area {
    grid-column: 1 !important;
    grid-row: 1 !important;
    min-width: 0 !important;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__photo-card {
    grid-column: 2 !important;
    grid-row: 1 !important;
    min-width: 0 !important;
    min-height: 330px;
    height: 100%;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__subcategory {
    box-sizing: border-box !important;
    height: 48px !important;
    min-height: 48px !important;
    max-height: 48px !important;
    padding: 8px 12px !important;
    font-size: 12px !important;
    line-height: 1.2 !important;
    gap: 8px !important;
    align-items: center !important;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__subcategory-label {
    display: -webkit-box !important;
    -webkit-box-orient: vertical !important;
    -webkit-line-clamp: 2 !important;
    overflow: hidden !important;
    max-height: 29px !important;
  }
}
"""
style_opens = list(re.finditer(r"<style\b", source, re.IGNORECASE))
if not style_opens:
    raise RuntimeError("В site-header.php не найден блок CSS.")
last_style_start = style_opens[-1].start()
style_end_match = re.search(r"</style\s*>", source[last_style_start:], re.IGNORECASE)
if not style_end_match:
    raise RuntimeError("Не найден конец последнего блока CSS.")
style_close = last_style_start + style_end_match.start()
new_source = source[:style_close] + css + "\n" + source[style_close:]
if new_source.count(MARKER) != 1:
    raise RuntimeError("Не удалось однозначно вставить CSS-маркер.")
new_bytes = new_source.encode("utf-8")
if len(new_bytes) > 1024 * 1024:
    raise RuntimeError("Обновлённый файл превышает лимит Site Handler write_bytes 1 MiB.")
if api.hash("site-header.php").get("sha256") != EXPECTED_SHA256:
    raise RuntimeError("site-header.php изменился перед записью; запись отменена.")

write_result = api.write_bytes("site-header.php", new_bytes, create_parents=False)
new_sha = hashlib.sha256(new_bytes).hexdigest()
readback = api.read_bytes("site-header.php")
if readback != new_bytes or hashlib.sha256(readback).hexdigest() != new_sha:
    try:
        api.write_bytes("site-header.php", old_bytes, create_parents=False)
    finally:
        raise RuntimeError("Проверка чтения после записи не прошла; выполнен возврат исходного файла.")

backup_response = api.backup_list(limit=100)
backup_items = backup_response.get("items", backup_response.get("backups", []))
backup_matches = []
if isinstance(backup_items, list):
    for item in backup_items:
        if isinstance(item, dict):
            combined = " ".join(str(item.get(k, "")) for k in ("path", "original_path", "target", "destination"))
            if "site-header.php" in combined and item.get("sha256") == old_sha:
                backup_matches.append({
                    k: item[k] for k in ("id", "backup_id", "path", "original_path", "created_at", "sha256", "name")
                    if k in item
                })
if not backup_matches:
    api.write_bytes("site-header.php", old_bytes, create_parents=False)
    restored = api.read_bytes("site-header.php")
    if restored != old_bytes:
        raise RuntimeError("Не найден backup исходного файла; попытка автоматического возврата также не подтвердилась.")
    raise RuntimeError("Не найден подтверждённый backup исходного site-header.php; исходный файл восстановлен, новая версия не оставлена.")

report = {
    "status": "testing",
    "file": "site-header.php",
    "old_sha256": old_sha,
    "new_sha256": new_sha,
    "write_result": write_result,
    "backup_matches": backup_matches,
    "database_modified": False,
    "other_site_files_modified": False,
    "mobile_css_changed": False,
}
errors = []
desktop = {}
mobile = {}
js_errors = []

def rect(locator):
    return locator.evaluate("(e) => { const r=e.getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}; }")

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)

        # Desktop: parent categories remain on the far left; submenu moves to the center; photo moves to the right.
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page.on("pageerror", lambda e: js_errors.append("desktop: " + str(e)[:250]))
        response = page.goto(SITE + "?mega-menu-photo-right=20261206a", wait_until="domcontentloaded", timeout=60000)
        if response is None or response.status != 200:
            errors.append("Desktop homepage is not HTTP 200.")
        details = page.locator("details.nav-services")
        if details.count() != 1:
            errors.append("Desktop services navigation details element is missing or ambiguous.")
        else:
            details.evaluate("(e) => { e.open = true; }")
        root = page.locator(".main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout)")
        root.wait_for(state="visible", timeout=20000)
        tabs = root.locator("[data-mega-tab]")
        panels = root.locator("[data-mega-panel]")
        tab_count = tabs.count()
        panel_count = panels.count()
        parent_heights = tabs.evaluate_all("(xs) => xs.map(e => e.getBoundingClientRect().height)")
        parent_min_height = min(parent_heights) if parent_heights else 0
        all_tile_heights = []
        layouts = []
        total_child_links = 0

        for i in range(1, 9):
            tabs.nth(i - 1).hover()
            page.wait_for_timeout(80)
            panel = root.locator("[data-mega-panel='" + str(i) + "']")
            area = panel.locator(".mega-menu__subcategory-area")
            photo = panel.locator(".mega-menu__photo-card")
            if not panel.is_visible() or area.count() != 1 or photo.count() != 1:
                errors.append("Category " + str(i) + " does not expose exactly one active submenu and photo.")
                continue
            area_box = rect(area)
            photo_box = rect(photo)
            if area_box["right"] > photo_box["x"] + 2:
                errors.append("Category " + str(i) + ": the thematic photo is not to the right of the submenu.")
            tiles = panel.locator(".mega-menu__subcategory[href]")
            count = tiles.count()
            total_child_links += count
            heights = tiles.evaluate_all("(xs) => xs.map(e => e.getBoundingClientRect().height)")
            all_tile_heights.extend(heights)
            cols = panel.locator(".mega-menu__subcategories").evaluate("(e) => getComputedStyle(e).columnCount")
            if count and cols != "2":
                errors.append("Category " + str(i) + ": the masonry submenu is not two columns.")
            if any(h >= parent_min_height - 1 for h in heights):
                errors.append("Category " + str(i) + ": submenu buttons are not shorter than parent category buttons.")
            layouts.append({
                "category": i,
                "selected": root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab"),
                "panel_visible": panel.is_visible(),
                "submenu_box": area_box,
                "photo_box": photo_box,
                "child_link_count": count,
                "masonry_columns": cols,
                "child_button_heights": heights,
            })

        if tab_count != 8 or panel_count != 8:
            errors.append("Desktop navigation does not contain eight category tabs and eight panels.")
        if total_child_links != 25:
            errors.append("Desktop submenu link count is not 25.")
        if not parent_heights or not all_tile_heights:
            errors.append("Could not measure parent or submenu button heights.")
        elif max(all_tile_heights) >= parent_min_height - 1:
            errors.append("At least one submenu button is not smaller than the parent category buttons.")

        # Verify the existing hover emphasis still responds.
        tabs.nth(2).hover()
        page.wait_for_timeout(90)
        tile = root.locator("[data-mega-panel='3'] .mega-menu__subcategory").first
        before = tile.evaluate("(e) => { const s=getComputedStyle(e); return {transform:s.transform,shadow:s.boxShadow,border:s.borderLeftColor}; }")
        tile.hover()
        page.wait_for_timeout(220)
        after = tile.evaluate("(e) => { const s=getComputedStyle(e); return {transform:s.transform,shadow:s.boxShadow,border:s.borderLeftColor}; }")
        if before == after or after["transform"] == "none" or after["shadow"] == before["shadow"]:
            errors.append("Submenu button hover effect no longer changes visually.")

        image_results = []
        image_srcs = root.locator(".mega-menu__photo-card img").evaluate_all("(xs) => xs.map(e => e.getAttribute('src'))")
        if image_srcs != IMAGE_SOURCES:
            errors.append("Thematic image mapping changed unexpectedly.")
        for src in IMAGE_SOURCES:
            image_response = page.request.get(urllib.parse.urljoin(SITE, src), timeout=30000)
            image_results.append({"src": src, "http": image_response.status})
            if image_response.status != 200:
                errors.append("Thematic image did not return HTTP 200: " + src)

        tabs.nth(2).hover()
        page.wait_for_timeout(120)
        out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
        out.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(out / "desktop-mega-menu-photo-right.png"), full_page=False)
        desktop = {
            "http": response.status if response else None,
            "tab_count": tab_count,
            "panel_count": panel_count,
            "child_link_count": total_child_links,
            "parent_button_heights": parent_heights,
            "parent_min_height": parent_min_height,
            "submenu_button_min_height": min(all_tile_heights) if all_tile_heights else None,
            "submenu_button_max_height": max(all_tile_heights) if all_tile_heights else None,
            "submenu_is_shorter_than_parent_buttons": bool(all_tile_heights) and max(all_tile_heights) < parent_min_height,
            "category_layouts": layouts,
            "image_sources": image_srcs,
            "images_http": image_results,
            "hover_before": before,
            "hover_after": after,
        }

        # Mobile: this desktop-only CSS must not change the tested compact drawer.
        mobile_page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mobile_page.on("pageerror", lambda e: js_errors.append("mobile: " + str(e)[:250]))
        mobile_response = mobile_page.goto(SITE + "?mobile-menu-after-desktop-reorder=20261206a", wait_until="domcontentloaded", timeout=60000)
        if mobile_response is None or mobile_response.status != 200:
            errors.append("Mobile homepage is not HTTP 200.")
        cookie = mobile_page.get_by_role("button", name="Только необходимые")
        if cookie.count() and cookie.first.is_visible():
            cookie.first.click(timeout=10000)
        mobile_page.locator("#sg-mobile-nav-toggle").click(timeout=15000)
        drawer = mobile_page.locator("#sg-mobile-nav")
        drawer.wait_for(state="visible", timeout=15000)
        mobile_root = drawer.locator(".sg-mobile-mega-layout[data-mega-menu]")
        mobile_root.wait_for(state="visible", timeout=15000)
        mobile_tabs = mobile_root.locator("[data-mega-tab]")
        mobile_panels = mobile_root.locator("[data-mega-panel]")
        mobile_links = mobile_root.locator(".mega-menu__subcategory[href]").count()
        mobile_tabs.nth(4).tap()
        mobile_page.wait_for_timeout(120)
        selected = mobile_root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
        selected_visible = mobile_root.locator("[data-mega-panel='5']").is_visible()
        mobile_cols = mobile_root.locator("[data-mega-panel='5'] .mega-menu__subcategories").evaluate("(e) => getComputedStyle(e).columnCount")
        fallback = drawer.locator(".sg-mobile-service-fallback")
        fallback.evaluate("(e) => { e.open = true; }")
        full_list_open = fallback.evaluate("(e) => e.open")
        group_count = fallback.locator(".sg-mobile-service-group").count()
        original_links = fallback.locator(".sg-mobile-service-group a[href]").count()
        mobile_photo_sources = mobile_root.locator(".mega-menu__photo-card img").evaluate_all("(xs) => xs.map(e => e.getAttribute('src'))")
        if mobile_tabs.count() != 8 or mobile_panels.count() != 8 or mobile_links != 25:
            errors.append("Mobile category navigation counts changed unexpectedly.")
        if selected != "5" or not selected_visible:
            errors.append("A real mobile tap did not activate category five.")
        if mobile_cols != "2":
            errors.append("Mobile two-column masonry changed unexpectedly.")
        if not full_list_open or group_count != 8 or original_links != 192:
            errors.append("The full mobile service-link fallback is not preserved.")
        if mobile_photo_sources != IMAGE_SOURCES:
            errors.append("Mobile thematic image mapping changed unexpectedly.")
        mobile_overflow = mobile_page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
        if mobile_overflow:
            errors.append("Mobile page has horizontal overflow.")
        mobile_out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
        mobile_out.mkdir(parents=True, exist_ok=True)
        mobile_page.screenshot(path=str(mobile_out / "mobile-mega-menu-after-reorder.png"), full_page=False)
        mobile = {
            "http": mobile_response.status if mobile_response else None,
            "tabs": mobile_tabs.count(),
            "panels": mobile_panels.count(),
            "child_links": mobile_links,
            "selected_after_real_tap": selected,
            "selected_panel_visible": selected_visible,
            "masonry_columns": mobile_cols,
            "full_list_open": full_list_open,
            "preserved_group_count": group_count,
            "preserved_original_link_count": original_links,
            "images_match_homepage": mobile_photo_sources == IMAGE_SOURCES,
            "horizontal_overflow": mobile_overflow,
        }
        browser.close()

except Exception as exc:
    errors.append("Browser verification exception: " + repr(exc)[:500])
    try:
        api.write_bytes("site-header.php", old_bytes, create_parents=False)
        restored = api.read_bytes("site-header.php")
        report["rollback"] = {
            "attempted": True,
            "restored": restored == old_bytes,
            "sha256": hashlib.sha256(restored).hexdigest(),
        }
    except Exception as rollback_exc:
        report["rollback"] = {"attempted": True, "error": repr(rollback_exc)[:400]}
    report.update({"status": "failed", "desktop": desktop, "mobile": mobile, "browser_js_errors": js_errors, "errors": errors})
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "mega-menu-layout-change.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(1)

if js_errors:
    errors.extend(js_errors)
if errors:
    try:
        api.write_bytes("site-header.php", old_bytes, create_parents=False)
        restored = api.read_bytes("site-header.php")
        report["rollback"] = {
            "attempted": True,
            "restored": restored == old_bytes,
            "sha256": hashlib.sha256(restored).hexdigest(),
        }
    except Exception as rollback_exc:
        report["rollback"] = {"attempted": True, "error": repr(rollback_exc)[:400]}
    report.update({"status": "failed", "desktop": desktop, "mobile": mobile, "browser_js_errors": js_errors, "errors": errors})
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "mega-menu-layout-change.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(1)

final_sha = hashlib.sha256(api.read_bytes("site-header.php")).hexdigest()
if final_sha != new_sha:
    raise RuntimeError("Final readback of site-header.php did not match the written content.")

report.update({
    "status": "success",
    "final_sha256": final_sha,
    "desktop": desktop,
    "mobile": mobile,
    "browser_js_errors": js_errors,
    "errors": [],
    "site_file_modified": "site-header.php",
    "database_modified": False,
    "other_site_files_modified": False,
})
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "mega-menu-layout-change.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
