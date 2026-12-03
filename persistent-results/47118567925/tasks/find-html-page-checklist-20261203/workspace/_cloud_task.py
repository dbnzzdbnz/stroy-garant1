from __future__ import annotations
import json, os
from pathlib import Path
import sys
sys.path.insert(0, os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
items=api.walk_all('',max_depth=12,max_entries=100000,include_hidden=False)
def pathof(x):
 return str(x.get('path','') if isinstance(x,dict) else x)
html=[x for x in items if pathof(x).lower().endswith(('.html','.htm'))]
# Rank likely page-production/checklist documents by filename.
ranked=[]
for x in html:
 p=pathof(x); low=p.lower()
 score=sum(w in low for w in ('check','чек','страниц','page','создан','тз','technical','seo','standard','шаблон'))
 if score: ranked.append({'path':p,'metadata':x if isinstance(x,dict) else None,'score':score})
ranked.sort(key=lambda z:(-z['score'],z['path']))
result={'total_entries':len(items),'html_files_count':len(html),'likely_html_checklists':ranked[:200],'html_paths':[pathof(x) for x in html[:1000]]}
out=Path(os.environ['CLOUD_TASK_ARTIFACTS']); out.mkdir(parents=True,exist_ok=True)
(out/'html-checklist-search.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
print('TASK_FINISHED')