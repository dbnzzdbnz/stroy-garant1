from __future__ import annotations
import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
slugs=[
 "otmostka-iz-trotuarnoy-plitki",
 "otmostka-vokrug-lentochnogo-fundamenta",
 "otmostka-vokrug-plity-fundamenta",
 "otmostka-vokrug-svayno-vintovogo-fundamenta",
 "otmostka-vokrug-tsokolnogo-etazha",
 "parkovka-iz-bu-dorozhnykh-plit",
 "parkovka-pod-mashinu",
 "stoyanka-iz-shchebnya",
 "inzhenernyy-zamer",
]
api=SiteFilesApiClient.from_environment()
ping=api.ping()
caps=api.capabilities(refresh=True)
router=api.read_bytes("site-page-router.php")
registry_raw=api.read_bytes("service-pages.json")
source=router.decode("utf-8-sig")
registry=json.loads(registry_raw.decode("utf-8-sig"))
services={}
groups={}
categories={}
for cat in registry.get("categories",[]):
 categories[cat.get("slug")]=cat
 for group in cat.get("groups",[]):
  groups[group.get("slug")]=group
  for svc in group.get("services",[]):
   services[svc.get("slug")]=svc
marker_prefix="if (($service['slug'] ?? '') === '"
routes=[]
for slug in slugs:
 marker=marker_prefix+slug+"'"
 positions=[];pos=0
 while True:
  i=source.find(marker,pos)
  if i<0:break
  positions.append(i);pos=i+len(marker)
 entry=services.get(slug)
 start=positions[0] if positions else -1
 nxt=source.find(marker_prefix,start+len(marker)) if start>=0 else -1
 snippet=source[start:nxt if nxt>=0 else min(len(source),start+12000)] if start>=0 else ""
 if len(snippet)>12000:snippet=snippet[:12000]+"\n[SNIPPET_TRUNCATED]"
 routes.append({
  "slug":slug,
  "registry_title":entry.get("title") if isinstance(entry,dict) else None,
  "registry_url":entry.get("url") if isinstance(entry,dict) else None,
  "route_marker_count":len(positions),
  "line_number":source.count("\n",0,start)+1 if start>=0 else None,
  "route_snippet":snippet
 })
report={
 "status":"success",
 "mode":"read_only_existing_route_inspection",
 "site":"https://stroy-garant1.ru/",
 "repository":"dbnzzdbnz/stroy-garant1",
 "router_sha256":hashlib.sha256(router).hexdigest(),
 "router_bytes":len(router),
 "service_registry_sha256":hashlib.sha256(registry_raw).hexdigest(),
 "site_handler_reachable":isinstance(ping,dict),
 "handler_version":caps.get("handler_version") if isinstance(caps,dict) else None,
 "routes":routes,
 "site_files_modified":[],
 "database_modified":False,
 "sitemap_modified":False,
 "credentials_emitted":False
}
(out/"existing-route-inspection.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
lines=["# Existing route inspection","",f"- Router SHA-256: {report['router_sha256']}",f"- Router bytes: {report['router_bytes']}","- No website files, database or sitemap were changed.",""]
for r in routes:
 lines += [f"## {r['slug']}",f"- Registry: {r['registry_title']} — {r['registry_url']}",f"- Existing route markers: {r['route_marker_count']}",f"- PHP line: {r['line_number']}","", "PHP_SNIPPET_START",r["route_snippet"],"PHP_SNIPPET_END",""]
(out/"existing-route-inspection-summary.md").write_text("\n".join(lines),encoding="utf-8")
print("ROUTE_INSPECTION=SUCCESS")
print(json.dumps({"router_sha256":report["router_sha256"],"routes":[{k:v for k,v in x.items() if k!="route_snippet"} for x in routes],"site_files_modified":[],"database_modified":False,"sitemap_modified":False}))
