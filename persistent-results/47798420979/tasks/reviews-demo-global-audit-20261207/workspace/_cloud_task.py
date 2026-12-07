from __future__ import annotations
import json, os, re, sys, urllib.request, urllib.error, concurrent.futures, html as htmlmod, xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if not isinstance(features, dict) or features.get("recursive_inventory") is not True:
    raise RuntimeError("Recursive inventory capability is unavailable.")
items = api.walk_all("", limit=500, max_depth=40, max_entries=150000, include_hidden=False)

def path_of(x):
    for k in ("path", "relative_path", "name"):
        v = x.get(k) if isinstance(x,dict) else None
        if isinstance(v,str) and v: return v
    return ""
def size_of(x):
    for k in ("size","bytes","size_bytes"):
        v = x.get(k) if isinstance(x,dict) else None
        if isinstance(v,int): return v
    return 0
text_ext = (".php",".phtml",".html",".htm",".js",".css",".json",".txt",".md",".xml",".svg")
source_matches=[]
source_errors=[]
source_scanned=0
all_hits=[]
terms = [
    "ии‑иллюстрация","ии-иллюстрация","не фото заказчика","review-card__label",
    "макет текста","примеры отзывов","пример отзывов","демонстрационные отзывы",
    "демонстрационный отзыв","демонстрационный пример","демонстрацион"
]
def scan_context(text, term, max_each=8):
    low=text.casefold()
    term=term.casefold()
    pos=0; found=[]
    while len(found)<max_each:
        i=low.find(term,pos)
        if i<0: break
        found.append({"term":term,"offset":i,"context":text[max(0,i-280):min(len(text),i+len(term)+320)]})
        pos=i+len(term)
    return found

active_text_files=[]
for it in items:
    p=path_of(it)
    if not p or not p.lower().endswith(text_ext): continue
    lowp=p.lower().replace("\\","/")
    if any(seg in lowp for seg in ("/.git/","/cache/","/tmp/","/logs/")): continue
    sz=size_of(it)
    if sz>4*1024*1024: continue
    active_text_files.append((p,sz))
for p,sz in active_text_files:
    try:
        raw=api.read_bytes(p)
        txt=raw.decode("utf-8-sig",errors="replace")
        file_hits=[]
        for term in terms:
            hs=scan_context(txt,term,6)
            if hs: file_hits.extend(hs)
        if file_hits:
            source_matches.append({"path":p,"size":len(raw),"hits":file_hits[:40]})
        source_scanned+=1
    except Exception as exc:
        source_errors.append({"path":p,"error":type(exc).__name__+": "+str(exc)[:160]})

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden=0; self.text=[]; self.anchors=[]; self.stack=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("script","style","noscript"): self.hidden+=1
        if tag=="a":
            item={"href":a.get("href"),"class":a.get("class",""),"text":""}
            self.stack.append(item)
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript") and self.hidden: self.hidden-=1
        if tag=="a" and self.stack:
            item=self.stack.pop()
            self.anchors.append(item)
            if self.stack: self.stack[-1]["text"]+=item["text"]
    def handle_data(self,data):
        if not self.hidden:
            s=" ".join(data.split())
            if s: self.text.append(s)
            for item in self.stack: item["text"]+=s

def fetch(url):
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxSiteAudit/1.0)"})
        with urllib.request.urlopen(req,timeout=22) as resp:
            body=resp.read(5*1024*1024+1)
            if len(body)>5*1024*1024: body=body[:5*1024*1024]
            return {"url":url,"status":resp.status,"body":body.decode("utf-8",errors="replace")}
    except Exception as exc:
        return {"url":url,"status":None,"error":type(exc).__name__+": "+str(exc)[:180]}

base="https://stroy-garant1.ru"
sitemap_urls=[base+"/sitemap.xml",base+"/sitemap_index.xml"]
sitemap_records=[]
for sm in sitemap_urls:
    x=fetch(sm)
    if x.get("status")==200 and "<" in x.get("body",""):
        try:
            root=ET.fromstring(x["body"])
            locs=[e.text.strip() for e in root.iter() if e.tag.endswith("loc") and e.text]
            sitemap_records.extend(locs)
            if locs and "sitemapindex" in root.tag.lower():
                for sub in locs[:30]:
                    y=fetch(sub)
                    if y.get("status")==200:
                        try:
                            rr=ET.fromstring(y["body"])
                            sitemap_records.extend(e.text.strip() for e in rr.iter() if e.tag.endswith("loc") and e.text)
                        except Exception: pass
        except Exception: pass
unique_urls=[]
seen=set()
for u in sitemap_records:
    if u.startswith(base+"/") and u not in seen:
        seen.add(u); unique_urls.append(u)
if not unique_urls:
    unique_urls=[base+"/",base+"/otzyvy/"]
if base+"/otzyvy/" not in unique_urls: unique_urls.append(base+"/otzyvy/")
if base+"/" not in unique_urls: unique_urls.append(base+"/")
unique_urls=unique_urls[:700]

def inspect_page(url):
    x=fetch(url)
    if x.get("status")!=200: return {k:v for k,v in x.items() if k!="body"}
    body=x["body"]
    parser=PageParser()
    try: parser.feed(body)
    except Exception: pass
    visible=" ".join(parser.text)
    checks={}
    for term in terms:
        n=visible.casefold().count(term.casefold())
        if n: checks[term]=n
    anchors=[]
    for a in parser.anchors:
        cls=a.get("class","").split()
        text=" ".join(a.get("text","").split())
        if "btn--shine" in cls or (text.casefold()=="подробнее" and a.get("href")=="#contacts"):
            anchors.append({"href":a.get("href"),"class":a.get("class"),"text":text[:120]})
    review_contexts=[]
    for marker in ("review-card","reviews-grid","testimonial"):
        pos=0; count=0
        while count<10:
            i=body.casefold().find(marker.casefold(),pos)
            if i<0: break
            snippet=re.sub(r"\s+"," ",body[max(0,i-180):min(len(body),i+620)])
            review_contexts.append({"marker":marker,"snippet":snippet[:850]})
            pos=i+len(marker); count+=1
    return {"url":url,"status":200,"phrase_counts":checks,
            "broad_demo_visible_count":visible.casefold().count("демонстрацион"),
            "anchors":anchors,"review_snippets":review_contexts[:14],
            "matching_page":bool(checks or anchors or review_contexts)}

with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
    pages=list(pool.map(inspect_page,unique_urls))
page_matches=[p for p in pages if p.get("matching_page") or p.get("phrase_counts")]
target_page=next((p for p in pages if p.get("url")==base+"/otzyvy/"),None)
home_page=next((p for p in pages if p.get("url")==base+"/"),None)
summary={
 "status":"success",
 "site":"https://stroy-garant1.ru/",
 "inventory":{"total_items":len(items),"text_files_scanned":source_scanned,"source_match_files":len(source_matches),"source_read_errors":len(source_errors)},
 "source_matches":source_matches[:200],
 "source_read_errors":source_errors[:100],
 "sitemap":{"urls_found":len(unique_urls),"first_urls":unique_urls[:12]},
 "live_pages":{"checked":len(pages),"http_200":sum(1 for p in pages if p.get("status")==200),"failed":sum(1 for p in pages if p.get("status")!=200),"match_pages":len(page_matches),"matches":page_matches[:250]},
 "reviews_page":target_page,"homepage":home_page,
 "all_demo_terms_absent_from_rendered_pages":not any(p.get("phrase_counts") for p in pages)
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"reviews-demo-global-audit.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_DEMO_GLOBAL_AUDIT=SUCCESS")
print(json.dumps({"inventory":summary["inventory"],"sitemap":summary["sitemap"],"live_pages":{"checked":len(pages),"http_200":summary["live_pages"]["http_200"],"failed":summary["live_pages"]["failed"],"match_pages":len(page_matches)},
                  "reviews_page":target_page,"homepage":home_page,"source_matches":source_matches[:25]},ensure_ascii=False,indent=2))
