from __future__ import annotations
import os,re,json,urllib.request,urllib.error,xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor,as_completed
from urllib.parse import urljoin,urlparse,urldefrag

BASE="https://stroy-garant1.ru/"
HOST="stroy-garant1.ru"
OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
HEADERS={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxReadOnlyAudit/1.1)"}

class P(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True); self.title=""; self.title_on=False
  self.description=None; self.robots=None; self.canonical=None
  self.headings=[]; self.images=[]; self.links=[]; self.sources=[]
  self.body=[]; self.main=[]; self.in_main=0; self.in_body=0
  self.heading=None; self.hbuf=[]; self.skip=0; self.details=0
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t in ("script","style","noscript","svg"): self.skip+=1
  if t=="body": self.in_body=1
  if t in ("main","article"): self.in_main+=1
  if t=="title": self.title_on=True
  if t in ("h1","h2","h3"): self.heading=t; self.hbuf=[]
  if t=="meta":
   n=(a.get("name") or "").lower()
   if n=="description": self.description=a.get("content")
   if n=="robots": self.robots=a.get("content")
  if t=="link" and (a.get("rel") or "").lower()=="canonical": self.canonical=a.get("href")
  if t=="img":
   src=a.get("src") or a.get("data-src") or a.get("data-lazy-src") or a.get("srcset")
   self.images.append({"src":src,"alt":a.get("alt") or ""})
  if t=="source" and a.get("srcset"): self.sources.append(a.get("srcset"))
  if t=="a" and a.get("href"): self.links.append(a["href"])
  if t=="details": self.details+=1
 def handle_endtag(self,t):
  if t in ("script","style","noscript","svg") and self.skip: self.skip-=1
  if t=="title": self.title_on=False
  if t in ("main","article") and self.in_main: self.in_main-=1
  if t==self.heading:
   v=" ".join(self.hbuf).strip()
   if v: self.headings.append({"tag":t,"text":v})
   self.heading=None; self.hbuf=[]
  if t=="body": self.in_body=0
 def handle_data(self,d):
  if self.skip: return
  s=d.strip()
  if not s: return
  if self.title_on: self.title+=s+" "
  if self.heading: self.hbuf.append(s)
  if self.in_main: self.main.append(s)
  elif self.in_body: self.body.append(s)

def get(url,timeout=30):
 req=urllib.request.Request(url,headers=HEADERS)
 with urllib.request.urlopen(req,timeout=timeout) as r:
  raw=r.read(8*1024*1024+1)
  if len(raw)>8*1024*1024: raise RuntimeError("response_too_large")
  ct=r.headers.get("content-type",""); m=re.search(r"charset=([A-Za-z0-9._-]+)",ct,re.I)
  enc=m.group(1) if m else "utf-8"
  try: txt=raw.decode(enc,errors="replace")
  except LookupError: txt=raw.decode("utf-8",errors="replace")
  return int(r.status),ct,txt

def norm(u):
 if not u:return None
 u=urldefrag(urljoin(BASE,u.strip()))[0]; p=urlparse(u)
 if p.scheme not in ("http","https") or p.hostname not in (HOST,"www."+HOST):return None
 if p.path.lower().endswith((".xml",".pdf",".jpg",".png",".webp",".jpeg",".svg",".zip")):return None
 if p.path.endswith("/robots.txt"):return None
 return p._replace(scheme="https",netloc=HOST).geturl()

checklist_url=BASE+"page-checklist.html"
source={}
urls=set()
status,ct,checkhtml=get(checklist_url)
source["checklist"]={"status":status,"content_type":ct.split(";")[0],"bytes":len(checkhtml)}
cp=P();cp.feed(checkhtml)
for h in cp.links:
 u=norm(h)
 if u and u!=checklist_url:urls.add(u)
# Also harvest URL-looking strings that might appear as text, not links.
raw_matches=re.findall(r"(?:https?://(?:www\.)?stroy-garant1\.ru)?/[A-Za-z0-9._~!$&'()*+,;=:@%/-]+",checkhtml,re.I)
for h in raw_matches:
 u=norm(h)
 if u and u!=checklist_url:
  path=urlparse(u).path
  # The checklist contains inline HTML/JS fragments such as /button and /script.
  # Retain actual nested site paths and explicit .html documents only.
  if path.lower().endswith(".html") or path.count("/")>=2:urls.add(u)
source["checklist_discovery"]={"anchor_count":len(cp.links),"unique_internal_urls_from_anchors_and_text":len(urls),"title":cp.title.strip()}
# Sitemap + robots
sitemap_locs=[]
for u in [BASE+"robots.txt",BASE+"sitemap.xml"]:
 try:
  st,c,b=get(u); source[u]={"status":st,"content_type":c.split(";")[0]}
  if u.endswith("robots.txt"):
   for line in b.splitlines():
    if line.lower().startswith("sitemap:"):
     sm=line.split(":",1)[1].strip()
     if sm not in sitemap_locs:sitemap_locs.append(sm)
  else:
   root=ET.fromstring(b)
   for e in root.iter():
    if e.tag.endswith("loc") and e.text:sitemap_locs.append(e.text.strip())
 except Exception as e:source[u]={"status":None,"error":type(e).__name__}
# Expand one sitemap index layer if needed.
for sm in sitemap_locs[:30]:
 if "sitemap" not in sm.lower():continue
 try:
  st,c,b=get(sm); root=ET.fromstring(b)
  for e in root.iter():
   if e.tag.endswith("loc") and e.text:
    child=e.text.strip()
    if "sitemap" in child.lower() and child.endswith(".xml"):
     try:
      st2,c2,b2=get(child); r2=ET.fromstring(b2)
      for e2 in r2.iter():
       if e2.tag.endswith("loc") and e2.text:
        v=norm(e2.text.strip())
        if v:urls.add(v)
     except Exception:pass
    else:
     v=norm(child)
     if v:urls.add(v)
 except Exception:pass
source["sitemap_loc_count"]=len(sitemap_locs)
if not urls:raise RuntimeError("No pages discovered")
def audit(u):
 try:
  st,ct,body=get(u)
  p=P();p.feed(body)
  tx=" ".join(p.main) or " ".join(p.body)
  wc=len(re.findall(r"[\wЁё-]+",tx,re.UNICODE))
  h1=[x["text"] for x in p.headings if x["tag"]=="h1"]
  h2=[x["text"] for x in p.headings if x["tag"]=="h2"]
  h3=[x["text"] for x in p.headings if x["tag"]=="h3"]
  low=tx.lower()
  explicit=any(s in low for s in ["страница создана и подготовлена для последующего наполнения","контент будет добавлен позже","страница находится в разработке","раздел находится в разработке"])
  if wc<220 and len(h2)<4 and len(p.images)<2: cls="placeholder"
  elif wc>=500 and len(h2)>=8: cls="content_substantive"
  else: cls="content_partial"
  return {"url":u,"status":st,"content_type":ct.split(";")[0],"title":p.title.strip(),"description":p.description,"robots":p.robots,"canonical":p.canonical,"h1":h1,"h2_count":len(h2),"h3_count":len(h3),"word_count":wc,"image_count_all_html":len(p.images),"image_alt_missing":sum(1 for x in p.images if not x["alt"]),"image_sources":[x["src"] for x in p.images],"picture_source_count":len(p.sources),"faq_details_count":p.details,"classification":cls,"explicit_placeholder_marker":explicit,"error":None}
 except urllib.error.HTTPError as e:return {"url":u,"status":e.code,"classification":"http_error","error":"HTTPError"}
 except Exception as e:return {"url":u,"status":None,"classification":"fetch_error","error":type(e).__name__+":"+str(e)[:200]}
rows=[]
with ThreadPoolExecutor(max_workers=8) as ex:
 fs={ex.submit(audit,u):u for u in sorted(urls)}
 for f in as_completed(fs):rows.append(f.result())
rows.sort(key=lambda x:x["url"])
counts={}
for r in rows:counts[r["classification"]]=counts.get(r["classification"],0)+1
robots={}
for r in rows:robots[r.get("robots") or "(missing)"]=robots.get(r.get("robots") or "(missing)",0)+1
report={"status":"success","mode":"read_only_corrected_sitewide_audit","site":BASE,"discovery":source,"unique_page_urls":len(urls),"classification_counts":counts,"robots_counts":robots,"pages":rows,"site_files_modified":[],"database_modified":False,"sitemap_modified":False}
(OUT/"sitewide-pages-audit-corrected.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
import csv
with (OUT/"sitewide-pages-audit-corrected.csv").open("w",newline="",encoding="utf-8-sig") as f:
 w=csv.writer(f);w.writerow(["classification","status","word_count","h1","h2_count","image_count","image_alt_missing","robots","title","url"])
 for r in rows:w.writerow([r.get("classification"),r.get("status"),r.get("word_count")," | ".join(r.get("h1",[])),r.get("h2_count"),r.get("image_count_all_html"),r.get("image_alt_missing"),r.get("robots"),r.get("title"),r["url"]])
lines=["# Исправленный аудит страниц сайта","",f"- URL страниц: {len(urls)}",f"- Распределение: {json.dumps(counts,ensure_ascii=False)}",f"- Чек-лист: {source.get('checklist_discovery')}", "", "## Реальные заглушки"]
for r in rows:
 if r["classification"]=="placeholder":lines.append(f"- {r['word_count']} слов; H2 {r['h2_count']}; img {r['image_count_all_html']} — {r['title']} — {r['url']}")
lines += ["","## Частичное содержимое"]
for r in rows:
 if r["classification"]=="content_partial":lines.append(f"- {r['word_count']} слов; H2 {r['h2_count']}; img {r['image_count_all_html']} — {r['title']} — {r['url']}")
(OUT/"sitewide-pages-audit-corrected-summary.md").write_text("\n".join(lines),encoding="utf-8")
print(json.dumps({"status":"success","unique_page_urls":len(urls),"discovery":source,"classification_counts":counts,"robots_counts":robots,"placeholders":[{"url":r["url"],"title":r.get("title"),"words":r.get("word_count"),"h2":r.get("h2_count"),"images":r.get("image_count_all_html")} for r in rows if r["classification"]=="placeholder"],"partial_count":counts.get("content_partial",0),"artifact_names":["sitewide-pages-audit-corrected.json","sitewide-pages-audit-corrected.csv","sitewide-pages-audit-corrected-summary.md"],"site_files_modified":[],"database_modified":False,"sitemap_modified":False},ensure_ascii=False,indent=2))
