from __future__ import annotations
import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True,exist_ok=True)
result={"mode":"read_only_preflight","site_files_modified":False,"database_modified":False,"sitemap_modified":False}
api=SiteFilesApiClient.from_environment()
result["ping"]=api.ping()
caps=api.capabilities(refresh=True)
features=caps.get("features",{}) if isinstance(caps,dict) else {}
result["handler_capabilities"]={
 "handler_version":caps.get("handler_version") if isinstance(caps,dict) else None,
 "resumable_upload":features.get("resumable_upload") is True,
 "sha256":features.get("sha256") is True,
 "features":sorted(k for k,v in features.items() if v is True) if isinstance(features,dict) else []
}
checks={}
for path in ("site-page-router.php","service-pages.json"):
 raw=api.read_bytes(path)
 checks[path]={
  "read_ok":True,
  "bytes":len(raw),
  "sha256":hashlib.sha256(raw).hexdigest(),
  "utf8_ok":True
 }
 if path.endswith(".json"):
  json.loads(raw.decode("utf-8-sig"))
  checks[path]["json_valid"]=True
 else:
  checks[path]["php_open_tag"]=raw.lstrip().startswith(b"<?php")
result["file_reads"]=checks
if not result["handler_capabilities"]["resumable_upload"] or not result["handler_capabilities"]["sha256"]:
 raise RuntimeError("The handler is reachable but lacks required upload/hash features.")
if not checks["site-page-router.php"]["php_open_tag"]:
 raise RuntimeError("Router read did not return valid PHP content.")
(OUT/"site-handler-files-preflight.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
