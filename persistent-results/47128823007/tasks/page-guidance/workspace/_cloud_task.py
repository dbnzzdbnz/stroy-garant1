from pathlib import Path
import os,sys,json,re
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
cap=api.capabilities(refresh=True)
root=api.walk_all('',limit=500,max_depth=8,max_entries=50000,include_hidden=False)
files=[]
for item in root:
 p=item.get('path') or item.get('name') or ''
 typ=item.get('type') or item.get('kind')
 if isinstance(p,str) and (typ in ('file','regular') or item.get('is_file') is True): files.append(p)
pat=re.compile(r'(seo|page|страниц|инструкц|шаблон|content|создан)',re.I)
candidates=[p for p in files if pat.search(Path(p).name) and Path(p).suffix.lower() in ('.md','.txt','.html','.htm','.json','.php')]
read=[]
for p in candidates[:80]:
 try:
  raw=api.read_bytes(p); content=raw.decode('utf-8-sig',errors='replace')
  if len(content)>150000: content=content[:150000]+'\n[TRUNCATED]'
  read.append({'path':p,'bytes':len(raw),'content':content})
 except Exception as e: read.append({'path':p,'error':type(e).__name__})
out={'status':'success','features':cap.get('features',{}) if isinstance(cap,dict) else {},'inventory_count':len(root),'file_count':len(files),'candidate_count':len(candidates),'candidates':candidates,'documents':read}
Path(os.environ['CLOUD_TASK_ARTIFACTS'],'page-guidance-search.json').write_text(json.dumps(out,ensure_ascii=True,indent=2),encoding='utf-8')
print(json.dumps({'status':'success','inventory_count':len(root),'file_count':len(files),'candidate_count':len(candidates),'candidates':candidates},ensure_ascii=True))
