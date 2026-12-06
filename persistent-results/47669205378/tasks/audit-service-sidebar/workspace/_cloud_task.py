from __future__ import annotations
import os, sys, json, re, hashlib, urllib.parse
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru/"
TEST_URL = SITE + "uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/?sidebar-audit=20261206"
api = SiteFilesApiClient.from_environment()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
walk = api.walk_all("", limit=500, max_depth=7, max_entries=30000, include_hidden=False)
paths = sorted(
    str(item.get("path", ""))
    for item in walk
    if isinstance(item, dict)
    and str(item.get("type", item.get("kind", ""))).lower() in {"file", "f"}
    and str(item.get("path", "")).lower().endswith(".php")
)
candidates = [
    p for p in paths
    if any(k in p.lower() for k in ("router", "service", "sidebar", "template", "layout", "header", "index", "include"))
    and not any(k in p.lower() for k in ("/config/", "/cloud-agent/", "/backup", "/cache/", "/vendor/"))
]
source_matches = []
read_errors = []
for path in candidates[:200]:
    try:
        raw = api.read_bytes(path)
        if b"sg-service-sidebar" not in raw and b"sg-service-" not in raw:
            continue
        text = raw.decode("utf-8-sig", errors="replace")
        for match in re.finditer(r"sg-service-sidebar", text, re.IGNORECASE):
            start = max(0, match.start() - 1800)
            end = min(len(text), match.end() + 9000)
            source_matches.append({
                "path": path,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "match_offset": match.start(),
                "context": text[start:end][:11000],
            })
            if len(source_matches) >= 8:
                break
        if len(source_matches) >= 8:
            break
    except Exception as exc:
        read_errors.append({"path": path, "error": repr(exc)[:220]})

browser_report = {"test_url": TEST_URL}
screens = []
browser_errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    for label, width, height, mobile in [
        ("desktop", 1440, 1100, False),
        ("mobile", 390, 844, True),
    ]:
        page = browser.new_page(
            viewport={"width": width, "height": height},
            is_mobile=mobile,
            has_touch=mobile,
        )
        page.on("pageerror", lambda e: browser_errors.append(str(e)[:250]))
        response = page.goto(TEST_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)
        if response is None or response.status != 200:
            browser_report[label] = {"http": response.status if response else None, "sidebar_found": False}
            continue
        side = page.locator(".sg-service-sidebar")
        count = side.count()
        data = {"http": response.status, "sidebar_count": count, "sidebar_found": count > 0}
        if count:
            sidebar = side.first
            data["sidebar"] = sidebar.evaluate("""(root) => {
              const box = (el) => {
                const r = el.getBoundingClientRect(), s = getComputedStyle(el);
                return {tag:el.tagName, cls:typeof el.className==='string'?el.className:'', text:(el.innerText||'').trim().slice(0,120),
                  x:Math.round(r.x*10)/10, y:Math.round(r.y*10)/10, width:Math.round(r.width*10)/10,
                  height:Math.round(r.height*10)/10, display:s.display, grid:s.gridTemplateColumns,
                  margin:s.margin, padding:s.padding, gap:s.gap, columnGap:s.columnGap, overflow:s.overflow};
              };
              const descendants = Array.from(root.querySelectorAll('ul,ol,li,a,button,details,summary'))
                .slice(0,100).map(box);
              const style = getComputedStyle(root);
              return {root:box(root), descendants,
                directChildren:Array.from(root.children).map(box),
                bg:style.backgroundColor, color:style.color, border:style.border,
                font:style.fontFamily, radius:style.borderRadius, boxShadow:style.boxShadow};
            }""")
            if mobile:
                data["horizontal_overflow"] = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
            filename = str(Path(os.environ["CLOUD_TASK_ARTIFACTS"]) / f"sidebar-{label}-before.png")
            Path(filename).parent.mkdir(parents=True, exist_ok=True)
            sidebar.screenshot(path=filename)
            screens.append(filename)
        browser_report[label] = data
        page.close()
    browser.close()

report = {
    "status": "audit_complete",
    "site": "stroy-garant1.ru",
    "capabilities_features": features,
    "php_file_count_in_walk": len(paths),
    "php_candidate_count": len(candidates),
    "searched_php_candidates": min(len(candidates), 200),
    "source_matches": source_matches,
    "read_errors": read_errors[:20],
    "browser": browser_report,
    "browser_js_errors": browser_errors,
    "screenshots": [Path(x).name for x in screens],
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "service-sidebar-audit.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=True, indent=2))
if not any(x.get("sidebar_found") for x in browser_report.values()):
    raise SystemExit("Target page did not expose .sg-service-sidebar; no website changes were made.")
