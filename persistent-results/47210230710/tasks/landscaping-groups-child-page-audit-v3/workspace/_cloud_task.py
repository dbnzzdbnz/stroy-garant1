from __future__ import annotations
import os,sys,json,hashlib,re,urllib.request,urllib.error
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("service-pages.json")
registry=json.loads(raw.decode("utf-8-sig"))
groups_wanted={"avtomaticheskiy-poliv","obustroystvo-gazona","vspashka-zemli-na-dachnom-uchastke","posadka-rasteniy"}
groups=[]
for cat in registry.get("categories",[]):
 for group in cat.get("groups",[]):
  if group.get("slug") in groups_wanted:
   groups.append({"category_slug":cat.get("slug"),"category_title":cat.get("title"),"group":group})
class Parser(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True);self.title="";self.in_title=False;self.meta={};self.headings=[];self.h=None;self.hbuf=[];self.main_depth=0;self.body_depth=0;self.skip=0;self.main=[];self.body=[];self.images=[];self.details=0
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t in ("script","style","noscript","svg"):self.skip+=1
  if t=="title":self.in_title=True
  if t=="meta" and a.get("name"):self.meta[a["name"].lower()]=a.get("content")
  if t in ("main","article"):self.main_depth+=1
  if t=="body":self.body_depth=1
  if t in ("h1","h2","h3"):self.h=t;self.hbuf=[]
  if t=="img":self.images.append({"src":a.get("src"),"alt":a.get("alt") or ""})
  if t=="details":self.details+=1
 def handle_endtag(self,t):
  if t in ("script","style","noscript","svg") and self.skip:self.skip-=1
  if t=="title":self.in_title=False
  if t in ("main","article") and self.main_depth:self.main_depth-=1
  if t=="body":self.body_depth=0
  if t==self.h:
   txt=" ".join(self.hbuf).strip()
   if txt:self.headings.append({"tag":t,"text":txt})
   self.h=None;self.hbuf=[]
 def handle_data(self,d):
  if self.skip:return
  x=d.strip()
  if not x:return
  if self.in_title:self.title+=x+" "
  if self.h:self.hbuf.append(x)
  if self.main_depth:self.main.append(x)
  elif self.body_depth:self.body.append(x)
def fetch(url):
 req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 CloudSandboxRouteAudit/1.0"})
 with urllib.request.urlopen(req,timeout=25) as r:
  data=r.read(8*1024*1024+1)
  if len(data)>8*1024*1024:raise RuntimeError("response too large")
  return r.status,data.decode("utf-8",errors="replace")
targets=[]
for obj in groups:
 g=obj["group"]; u=g.get("url")
 if u:targets.append({"kind":"group","category_slug":obj["category_slug"],"category_title":obj["category_title"],"group_title":g.get("title"),"slug":g.get("slug"),"url":"https://stroy-garant1.ru"+u})
 for svc in g.get("services",[]):
  if svc.get("url"):
   targets.append({"kind":"service","category_slug":obj["category_slug"],"category_title":obj["category_title"],"group_title":g.get("title"),"slug":svc.get("slug"),"title":svc.get("title"),"url":"https://stroy-garant1.ru"+svc["url"]})
rows=[]
for item in targets:
 r=dict(item)
 try:
  st,html=fetch(r["url"]);p=Parser();p.feed(html)
  tx=" ".join(p.main) or " ".join(p.body)
  hs=[x for x in p.headings if x["tag"]=="h2"]
  r.update({"http_status":st,"title_html":p.title.strip(),"robots":p.meta.get("robots"),"canonical":None,"h1":[x["text"] for x in p.headings if x["tag"]=="h1"],"h2_count":len(hs),"h2": [x["text"] for x in hs],"h3_count":sum(1 for x in p.headings if x["tag"]=="h3"),"word_count":len(re.findall(r"[\\wЁё-]+",tx)),"image_count":len(p.images),"images":p.images,"faq_count":p.details,"text_start":tx[:800]})
 except urllib.error.HTTPError as e:r.update({"http_status":e.code,"error":"HTTPError"})
 except Exception as e:r.update({"error":type(e).__name__+":"+str(e)[:200]})
 rows.append(r)
report={"status":"success","mode":"read_only_child_service_and_group_audit","registry_sha256":hashlib.sha256(raw).hexdigest(),"groups":sorted(groups_wanted),"target_count":len(targets),"rows":rows,"site_files_modified":[],"database_modified":False,"sitemap_modified":False}
(out/"landscaping-group-detail-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
lines=["# Read-only audit: four landscaping service groups","",f"- Registry SHA-256: {report['registry_sha256']}",f"- URLs checked: {len(targets)}",""]
for r in rows:
 lines += [f"## {r.get('kind')} — {r.get('title') or r.get('group_title')}",f"- URL: {r['url']}",f"- HTTP: {r.get('http_status')}",f"- Words: {r.get('word_count')}; H2: {r.get('h2_count')}; images: {r.get('image_count')}; FAQ: {r.get('faq_count')}",f"- Robots: {r.get('robots')}",f"- H2: {' | '.join(r.get('h2',[]))}",""]
(out/"landscaping-group-detail-audit-summary.md").write_text("\n".join(lines),encoding="utf-8")
print("GROUP_DETAIL_AUDIT=SUCCESS")
print(json.dumps({"registry_sha256":report["registry_sha256"],"target_count":len(targets),"rows":[{k:r.get(k) for k in ["kind","slug","title","group_title","url","http_status","word_count","h2_count","image_count","robots","error"]} for r in rows],"site_files_modified":[],"database_modified":False,"sitemap_modified":False},ensure_ascii=False,indent=2))
