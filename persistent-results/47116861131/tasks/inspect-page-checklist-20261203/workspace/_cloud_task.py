from __future__ import annotations
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
paths=['seo_standard_stroy_garant.md','README.md','page-template.php']
out={}
patterns=[r'чек.?лист',r'создани[ея].{0,80}страниц',r'новой страниц',r'страниц.{0,80}создан',r'перед публикац',r'публикац']
for p in paths:
    try:
        raw=api.read_bytes(p)
        txt=raw.decode('utf-8-sig',errors='replace')
        lines=txt.splitlines()
        hits=[]
        for i,line in enumerate(lines):
            if any(re.search(pat,line,re.I) for pat in patterns):
                lo=max(0,i-3); hi=min(len(lines),i+5)
                hits.append({'line':i+1,'context':'\n'.join(f'{j+1}: {lines[j]}' for j in range(lo,hi))})
        out[p]={'bytes':len(raw),'lines':len(lines),'hits':hits[:150]}
    except Exception as e: out[p]={'error':type(e).__name__+': '+str(e)}
dest=Path(os.environ['CLOUD_TASK_ARTIFACTS']); dest.mkdir(parents=True,exist_ok=True)
(dest/'checklist-content-search.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))