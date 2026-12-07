from __future__ import annotations
import json, os, re, sys, hashlib
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode, unquote
from datetime import datetime, timezone

ART = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
ART.mkdir(parents=True, exist_ok=True)
REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "sandbox"))
from site_handler import SiteFilesApiClient

BASE = "https://stroy-garant1.ru/"
report = {
    "started_utc": datetime.now(timezone.utc).isoformat(),
    "site": BASE, "mode": "read_only",
    "database_accessed": False, "database_modified": False, "site_files_modified": False,
    "site_handler": {}, "root_entries": [], "candidate_source_files": {},
    "crawl": {"pages": [], "broken_internal_links": [], "broken_fragments": [], "resource_errors": [], "external_link_observations": []},
}
def save(name, value):
    (ART / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")

api = SiteFilesApiClient.from_environment()
caps = api.capabilities(refresh=True)
root = api.list_dir("", limit=500, cursor=0)
report["site_handler"] = {"connected": True, "capabilities": caps, "root_listing_meta": {k:v for k,v in root.items() if k != "items"}}
report["root_entries"] = root.get("items", [])
candidates = [".htaccess","index.php","index.html","index.htm","home.php","header.php","footer.php","page-template.php","site-page-router.php","css/style.css","css/main.css","css/internal-pages.css","js/main.js","js/site.js"]
for path in candidates:
    try:
        meta = api.stat(path)
        raw = api.read_bytes(path)
        text = raw.decode("utf-8-sig", errors="replace")
        max_preview = 180000 if path in ("index.php","index.html","index.htm","home.php","header.php","footer.php","page-template.php") else 50000
        report["candidate_source_files"][path] = {"exists":True,"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"text_preview":text[:max_preview]}
    except Exception as exc:
        report["candidate_source_files"][path] = {"exists":False,"error_type":type(exc).__name__}

from playwright.sync_api import sync_playwright
from collections import deque

def canon(raw, base):
    raw = (raw or "").strip()
    if not raw or raw in ("#","/") and raw == "#":
        return None
    if raw.startswith("#"):
        fragment = unquote(raw[1:])
        if not fragment:
            return None
        p = urlsplit(base)
        target = urlunsplit(("https","stroy-garant1.ru",p.path or "/",p.query,""))
        return ("internal",target,fragment)
    if raw.lower().startswith(("javascript:","mailto:","tel:","data:","sms:")):
        return None
    absolute = urljoin(base, raw)
    p = urlsplit(absolute)
    if p.scheme not in ("http","https") or not p.hostname:
        return None
    host = p.hostname.lower()
    if host not in ("stroy-garant1.ru","www.stroy-garant1.ru"):
        return ("external",urlunsplit((p.scheme,p.netloc,p.path,p.query,p.fragment)))
    pairs = [(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if k.lower() not in ("utm_source","utm_medium","utm_campaign","utm_term","utm_content","fbclid","gclid","yclid")]
    query = urlencode(pairs,doseq=True)
    path = p.path or "/"
    path = re.sub(r"/{2,}","/",path) if path != "/" else "/"
    return ("internal",urlunsplit(("https","stroy-garant1.ru",path,query,"")),unquote(p.fragment))

queue=deque([BASE]); seen=set(); fragment_checks=[]; max_pages=300; resource_seen=set()
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True)
    context=browser.new_context(ignore_https_errors=False,viewport={"width":1440,"height":1000})
    page=context.new_page()
    pending_responses=[]
    def on_response(resp):
        try:
            u=urlsplit(resp.url)
            if u.hostname and u.hostname.lower().removeprefix("www.")=="stroy-garant1.ru" and resp.status>=400:
                key=(resp.url,resp.status)
                if key not in resource_seen:
                    resource_seen.add(key)
                    pending_responses.append({"url":resp.url,"status":resp.status,"resource_type":resp.request.resource_type})
        except Exception:
            pass
    page.on("response",on_response)
    while queue and len(seen)<max_pages:
        url=queue.popleft()
        if url in seen: continue
        seen.add(url)
        item={"url":url,"status":None,"final_url":None,"title":None,"links_found":0}
        try:
            response=page.goto(url,wait_until="domcontentloaded",timeout=30000)
            item["status"]=response.status if response else None
            item["final_url"]=page.url
            item["title"]=page.title()
            if response is None or response.status>=400:
                report["crawl"]["broken_internal_links"].append({"source":"crawl","url":url,"status":item["status"],"final_url":item["final_url"]})
                report["crawl"]["pages"].append(item)
                continue
            data=page.evaluate("""() => ({
              anchors:[...document.querySelectorAll('a[href]')].map(a=>({href:a.getAttribute('href'),text:(a.innerText||a.getAttribute('aria-label')||'').trim().slice(0,180)})),
              resources:[...document.querySelectorAll('img[src],script[src],link[rel~="stylesheet"][href],source[src],video[src],audio[src]')].map(e=>({tag:e.tagName,url:e.getAttribute('src')||e.getAttribute('href')})),
              sections:[...document.querySelectorAll('section,article,main,nav')].filter(e=>(e.innerText||'').includes('Наши работы и идеи для участка')).map(e=>({tag:e.tagName,id:e.id,className:e.className,text:(e.innerText||'').slice(0,12000),html:e.outerHTML.slice(0,70000)})),
              nav:[...document.querySelectorAll('header nav,nav[aria-label],.nav,.main-menu,.site-header nav')].map(e=>e.outerHTML.slice(0,25000)),
              headingTexts:[...document.querySelectorAll('h1,h2,h3')].map(e=>(e.innerText||'').trim()).filter(Boolean).slice(0,120)
            })""")
            item["links_found"]=len(data["anchors"])
            item["headings"]=data["headingTexts"]
            item["project_section_matches"]=len(data["sections"])
            if url.rstrip("/") == BASE.rstrip("/"):
                report["homepage_extract"]={"sections":data["sections"],"nav":data["nav"],"anchor_samples":data["anchors"][:300],"resources":data["resources"][:300],"screenshot":"homepage-before.png"}
                page.screenshot(path=str(ART/"homepage-before.png"),full_page=True)
            for a in data["anchors"]:
                resolved=canon(a.get("href"),page.url)
                if not resolved: continue
                if resolved[0]=="external":
                    report["crawl"]["external_link_observations"].append({"source":url,"url":resolved[1],"text":a.get("text","")})
                    continue
                target,frag=resolved[1],resolved[2]
                if frag: fragment_checks.append({"source":url,"target":target,"fragment":frag,"text":a.get("text",""),"raw_href":a.get("href")})
                if target not in seen and len(seen)+len(queue)<max_pages: queue.append(target)
            item["internal_links_seen"]=sum(1 for a in data["anchors"] if canon(a.get("href"),page.url) and canon(a.get("href"),page.url)[0]=="internal")
        except Exception as exc:
            item["error"]=type(exc).__name__+": "+str(exc)[:350]
            report["crawl"]["broken_internal_links"].append({"source":"crawl","url":url,"error":item["error"]})
        report["crawl"]["pages"].append(item)
    ids_by_url={}
    for url in list(seen):
        try:
            page.goto(url,wait_until="domcontentloaded",timeout=25000)
            ids_by_url[url]=set(page.locator("[id]").evaluate_all("(els)=>els.map(e=>e.id).filter(Boolean)"))
        except Exception:
            ids_by_url[url]=set()
    for check in fragment_checks:
        if check["target"] not in ids_by_url:
            try:
                page.goto(check["target"],wait_until="domcontentloaded",timeout=25000)
                ids_by_url[check["target"]]=set(page.locator("[id]").evaluate_all("(els)=>els.map(e=>e.id).filter(Boolean)"))
            except Exception:
                ids_by_url[check["target"]]=set()
        if check["fragment"] not in ids_by_url.get(check["target"],set()):
            report["crawl"]["broken_fragments"].append(check)
    report["crawl"]["resource_errors"]=pending_responses
    context.close(); browser.close()

report["crawl"]["summary"]={
 "pages_checked":len(report["crawl"]["pages"]),
 "pages_http_errors":sum(1 for p in report["crawl"]["pages"] if p.get("status") is not None and p["status"]>=400),
 "broken_internal_links":len(report["crawl"]["broken_internal_links"]),
 "broken_fragments":len(report["crawl"]["broken_fragments"]),
 "resource_errors":len(report["crawl"]["resource_errors"]),
 "external_links_observed":len(report["crawl"]["external_link_observations"]),
 "crawl_limit":max_pages,"queue_remaining":len(queue),
 "fragment_links_checked":len(fragment_checks),
}
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
save("site-link-audit-before.json",report)
save("site-link-audit-summary.json",report["crawl"]["summary"])
print(json.dumps({
 "site_handler_connected":report["site_handler"].get("connected"),
 "features":report["site_handler"].get("capabilities",{}).get("features"),
 "root_entries_count":len(report["root_entries"]),
 "root_entries":report["root_entries"][:100],
 "homepage_extract":bool(report.get("homepage_extract")),
 "crawl_summary":report["crawl"]["summary"],
 "homepage_sections":(report.get("homepage_extract") or {}).get("sections",[])
},ensure_ascii=False,indent=2))
print("AUDIT_REPORT_WRITTEN")
