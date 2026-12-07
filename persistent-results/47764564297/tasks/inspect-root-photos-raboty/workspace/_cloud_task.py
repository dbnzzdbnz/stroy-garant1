from __future__ import annotations
import json, os, re, sys, hashlib, subprocess, importlib.util
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
caps=api.capabilities(refresh=True)
features=caps.get("features",{}) if isinstance(caps,dict) else {}
db={"configured":features.get("database") is True,"checked":False,"connected":None,"driver":None}
if db["configured"]:
    x=api.db_ping()
    db.update({"checked":True,"connected":x.get("connected") is True,"driver":x.get("driver")})
if not ping or (db["configured"] and not db["connected"]):
    raise RuntimeError("Read-only Site Handler preflight did not pass")

def sha(data): return hashlib.sha256(data).hexdigest()
root=api.list_dir("",limit=500)
folder=api.walk_all("1",limit=500,max_depth=8,max_entries=10000,include_hidden=False)
image_ext={".jpg",".jpeg",".png",".webp",".gif",".bmp",".tif",".tiff",".avif",".heic"}
images=[x for x in folder if str(x.get("path","")).lower().endswith(tuple(image_ext))]
root_images=[x for x in root.get("items",[]) if str(x.get("name","")).lower().endswith(tuple(image_ext))]
php=api.read_bytes("site-page-router.php").decode("utf-8-sig")
css=api.read_bytes("css/internal-pages.css").decode("utf-8-sig")
index=api.read_bytes("index.php").decode("utf-8-sig")
def context(src,term,radius=2400):
    i=src.find(term)
    return {"term":term,"found":i>=0,"offset":i,"context":src[max(0,i-radius):i+radius] if i>=0 else ""}
route_snips=[context(php,t) for t in ["if ($slug === 'o-kompanii')","$contentMap=[","$pageBodyHtml='<div class=\"sg-service-layout\"","sgp_placeholder_section($item"]]
gallery_css=[context(css,t,1000) for t in [".sg-demo-reviews",".sg-object-row",".sg-gallery",".sg-lightbox"]]
try:
    from PIL import Image, features as pil_features
    pil={"available":True,"version":getattr(__import__("PIL"),"__version__","unknown"),"webp":bool(pil_features.check("webp")),"avif":bool(pil_features.check("avif"))}
except Exception as exc:
    pil={"available":False,"error":type(exc).__name__}
magick=subprocess.run(["where.exe","magick"],capture_output=True,text=True).stdout.strip().splitlines() if os.name=="nt" else []
data={
 "status":"success",
 "preflight":{"handler_version":(handler.get("capabilities",{}).get("handler",{}) or {}).get("version"),"site_files_api_reachable":bool(ping),"database":db,"features":sorted(k for k,v in features.items() if v is True),"credentials_emitted":False,"database_modified":False,"site_files_modified":False},
 "root":{"items":root.get("items",[]),"image_files":root_images},
 "folder_1":{"item_count":len(folder),"items":folder,"images":images,"non_images":[x for x in folder if str(x.get("path","")).lower().endswith(tuple(image_ext)) is False][:100]},
 "files":{"site-page-router.php":{"bytes":len(php.encode()),"sha256":sha(php.encode())},"css/internal-pages.css":{"bytes":len(css.encode()),"sha256":sha(css.encode())},"index.php":{"bytes":len(index.encode()),"sha256":sha(index.encode())}},
 "router_snippets":route_snips,
 "css_snippets":gallery_css,
 "image_tooling":{"pillow":pil,"imagemagick_paths":magick},
 "browser":{}
}
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,channel="chrome")
    for mode,viewport in [("desktop",{"width":1440,"height":1200}),("mobile",{"width":390,"height":844})]:
        page=browser.new_page(viewport=viewport)
        response=page.goto("https://stroy-garant1.ru/raboty/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(800)
        data["browser"][mode]={"http":response.status if response else None,"title":page.title(),"h1":page.locator("h1").all_text_contents(),"body_text":page.locator("body").inner_text()[:3500],"placeholder_count":page.get_by_text("Раздел подготовлен к наполнению.",exact=True).count(),"horizontal_overflow":page.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth")}
        page.close()
    browser.close()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"work-gallery-inspection.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
print("GALLERY_INSPECTION=SUCCESS")
print(json.dumps({"preflight":data["preflight"],"root_item_names":[x.get("name") for x in data["root"]["items"]],"root_images":data["root_images"],"folder_1_item_count":len(folder),"folder_1_images":images,"folder_1_items":folder,"files":data["files"],"browser":{k:{kk:vv for kk,vv in v.items() if kk!="body_text"} for k,v in data["browser"].items()},"image_tooling":pil},ensure_ascii=False,indent=2))
