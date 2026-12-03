from __future__ import annotations
import json, os, sys, re
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
standard=api.read_bytes("seo_standard_stroy_garant.md").decode("utf-8-sig",errors="replace")
lines=standard.splitlines()
sections={}
for i,line in enumerate(lines):
    m=re.match(r"^##\s+(8|9|11)\.",line)
    if m:
        start=i; end=next((j for j in range(i+1,len(lines)) if re.match(r"^##\s+",lines[j])),len(lines))
        sections[m.group(1)]="\n".join(lines[start:end])
registry=json.loads(api.read_bytes("service-pages.json").decode("utf-8-sig"))
groups=[]
def scan(node, ancestors=None):
    ancestors=ancestors or []
    if isinstance(node,dict):
        if node.get("title")=="Отмостка вокруг дома" and isinstance(node.get("services"),list):
            groups.append({"ancestors":ancestors,"group":node})
        for k,v in node.items():
            if isinstance(v,(dict,list)): scan(v,ancestors+[{"key":k,"title":node.get("title")}])
    elif isinstance(node,list):
        for v in node: scan(v,ancestors)
scan(registry)
res={"status":"success","read_only":True,"site_files_modified":False,"database_modified":False,"standard_sections":sections,"otmostka_groups":groups}
(out/"page-source-and-link-map.json").write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"status":res["status"],"section_lengths":{k:len(v) for k,v in sections.items()},"group_count":len(groups),"sibling_pages":[{"title":s.get("title"),"slug":s.get("slug"),"url":s.get("url")} for g in groups for s in g["group"].get("services",[])]},ensure_ascii=False,indent=2))
