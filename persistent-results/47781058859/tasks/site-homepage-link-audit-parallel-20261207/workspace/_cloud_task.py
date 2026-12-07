from __future__ import annotations
import base64, json, os, re, sys, hashlib, threading
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode, unquote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/"sandbox"))
from site_handler import SiteFilesApiClient
BASE="https://stroy-garant1.ru/"
report={"started_utc":datetime.now(timezone.utc).isoformat(),"site":BASE,"mode":"read_only","database_accessed":False,"database_modified":False,"site_files_modified":False,"site_handler":{},"root_entries":[],"source_previews":{},"crawl":{"pages":[],"broken_internal_links":[],"broken_fragments":[],"resource_errors":[],"external_links":[]}}
def save(name,obj): (ART/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")

api=SiteFilesApiClient.from_environment()
caps=api.capabilities(refresh=True); root=api.list_dir("",limit=500,cursor=0)
report["site_handler"]={"connected":True,"capabilities":caps,"root_listing_meta":{k:v for k,v in root.items() if k!="items"}}
report["root_entries"]=root.get("items",[])
for path in ("index.php","index.html","index.htm","header.php","footer.php",".htaccess"):
 try:
  st=api.stat(path)
  chk=api.read_chunk(path,offset=0,limit=131072)
  raw=base64.b64decode(chk["content_base64"])
  report["source_previews"][path]={"exists":True,"stat":st,"sha256":api.hash(path),"preview_bytes":len(raw),"preview":raw.decode("utf-8-sig",errors="replace")}
 except Exception as exc:
  report["source_previews"][path]={"exists":False,"error_type":type(exc).__name__}

class Parser(HTMLParser):
 def __init__(self): super().__init__(convert_charrefs=True); self.ids=set(); self.links=[]; self.resources=[]; self._a=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get("id"): self.ids.add(a["id"])
  if tag.lower()=="a" and "href" in a: self._a={"href":a["href"],"txt":[]}
  if tag.lower() in ("img","script","iframe","source","video","audio") and a.get("src"): self.resources.append(a["src"])
  if tag.lower()=="link" and a.get("href") and any(x in (a.get("rel") or "").lower() for x in ("stylesheet","icon")): self.resources.append(a["href"])
  if a.get("srcset"):
   for p in a["srcset"].split(","):
    v=p.strip().split()[0]
    if v: self.resources.append(v)
 def handle_data(self,data):
  if self._a is not None: self._a["txt"].append(data)
 def handle_endtag(self,tag):
  if tag.lower()=="a" and self._a is not None:
   self.links.append({"href":self._a["href"],"text":" ".join(" ".join(self._a["txt"]).split())[:160]}); self._a=None

def normalize(raw,base):
 raw=(raw or "").strip()
 if not raw or raw=="#": return None
 if raw.lower().startswith(("javascript:","mailto:","tel:","data:","sms:")): return None
 p=urlsplit(urljoin(base,raw))
 if p.scheme not in ("http","https") or not p.hostname: return None
 if p.hostname.lower() not in ("stroy-garant1.ru","www.stroy-garant1.ru"):
  return ("external",urlunsplit((p.scheme,p.netloc,p.path,p.query,p.fragment)))
 q=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if k.lower() not in ("utm_source","utm_medium","utm_campaign","utm_term","utm_content","fbclid","gclid","yclid")]
 path=re.sub(r"/{2,}","/",p.path or "/")
 return ("internal",urlunsplit(("https","stroy-garant1.ru",path,urlencode(q,doseq=True),"" )),unquote(p.fragment))

def fetch(url,timeout=9,limit=5*1024*1024):
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; SiteLinkAudit/1.1)","Accept":"text/html,application/xhtml+xml,*/*","Accept-Encoding":"identity"})
 with urlopen(req,timeout=timeout) as r:
  data=r.read(limit+1)
  if len(data)>limit: data=data[:limit]
  enc=r.headers.get_content_charset() or "utf-8"
  return {"status":r.status,"final_url":r.geturl(),"ctype":r.headers.get("Content-Type",""),"text":data.decode(enc,errors="replace"),"bytes":len(data)}

visited=set(); discovered={BASE}; page_data={}; fragments=[]; external=[]
MAX=300; workers=12
while discovered and len(visited)<MAX:
 batch=[]
 while discovered and len(batch)<workers and len(visited)+len(batch)<MAX:
  u=discovered.pop()
  if u not in visited: batch.append(u); visited.add(u)
 if not batch: break
 with ThreadPoolExecutor(max_workers=workers) as pool:
  fut={pool.submit(fetch,u):u for u in batch}
  for f in as_completed(fut):
   u=fut[f]; item={"url":u,"status":None,"final_url":None,"links_found":0}
   try:
    res=f.result(); item.update({"status":res["status"],"final_url":res["final_url"],"content_type":res["ctype"],"bytes":res["bytes"]})
    if res["status"]>=400: report["crawl"]["broken_internal_links"].append({"source":"crawl","url":u,"status":res["status"]})
    else:
     p=Parser(); p.feed(res["text"]); page_data[u]={"ids":p.ids,"links":p.links,"resources":p.resources}; item["links_found"]=len(p.links); item["unique_ids"]=len(p.ids)
     if u.rstrip("/")=="https://stroy-garant1.ru": (ART/"homepage-before.html").write_text(res["text"],encoding="utf-8")
     for a in p.links:
      z=normalize(a["href"],res["final_url"])
      if not z: continue
      if z[0]=="external": external.append({"source":u,"url":z[1],"text":a["text"]}); continue
      if z[2]: fragments.append({"source":u,"target":z[1],"fragment":z[2],"raw_href":a["href"],"text":a["text"]})
      if z[1] not in visited: discovered.add(z[1])
   except HTTPError as e:
    item.update({"status":e.code,"error_type":"HTTPError"}); report["crawl"]["broken_internal_links"].append({"source":"crawl","url":u,"status":e.code})
   except Exception as e:
    item.update({"error_type":type(e).__name__,"error":str(e)[:250]}); report["crawl"]["broken_internal_links"].append({"source":"crawl","url":u,"error_type":type(e).__name__,"error":str(e)[:250]})
   report["crawl"]["pages"].append(item)

for f in fragments:
 if f["fragment"] not in page_data.get(f["target"],{}).get("ids",set()): report["crawl"]["broken_fragments"].append(f)

assets=set()
for u,p in page_data.items():
 for raw in p["resources"]:
  z=normalize(raw,u)
  if z and z[0]=="internal": assets.add(z[1])
def check_asset(u):
 try:
  req=Request(u,headers={"User-Agent":"Mozilla/5.0 (compatible; SiteLinkAudit/1.1)","Range":"bytes=0-0","Accept-Encoding":"identity"})
  with urlopen(req,timeout=7) as r: return {"url":u,"status":r.status}
 except HTTPError as e: return {"url":u,"status":e.code}
 except Exception as e: return {"url":u,"error_type":type(e).__name__}
with ThreadPoolExecutor(max_workers=workers) as pool:
 for r in pool.map(check_asset,sorted(assets)):
  if r.get("status",200)>=400 or "error_type" in r: report["crawl"]["resource_errors"].append(r)
report["crawl"]["external_links"]=external
report["crawl"]["summary"]={"pages_checked":len(report["crawl"]["pages"]),"pages_http_errors":sum(1 for x in report["crawl"]["pages"] if isinstance(x.get("status"),int) and x["status"]>=400),"broken_internal_links":len(report["crawl"]["broken_internal_links"]),"broken_fragments":len(report["crawl"]["broken_fragments"]),"fragment_links_checked":len(fragments),"same_origin_resources_checked":len(assets),"resource_errors":len(report["crawl"]["resource_errors"]),"external_links_observed":len(external),"page_limit":MAX,"unique_urls_queued_or_seen":len(visited)+len(discovered),"queue_remaining":len(discovered)}
# Live browser sample: desktop homepage visible nav, section markup, actual elements and screenshot.
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel="chrome",headless=True)
  page=b.new_page(viewport={"width":1440,"height":1000})
  rr=page.goto(BASE,wait_until="domcontentloaded",timeout=30000)
  live=page.evaluate("""() => ({title:document.title,headings:[...document.querySelectorAll('h1,h2,h3')].map(e=>(e.innerText||'').trim()).filter(Boolean),nav:[...document.querySelectorAll('header nav,nav[aria-label],.nav,.main-menu,.site-header nav')].map(e=>e.outerHTML),links:[...document.querySelectorAll('a[href]')].map(a=>({href:a.getAttribute('href'),text:(a.innerText||'').trim()})),projectSections:[...document.querySelectorAll('section,article,main,div')].filter(e=>(e.innerText||'').includes('Наши работы и идеи для участка')).slice(0,5).map(e=>({tag:e.tagName,id:e.id,className:e.className,text:(e.innerText||'').slice(0,10000),html:e.outerHTML.slice(0,70000)})),contacts:[...document.querySelectorAll('[id="contacts"]')].map(e=>({tag:e.tagName,className:e.className,text:(e.innerText||'').slice(0,1500)}))})""")
  live["http_status"]=rr.status if rr else None
  report["homepage_live"]=live
  page.screenshot(path=str(ART/"homepage-before.png"),full_page=True)
  b.close()
except Exception as e: report["homepage_browser_error"]={"type":type(e).__name__,"message":str(e)[:300]}
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
save("site-link-audit-before.json",report); save("site-link-audit-summary.json",report["crawl"]["summary"])
print(json.dumps({"site_handler":report["site_handler"],"root_entries_count":len(report["root_entries"]),"source_preview_names":list(report["source_previews"]),"crawl_summary":report["crawl"]["summary"],"homepage_live":report.get("homepage_live")},ensure_ascii=False,indent=2))
print("AUDIT_REPORT_WRITTEN")
