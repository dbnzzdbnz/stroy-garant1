from __future__ import annotations
import os, sys, json, hashlib, urllib.parse, subprocess, shutil
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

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
source = api.read_bytes("site-header.php").decode("utf-8-sig")
backup_response = api.backup_list(limit=100)
backup_items = backup_response.get("items", backup_response.get("backups", []))
safe_backups = []
if isinstance(backup_items, list):
    for item in backup_items:
        if not isinstance(item, dict):
            continue
        raw_path = " ".join(str(item.get(k, "")) for k in ("path","original_path","target","destination"))
        if "site-header.php" not in raw_path:
            continue
        safe_backups.append({
            key: item[key] for key in ("id","backup_id","path","original_path","target","destination","created_at","created","size","sha256","name")
            if key in item
        })

report = {
    "live_site": SITE,
    "site_header_sha256": current_hash,
    "site_header_size": current_stat.get("size"),
    "source_markers": {
        "css": "SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06" in source,
        "marker_count": source.count("SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06"),
        "tabs": source.count('data-mega-tab='),
        "panels": source.count('data-mega-panel='),
        "masonry_columns_css": "columns: 2" in source,
    },
    "backup_list_response_keys": sorted(backup_response.keys()),
    "backup_candidates_for_site_header": safe_backups,
}
errors = []
if not report["source_markers"]["css"] or report["source_markers"]["marker_count"] != 2:
    errors.append("В site-header.php отсутствуют оба маркера новой реализации.")
if report["source_markers"]["tabs"] != 8 or report["source_markers"]["panels"] != 8:
    errors.append("Число вкладок или панелей в исходном файле не равно восьми.")

browser = None
browser_note = None
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    # Prefer the Edge browser already installed on GitHub's Windows hosted runner.
    try:
        browser = p.chromium.launch(channel="msedge", headless=True)
        browser_note = "Microsoft Edge (Playwright Chromium channel)"
    except Exception as edge_error:
        browser_note = "Edge launch failed: " + type(edge_error).__name__
        try:
            browser = p.chromium.launch(headless=True)
            browser_note = "Playwright Chromium"
        except Exception as chromium_error:
            # Browser package may be missing even though Playwright Python is installed.
            install_result = subprocess.run(
                [sys.executable, "-m", "playwright", "install", "chromium"],
                capture_output=True, text=True, timeout=180
            )
            if install_result.returncode == 0:
                browser = p.chromium.launch(headless=True)
                browser_note = "Playwright Chromium downloaded during verification"
            else:
                browser_note += "; Chromium install failed: " + (install_result.stderr or install_result.stdout)[-900:]

    report["browser_engine"] = browser_note
    if browser is None:
        report["interactive_browser_test"] = {
            "status": "not_run",
            "reason": browser_note,
        }
        errors.append("На Windows Runner не удалось запустить Edge или Chromium; интерактивная проверка не выполнена.")
    else:
        desktop = browser.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
        page_errors = []
        desktop.on("pageerror", lambda exc: page_errors.append(str(exc)[:400]))
        response = desktop.goto(SITE + "?mega-menu-verify=20261206b", wait_until="domcontentloaded", timeout=60000)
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
        parent_titles = [x.strip() for x in root.locator(".mega-menu__category-label").all_text_contents()]
        masonry_count = root.locator(".mega-menu__panel.is-active .mega-menu__subcategories").evaluate("(el) => getComputedStyle(el).columnCount")
        report["desktop_structure"] = {
            "tab_count": tab_count,
            "panel_count": panel_count,
            "subcategory_link_count": subcategory_count,
            "menu_anchor_count": menu_anchor_count,
            "image_sources": image_sources,
            "parent_hrefs": parent_hrefs,
            "parent_titles": parent_titles,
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

        tab3 = root.locator("[data-mega-tab='3']")
        tab3.hover()
        desktop.wait_for_timeout(180)
        selected_after_hover = root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
        panel3_visible = root.locator("[data-mega-panel='3']").is_visible()
        report["desktop_hover_switch"] = {
            "selected_tab": selected_after_hover,
            "third_panel_visible": panel3_visible,
            "third_panel_subcategory_count": root.locator("[data-mega-panel='3'] .mega-menu__subcategory[href]").count(),
        }
        if selected_after_hover != "3" or not panel3_visible:
            errors.append("Наведение на третью категорию не переключило правую панель")

        tile = root.locator("[data-mega-panel='3'] .mega-menu__subcategory").first
        tile_before = tile.evaluate("(el) => { const s=getComputedStyle(el); return {transform:s.transform,background:s.backgroundColor,boxShadow:s.boxShadow,borderColor:s.borderLeftColor}; }")
        tile.hover()
        desktop.wait_for_timeout(240)
        tile_after = tile.evaluate("(el) => { const s=getComputedStyle(el); return {transform:s.transform,background:s.backgroundColor,boxShadow:s.boxShadow,borderColor:s.borderLeftColor}; }")
        report["subcategory_hover_effect"] = {"before":tile_before,"after":tile_after}
        if tile_after["transform"] == "none" or tile_after["boxShadow"] == tile_before["boxShadow"]:
            errors.append("У кнопки подкатегории не подтвердился визуальный hover-эффект")

        out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
        out.mkdir(parents=True, exist_ok=True)
        desktop.screenshot(path=str(out / "mega-menu-desktop.png"), full_page=False)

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

        mobile = browser.new_page(viewport={"width":390,"height":844}, device_scale_factor=1, is_mobile=True, has_touch=True)
        mobile.on("pageerror", lambda exc: page_errors.append(str(exc)[:400]))
        mobile_response = mobile.goto(SITE + "?mega-menu-mobile-verify=20261206b", wait_until="domcontentloaded", timeout=60000)
        mobile.locator(".mega-menu__layout[data-mega-menu]").wait_for(state="attached", timeout=20000)
        mobile.locator("details.nav-services").evaluate("(el) => { el.open = true; }")
        mobile.wait_for_timeout(250)
        mobile_root = mobile.locator(".mega-menu__layout[data-mega-menu]")
        mobile_sidebar_columns = mobile_root.locator(".mega-menu__sidebar").evaluate("(el) => getComputedStyle(el).gridTemplateColumns")
        mobile_root.locator("[data-mega-tab='5']").tap()
        mobile.wait_for_timeout(150)
        mobile_selected = mobile_root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
        mobile_panel_visible = mobile_root.locator("[data-mega-panel='5']").is_visible()
        report["mobile_tap_switch"] = {
            "homepage_http_status": mobile_response.status if mobile_response else None,
            "sidebar_grid_columns": mobile_sidebar_columns,
            "selected_tab_after_tap": mobile_selected,
            "fifth_panel_visible": mobile_panel_visible,
            "fifth_panel_child_links": mobile_root.locator("[data-mega-panel='5'] .mega-menu__subcategory[href]").count(),
        }
        if mobile_response is None or mobile_response.status != 200: errors.append("Мобильная главная страница не вернула HTTP 200")
        if mobile_selected != "5" or not mobile_panel_visible:
            errors.append("Нажатие на категорию на мобильном экране не переключило правую панель")
        if page_errors:
            report["browser_page_errors"] = page_errors
            errors.append("Браузер сообщил ошибки JavaScript: " + "; ".join(page_errors[:3]))
        mobile.screenshot(path=str(out / "mega-menu-mobile.png"), full_page=False)
        browser.close()

report["errors"] = errors
report["verified"] = not errors
report["database_modified"] = False
report["site_files_modified_by_verification"] = False
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "mega-menu-post-deploy-verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if errors:
    raise SystemExit(1)
