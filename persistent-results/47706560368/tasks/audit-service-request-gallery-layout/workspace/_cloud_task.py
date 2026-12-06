from __future__ import annotations
import os, sys, re, json, hashlib, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru"
TARGET = SITE + "/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukladka-rulonnogo-gazona/"
api = SiteFilesApiClient.from_environment()
files = {}
for path in ["js/contact-ui.js", "css/service-pages.css", "site-header.php", "site-footer.php"]:
    raw = api.read_bytes(path)
    files[path] = {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "content": raw.decode("utf-8-sig", errors="replace")
    }
js = files["js/contact-ui.js"]["content"]
css = files["css/service-pages.css"]["content"]
site_request_marker = "SG_SERVICE_REQUEST_AND_SVG_REFRESH_20261206"
site_gallery_rules = []
for m in re.finditer(r"(?is)(?:^|})\s*([^{}]*service-gallery[^{}]*)\{([^{}]*)\}", css):
    site_gallery_rules.append({"selector": m.group(1).strip()[-300:], "declarations": m.group(2).strip()[:1000]})
insertion_excerpt = ""
for needle in ["const serviceLayout = serviceMain.closest('.sg-service-layout');", "let insertionPoint = null;"]:
    pos = js.find(needle)
    if pos >= 0:
        insertion_excerpt = js[max(0,pos-350):pos+1300]
        break

def read_sitemap(url, seen=None):
    if seen is None: seen=set()
    if url in seen: return []
    seen.add(url)
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; SGLayoutAudit/1.0)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()
    root = ET.fromstring(body)
    tag = root.tag.rsplit("}",1)[-1]
    locs = [x.text.strip() for x in root if x.tag.rsplit("}",1)[-1] in ("loc",) and x.text]
    if tag == "sitemapindex":
        out=[]
        for loc in locs:
            out.extend(read_sitemap(loc, seen))
        return out
    return locs

sitemap_urls = read_sitemap(SITE + "/sitemap.xml")
service_urls = sorted({
    u.split("#",1)[0].split("?",1)[0]
    for u in sitemap_urls
    if urlparse(u).hostname == "stroy-garant1.ru"
    and urlparse(u).path.startswith("/uslugi/")
    and len([p for p in urlparse(u).path.split("/") if p]) >= 4
})
if TARGET not in service_urls:
    service_urls.append(TARGET)
    service_urls.sort()

report = {
    "status":"running",
    "site":SITE,
    "target":TARGET,
    "sitemap_url_count":len(sitemap_urls),
    "service_url_count":len(service_urls),
    "site_files":{p:{k:v for k,v in info.items() if k!="content"} for p,info in files.items()},
    "request_marker_present":site_request_marker in js,
    "insertion_excerpt":insertion_excerpt,
    "service_gallery_css_rules":site_gallery_rules,
    "scanned":[],
    "errors":[]
}

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width":1440,"height":1200}, device_scale_factor=1)
    page.set_default_navigation_timeout(25000)
    for i, url in enumerate(service_urls, 1):
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=25000)
            if response is None:
                raise RuntimeError("navigation returned no response")
            page.wait_for_timeout(220)
            data = page.evaluate("""() => {
              const rect=e=>{if(!e)return null;const r=e.getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.y+scrollY),width:Math.round(r.width),height:Math.round(r.height)}};
              const label=e=>e?e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(e.classList&&e.classList.length?'.'+Array.from(e.classList).join('.'): ''):null;
              const ancestry=e=>{const a=[];for(let n=e;n&&a.length<7;n=n.parentElement)a.push(label(n));return a};
              const main=document.querySelector('.sg-service-main:not(.sg-service-main--full)')||document.querySelector('.sg-service-main');
              const requests=Array.from(document.querySelectorAll('.sg-service-request'));
              const galleries=Array.from(document.querySelectorAll('.service-gallery'));
              return {
                title:document.title,
                h1:(document.querySelector('h1')?.innerText||'').trim(),
                main:rect(main),
                mainLabel:label(main),
                requestCount:requests.length,
                requests:requests.map(e=>({ancestry:ancestry(e),insideServiceMain:!!(main&&main.contains(e)),rect:rect(e),gridColumn:getComputedStyle(e).gridColumn,display:getComputedStyle(e).display})),
                galleryCount:galleries.length,
                galleries:galleries.map(g=>{
                  const s=getComputedStyle(g);
                  const children=Array.from(g.children);
                  const items=children.map(c=>{const cs=getComputedStyle(c);const img=c.querySelector('img');const cap=c.querySelector('figcaption,[class*="caption"],[class*="title"]');const is=getComputedStyle(img||c);return {label:label(c),rect:rect(c),display:cs.display,borderRadius:cs.borderRadius,gridColumn:cs.gridColumn,imageCount:c.querySelectorAll('img').length,imageRadius:img?is.borderRadius:null,caption:cap?(cap.innerText||'').trim().slice(0,180):null,captionLabel:label(cap),captionStyle:cap?{color:getComputedStyle(cap).color,fontSize:getComputedStyle(cap).fontSize,fontWeight:getComputedStyle(cap).fontWeight,background:getComputedStyle(cap).backgroundColor,padding:getComputedStyle(cap).padding}:null}});return {label:label(g),ancestry:ancestry(g),rect:rect(g),display:s.display,columns:s.gridTemplateColumns,gap:s.gap,borderRadius:s.borderRadius,overflow:s.overflow,childCount:children.length,items,html:g.outerHTML.slice(0,8500)};})
              };
            }""")
            entry={"url":url,"http":response.status,"title":data["title"],"h1":data["h1"],"requestCount":data["requestCount"],"requests":data["requests"],"galleryCount":data["galleryCount"],"galleries":[{k:v for k,v in g.items() if k!="html"} for g in data["galleries"]]}
            if url == TARGET:
                entry["target_full"] = data
                for device, width, height, mobile in [("desktop",1440,1200,False),("mobile",390,844,True)]:
                    page.set_viewport_size({"width":width,"height":height})
                    page.reload(wait_until="domcontentloaded", timeout=25000)
                    page.wait_for_timeout(250)
                    shot=Path(os.environ["CLOUD_TASK_ARTIFACTS"])/(f"ukladka-rulonnogo-gazona-before-{device}.png")
                    page.screenshot(path=str(shot),full_page=True)
                    entry.setdefault("screenshots",{})[device]=shot.name
                # Restore desktop viewport for the remaining scans.
                page.set_viewport_size({"width":1440,"height":1200})
            report["scanned"].append(entry)
        except Exception as exc:
            report["errors"].append({"url":url,"error":repr(exc)[:400]})
    browser.close()

def issue_flags(item):
    flags=[]
    if item.get("requestCount") != 1:
        flags.append("request_count")
    elif not item["requests"][0].get("insideServiceMain"):
        flags.append("request_outside_main")
    elif (item["requests"][0].get("rect") or {}).get("y",0) > 1600:
        flags.append("request_too_low")
    for g in item.get("galleries",[]):
        cols=g.get("columns","")
        col_count = len([x for x in cols.split(" ") if x.strip()])
        if g.get("display") != "grid" or col_count < 2:
            flags.append("gallery_not_two_column")
        for it in g.get("items",[]):
            if it.get("imageRadius") in (None,"0px","0px 0px 0px 0px") or not it.get("caption"):
                flags.append("gallery_card_style")
                break
    return sorted(set(flags))
for item in report["scanned"]:
    item["issues"]=issue_flags(item)
report["issues"]=[{"url":x["url"],"h1":x["h1"],"issues":x["issues"],"requestCount":x["requestCount"],"galleryCount":x["galleryCount"]} for x in report["scanned"] if x.get("issues")]
target_entry=next((x for x in report["scanned"] if x["url"]==TARGET),None)
report["status"]="success" if target_entry and target_entry["http"]==200 else "failed"
report["summary"]={
 "scanned_pages":len(report["scanned"]),
 "http_errors":sum(1 for x in report["scanned"] if x.get("http")!=200),
 "pages_with_request_block":sum(1 for x in report["scanned"] if x.get("requestCount",0)>0),
 "pages_missing_request_block":sum(1 for x in report["scanned"] if x.get("requestCount",0)==0),
 "pages_with_gallery":sum(1 for x in report["scanned"] if x.get("galleryCount",0)>0),
 "pages_with_gallery_issue":sum(1 for x in report["scanned"] if any(s.startswith("gallery_") for s in x.get("issues",[]))),
 "pages_with_request_issue":sum(1 for x in report["scanned"] if any(s.startswith("request_") or s=="request_count" for s in x.get("issues",[]))),
 "errors":len(report["errors"])
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"service-request-gallery-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"status":report["status"],"summary":report["summary"],"target":target_entry,"issues":report["issues"][:80],"errors":report["errors"][:10],"artifact":"service-request-gallery-audit.json"},ensure_ascii=False,indent=2))
if report["status"]!="success": raise SystemExit(1)
