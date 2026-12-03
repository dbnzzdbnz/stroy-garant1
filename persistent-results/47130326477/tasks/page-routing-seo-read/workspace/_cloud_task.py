from __future__ import annotations
import json, os, sys, re
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True, exist_ok=True)
result = {"status":"started","read_only":True,"site_files_modified":False,"database_modified":False}
listing = api.list_dir("", limit=1000)
items = listing.get("items", [])
result["root_listing"] = {"keys": list(listing.keys()), "count":len(items), "sample":items[:15]}
paths=[]
for item in items:
    if isinstance(item,dict):
        p=item.get("path") or item.get("relative_path") or item.get("name")
        if isinstance(p,str): paths.append(p)
result["root_paths"] = paths[:200]
def read(path):
    raw=api.read_bytes(path)
    return raw.decode("utf-8-sig",errors="replace")
docs={}
for p in ["seo_standard_stroy_garant.md","page-checklist.html","page-template.php","service-pages.json","site-page-router.php"]:
    if p in paths or p in ["seo_standard_stroy_garant.md","page-checklist.html","page-template.php","service-pages.json","site-page-router.php"]:
        try: docs[p]=read(p)
        except Exception as e: docs[p]={"read_error":type(e).__name__+":"+str(e)}
standard=docs.get("seo_standard_stroy_garant.md","")
if isinstance(standard,str):
    lines=standard.splitlines()
    sections={}
    current=None
    for line in lines:
        if re.match(r"^##\s+",line):
            current=line
            sections[current]=[]
        elif current is not None:
            sections[current].append(line)
    selected={}
    for key,vals in sections.items():
        if re.match(r"##\s*(4\.|5\.|10\.)",key):
            selected[key]="\n".join(vals)
    result["seo_standard_sections"] = selected
    result["standard_headings"]=[k for k in sections.keys()]
# Locate page route data by slug or phrase.
service=docs.get("service-pages.json","")
if isinstance(service,str):
    hits=[]
    for n,line in enumerate(service.splitlines(),1):
        if "myagkaya-otmostka" in line.lower() or "мягкая отмостка" in line.lower() or "отмостка" in line.lower():
            hits.append({"line":n,"text":line[:1200]})
    result["service_registry_hits"]=hits[:100]
router=docs.get("site-page-router.php","")
if isinstance(router,str):
    result["router_excerpt"]=router[:16000]
template=docs.get("page-template.php","")
if isinstance(template,str):
    result["template_excerpt"]=template[:18000]
check=docs.get("page-checklist.html","")
if isinstance(check,str):
    result["checklist_excerpt"]=check[:18000]
result["documents_meta"]={k:({"read_error":v["read_error"]} if isinstance(v,dict) and "read_error" in v else {"bytes":len(v.encode("utf-8"))}) for k,v in docs.items()}
result["status"]="success"
(out/"page-routing-and-seo-standard.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in result.items() if k not in ["router_excerpt","template_excerpt","checklist_excerpt","seo_standard_sections"]},ensure_ascii=False,indent=2))
