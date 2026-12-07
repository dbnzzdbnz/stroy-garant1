from __future__ import annotations
import json, os, sys, subprocess, hashlib
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities();ping=api.ping();caps=api.capabilities(refresh=True)
features=caps.get("features",{}) if isinstance(caps,dict) else {}
db={"configured":features.get("database") is True,"checked":False,"connected":None,"driver":None}
if db["configured"]:
 x=api.db_ping();db.update({"checked":True,"connected":x.get("connected") is True,"driver":x.get("driver")})
if not ping or(db["configured"] and not db["connected"]):raise RuntimeError("Preflight failed")
exts=(".jpg",".jpeg",".png",".webp",".gif",".bmp",".tif",".tiff",".avif",".heic")
root=api.list_dir("",limit=500)
files={}
for directory in ["1","2"]:
 items=api.walk_all(directory,limit=500,max_depth=8,max_entries=20000,include_hidden=False)
 files[directory]=[x for x in items if str(x.get("path","")).lower().endswith(exts)]
root_images=[x for x in root.get("items",[]) if str(x.get("name","")).lower().endswith(exts)]
# Check format and dimensions with the runner's installed ImageMagick, without changing site files.
magick=Path(r"C:\Program Files\ImageMagick-7.1.2-Q16-HDRI\magick.exe")
dims={}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);work=art/"image-samples";work.mkdir(parents=True,exist_ok=True)
for path in ["1/Благоустройство.jpg","2/__dummy__"]:
 try:
  if api.exists(path):
   b=api.read_bytes(path);local=work/(Path(path).name)
   local.write_bytes(b)
   if magick.exists():
    q=subprocess.run([str(magick),"identify","-format","%m %wx%h %[channels] %b",str(local)],capture_output=True,text=True,timeout=30)
    dims[path]={"identify":q.stdout.strip(),"stderr":q.stderr[-500:],"bytes":len(b)}
 except Exception as e:dims[path]={"error":str(e)}
out={"status":"success","preflight":{"handler_version":(handler.get("capabilities",{}).get("handler",{}) or {}).get("version"),"api_reachable":bool(ping),"database":db,"credentials_emitted":False,"database_modified":False,"site_files_modified":False},"root_images":root_images,"folders":files,"image_dimensions_sample":dims,"magick_exists":magick.exists()}
(art/"root-photo-folder-comparison.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print("ROOT_PHOTO_COMPARISON=SUCCESS")
print(json.dumps(out,ensure_ascii=False,indent=2))
