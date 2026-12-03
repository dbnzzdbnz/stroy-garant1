import os,sys,re,hashlib,urllib.request,xml.etree.ElementTree as ET,json
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes('page-checklist.html')
s=raw.decode('utf-8-sig',errors='replace')
req=urllib.request.Request('https://stroy-garant1.ru/page-checklist.html',headers={'User-Agent':'Mozilla/5.0'})
with urllib.request.urlopen(req,timeout=25) as r:
 body=r.read(); status=r.status; final=r.geturl()
sm=api.read_bytes('sitemap.xml')
root=ET.fromstring(sm)
ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
locs=[e.text.strip() for e in root.findall('.//s:loc',ns) if e.text]
m=re.search(r'<title[^>]*>(.*?)</title>',body.decode('utf-8','replace'),re.I|re.S)
print(json.dumps({'file_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'http_status':status,'final_url':final,'title':re.sub(r'\\s+',' ',m.group(1)).strip() if m else None,'page_data_count':len(json.loads(re.search(r'<script type="application/json" id="page-data">(.*?)</script>',s,re.S).group(1))),'sitemap_count':len(locs),'sitemap_sample':locs[:5],'interactive_controls':all(x in s for x in ['localStorage','id="filter"','id="search"','id="bar"'])},ensure_ascii=False,indent=2))
print('TASK_FINISHED')