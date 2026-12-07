from __future__ import annotations
import base64, json, os, sys, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
result = {"status":"running","database_accessed":False,"database_modified":False,"source":{},"served_html":{},"browser":{}}
for path in ["index.html","site-page-router.php"]:
    try:
        result["source"][path] = api.hash(path)
    except Exception as exc:
        result["source"][path] = {"error":type(exc).__name__+": "+str(exc)[:180]}
try:
    raw = bytearray()
    offset = 0
    while True:
        response = api.read_chunk("index.html",offset=offset,limit=262144)
        block = base64.b64decode(response["content_base64"])
        raw.extend(block)
        offset += len(block)
        if response.get("eof") is True:
            break
        if not block:
            raise RuntimeError("empty non-eof chunk")
    src = raw.decode("utf-8-sig",errors="replace")
    pos = src.find('id="reviews"')
    result["source"]["index_content"] = {
        "bytes":len(raw),
        "reviews_id_count":src.count('id="reviews"'),
        "review_article_start_count":src.count('<article class="review-card'),
        "label_text_count":src.count("\u041c\u0430\u043a\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430"),
        "review_section_snippet":None if pos < 0 else src[pos:pos+4200]
    }
except Exception as exc:
    result["source"]["index_content"] = {"error":type(exc).__name__+": "+str(exc)[:200]}
for url in ["https://stroy-garant1.ru/","https://stroy-garant1.ru/otzyvy/"]:
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache","Pragma":"no-cache"})
        with urllib.request.urlopen(req,timeout=35) as response:
            body=response.read(5*1024*1024).decode("utf-8",errors="replace")
            result["served_html"][url]={
                "status":response.status,
                "bytes":len(body),
                "review_card_marker_count":body.count('class="review-card'),
                "review_label_marker_count":body.count('review-card__label'),
                "reviews_id_count":body.count('id="reviews"'),
                "reviews_heading_marker":'id="reviews-title"' in body,
                "mock_text_markers":{term:body.casefold().count(term.casefold()) for term in ["maket text","review-card__label","\u0418\u0418","\u041c\u0430\u043a\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430"]}
            }
    except Exception as exc:
        result["served_html"][url]={"error":type(exc).__name__+": "+str(exc)[:200]}
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
    for key,url in [("home","https://stroy-garant1.ru/"),("reviews","https://stroy-garant1.ru/otzyvy/")]:
        response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(600)
        if response is None:
            result["browser"][key]={"error":"no response"}
            continue
        result["browser"][key]={
            "status":response.status,
            "title":page.title(),
            "id_reviews_count":page.locator("[id='reviews']").count(),
            "review_cards_inside":page.locator("#reviews .review-card").count(),
            "review_cards_total":page.locator(".review-card").count(),
            "review_labels_inside":page.locator("#reviews .review-card__label").count(),
            "review_labels_total":page.locator(".review-card__label").count(),
            "demo_nodes":page.locator(".sg-demo-review, .sg-demo-reviews").count(),
            "reviews_nodes":page.locator("[id='reviews']").evaluate_all("(els)=>els.map(e=>({tag:e.tagName,cls:String(e.className),text:e.innerText.slice(0,700),html:e.innerHTML.slice(0,3600)}))"),
            "body_text_preview":page.locator("body").inner_text()[:1000]
        }
        page.screenshot(path=str(Path(os.environ["CLOUD_TASK_ARTIFACTS"])/(key+"-diagnostic.png")),full_page=True)
    browser.close()
result["status"]="success"
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"reviews-homepage-dom-diagnostic.json").write_text(json.dumps(result,ensure_ascii=True,indent=2),encoding="utf-8")
print("REVIEWS_HOMEPAGE_DOM_DIAGNOSTIC=SUCCESS")
print(json.dumps(result,ensure_ascii=True,indent=2))
