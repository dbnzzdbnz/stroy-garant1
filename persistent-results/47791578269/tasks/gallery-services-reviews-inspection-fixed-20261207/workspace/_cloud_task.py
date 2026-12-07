from __future__ import annotations
import base64, json, os, re, sys, hashlib, io, html
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import datetime, timezone

ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/"sandbox"))
from site_handler import SiteFilesApiClient
BASE="https://stroy-garant1.ru/"
report={"started_utc":datetime.now(timezone.utc).isoformat(),"site":BASE,"database_accessed":False,"database_modified":False,"site_files_modified":False}
api=SiteFilesApiClient.from_environment()
caps=api.capabilities(refresh=True)
report["site_handler"]={"connected":True,"capabilities":caps}
paths=[".htaccess","index.php","site-header.php","site-footer.php","site-page-router.php","page-template.php","service-pages.json","css/internal-pages.css","css/service-pages.css","js/portfolio-gallery.js"]
source={}
for path in paths:
 try:
  st=api.stat(path); data=api.read_bytes(path)
  name=path.replace("/","__")+".txt"
  text=data.decode("utf-8-sig",errors="replace")
  (ART/name).write_text(text,encoding="utf-8")
  source[path]={"size":len(data),"sha256":hashlib.sha256(data).hexdigest(),"stat":st,"artifact":name}
  if path in ("index.php","site-page-router.php","service-pages.json"):
   source[path]["content"]=text
 except Exception as e:
  source[path]={"error_type":type(e).__name__,"detail":str(e)[:250]}
if "content" not in source.get("service-pages.json",{}): raise RuntimeError("Could not read service-pages.json.")
service_config=json.loads(source["service-pages.json"]["content"])
services=[]
for category in service_config.get("categories",[]):
 for group in category.get("groups",[]):
  for service in group.get("services",[]):
   services.append({"category":category.get("title"),"category_slug":category.get("slug"),"group":group.get("title"),"group_slug":group.get("slug"),**service})
report["service_count"]=len(services)
report["service_config_summary"]=[{"category":c["title"],"groups":[{"title":g["title"],"services":[{"title":s["title"],"url":s["url"]} for s in g.get("services",[])]} for g in c.get("groups",[])]} for c in service_config.get("categories",[])]
# Find all photo and review-avatar files using recursive inventory.
inventory=api.walk_all("assets",limit=500,max_depth=4,max_entries=5000,include_hidden=False)
gallery=sorted([x for x in inventory if (x.get("path","").startswith("assets/portfolio/") and x.get("path","").lower().endswith((".webp",".jpg",".jpeg",".png")))],key=lambda x:x["path"])
avatars=sorted([x for x in inventory if re.fullmatch(r"assets/review-avatar-[^/]+\.(?:png|webp|jpg|jpeg)",x.get("path",""),re.I)],key=lambda x:x["path"])
report["gallery_inventory"]=[{"path":x["path"],"size":x.get("size")} for x in gallery]
report["avatar_inventory"]=[{"path":x["path"],"size":x.get("size")} for x in avatars]
# Fetch page HTML via browser-compatible HTTP GET and save using correct path joins.
def get(url,timeout=25):
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36","Accept":"text/html,application/xhtml+xml,*/*","Accept-Encoding":"identity"})
 with urlopen(req,timeout=timeout) as r:
  data=r.read(8*1024*1024+1)[:8*1024*1024]
  charset=r.headers.get_content_charset() or "utf-8"
  return {"status":r.status,"final_url":r.geturl(),"html":data.decode(charset,errors="replace")}

class Parser(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True); self.links=[]; self.images=[]; self.headings=[]; self.ids=[]; self.cards=[]; self._a=None; self._h=None; self._card=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get("id"): self.ids.append(a["id"])
  cl=a.get("class","")
  if tag.lower()=="a" and a.get("href"): self._a={"href":a["href"],"text":[]}
  if tag.lower() in ("img","source") and any(k in a for k in ("src","data-src","srcset")):
   self.images.append({"tag":tag,"src":a.get("src"),"data_src":a.get("data-src"),"srcset":a.get("srcset"),"alt":a.get("alt"),"class":cl})
  if tag.lower() in ("h1","h2","h3","h4"): self._h={"tag":tag,"text":[]}
  if tag.lower()=="article" and ("review-card" in cl or "sg-review" in cl):
   self._card={"class":cl,"text":[],"html_start":str(a)[:400]}
 def handle_data(self,data):
  if self._a is not None:self._a["text"].append(data)
  if self._h is not None:self._h["text"].append(data)
  if self._card is not None:self._card["text"].append(data)
 def handle_endtag(self,tag):
  if tag.lower()=="a" and self._a is not None:
   self.links.append({"href":self._a["href"],"text":" ".join(" ".join(self._a["text"]).split())[:220]}); self._a=None
  if self._h is not None and tag.lower()==self._h["tag"]:
   self.headings.append({"tag":self._h["tag"],"text":" ".join(" ".join(self._h["text"]).split())[:300]}); self._h=None
  if tag.lower()=="article" and self._card is not None:
   self._card["text"]=" ".join(" ".join(self._card["text"]).split())
   self.cards.append(self._card); self._card=None

page_paths=["/","/raboty/","/uslugi/","/otzyvy/"]
pages={}
for path in page_paths:
 try:
  item=get(BASE.rstrip("/") + path)
  parser=Parser(); parser.feed(item["html"])
  safe=(path.strip("/").replace("/","_") or "home")+".html"
  (ART/safe).write_text(item["html"],encoding="utf-8")
  pages[path]={"status":item["status"],"final_url":item["final_url"],"headings":parser.headings,"links":parser.links,"images":parser.images,"ids":parser.ids,"review_cards":parser.cards,"html_artifact":safe,"text_excerpt":re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",item["html"]))[:30000]}
 except Exception as e:
  pages[path]={"error_type":type(e).__name__,"detail":str(e)[:350]}
report["pages"]=pages
# Retrieve candidate service pages whose page body can legitimately show one or two relevant project photos.
candidate_keywords=[
 "zemlyanye-raboty-vruchnuyu","podnyatie-zemelnogo-uchastka","otsypka-uchastka-gruntom","vyravnivanie-uchastka",
 "kopka-transhei","uborka-i-raschistka-uchastka","raskorchyovka-uchastka","ustroystvo-zaezda-na-uchastok",
 "stoyanka-iz-shchebnya","dorozhki-iz-shchebnya","shcheben-i-graviy","parkovka-pod-mashinu",
 "ukladka-dorozhnogo-bordyura","ukladka-bordyurnogo-kamnya","moshchenie-dorozhek-s-ustroystvom-peschanogo-osnovaniya",
 "ukladka-trotuarnoy-plitki","ukladka-dorozhek-na-dache","ukreplenie-otkosov"
]
selected=[s for s in services if any(k in s["url"] for k in candidate_keywords)]
report["selected_services"]=[{k:v for k,v in s.items() if k not in ("content",)} for s in selected]
candidate_pages={}
for s in selected:
 u=BASE.rstrip("/") + s["url"]
 try:
  x=get(u); p=Parser(); p.feed(x["html"])
  safe="service_"+s["slug"]+".html"
  (ART/safe).write_text(x["html"],encoding="utf-8")
  candidate_pages[s["url"]]={"status":x["status"],"title":s["title"],"headings":p.headings,"images":p.images,"text_excerpt":re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",x["html"]))[:9000],"html_artifact":safe}
 except Exception as e:
  candidate_pages[s["url"]]={"title":s["title"],"error_type":type(e).__name__,"detail":str(e)[:250]}
report["selected_service_pages"]=candidate_pages

# Extract review source, occurrences and text around each review card.
home_text=source["index.php"]["content"]
demo_hits=[]
for m in re.finditer(r"Демонстрационный пример\s*№\s*(\d+)",home_text,re.I):
 demo_hits.append({"number":int(m.group(1)),"offset":m.start(),"context":home_text[max(0,m.start()-350):m.start()+1100]})
report["homepage_demo_review_hits"]=demo_hits
router_text=source["site-page-router.php"]["content"]
router_review=[]
for m in re.finditer(r"Демонстрационный пример\s*№\s*(\d+)",router_text,re.I):
 router_review.append({"number":int(m.group(1)),"offset":m.start(),"context":router_text[max(0,m.start()-350):m.start()+1100]})
report["router_demo_review_hits"]=router_review[:60]
# Build contact sheets in Chrome using data URIs so no additional imaging package is required.
def make_sheet(files,output,title,cols=3,cellw=360,cellh=250):
 from playwright.sync_api import sync_playwright
 imgs=[]
 for item in files:
  raw=api.read_bytes(item["path"])
  ext=item["path"].rsplit(".",1)[-1].lower()
  mime={"jpg":"image/jpeg","jpeg":"image/jpeg","png":"image/png","webp":"image/webp"}.get(ext,"application/octet-stream")
  b64=base64.b64encode(raw).decode("ascii")
  imgs.append({"name":item["path"].split("/")[-1],"src":f"data:{mime};base64,{b64}"})
 rows=[]
 for im in imgs:
  rows.append('<article><img src="'+im["src"]+'" alt="'+html.escape(im["name"])+'"><div>'+html.escape(im["name"])+'</div></article>')
 doc='''<!doctype html><html lang="ru"><head><meta charset="utf-8"><style>
 *{box-sizing:border-box}body{margin:0;padding:24px;background:#eef0ec;color:#16261a;font:16px Arial,sans-serif}
 h1{font-size:24px;margin:0 0 22px}.grid{display:grid;grid-template-columns:repeat('''+str(cols)+''',minmax(0,1fr));gap:18px}
 article{padding:10px;background:white;border-radius:12px;box-shadow:0 2px 8px #0001;min-width:0}
 img{width:100%;height:'''+str(cellh-50)+'''px;object-fit:contain;display:block;background:#f8f8f6}
 div{padding:8px 2px 2px;font-weight:700;font-size:14px;overflow-wrap:anywhere}
 </style></head><body><h1>'''+html.escape(title)+'''</h1><div class="grid">'''+''.join(rows)+'''</div></body></html>'''
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel="chrome",headless=True)
  page=b.new_page(viewport={"width":cols*cellw+48,"height":1200},device_scale_factor=1)
  page.set_content(doc,wait_until="load",timeout=60000)
  page.evaluate("Promise.all(Array.from(document.images).map(i=>i.decode()))")
  page.screenshot(path=str(ART/output),full_page=True,animations="disabled")
  b.close()
 return {"path":output,"images":len(imgs)}
try:
 report["gallery_contact_sheet"]=make_sheet(gallery,"gallery-contact-sheet.jpg","Галерея фотографий /raboty/ — исходные 27 фото",cols=3,cellw=350,cellh=245)
except Exception as e:
 report["gallery_contact_sheet_error"]={"type":type(e).__name__,"detail":str(e)[:500]}
try:
 report["review_avatar_contact_sheet"]=make_sheet(avatars,"review-avatar-contact-sheet.jpg","Аватары демонстрационных отзывов — определить пол персонажа",cols=2,cellw=430,cellh=280)
except Exception as e:
 report["review_avatar_contact_sheet_error"]={"type":type(e).__name__,"detail":str(e)[:500]}
# Router structure hints to locate review markup and service page renderer.
report["router_functions"]=[m.group(1) for m in re.finditer(r"function\s+([A-Za-z0-9_]+)\s*\(",router_text)]
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
(ART/"inspection-report-fixed.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({
 "site_handler_connected":report["site_handler"]["connected"],
 "features":caps.get("features"),
 "service_count":len(services),
 "gallery_images":len(gallery),
 "avatars":len(avatars),
 "pages":{k:{"status":v.get("status"),"error":v.get("error_type"),"headings":v.get("headings"),"links_count":len(v.get("links",[])),"images_count":len(v.get("images",[])),"review_cards":v.get("review_cards"),"text":v.get("text_excerpt","")[:3500]} for k,v in pages.items()},
 "selected_services":report["selected_services"],
 "service_pages":{k:{"status":v.get("status"),"title":v.get("title"),"headings":v.get("headings"),"image_count":len(v.get("images",[])),"text":v.get("text_excerpt","")[:3000],"error":v.get("detail")} for k,v in candidate_pages.items()},
 "demo_review_count":len(demo_hits),
 "router_demo_review_count":len(router_review),
 "review_avatars":report.get("review_avatar_contact_sheet"),
 "gallery_sheet":report.get("gallery_contact_sheet"),
 "contact_sheet_errors":{"gallery":report.get("gallery_contact_sheet_error"),"avatars":report.get("review_avatar_contact_sheet_error")},
 "source_hashes":{k:v.get("sha256") for k,v in source.items()}
},ensure_ascii=False,indent=2))
print("FIXED_INSPECTION_COMPLETE")
