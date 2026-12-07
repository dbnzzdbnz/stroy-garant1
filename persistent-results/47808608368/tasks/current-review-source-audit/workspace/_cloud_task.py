from __future__ import annotations
import base64, json, os, re, sys, hashlib, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
report = {
    "status":"running",
    "database_accessed":False,
    "database_modified":False,
    "site_files_modified":False,
    "files":{},
    "root_listing":[],
    "matches":{},
    "live_home":{}
}
def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def snippets(text: str, terms: list[str], radius: int = 550, max_each: int = 12):
    result={}
    folded=text.casefold()
    for term in terms:
        needle=term.casefold()
        positions=[]
        start=0
        while len(positions)<max_each:
            pos=folded.find(needle,start)
            if pos<0: break
            positions.append({"offset":pos,"context":text[max(0,pos-radius):min(len(text),pos+len(term)+radius)]})
            start=pos+len(needle)
        result[term]={"count":folded.count(needle),"contexts":positions}
    return result

try:
    listing=api.list_dir("",limit=1000)
    entries=listing.get("entries", listing.get("items", []))
    report["root_listing"]=[{"name":x.get("name"),"path":x.get("path"),"type":x.get("type")} for x in entries]
    names=[x.get("path") or x.get("name") for x in entries if x.get("type")=="file"]
    candidates=[p for p in names if p and p.lower().endswith((".php",".html")) and (
        p.lower().endswith(".php") or p.lower() in ("index.html",)
    )]
    # The routing file is always included even if the directory listing omits it.
    if "site-page-router.php" not in candidates:
        candidates.append("site-page-router.php")
    terms=[
        "Макет текста",
        "ИИ‑иллюстрация · не фото заказчика",
        "ИИ-иллюстрация",
        "review-card__label",
        "review-card",
        "review-section",
        "reviews-carousel",
        "showcase-footer",
        "href=\"#contacts\"",
        "href=\"/otzyvy/\"",
        "sg-demo-reviews",
        "if ($slug === 'otzyvy')",
        "if ($slug === 'index')",
        "SG_SITE_BOOTSTRAPPED"
    ]
    for path in candidates[:35]:
        try:
            meta=api.hash(path)
            report["files"][path]={"meta":meta}
            size=meta.get("size",0)
            if size>8*1024*1024:
                report["files"][path]["read_skipped"]="larger than 8 MiB"
                continue
            raw=api.read_bytes(path)
            decoded=raw.decode("utf-8-sig",errors="replace")
            report["files"][path]["readback_sha256"]=sha(raw)
            report["files"][path]["bytes"]=len(raw)
            report["matches"][path]=snippets(decoded,terms,radius=420,max_each=10)
        except Exception as exc:
            report["files"][path]={"error":type(exc).__name__+": "+str(exc)[:240]}
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
        resp=page.goto("https://stroy-garant1.ru/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(500)
        report["live_home"]={
            "status":None if resp is None else resp.status,
            "title":page.title(),
            "review_sections":page.locator(".review-section, [id='reviews']").evaluate_all(
                "(els)=>els.map(e=>({tag:e.tagName,id:e.id,classes:String(e.className),cards:e.querySelectorAll('.review-card').length,labels:e.querySelectorAll('.review-card__label').length,buttons:[...e.querySelectorAll('.showcase-footer a.btn--shine, .showcase-heading a.btn--shine')].map(a=>({text:a.innerText.trim(),href:a.getAttribute('href')})),text:e.innerText.slice(0,1400)}))"
            ),
            "review_card_total":page.locator(".review-card").count(),
            "mock_label_total":page.locator(".review-card__label").count(),
            "demo_label_text_total":page.get_by_text("Макет текста",exact=False).count(),
            "links":page.locator("a.btn--shine").evaluate_all(
                "(els)=>els.map(a=>({text:a.innerText.trim(),href:a.getAttribute('href')}))"
            )
        }
        page.screenshot(path=str(Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"homepage-current-review-source-audit.png"),full_page=True)
        browser.close()
    report["status"]="success"
except Exception as exc:
    report["status"]="failed"
    report["error"]=type(exc).__name__+": "+str(exc)
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"current-review-source-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CURRENT_REVIEW_SOURCE_AUDIT="+report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2))