from __future__ import annotations
import json, os
from pathlib import Path
import sys
sys.path.insert(0, os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
items = api.walk_all('', max_depth=12, max_entries=100000, include_hidden=False)
def pick(x):
    if not isinstance(x, dict): return x
    return {k:x.get(k) for k in ('path','name','type','kind','size','is_dir','mime_type') if k in x}
files = [pick(x) for x in items]
matches = [x for x in files if any(w in str(x.get('path','')).lower() for w in ('check','чек','страниц','page','создан'))]
docs = [x for x in files if str(x.get('path','')).lower().endswith(('.md','.txt','.doc','.docx','.pdf','.xlsx'))]
result = {'status':'success','total_entries':len(items),'matches':matches[:300],'documentation_files':docs[:500]}
out = Path(os.environ['CLOUD_TASK_ARTIFACTS']); out.mkdir(parents=True,exist_ok=True)
(out/'site-file-search.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))