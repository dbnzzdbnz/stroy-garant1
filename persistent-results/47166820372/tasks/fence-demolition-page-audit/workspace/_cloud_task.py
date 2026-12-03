from __future__ import annotations
import os,sys,json,re,urllib.request
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

BASE="https://stroy-garant1.ru"
SLUGS=[
 ("demontazh-derevyannogo-zabora","Демонтаж деревянного забора","/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-derevyannogo-zabora/"),
 ("demontazh-zhelezobetonnogo-zabora","Демонтаж железобетонного забора","/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zhelezobetonnogo-zabora/"),
 ("demontazh-zabora-iz-proflista","Демонтаж забора из профлиста","/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-proflista/"),
 ("demontazh-zabora-iz-setki-rabitsy","Демонтаж забора из сетки рабицы","/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-setki-rabitsy/"),
 ("demontazh-kirpichnogo-zabora","Демонтаж кирпичного забора","/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-kirpichnogo-zabora/"),
 ("demontazh-metallicheskogo-shtaketnika","Демонтаж металлического штакетника","/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-metallicheskogo-shtaketnika/")
]
class Parser(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True)
  self.in_main=0; self.skip=0; self.stack=[]; self.text=[]; self.headings=[]; self.current=None
  self.title_on=False; self.title=[]; self.meta={}; self.canonical=None; self.images=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=="title": self.title_on=True
  if tag=="meta":
   key=(a.get("name") or "").lower()
   if key:self.meta[key]=a.get("content","")
  if tag=="link" and "canonical" in (a.get("rel") or "").split():self.canonical=a.get("href")
  if tag=="main":self.in_main+=1
  if self.in_main and tag in ("nav","aside","header","footer"):self.skip+=1
  if self.in_main and self.skip==0 and tag in ("h1","h2","h3"):
   self.current=[tag,[]];self.stack.append(self.current)
  if self.in_main and self.skip==0 and tag=="img":
   self.images.append({"src":a.get("src"),"alt":a.get("alt"),"width":a.get("width"),"height":a.get("height")})
 def handle_endtag(self,tag):
  if tag=="title":self.title_on=False
  if self.in_main and tag in ("nav","aside","header","footer") and self.skip:self.skip-=1
  if self.in_main and tag=="main":self.in_main=max(0,self.in_main-1)
  if self.stack and self.stack[-1][0]==tag:
   x=self.stack.pop();self.headings.append({"level":x[0],"text":" ".join(x[1]).strip()})
 def handle_data(self,data):
  s=data.strip()
  if not s:return
  if self.title_on:self.title.append(s)
  if self.in_main and self.skip==0:
   self.text.append(s)
   for h in self.stack:h[1].append(s)
def get(url):
 req=urllib.request.Request(url,headers={"User-Agent":"CloudSandbox-PageAudit/1.0"})
 with urllib.request.urlopen(req,timeout=35) as res:
  raw=res.read(7*1024*1024+1)
  p=Parser();p.feed(raw[:7*1024*1024].decode("utf-8",errors="replace"))
  txt=" ".join(p.text)
  return {"http":res.status,"title":" ".join(p.title),"description":p.meta.get("description"),
   "robots":p.meta.get("robots"),"canonical":p.canonical,
   "h1":[h["text"] for h in p.headings if h["level"]=="h1"],
   "h2":[h["text"] for h in p.headings if h["level"]=="h2"],
   "h3":[h["text"] for h in p.headings if h["level"]=="h3"],
   "main_words":len(re.findall(r"\b[\wА-Яа-яЁё-]+\b",txt)),
   "placeholder":bool(re.search(r"Страница создана и подготовлена|раздел готовится|последующего наполнения|страница в разработке",txt,re.I)),
   "excerpt":txt[:1800],"images":p.images}
api=SiteFilesApiClient.from_environment()
registry=json.loads(api.read_bytes("service-pages.json").decode("utf-8-sig"))
router=api.read_bytes("site-page-router.php").decode("utf-8-sig",errors="replace")
services={}
for cat in registry.get("categories",[]):
 for group in cat.get("groups",[]):
  for svc in group.get("services",[]):services[svc.get("slug")]=svc
results=[]
for slug,title,path in SLUGS:
 item=services.get(slug,{})
 try: page=get(BASE+path)
 except Exception as exc: page={"error":type(exc).__name__+": "+str(exc)}
 page.update({"slug":slug,"registry_title":item.get("title"),"registry_url":item.get("url"),
  "dedicated_router_branch_count":router.count("=== '"+slug+"'")})
 results.append(page)
report={"status":"success","mode":"read_only","pages":results,"site_files_modified":False,"database_modified":False}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"fence-demolition-page-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
for p in results:
 print(p["slug"],"HTTP",p.get("http"),"WORDS",p.get("main_words"),"PLACEHOLDER",p.get("placeholder"),"H2",len(p.get("h2",[])),"ROUTE_BRANCH",p.get("dedicated_router_branch_count"))
print("FENCE_DEMOLITION_AUDIT=SUCCESS")
