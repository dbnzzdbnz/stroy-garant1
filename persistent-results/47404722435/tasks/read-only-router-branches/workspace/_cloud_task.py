import os,sys,json
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
api=SiteFilesApiClient.from_environment()
src=api.read_bytes("site-page-router.php").decode("utf-8-sig")
lines=src.splitlines()
result={"status":"success","read_only":True,"router_excerpt":"\n".join(f"{i+1}: {lines[i]}" for i in range(510,min(755,len(lines))))}
(out/"router-category-group-flow.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"status":"success","lines":len(lines)},ensure_ascii=False))
