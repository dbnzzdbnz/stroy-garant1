from __future__ import annotations
import os, sys, json, hashlib, urllib.parse
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru/"
EXPECTED_IMAGES = [
    "assets/urban-service-parent-01-landscape-design-2026.png",
    "assets/urban-service-parent-02-landscape-works-2026.png",
    "assets/urban-service-parent-03-engineering-communications-2026.png",
    "assets/urban-service-parent-04-greening-2026.png",
    "assets/urban-service-parent-05-site-improvement-2026.png",
    "assets/urban-service-parent-06-cleanup-clearing-2026.png",
    "assets/urban-service-parent-07-demolition-2026.png",
    "assets/urban-service-parent-08-engineering-survey-2026.png",
]
EXPECTED_PARENT_PATHS = [
    "/uslugi/landshaftnyy-dizayn/",
    "/uslugi/landshaftnye-raboty/",
    "/uslugi/inzhenernye-kommunikatsii/",
    "/uslugi/ozelenenie/",
    "/uslugi/blagoustroystvo/",
    "/uslugi/uborka-i-raschistka/",
    "/uslugi/snos-i-demontazh/",
    "/uslugi/inzhenernyy-zamer/",
]

api = SiteFilesApiClient.from_environment()
current_hash = api.hash("site-header.php").get("sha256")
current_stat = api.stat("site-header.php")
raw = api.read_bytes("site-header.php")
source = raw.decode("utf-8-sig")
backup_response = api.backup_list(limit=100)
backup_items = backup_response.get("items", backup_response.get("backups", []))
safe_backups = []
if isinstance(backup_items, list):
    for item in backup_items:
        if not isinstance(item, dict):
            continue
        path_value = str(item.get("path", item.get("original_path", item.get("target", ""))))
        if "site-header.php" not in path_value:
            continue
        safe_backups.append({
            key: item[key] for key in ("id","backup_id","path","original_path","target","created_at","created","size","sha256","name")
            if key in item
        })

report = {
    "live_site": SITE,
    "site_header_sha256": current_hash,
    "site_header_size": current_stat.get("size"),
    "source_markers": {
        "css": "SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06" in source,
        "js": source.count("SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06") == 2,
    },
    "backup_candidates_for_site_header": safe_backups,
}
errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    desktop = browser.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
    response = desktop.goto(SITE + "?mega-menu-verify=20261206", wait_until="domcontentloaded", timeout=60000)
    report["homepage_http_status"] = response.status if response else None
    desktop.locator(".mega-menu__layout[data-mega-menu]").wait_for(state="attached", timeout=20000)
    desktop.locator("details.nav-services").evaluate("(el) => { el.open = true; }")
    desktop.wait_for_timeout(350)

    root = desktop.locator(".mega-menu__layout[data-mega-menu]")
    tab_count = root.locator("[data-mega-tab]").count()
    panel_count = root.locator("[data-mega-panel]").count()
    subcategory_count = root.locator(".mega-menu__panel .mega-menu__subcategory[href]").count()
    menu_anchor_count = desktop.locator(".mega-menu a[href]").count()
    image_sources = root.locator(".mega-menu__photo-card img").evaluate_all("(els) => els.map(el => el.getAttribute('src'))")
    parent_hrefs = root.locator(".mega-menu__photo-card[href]").evaluate_all("(els) => els.map(el => el.getAttribute('href'))")
    parent_titles = root.locator(".mega-menu__category-label").all_text_contents()
    masonry_count = root.locator(".mega-menu__panel.is-active .mega-menu__subcategories").evaluate("(el) => getComputedStyle(el).columnCount")
    report["desktop_structure"] = {
        "tab_count": tab_count,
        "panel_count": panel_count,
        "subcategory_link_count": subcategory_count,
        "menu_anchor_count": menu_anchor_count,
        "image_sources": image_sources,
        "parent_hrefs": parent_hrefs,
        "parent_titles": [x.strip() for x in parent_titles],
        "masonry_column_count": masonry_count,
        "initial_selected": root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab"),
    }
    if tab_count != 8: errors.append(f"Ожидалось 8 вкладок, получено {tab_count}")
    if panel_count != 8: errors.append(f"Ожидалось 8 панелей, получено {panel_count}")
    if subcategory_count != 25: errors.append(f"Ожидалось 25 ссылок подкатегорий, получено {subcategory_count}")
    if image_sources != EXPECTED_IMAGES: errors.append("Пути фотографий не совпали с восемью оригинальными изображениями главной страницы")
    if parent_hrefs != EXPECTED_PARENT_PATHS: errors.append("Родительские ссылки не совпали с исходными адресами")
    if masonry_count != "2": errors.append(f"Для masonry ожидались 2 колонки, получено {masonry_count}")
    if response is None or response.status != 200: errors.append("Главная страница не вернула HTTP 200")

    # Hover switches from the default first category to the third category.
    tab3 = root.locator("[data-mega-tab='3']")
    tab3.hover()
    desktop.wait_for_timeout(150)
    selected_after_hover = root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
    panel3_visible = root.locator("[data-mega-panel='3']").is_visible()
    report["desktop_hover_switch"] = {
        "selected_tab": selected_after_hover,
        "third_panel_visible": panel3_visible,
        "third_panel_subcategory_count": root.locator("[data-mega-panel='3'] .mega-menu__subcategory[href]").count(),
    }
    if selected_after_hover != "3" or not panel3_visible:
        errors.append("Наведение на третью категорию не переключило правую панель")

    # Hover styling must be visually detectable on the child buttons.
    tile = root.locator("[data-mega-panel='3'] .mega-menu__subcategory").first
    tile_before = tile.evaluate("(el) => { const s=getComputedStyle(el); return {transform:s.transform,background:s.backgroundColor,boxShadow:s.boxShadow,borderColor:s.borderLeftColor}; }")
    tile.hover()
    desktop.wait_for_timeout(250)
    tile_after = tile.evaluate("(el) => { const s=getComputedStyle(el); return {transform:s.transform,background:s.backgroundColor,boxShadow:s.boxShadow,borderColor:s.borderLeftColor}; }")
    report["subcategory_hover_effect"] = {"before":tile_before,"after":tile_after}
    if tile_after["transform"] == "none" or tile_after["boxShadow"] == tile_before["boxShadow"]:
        errors.append("У кнопки подкатегории не подтвердился визуальный hover-эффект")

    # Make a desktop screenshot of the opened menu with the third category selected.
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    desktop.screenshot(path=str(out / "mega-menu-desktop.png"), full_page=False)

    # Check that all eight existing image URLs are reachable with HTTP 200.
    image_http = []
    for path in EXPECTED_IMAGES:
        try:
            img_response = desktop.request.get(urllib.parse.urljoin(SITE, path), timeout=30000)
            image_http.append({"path":path,"status":img_response.status})
            if img_response.status != 200: errors.append(f"Фото {path} вернуло HTTP {img_response.status}")
        except Exception as exc:
            image_http.append({"path":path,"error_type":type(exc).__name__})
            errors.append(f"Не удалось проверить фото {path}: {type(exc).__name__}")
    report["image_http_checks"] = image_http

    # Mobile/touch test: selecting a parent tab via tap displays its panel.
    mobile = browser.new_page(viewport={"width":390,"height":844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    mobile_response = mobile.goto(SITE + "?mega-menu-mobile-verify=20261206", wait_until="domcontentloaded", timeout=60000)
    mobile.locator(".mega-menu__layout[data-mega-menu]").wait_for(state="attached", timeout=20000)
    mobile.locator("details.nav-services").evaluate("(el) => { el.open = true; }")
    mobile.wait_for_timeout(250)
    mobile_root = mobile.locator(".mega-menu__layout[data-mega-menu]")
    mobile_sidebar_columns = mobile_root.locator(".mega-menu__sidebar").evaluate("(el) => getComputedStyle(el).gridTemplateColumns")
    mobile_root.locator("[data-mega-tab='5']").tap()
    mobile.wait_for_timeout(150)
    mobile_selected = mobile_root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
    mobile_panel_visible = mobile_root.locator("[data-mega-panel='5']").is_visible()
    mobile_report = {
        "homepage_http_status": mobile_response.status if mobile_response else None,
        "sidebar_grid_columns": mobile_sidebar_columns,
        "selected_tab_after_tap": mobile_selected,
        "fifth_panel_visible": mobile_panel_visible,
        "fifth_panel_child_links": mobile_root.locator("[data-mega-panel='5'] .mega-menu__subcategory[href]").count(),
    }
    report["mobile_tap_switch"] = mobile_report
    if mobile_selected != "5" or not mobile_panel_visible:
        errors.append("Нажатие на категорию на мобильном экране не переключило правую панель")
    mobile.screenshot(path=str(out / "mega-menu-mobile.png"), full_page=False)
    browser.close()

report["errors"] = errors
report["verified"] = not errors
report["database_modified"] = False
report["site_files_modified_by_verification"] = False
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
(out / "mega-menu-post-deploy-verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if errors:
    raise SystemExit(1)
