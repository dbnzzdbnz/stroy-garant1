import os,sys,json,re
from pathlib import Path
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
items=api.walk_all('',max_depth=12,max_entries=100000,include_hidden=False)
def pth(x): return str(x.get('path','') if isinstance(x,dict) else x).lstrip('/')
paths=[pth(x) for x in items]
wanted=[p for p in paths if any(k in p.lower() for k in ('service-pages.json','site-page-router.php','sitemap.xml','robots.txt','page-template.php'))]
data={}
for p in wanted:
 try:
  raw=api.read_bytes(p); data[p]=raw.decode('utf-8-sig',errors='replace')
 except Exception as e: data[p]='READ_ERROR: '+str(e)
out=Path(os.environ['CLOUD_TASK_ARTIFACTS']);out.mkdir(parents=True,exist_ok=True)
(out/'inventory-source-files.json').write_text(json.dumps({'total_entries':len(items),'wanted_paths':wanted,'source_contents':data},ensure_ascii=False,indent=2),encoding='utf-8')
print('TOTAL_ENTRIES',len(items))
print('WANTED_PATHS',json.dumps(wanted,ensure_ascii=False))
for p,s in data.items():
 print('\\n===== FILE:',p,'=====\\n')
 print(s[:30000])
print('TASK_FINISHED')