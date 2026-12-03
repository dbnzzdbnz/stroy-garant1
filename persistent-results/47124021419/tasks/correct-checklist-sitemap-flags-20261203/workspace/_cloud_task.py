import os,sys,re,json,hashlib,xml.etree.ElementTree as ET,urllib.request
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
target='page-checklist.html'
backup='cloud-agent/backups/page-checklist-before-sitemap-fix-20261203.html'
raw=api.read_bytes(target); text=raw.decode('utf-8-sig')
if api.exists(backup): raise RuntimeError('Backup path already exists; stop without overwriting')
api.copy(target,backup,create_parents=True)
sm=ET.fromstring(api.read_bytes('sitemap.xml'))
ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
locs={e.text.strip() for e in sm.findall('.//s:loc',ns) if e.text}
m=re.search(r'(<script type="application/json" id="page-data">)(.*?)(</script>)',text,re.S)
if not m: raise RuntimeError('Cannot locate embedded page data')
pages=json.loads(m.group(2))
for p in pages: p['in_sitemap']=('https://stroy-garant1.ru'+p['url']) in locs
data=json.dumps(pages,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
updated=text[:m.start(2)]+data+text[m.end(2):]
content=updated.encode('utf-8')
wr=api.write_bytes(target,content,create_parents=True)
rb=api.read_bytes(target)
sha=hashlib.sha256(rb).hexdigest()
if sha!=hashlib.sha256(content).hexdigest(): raise RuntimeError('Read-back SHA mismatch')
req=urllib.request.Request('https://stroy-garant1.ru/page-checklist.html',headers={'User-Agent':'Mozilla/5.0'})
with urllib.request.urlopen(req,timeout=25) as r: status=r.status; body=r.read()
check=re.search(r'<script type="application/json" id="page-data">(.*?)</script>',body.decode('utf-8','replace'),re.S)
final_pages=json.loads(check.group(1))
print(json.dumps({'updated':target,'backup':backup,'backup_exists':api.exists(backup),'write':wr,'bytes':len(rb),'sha256':sha,'http_status':status,'pages':len(final_pages),'in_sitemap':sum(1 for p in final_pages if p['in_sitemap']),'not_in_sitemap':sum(1 for p in final_pages if not p['in_sitemap'])},ensure_ascii=False,indent=2))
print('TASK_FINISHED')