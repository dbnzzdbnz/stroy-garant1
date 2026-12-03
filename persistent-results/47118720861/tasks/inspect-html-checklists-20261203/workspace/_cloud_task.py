import os,sys,json,re
from pathlib import Path
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
paths=['company-information.html','index.html','personal-data-consent.html','privacy-policy.html','service-terms.html','styleguide.html']
terms=['чек-лист','чеклист','техническое задание','создание страницы','созданию страницы','page checklist','technical specification','seo','структура страницы']
results=[]
for p in paths:
 try:
  raw=api.read_bytes(p); s=raw.decode('utf-8-sig',errors='replace')
  hits=[]
  low=s.lower()
  for t in terms:
   start=0
   while True:
    i=low.find(t.lower(),start)
    if i<0: break
    hits.append({'term':t,'snippet':re.sub(r'\\s+',' ',s[max(0,i-250):i+500])})
    start=i+len(t)
  results.append({'path':p,'bytes':len(raw),'title':(re.search(r'<title[^>]*>(.*?)</title>',s,re.I|re.S).group(1).strip() if re.search(r'<title[^>]*>(.*?)</title>',s,re.I|re.S) else ''),'hits':hits[:30]})
 except Exception as e: results.append({'path':p,'error':str(e)})
out=Path(os.environ['CLOUD_TASK_ARTIFACTS']);out.mkdir(parents=True,exist_ok=True)
(out/'html-content-inspection.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=False,indent=2));print('TASK_FINISHED')