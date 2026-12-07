from __future__ import annotations
import os,sys,re,json,html,urllib.request,concurrent.futures,traceback
from urllib.parse import urlparse
from pathlib import Path
from html.parser import HTMLParser
from playwright.sync_api import sync_playwright

BASE="https://stroy-garant1.ru"
terms=re.compile(r"демонстр|demonstrat|(?<![A-Za-z])demo(?![A-Za-z])",re.I)

def fetch(url,timeout=25):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; SiteContentAudit/1.0)"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        data=response.read(4_000_001)
        if len(data)>4_000_000: raise RuntimeError("response exceeds 4MB")
        return response.status,response.geturl(),data.decode("utf-8",errors="replace")

report={"status":"running","database_accessed":False,"database_modified":False,"pages":{},"sitemap_pages":0,"sitemap_term_matches":[],"sitemap_errors":[],"browser":{"desktop":[],"mobile":[]},"source_checks":{}}
# Exhaustively check live HTML for every sitemap URL.
status,final_url,xml=fetch(BASE+"/sitemap.xml")
urls=[]
for item in re.findall(r"<loc>\s*(.*?)\s*</loc>",xml,re.I|re.S):
    url=html.unescape(item.strip())
    parsed=urlparse(url)
    if parsed.scheme=="https" and parsed.netloc.lower() in {"stroy-garant1.ru","www.stroy-garant1.ru"}:
        urls.append(url)
urls=list(dict.fromkeys(urls))
report["sitemap_pages"]=len(urls)

def check_url(url):
    try:
        st,final,body=fetch(url,timeout=30)
        decoded=html.unescape(body)
        findings=[{"term":m.group(0),"snippet":decoded[max(0,m.start()-180):min(len(decoded),m.end()+260)].replace("\r","")} for m in terms.finditer(decoded)]
        return {"url":url,"status":st,"final_url":final,"matches":findings}
    except Exception as exc:
        return {"url":url,"error":type(exc).__name__+": "+str(exc)[:240]}
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
    results=list(pool.map(check_url,urls))
for result in results:
    if result.get("matches"): report["sitemap_term_matches"].append(result)
    if result.get("error"): report["sitemap_errors"].append(result)
# Check sitemap URLs that contain actual services to ensure service routes are still reachable.
service_urls=[u for u in urls if "/uslugi/" in urlparse(u).path]
report["service_page_count"]=len(service_urls)
# Browser checks desktop and mobile, including routes not in sitemap.
checks=[
 ("/","home"),
 ("/otzyvy/","reviews"),
 ("/proekty/","projects_redirect"),
 ("/raboty/","real_work_gallery"),
 ("/proekty/asfaltovyy-vyezd-petrovskoe/","old_fake_project_url"),
 ("/o-kompanii/","about"),
 ("/uslugi/","services_index"),
 ("/styleguide.html","styleguide")
]
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    for device,viewport in [("desktop",{"width":1440,"height":1000}),("mobile",{"width":390,"height":844})]:
        ctx=browser.new_context(viewport=viewport)
        page=ctx.new_page()
        page_errors=[]
        page.on("pageerror",lambda e:page_errors.append(str(e)))
        device_rows=[]
        for path,label in checks:
            row={"path":path,"label":label}
            try:
                response=page.goto(BASE+path,wait_until="domcontentloaded",timeout=45000)
                row["http_status"]=response.status if response else None
                row["final_url"]=page.url
                raw=page.content()
                body=page.locator("body").inner_text(timeout=12000)
                row["visible_demo_terms"]=len(terms.findall(body))
                row["raw_html_demo_terms"]=len(terms.findall(html.unescape(raw)))
                if label=="home":
                    row["fake_project_cards"]=page.locator(".sg-home-project-card").count()
                    row["fake_review_cards"]=page.locator(".sg-demo-review, .review-card").count()
                    row["gallery_link_count"]=page.locator('a[href="/raboty/"]').count()
                    row["honest_reviews_empty_state"]="Пока нет опубликованных отзывов." in body
                    row["horizontal_overflow"]=page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
                elif label=="reviews":
                    row["honest_reviews_empty_state"]="Пока нет опубликованных отзывов." in body
                    row["fake_review_cards"]=page.locator(".sg-demo-review, .review-card").count()
                    row["horizontal_overflow"]=page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
                elif label=="projects_redirect":
                    row["redirected_to_gallery"]=urlparse(page.url).path.rstrip("/")=="/raboty"
                elif label=="old_fake_project_url":
                    row["expected_gone"]=row["http_status"]==410
                elif label=="real_work_gallery":
                    row["gallery_has_content"]=len(body.strip())>40
                    row["horizontal_overflow"]=page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
                row["passed"]=(
                    row["visible_demo_terms"]==0 and row["raw_html_demo_terms"]==0 and
                    (label not in {"home","reviews"} or row.get("honest_reviews_empty_state") is True) and
                    (label!="home" or (row.get("fake_project_cards")==0 and row.get("fake_review_cards")==0 and row.get("gallery_link_count",0)>0)) and
                    (label!="reviews" or row.get("fake_review_cards")==0) and
                    (label!="projects_redirect" or row.get("redirected_to_gallery") is True) and
                    (label!="old_fake_project_url" or row.get("expected_gone") is True) and
                    (label!="real_work_gallery" or row.get("gallery_has_content") is True) and
                    (row.get("horizontal_overflow") is not True)
                )
                if label in {"home","reviews","real_work_gallery","about","services_index","styleguide"} and row["http_status"]!=200:
                    row["passed"]=False
                if not row["passed"]: row["error"]="One or more page assertions failed."
            except Exception as exc:
                row["passed"]=False
                row["error"]=type(exc).__name__+": "+str(exc)[:350]
            device_rows.append(row)
        report["browser"][device]=device_rows
        report["browser"][device+"_page_errors"]=page_errors
        ctx.close()
    browser.close()

# Re-read live source files and verify exact published checksums/content terms.
import hashlib
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
expected={
 "index.php":"8e4b59f004443bfe1316dda5f43e0ee0628fed81f8ae076e4d60f649523bed66",
 "site-page-router.php":"6ac72bb38a7958cea1ebc2aea2679a2d253b2ca5b0ceb530a6dbe988f65b28dd",
 "styleguide.html":"ed9f65c1c94fc730c9a61f42902dfe8ef210e27d9f9333558712407deaf7b223",
 "css/internal-pages.css":"93704153f71f76967c5ebd4856713ee4773e1f5266a4f821fdc3791e344f6a7e"
}
for path,want in expected.items():
    raw=api.read_bytes(path)
    digest=hashlib.sha256(raw).hexdigest()
    text=raw.decode("utf-8-sig",errors="replace")
    check={"sha256":digest,"expected_sha256":want,"sha_matches":digest==want}
    if path.endswith(".css"): check["demo_css_selectors"]=len(re.findall(r"sg-demo|SG_DEMO",text,re.I))
    else: check["russian_demo_terms"]=len(re.findall(r"демонстр",text,re.I))
    report["source_checks"][path]=check

report["status"]="success" if (
    not report["sitemap_term_matches"] and not report["sitemap_errors"] and
    all(r.get("passed") for device in ["desktop","mobile"] for r in report["browser"][device]) and
    all(not e for e in report["browser"]["desktop_page_errors"]+report["browser"]["mobile_page_errors"]) and
    all(x["sha_matches"] for x in report["source_checks"].values()) and
    all(x.get("demo_css_selectors",0)==0 and x.get("russian_demo_terms",0)==0 for x in report["source_checks"].values())
) else "failed"
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"post-cleanup-browser-qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2)[:65000])
print("TASK_FINISHED")
