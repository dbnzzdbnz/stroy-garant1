from __future__ import annotations
import concurrent.futures, json, os, re, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
BASE = "https://stroy-garant1.ru"
EXPECTED = {"index.html":"7d3355136d4ca4aeb28f18db3e330666c2563764aa5fb15aaa697ff1764a148e","site-page-router.php":"ac493186a884f6cd0366bae565e9a7bd615d2a7a3474e7eeae82b2b06819ad65"}
BACKUPS = {"private-backups/production-review-cleanup-index-html-20261207.bak":"600cf61d535f9e554322dabe5da434c3f99fc2d469bcd579886114bd475ccbea","private-backups/production-review-cleanup-site-page-router-php-20261207.bak":"4e4f1e11ade53946ba357e7353a09b9a506e2fd0206bec1d46dd632a1a87ddd5","private-backups/production-review-cleanup-index-html-20261207-2.bak":"600cf61d535f9e554322dabe5da434c3f99fc2d469bcd579886114bd475ccbea","private-backups/production-review-cleanup-site-page-router-php-20261207-2.bak":"4e4f1e11ade53946ba357e7353a09b9a506e2fd0206bec1d46dd632a1a87ddd5"}
def u(seq): return "".join(chr(n) for n in seq)
TERMS = [
u([1048,1048,8209,1080,1083,1083,1102,1089,1090,1088,1072,1094,1080,1103]),
u([1085,1077,32,1092,1086,1090,1086,32,1079,1072,1082,1072,1079,1095,1080,1082,1072]),
u([1052,1072,1082,1077,1090,32,1090,1077,1082,1089,1090,1072]),
u([1044,1077,1084,1086,1085,1089,1090,1088,1072,1094,1080,1086,1085,1085,1099,1081,32,1087,1088,1080,1084,1077,1088]),
u([1055,1088,1080,1084,1077,1088,32,1092,1086,1088,1084,1091,1083,1080,1088,1086,1074,1082,1080]),
u([1087,1088,1080,1084,1077,1088,1099,32,1086,1090,1079,1099,1074,1086,1074]),
u([1076,1077,1084,1086,1085,1089,1090,1088,1072,1094,1080,1086,1085,1085,1099,1077,32,1086,1090,1079,1099,1074,1099]),
u([1044,1045,1052,1054,1053,1057,1058,1056,1040,1062,1048,1054,1053,1053,1067,1049,32,1056,1040,1047,1044,1045,1051]),
u([1091,1089,1083,1086,1074,1085,1072,1103,32,1086,1094,1077,1085,1082,1072]),
u([1044,1077,1084,1086,1085,1089,1090,1088,1072,1094,1080,1086,1085,1085,1072,1103,32,1080,1083,1083,1102,1089,1090,1088,1072,1094,1080,1103]),
u([1090,1077,1082,1089,1090,1099,32,1080,32,1086,1094,1077,1085,1082,1080,32,1085,1080,1078,1077,32,1087,1088,1080,1076,1091,1084,1072,1085,1099])
]
class VisibleParser(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.hidden=0; self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","noscript","template"): self.hidden+=1
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript","template") and self.hidden: self.hidden-=1
    def handle_data(self,data):
        if not self.hidden:
            value=" ".join(data.split())
            if value: self.parts.append(value)
def fetch(url,timeout=22):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; StroyGarantPostDeployCheck/1.0)"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        return response.status,response.read(6*1024*1024).decode("utf-8",errors="replace")
report={"status":"running","database_accessed":False,"database_modified":False,"site_files_modified_by_verification":False,"source_hashes":{},"backup_hashes":{},"sitemap":{},"page_scan":{},"browser_qa":{},"errors":[]}
for path,expected in EXPECTED.items():
    try:
        actual=api.hash(path); report["source_hashes"][path]=actual
        if actual.get("sha256")!=expected: report["errors"].append({"path":path,"kind":"source_hash_mismatch","expected":expected,"actual":actual.get("sha256")})
    except Exception as exc: report["errors"].append({"path":path,"kind":"source_hash_error","error":type(exc).__name__+": "+str(exc)[:180]})
for path,expected in BACKUPS.items():
    try:
        actual=api.hash(path); report["backup_hashes"][path]=actual
        if actual.get("sha256")!=expected: report["errors"].append({"path":path,"kind":"backup_hash_mismatch","expected":expected,"actual":actual.get("sha256")})
    except Exception as exc: report["errors"].append({"path":path,"kind":"backup_hash_error","error":type(exc).__name__+": "+str(exc)[:180]})
urls=[]
try:
    _,sitemap=fetch(BASE+"/sitemap.xml"); root=ET.fromstring(sitemap)
    locs=[x.text.strip() for x in root.iter() if x.tag.lower().endswith("loc") and x.text]
    if "sitemapindex" in root.tag.lower():
        for child in locs:
            try:
                _,body=fetch(child); rr=ET.fromstring(body)
                urls.extend(x.text.strip() for x in rr.iter() if x.tag.lower().endswith("loc") and x.text)
            except Exception as exc: report["errors"].append({"sitemap":child,"error":type(exc).__name__+": "+str(exc)[:140]})
    else: urls=locs
except Exception as exc: report["errors"].append({"sitemap":BASE+"/sitemap.xml","error":type(exc).__name__+": "+str(exc)[:160]})
pages=[]; seen=set()
for url in urls:
    if url.startswith(BASE+"/") and url not in seen: pages.append(url); seen.add(url)
for required in [BASE+"/",BASE+"/otzyvy/",BASE+"/raboty/",BASE+"/o-kompanii/"]:
    if required not in seen: pages.append(required)
report["sitemap"]={"unique_urls":len(pages),"first_urls":pages[:10]}
def scan_page(url):
    try:
        status,body=fetch(url); parser=VisibleParser(); parser.feed(body); visible=" ".join(parser.parts); folded=visible.casefold()
        matches={term:folded.count(term.casefold()) for term in TERMS if term.casefold() in folded}
        title=re.search(r"<title[^>]*>(.*?)</title>",body,re.I|re.S)
        return {"url":url,"status":status,"visible_matches":matches,"title":title.group(1).strip() if title else None}
    except Exception as exc: return {"url":url,"status":None,"error":type(exc).__name__+": "+str(exc)[:160]}
with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool: page_results=list(pool.map(scan_page,pages))
bad=[x for x in page_results if x.get("status")!=200 or x.get("visible_matches")]
report["page_scan"]={"checked":len(page_results),"http_200":sum(1 for x in page_results if x.get("status")==200),"failed":sum(1 for x in page_results if x.get("status")!=200),"pages_with_review_demo_content":sum(1 for x in page_results if x.get("visible_matches")),"matches":bad[:100],"status":"success" if not bad else "failed"}
from playwright.sync_api import sync_playwright
browser_results={}; page_errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
    page.on("pageerror",lambda exc:page_errors.append(str(exc)))
    for key,url in [("home",BASE+"/"),("reviews",BASE+"/otzyvy/"),("portfolio",BASE+"/raboty/"),("about",BASE+"/o-kompanii/")]:
        response=page.goto(url,wait_until="domcontentloaded",timeout=60000); page.wait_for_timeout(350)
        if response is None or response.status!=200: raise RuntimeError(key+" did not return HTTP 200")
        item={"url":url,"http_status":response.status,"title":page.title()}
        if key=="home":
            cards=page.locator("#reviews .review-card").count(); labels=page.locator("#reviews .review-card__label").count()
            section_text=page.locator("#reviews").inner_text()
            hrefs=page.locator("a.btn.btn--shine").evaluate_all("(els) => els.filter(a => a.innerText.trim() === '\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435').map(a => a.getAttribute('href'))")
            item.update({"review_cards":cards,"review_labels":labels,"detail_button_hrefs":hrefs,"review_section_text":section_text[:600]})
            if cards or labels: raise RuntimeError("Homepage still has demo review cards or labels")
            if hrefs!=["/raboty/","/otzyvy/","/o-kompanii/"]: raise RuntimeError("Unexpected homepage detail button destinations: "+repr(hrefs))
            if any(term.casefold() in section_text.casefold() for term in TERMS): raise RuntimeError("Homepage review section retains forbidden text")
        elif key=="reviews":
            body_text=page.locator("body").inner_text()
            nodes=page.locator(".sg-demo-review, .sg-demo-reviews, .review-card, .review-card__label").count()
            matches=[term for term in TERMS if term.casefold() in body_text.casefold()]
            item.update({"demo_review_nodes":nodes,"forbidden_visible_terms":matches,"body_preview":body_text[:700]})
            if nodes or matches: raise RuntimeError("/otzyvy/ still contains demo review content")
        browser_results[key]=item
    browser.close()
if page_errors: report["errors"].append({"kind":"browser_page_errors","values":page_errors[:10]})
report["browser_qa"]={"pages":browser_results,"page_errors":page_errors,"status":"success" if not page_errors else "failed"}
report["status"]="success" if not report["errors"] and not bad and not page_errors else "failed"
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"reviews-independent-postdeploy-verification.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("REVIEWS_INDEPENDENT_POSTDEPLOY_VERIFICATION="+report["status"].upper())
print(json.dumps(report,ensure_ascii=True,indent=2))
if report["status"]!="success": raise RuntimeError("Independent post-deployment checks failed; inspect report.")
