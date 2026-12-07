from __future__ import annotations
import base64, json, os, re, sys, hashlib
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from datetime import datetime, timezone

ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/"sandbox"))
from site_handler import SiteFilesApiClient

BASE="https://stroy-garant1.ru/"
report={"started_utc":datetime.now(timezone.utc).isoformat(),"site":BASE,"database_accessed":False,"database_modified":False,"site_files_modified":False}
api=SiteFilesApiClient.from_environment()
caps=api.capabilities(refresh=True)
report["site_handler"]={"connected":True,"capabilities":caps}
inventory=api.walk_all("",limit=500,max_depth=5,max_entries=30000,include_hidden=False)
relevant=[]
for item in inventory:
 path=item.get("path") or item.get("name") or ""
 low=path.lower()
 if any(k in low for k in ("uslugi","otzyv","raboty","portfolio","review","service")) or low.endswith(("site-page-router.php","page-template.php","index.php","header.php","footer.php","internal-pages.css")):
  relevant.append(item)
report["inventory"]={"entry_count":len(inventory),"relevant_entries":relevant[:2000]}
# Inspect relevant PHP/page source text via File API.
source_paths=[]
for item in inventory:
 path=item.get("path","")
 low=path.lower()
 if low.endswith((".php",".html",".json",".css")) and (
    low in ("index.php","site-header.php","site-footer.php","site-page-router.php","page-template.php","css/internal-pages.css")
    or "otzyv" in low or "uslug" in low or "service" in low or "review" in low or "raboty" in low
 ):
  source_paths.append(path)
# Ensure standard known files included when they exist.
for p in (".htaccess","index.php","site-header.php","site-footer.php","site-page-router.php","page-template.php","css/internal-pages.css"):
 if p not in source_paths:
  try: api.stat(p); source_paths.append(p)
  except Exception: pass
report["source_files"]={}
for path in sorted(set(source_paths)):
 try:
  st=api.stat(path)
  size=st.get("size") or st.get("size_bytes") or 0
  raw=api.read_bytes(path)
  text=raw.decode("utf-8-sig",errors="replace")
  name=path.replace("/","__")+".txt"
  (ART/name).write_text(text,encoding="utf-8")
  # targeted hits to avoid sending very large router source in report
  terms=["демонстрационный пример","Демонстрационный пример","demo","reviews","otzyvy","услуг","services","portfolio","raboty","showcase"]
  hits={}
  for term in terms:
   vals=[m.start() for m in re.finditer(re.escape(term),text,re.IGNORECASE)]
   if vals: hits[term]={"count":len(vals),"first_offsets":vals[:15]}
  report["source_files"][path]={"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"stat":st,"text_artifact":name,"hits":hits}
 except Exception as e:
  report["source_files"][path]={"error_type":type(e).__name__,"detail":str(e)[:250]}

class Parser(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True); self.links=[]; self.images=[]; self.headings=[]; self.sections=[]; self.ids=[]; self._a=None; self._h=None; self._tag_stack=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get("id"): self.ids.append(a["id"])
  if tag.lower()=="a" and a.get("href"): self._a={"href":a["href"],"text":[]}
  if tag.lower() in ("img","source") and (a.get("src") or a.get("data-src") or a.get("srcset")):
   self.images.append({"tag":tag,"src":a.get("src"),"data_src":a.get("data-src"),"srcset":a.get("srcset"),"alt":a.get("alt"),"class":a.get("class"),"loading":a.get("loading")})
  if tag.lower() in ("h1","h2","h3","h4"): self._h={"tag":tag,"text":[]}
  if tag.lower() in ("article","section") and (a.get("class") or a.get("id")):
   self.sections.append({"tag":tag,"id":a.get("id"),"class":a.get("class")})
 def handle_data(self,data):
  if self._a is not None:self._a["text"].append(data)
  if self._h is not None:self._h["text"].append(data)
 def handle_endtag(self,tag):
  if tag.lower()=="a" and self._a is not None:
   self.links.append({"href":self._a["href"],"text":" ".join(" ".join(self._a["text"]).split())[:220]}); self._a=None
  if self._h is not None and tag.lower()==self._h["tag"]:
   self.headings.append({"tag":self._h["tag"],"text":" ".join(" ".join(self._h["text"]).split())[:300]}); self._h=None

def get(url):
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; StroyGarantAudit/1.0)","Accept":"text/html,*/*"})
 with urlopen(req,timeout=25) as r:
  data=r.read(8*1024*1024+1)[:8*1024*1024]
  charset=r.headers.get_content_charset() or "utf-8"
  return {"status":r.status,"final_url":r.geturl(),"html":data.decode(charset,errors="replace")}
targets=["/","/raboty/","/uslugi/","/otzyvy/"]
pages={}
for path in targets:
 try:
  x=get(urljoin(BASE,path))
  p=Parser(); p.feed(x["html"])
  (ART/(path.strip("/").replace("/","_") or "home")+".html").write_text(x["html"],encoding="utf-8")
  pages[path]={"status":x["status"],"final_url":x["final_url"],"title":re.search(r"<title[^>]*>(.*?)</title>",x["html"],re.I|re.S).group(1).strip() if re.search(r"<title[^>]*>(.*?)</title>",x["html"],re.I|re.S) else None,"headings":p.headings,"links":p.links,"images":p.images,"sections":p.sections,"ids":p.ids,"text_excerpt":re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",x["html"]))[:18000]}
 except Exception as e:
  pages[path]={"error_type":type(e).__name__,"detail":str(e)[:300]}
report["pages"]=pages
service_urls=[]
for link in pages.get("/uslugi/",{}).get("links",[]):
 href=link["href"]
 if href.startswith("/uslugi/") and href.rstrip("/")!="/uslugi": service_urls.append(href.split("?")[0])
service_urls=sorted(set(service_urls))
report["service_urls"]=service_urls
service_pages={}
for path in service_urls:
 try:
  x=get(urljoin(BASE,path)); p=Parser(); p.feed(x["html"])
  (ART/("service_"+re.sub(r"[^a-zA-Z0-9_-]","_",path.strip("/"))+".html")).write_text(x["html"],encoding="utf-8")
  service_pages[path]={"status":x["status"],"final_url":x["final_url"],"headings":p.headings,"links":p.links[:150],"images":p.images,"sections":p.sections,"ids":p.ids,"text_excerpt":re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",x["html"]))[:10000]}
 except Exception as e: service_pages[path]={"error_type":type(e).__name__,"detail":str(e)[:300]}
report["service_pages"]=service_pages
# collect current portfolio inventory, including full 27 originals if present
portfolio=[]
for item in inventory:
 path=item.get("path","")
 if path.startswith("assets/portfolio/") and path.lower().endswith((".webp",".jpg",".jpeg",".png")):
  portfolio.append({"path":path,"size":item.get("size")})
report["gallery_inventory"]={"files":sorted(portfolio,key=lambda x:x["path"]),"count":len(portfolio)}
# Download a contact sheet from the actual gallery images to visually map image content to services.
try:
 from PIL import Image,ImageOps,ImageDraw,ImageFont
 import io, math
 image_rows=[]
 for item in sorted(portfolio,key=lambda x:x["path"]):
  raw=api.read_bytes(item["path"])
  im=Image.open(io.BytesIO(raw)).convert("RGB")
  im.thumbnail((300,190))
  image_rows.append((item["path"],im))
 cols=3; cell_w=340; cell_h=230
 rows=math.ceil(len(image_rows)/cols)
 sheet=Image.new("RGB",(cols*cell_w,rows*cell_h),(245,245,245))
 draw=ImageDraw.Draw(sheet)
 try: font=ImageFont.truetype("arial.ttf",16)
 except Exception: font=ImageFont.load_default()
 for i,(name,im) in enumerate(image_rows):
  x=(i%cols)*cell_w+20; y=(i//cols)*cell_h+10
  sheet.paste(im,(x,y))
  draw.text((x,y+195),name,fill=(10,10,10),font=font)
 sheet.save(ART/"gallery-contact-sheet.jpg",quality=88)
 report["contact_sheet"]={"path":"gallery-contact-sheet.jpg","images":len(image_rows)}
except Exception as e:
 report["contact_sheet_error"]={"type":type(e).__name__,"message":str(e)[:500]}
(ART/"inspection-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({
 "site_handler_connected":report["site_handler"]["connected"],
 "features":report["site_handler"]["capabilities"].get("features"),
 "inventory_count":len(inventory),
 "relevant_files":list(report["source_files"]),
 "pages":{k:{"status":v.get("status"),"headings":v.get("headings"),"links_count":len(v.get("links",[])),"images_count":len(v.get("images",[])),"text_excerpt":v.get("text_excerpt","")[:5000]} for k,v in pages.items()},
 "service_urls":service_urls,
 "service_pages":{k:{"status":v.get("status"),"headings":v.get("headings"),"images":v.get("images"),"text_excerpt":v.get("text_excerpt","")[:4000]} for k,v in service_pages.items()},
 "gallery_files":report["gallery_inventory"],
 "contact_sheet":report.get("contact_sheet"),
 "source_review_hits":{k:v.get("hits") for k,v in report["source_files"].items() if v.get("hits")}
},ensure_ascii=False,indent=2))
print("INSPECTION_COMPLETE")
