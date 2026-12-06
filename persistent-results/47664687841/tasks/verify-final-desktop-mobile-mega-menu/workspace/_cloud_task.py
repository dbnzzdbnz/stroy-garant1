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
EXPECTED_HEADER_SHA = "6d13cd0a364977837a1872df375b815a88f57f414ff36cc1ce0c443108e5ec7f"
EXPECTED_BACKUP_SHA = "a09ef1eb8321b1d6eeb51e318ff6800d85fb616df73fde76dd79fa87175fec16"

api = SiteFilesApiClient.from_environment()
current_header = api.read_bytes("site-header.php")
current_hash = hashlib.sha256(current_header).hexdigest()
backup_response = api.backup_list(limit=100)
backup_items = backup_response.get("items", backup_response.get("backups", []))
backup_matches = []
for item in backup_items if isinstance(backup_items, list) else []:
    if not isinstance(item, dict):
        continue
    path_text = " ".join(str(item.get(k, "")) for k in ("path","original_path","target","destination"))
    if "site-header.php" in path_text:
        backup_matches.append({
            k: item[k] for k in ("backup_id","id","path","original_path","target","destination","created_at","created","sha256","name")
            if k in item
        })

report = {
    "live_site": SITE,
    "site_header_sha256": current_hash,
    "expected_site_header_sha256": EXPECTED_HEADER_SHA,
    "site_header_matches_implementation": current_hash == EXPECTED_HEADER_SHA,
    "site_header_size_bytes": len(current_header),
    "backup_records_for_site_header": backup_matches,
    "expected_previous_version_sha256": EXPECTED_BACKUP_SHA,
    "previous_version_backup_present": any(x.get("sha256") == EXPECTED_BACKUP_SHA for x in backup_matches),
    "expected_images": EXPECTED_IMAGES,
    "database_modified": False,
    "site_files_modified_by_verification": False,
}
errors = []
if current_hash != EXPECTED_HEADER_SHA:
    errors.append("Текущий site-header.php не совпал с версией мобильной реализации.")
if not report["previous_version_backup_present"]:
    errors.append("Не обнаружена резервная копия предыдущей версии site-header.php.")

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    js_errors = []
    desktop = browser.new_page(viewport={"width":1440,"height":1100}, device_scale_factor=1)
    desktop.on("pageerror", lambda exc: js_errors.append("desktop: " + str(exc)[:350]))
    response = desktop.goto(SITE + "?mega-menu-final-check=20261206", wait_until="domcontentloaded", timeout=60000)
    report["homepage_http_status"] = response.status if response else None
    if response is None or response.status != 200:
        errors.append("Главная страница не вернула HTTP 200.")

    desktop.locator(".mega-menu__layout[data-mega-menu]").first.wait_for(state="attached", timeout=20000)
    desktop.locator("details.nav-services").evaluate("(el) => { el.open = true; }")
    root = desktop.locator(".main-nav .mega-menu__layout[data-mega-menu]")
    root.wait_for(state="visible", timeout=15000)
    tabs = root.locator("[data-mega-tab]")
    panels = root.locator("[data-mega-panel]")
    tab_count, panel_count = tabs.count(), panels.count()
    all_child_links = root.locator(".mega-menu__subcategory[href]").count()
    photos = root.locator(".mega-menu__photo-card img").evaluate_all("(els) => els.map(el => el.getAttribute('src'))")
    parent_hrefs = root.locator(".mega-menu__photo-card[href]").evaluate_all("(els) => els.map(el => el.getAttribute('href'))")
    masonry_columns = root.locator("[data-mega-panel='1'] .mega-menu__subcategories").evaluate("(el) => getComputedStyle(el).columnCount")
    report["desktop"] = {
        "tab_count": tab_count,
        "panel_count": panel_count,
        "subcategory_link_count": all_child_links,
        "image_sources": photos,
        "parent_hrefs": parent_hrefs,
        "masonry_columns": masonry_columns,
        "parent_labels": [x.strip() for x in root.locator(".mega-menu__category-label").all_text_contents()],
    }
    if tab_count != 8: errors.append(f"В desktop меню ожидалось 8 вкладок, получено {tab_count}.")
    if panel_count != 8: errors.append(f"В desktop меню ожидалось 8 панелей, получено {panel_count}.")
    if all_child_links != 25: errors.append(f"В desktop меню ожидалось 25 ссылок подкатегорий, получено {all_child_links}.")
    if photos != EXPECTED_IMAGES: errors.append("Фотографии desktop меню не совпали с оригинальными восемью фото главной.")
    if parent_hrefs != EXPECTED_PARENT_PATHS: errors.append("Родительские ссылки desktop меню отличаются от проверенных.")
    if masonry_columns != "2": errors.append(f"В desktop masonry ожидалось 2 колонки, получено {masonry_columns}.")

    # Confirm that hovering each parent category selects its corresponding panel.
    hover_results = []
    for index in range(1, 9):
        root.locator(f"[data-mega-tab='{index}']").hover()
        desktop.wait_for_timeout(60)
        selected = root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
        visible = root.locator(f"[data-mega-panel='{index}']").is_visible()
        hover_results.append({"index":index,"selected":selected,"panel_visible":visible})
        if selected != str(index) or not visible:
            errors.append(f"Desktop hover category {index} did not activate its panel.")
    report["desktop"]["hover_switches"] = hover_results

    # Check that each of the eight image sources resolves successfully.
    image_http = []
    for path in EXPECTED_IMAGES:
        try:
            image_response = desktop.request.get(urllib.parse.urljoin(SITE, path), timeout=30000)
            image_http.append({"path":path,"status":image_response.status})
            if image_response.status != 200:
                errors.append(f"Фото {path} вернуло HTTP {image_response.status}.")
        except Exception as exc:
            image_http.append({"path":path,"error":type(exc).__name__})
            errors.append(f"Не удалось проверить фото {path}.")
    report["image_http_checks"] = image_http

    # Check visible button affordance and hover styling in a populated category.
    tile = root.locator("[data-mega-panel='3'] .mega-menu__subcategory").first
    tile_before = tile.evaluate("(el) => { const s=getComputedStyle(el); return {transform:s.transform,background:s.backgroundColor,boxShadow:s.boxShadow,border:s.borderLeftColor}; }")
    tile.hover()
    desktop.wait_for_timeout(220)
    tile_after = tile.evaluate("(el) => { const s=getComputedStyle(el); return {transform:s.transform,background:s.backgroundColor,boxShadow:s.boxShadow,border:s.borderLeftColor}; }")
    report["desktop_subcategory_hover_effect"] = {"before":tile_before,"after":tile_after}
    if tile_after["transform"] == "none" or tile_after["boxShadow"] == tile_before["boxShadow"] or tile_after["background"] == tile_before["background"]:
        errors.append("Для desktop кнопки подкатегории не подтвердились визуальные эффекты hover.")

    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    desktop.screenshot(path=str(out / "mega-menu-desktop-final.png"), full_page=False)

    # Real mobile interaction: open the separate mobile navigation drawer, then tap a tab.
    mobile = browser.new_page(viewport={"width":390,"height":844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    mobile.on("pageerror", lambda exc: js_errors.append("mobile: " + str(exc)[:350]))
    mobile_response = mobile.goto(SITE + "?mega-menu-mobile-final-check=20261206", wait_until="domcontentloaded", timeout=60000)
    if mobile_response is None or mobile_response.status != 200:
        errors.append("Мобильная главная страница не вернула HTTP 200.")
    mobile.locator("#sg-mobile-nav-toggle").wait_for(state="visible", timeout=15000)
    mobile.locator("#sg-mobile-nav-toggle").click()
    mobile.locator("#sg-mobile-nav.is-open").wait_for(state="visible", timeout=15000)
    mobile_root = mobile.locator("#sg-mobile-nav .sg-mobile-mega-layout[data-mega-menu]")
    mobile_root.wait_for(state="visible", timeout=15000)
    mobile_tab_count = mobile_root.locator("[data-mega-tab]").count()
    mobile_panel_count = mobile_root.locator("[data-mega-panel]").count()
    mobile_child_count = mobile_root.locator(".mega-menu__subcategory[href]").count()
    mobile_image_sources = mobile_root.locator(".mega-menu__photo-card img").evaluate_all("(els) => els.map(el => el.getAttribute('src'))")
    mobile_root.locator("[data-mega-tab='5']").tap()
    mobile.wait_for_timeout(150)
    selected_after_tap = mobile_root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
    panel5_visible = mobile_root.locator("[data-mega-panel='5']").is_visible()
    mobile_columns = mobile_root.locator("[data-mega-panel='5'] .mega-menu__subcategories").evaluate("(el) => getComputedStyle(el).columnCount")
    mobile_report = {
        "mobile_tab_count": mobile_tab_count,
        "mobile_panel_count": mobile_panel_count,
        "subcategory_link_count": mobile_child_count,
        "image_sources": mobile_image_sources,
        "selected_after_tap": selected_after_tap,
        "panel_5_visible": panel5_visible,
        "masonry_columns": mobile_columns,
        "drawer_is_open": mobile.locator("#sg-mobile-nav").evaluate("(el) => el.classList.contains('is-open')"),
    }
    report["mobile"] = mobile_report
    if mobile_tab_count != 8: errors.append(f"В мобильном каталоге ожидалось 8 вкладок, получено {mobile_tab_count}.")
    if mobile_panel_count != 8: errors.append(f"В мобильном каталоге ожидалось 8 панелей, получено {mobile_panel_count}.")
    if mobile_child_count != 25: errors.append(f"В мобильном каталоге ожидалось 25 ссылок подкатегорий, получено {mobile_child_count}.")
    if mobile_image_sources != EXPECTED_IMAGES: errors.append("Фотографии мобильного каталога не совпали с оригинальными восемью фото главной.")
    if selected_after_tap != "5" or not panel5_visible:
        errors.append("Нажатие на пятую категорию в мобильной панели не переключило правую часть.")
    if mobile_columns != "2":
        errors.append(f"В мобильной masonry ожидалось 2 колонки, получено {mobile_columns}.")

    # Verify the original deep service navigation remains available in the collapsible fallback.
    fallback = mobile.locator("#sg-mobile-nav .sg-mobile-service-fallback")
    fallback.locator("summary").click()
    fallback.locator(".sg-mobile-service-group").first.wait_for(state="visible", timeout=10000)
    preserved_groups = fallback.locator(".sg-mobile-service-group").count()
    preserved_anchors = fallback.locator(".sg-mobile-service-group a[href]").count()
    report["mobile"]["full_navigation_fallback"] = {
        "expanded": fallback.evaluate("(el) => el.open"),
        "group_count": preserved_groups,
        "deep_and_category_link_count": preserved_anchors,
    }
    if preserved_groups != 8: errors.append(f"В полном списке ожидалось 8 групп, получено {preserved_groups}.")
    if preserved_anchors != 192: errors.append(f"В полном списке ожидалось 192 исходные ссылки, получено {preserved_anchors}.")

    mobile.screenshot(path=str(out / "mega-menu-mobile-final.png"), full_page=False)
    browser.close()

report["browser_page_errors"] = js_errors
if js_errors:
    errors.append("В браузере обнаружены ошибки JavaScript: " + "; ".join(js_errors[:4]))
report["errors"] = errors
report["verified"] = not errors
report["site_files_modified_by_verification"] = False
report["database_modified"] = False
(out / "mega-menu-final-verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if errors:
    raise SystemExit(1)
