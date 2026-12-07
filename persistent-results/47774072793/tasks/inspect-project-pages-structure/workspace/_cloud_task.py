from __future__ import annotations
import json, os, re, sys, hashlib
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if features.get("site_files") is not True:
    raise RuntimeError("Site Files feature unavailable; inspection stopped.")

files = {}
for path in ["site-page-router.php", "css/internal-pages.css", "js/portfolio-gallery.js"]:
    try:
        raw = api.read_bytes(path)
        files[path] = raw.decode("utf-8", errors="replace")
    except Exception as exc:
        files[path] = "READ_ERROR: " + type(exc).__name__

router = files.get("site-page-router.php", "")
css = files.get("css/internal-pages.css", "")
js = files.get("js/portfolio-gallery.js", "")

def excerpts(source, patterns, before=5, after=16, max_blocks=40):
    lines = source.splitlines()
    found = []
    for i, line in enumerate(lines):
        if any(re.search(p, line, re.I) for p in patterns):
            a=max(0,i-before); b=min(len(lines),i+after+1)
            found.append({"line":i+1,"text":"\n".join(f"{n+1}: {lines[n]}" for n in range(a,b))})
            if len(found)>=max_blocks:
                break
    return found

dirs = {}
for path in ["", "css", "js", "assets", "assets/portfolio"]:
    try:
        r = api.list_dir(path, limit=500)
        dirs[path or "/"] = {
            "items":[{"name":x.get("name"),"type":x.get("type"),"size":x.get("size")} for x in r.get("items",[])],
            "has_more":r.get("has_more")
        }
    except Exception as exc:
        dirs[path or "/"] = {"error":type(exc).__name__}

browser_pages = {}
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=str(CHROME), headless=True)
    for url in ["https://stroy-garant1.ru/proekty/", "https://stroy-garant1.ru/raboty/", "https://stroy-garant1.ru/uslugi/"]:
        page = browser.new_page(viewport={"width":1440,"height":1000})
        errors=[]
        page.on("pageerror", lambda e: errors.append(str(e)))
        response = page.goto(url, wait_until="networkidle", timeout=60000)
        browser_pages[url] = {
            "status": response.status if response else None,
            "title": page.title(),
            "h1": page.locator("h1").all_text_contents(),
            "body_text": page.locator("body").inner_text()[:5000],
            "body_classes": page.locator("body").get_attribute("class"),
            "main_classes": page.locator("main, #main, .page-content").evaluate_all("(els)=>els.map(e=>({tag:e.tagName,cls:e.className,id:e.id}))"),
            "portfolio_cards": page.locator("[data-portfolio-item]").count(),
            "portfolio_dialogs": page.locator("dialog, [role=dialog], .sg-portfolio__lightbox").count(),
            "script_urls": page.locator("script[src]").evaluate_all("(els)=>els.map(e=>e.src)"),
            "errors": errors
        }
        page.close()
    browser.close()

result = {
    "status":"success",
    "site":"https://stroy-garant1.ru/",
    "read_only":True,
    "database_modified":False,
    "site_files_modified":False,
    "handler_version":handler.get("version") or handler.get("handler_version"),
    "handler_ping":ping,
    "features":features,
    "files":{k:{"bytes":len(v.encode("utf-8")),"sha256":hashlib.sha256(v.encode("utf-8")).hexdigest()} for k,v in files.items()},
    "router_route_excerpts":excerpts(router,[r"proekty",r"raboty",r"portfolio",r"case",r"projects",r"sg-portfolio",r"page-router"],before=4,after=24),
    "router_title_meta_excerpts":excerpts(router,[r"<title",r"og:title",r"meta name=.*description",r"canonical"],before=2,after=7,max_blocks=15),
    "css_project_excerpts":excerpts(css,[r"sg-portfolio",r"sg-project",r"sg-case",r"sg-layout",r"sg-service-sidebar"],before=2,after=8,max_blocks=50),
    "gallery_js_head":js[:20000],
    "directories":dirs,
    "browser_pages":browser_pages
}
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
(artifacts/"project-pages-readonly-inspection.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
(artifacts/"site-page-router.php.txt").write_text(router,encoding="utf-8")
(artifacts/"internal-pages.css.txt").write_text(css,encoding="utf-8")
(artifacts/"portfolio-gallery.js.txt").write_text(js,encoding="utf-8")
print(json.dumps({
    "status":"success",
    "proekty":browser_pages.get("https://stroy-garant1.ru/proekty/",{}).get("status"),
    "raboty":browser_pages.get("https://stroy-garant1.ru/raboty/",{}).get("status"),
    "uslugi":browser_pages.get("https://stroy-garant1.ru/uslugi/",{}).get("status"),
    "resumable_upload":features.get("resumable_upload"),
    "files":result["files"],
    "site_files_modified":False,"database_modified":False
},ensure_ascii=False))
print("TASK_FINISHED")