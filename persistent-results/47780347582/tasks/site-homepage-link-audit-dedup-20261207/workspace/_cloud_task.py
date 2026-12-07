from __future__ import annotations
import base64, hashlib, json, os, re, sys, time
from pathlib import Path
from collections import deque
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode, unquote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
REPO_ROOT=Path(__file__).resolve().parents[4]; sys.path.insert(0,str(REPO_ROOT/"sandbox"))
from site_handler import SiteFilesApiClient

BASE="https://stroy-garant1.ru/"
report={
 "started_utc":datetime.now(timezone.utc).isoformat(),"site":BASE,"mode":"read_only",
 "database_accessed":False,"database_modified":False,"site_files_modified":False,
 "site_handler":{},"root_entries":[],"source_files":{},
 "crawl":{"pages":[],"broken_internal_links":[],"broken_fragments":[],"resource_errors":[],"external_links":[]}
}
def save(name,obj):
 (ART/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")

api=SiteFilesApiClient.from_environment()
caps=api.capabilities(refresh=True)
root=api.list_dir("",limit=500,cursor=0)
report["site_handler"]={"connected":True,"capabilities":caps,"root_listing_meta":{k:v for k,v in root.items() if k!="items"}}
report["root_entries"]=root.get("items",[])
candidates=[".htaccess","index.php","index.html","index.htm","home.php","header.php","footer.php","page-template.php","site-page-router.php","css/style.css","css/main.css","css/internal-pages.css","js/main.js","js/site.js"]
for path in candidates:
 try:
  st=api.stat(path); hh=api.hash(path)
  size=st.get("size") or st.get("size_bytes") or st.get("bytes")
  rec={"exists":True,"stat":st,"hash":hh}
  if isinstance(size,(int,float)) and size>700000:
   chunk=api.read_chunk(path,offset=0,limit=65536)
   raw=base64.b64decode(chunk["content_base64"])
   rec["preview"]=raw.decode("utf-8-sig",errors="replace")
   rec["preview_bytes"]=len(raw)
  else:
   raw=api.read_bytes(path)
   rec["content"]=raw.decode("utf-8-sig",errors="replace")
   rec["sha256_local"]=hashlib.sha256(raw).hexdigest()
  report["source_files"][path]=rec
 except Exception as exc:
  report["source_files"][path]={"exists":False,"error_type":type(exc).__name__}

class PageParser(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True); self.ids=set(); self.links=[]; self.resources=[]; self.current_anchor=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get("id"): self.ids.add(a["id"])
  if tag.lower()=="a" and a.get("href") is not None:
   self.current_anchor={"href":a.get("href"),"text_parts":[]}
  if tag.lower() in ("img","script","iframe","source","video","audio","input") and a.get("src"):
   self.resources.append({"tag":tag.lower(),"url":a["src"]})
  if tag.lower()=="link" and a.get("href") and ("stylesheet" in (a.get("rel") or "").lower() or "icon" in (a.get("rel") or "").lower()):
   self.resources.append({"tag":"link","url":a["href"]})
  if a.get("srcset"):
   for piece in a["srcset"].split(","):
    v=piece.strip().split(" ")[0]
    if v: self.resources.append({"tag":tag.lower()+"-srcset","url":v})
 def handle_data(self,data):
  if self.current_anchor is not None: self.current_anchor["text_parts"].append(data)
 def handle_endtag(self,tag):
  if tag.lower()=="a" and self.current_anchor is not None:
   self.links.append({"href":self.current_anchor["href"],"text":" ".join(" ".join(self.current_anchor["text_parts"]).split())[:180]})
   self.current_anchor=None

def canon(raw,base):
 raw=(raw or "").strip()
 if not raw or raw=="#": return None
 if raw.lower().startswith(("javascript:","mailto:","tel:","data:","sms:")): return None
 absolute=urljoin(base,raw); p=urlsplit(absolute)
 if p.scheme not in ("http","https") or not p.hostname: return None
 host=p.hostname.lower()
 if host not in ("stroy-garant1.ru","www.stroy-garant1.ru"):
  return ("external",urlunsplit((p.scheme,p.netloc,p.path,p.query,p.fragment)))
 pairs=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if k.lower() not in ("utm_source","utm_medium","utm_campaign","utm_term","utm_content","fbclid","gclid","yclid")]
 path=re.sub(r"/{2,}","/",p.path or "/")
 url=urlunsplit(("https","stroy-garant1.ru",path,urlencode(pairs,doseq=True),""))
 return ("internal",url,unquote(p.fragment))

def get(url,timeout=18,limit=8*1024*1024):
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; SiteLinkAudit/1.0)","Accept":"text/html,application/xhtml+xml,*/*","Accept-Encoding":"identity"})
 with urlopen(req,timeout=timeout) as response:
  raw=response.read(limit+1)
  if len(raw)>limit: raw=raw[:limit]
  ctype=response.headers.get("Content-Type","")
  enc=response.headers.get_content_charset() or "utf-8"
  return {"status":response.status,"final_url":response.geturl(),"content_type":ctype,"body":raw.decode(enc,errors="replace"),"bytes":len(raw)}

queue=deque([BASE]); queued={BASE}; visited=set(); ids_by_url={}; page_links=[]; resource_urls=set(); MAX_PAGES=250
while queue and len(visited)<MAX_PAGES:
 url=queue.popleft()
 if url in visited: continue
 visited.add(url)
 item={"url":url,"status":None,"final_url":None,"links_found":0}
 try:
  res=get(url,timeout=18,limit=8*1024*1024)
  item.update({"status":res["status"],"final_url":res["final_url"],"content_type":res["content_type"],"bytes":res["bytes"]})
  if res["status"]>=400:
   report["crawl"]["broken_internal_links"].append({"source":"crawl","url":url,"status":res["status"]})
   report["crawl"]["pages"].append(item); continue
  parsed=PageParser(); parsed.feed(res["body"])
  ids_by_url[url]=parsed.ids
  item["links_found"]=len(parsed.links)
  item["unique_ids"]=len(parsed.ids)
  page_links.extend({"source":url,**a} for a in parsed.links)
  for asset in parsed.resources:
   rr=canon(asset["url"],res["final_url"])
   if rr and rr[0]=="internal": resource_urls.add(rr[1])
  if url==BASE or url.rstrip("/")=="https://stroy-garant1.ru":
   (ART/"homepage-before.html").write_text(res["body"],encoding="utf-8")
   item["homepage_saved"]=True
  for a in parsed.links:
   rr=canon(a["href"],res["final_url"])
   if not rr: continue
   if rr[0]=="external":
    report["crawl"]["external_links"].append({"source":url,"url":rr[1],"text":a["text"]})
    continue
   target,frag=rr[1],rr[2]
   if frag:
    report["crawl"]["_fragments"].append({"source":url,"target":target,"fragment":frag,"raw_href":a["href"],"text":a["text"]}) if "_fragments" in report["crawl"] else report["crawl"].update({"_fragments":[{"source":url,"target":target,"fragment":frag,"raw_href":a["href"],"text":a["text"]}]})
   if target not in queued and len(queued)<MAX_PAGES:
    queued.add(target); queue.append(target)
 except HTTPError as exc:
  item.update({"status":exc.code,"error":"HTTPError"})
  report["crawl"]["broken_internal_links"].append({"source":"crawl","url":url,"status":exc.code})
 except (URLError,TimeoutError,OSError) as exc:
  item["error_type"]=type(exc).__name__
  report["crawl"]["broken_internal_links"].append({"source":"crawl","url":url,"error_type":type(exc).__name__})
 except Exception as exc:
  item["error_type"]=type(exc).__name__; item["error"]=str(exc)[:300]
  report["crawl"]["broken_internal_links"].append({"source":"crawl","url":url,"error_type":type(exc).__name__,"error":str(exc)[:300]})
 report["crawl"]["pages"].append(item)

fragments=report["crawl"].pop("_fragments",[])
for check in fragments:
 if check["fragment"] not in ids_by_url.get(check["target"],set()):
  report["crawl"]["broken_fragments"].append(check)

# Check same-origin resources in a bounded way; a lightweight GET verifies the server response.
for asset_url in sorted(resource_urls):
 try:
  req=Request(asset_url,headers={"User-Agent":"Mozilla/5.0 (compatible; SiteLinkAudit/1.0)","Range":"bytes=0-0","Accept-Encoding":"identity"})
  with urlopen(req,timeout=12) as response:
   if response.status>=400:
    report["crawl"]["resource_errors"].append({"url":asset_url,"status":response.status})
 except HTTPError as exc:
  report["crawl"]["resource_errors"].append({"url":asset_url,"status":exc.code})
 except (URLError,TimeoutError,OSError) as exc:
  report["crawl"]["resource_errors"].append({"url":asset_url,"error_type":type(exc).__name__})

report["crawl"]["summary"]={
 "pages_checked":len(report["crawl"]["pages"]),
 "pages_http_errors":sum(1 for p in report["crawl"]["pages"] if isinstance(p.get("status"),int) and p["status"]>=400),
 "broken_internal_links":len(report["crawl"]["broken_internal_links"]),
 "broken_fragments":len(report["crawl"]["broken_fragments"]),
 "same_origin_resources_checked":len(resource_urls),
 "resource_errors":len(report["crawl"]["resource_errors"]),
 "external_links_observed":len(report["crawl"]["external_links"]),
 "fragment_links_checked":len(fragments),
 "crawl_limit":MAX_PAGES,
 "queue_remaining":len(queue),
 "unique_urls_discovered":len(queued)
}
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
save("site-link-audit-before.json",report)
save("site-link-audit-summary.json",report["crawl"]["summary"])
print(json.dumps({
 "site_handler_connected":report["site_handler"].get("connected"),
 "features":report["site_handler"].get("capabilities",{}).get("features"),
 "root_entries_count":len(report["root_entries"]),
 "root_entries":report["root_entries"][:100],
 "source_files":{k:{kk:vv for kk,vv in v.items() if kk not in ("content","preview")} for k,v in report["source_files"].items()},
 "crawl_summary":report["crawl"]["summary"],
 "homepage_file_saved":(ART/"homepage-before.html").exists()
},ensure_ascii=False,indent=2))
print("AUDIT_REPORT_WRITTEN")
