import os, json, re, hashlib
from pathlib import Path
sys_path = os.environ.get("CLOUD_SANDBOX_HELPERS")
import sys
sys.path.insert(0, sys_path)
from site_handler import SiteFilesApiClient
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
api = SiteFilesApiClient.from_environment()
result = {"status":"running","read_only":True}
ping = api.ping()
caps = api.capabilities(refresh=True)
result["ping"] = isinstance(ping, dict)
result["handler_version"] = caps.get("handler_version") if isinstance(caps,dict) else None
router = api.read_bytes("site-page-router.php")
registry_raw = api.read_bytes("service-pages.json")
source = router.decode("utf-8-sig")
registry = json.loads(registry_raw.decode("utf-8-sig"))
result["router_sha256"] = hashlib.sha256(router).hexdigest()
result["router_bytes"] = len(router)
result["registry_sha256"] = hashlib.sha256(registry_raw).hexdigest()
result["registry_top_keys"] = list(registry.keys()) if isinstance(registry,dict) else type(registry).__name__
result["registry_category_count"] = len(registry.get("categories",[]))
result["registry_categories"] = []
for c in registry.get("categories",[]):
    cinfo={"slug":c.get("slug"),"title":c.get("title"),"url":c.get("url"),
           "keys":list(c.keys()),"groups":[]}
    for g in c.get("groups",[]):
        cinfo["groups"].append({"slug":g.get("slug"),"title":g.get("title"),
                                "url":g.get("url"),"keys":list(g.keys()),
                                "service_count":len(g.get("services",[]))})
    result["registry_categories"].append(cinfo)
patterns = [
 ("service_slug",r"(?m)^[ \t]*if\s*\(\(\$service\['slug'\]\s*\?\?\s*''\)\s*===\s*'[^']+'\)\s*\{"),
 ("category_slug",r"(?m)^[ \t]*if\s*\(\(\$category\['slug'\]\s*\?\?\s*''\)\s*===\s*'[^']+'\)\s*\{"),
 ("group_slug",r"(?m)^[ \t]*if\s*\(\(\$group\['slug'\]\s*\?\?\s*''\)\s*===\s*'[^']+'\)\s*\{"),
 ("page_slug",r"(?m)^[ \t]*if\s*\(\(\$page\['slug'\]\s*\?\?\s*''\)\s*===\s*'[^']+'\)\s*\{"),
 ("categories_loop",r"foreach\s*\(\s*\$categories"),
 ("groups_loop",r"foreach\s*\(\s*\$groups"),
]
counts={}
matches={}
for name,pat in patterns:
    found=list(re.finditer(pat,source))
    counts[name]=len(found)
    matches[name]=[source[max(0,m.start()-250):min(len(source),m.start()+700)] for m in found[:5]]
result["route_pattern_counts"]=counts
result["route_examples"]=matches
needles=["$category['slug']","$group['slug']","$service['slug']","$pageCanonicalUrl","service-pages.json","$category =","$group ="]
result["anchor_lines"]={}
for needle in needles:
    result["anchor_lines"][needle]=[{"line":i+1,"text":line.strip()} for i,line in enumerate(source.splitlines()) if needle in line][:35]
(out/"hub-router-diagnostic.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
result["status"]="success"
(out/"hub-router-diagnostic.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"status":"success","router_bytes":len(router),"registry_categories":len(registry.get("categories",[])),"patterns":counts},ensure_ascii=False))
