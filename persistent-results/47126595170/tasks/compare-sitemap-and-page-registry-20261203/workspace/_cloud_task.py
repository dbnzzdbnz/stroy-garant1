import os,sys,re,json,xml.etree.ElementTree as ET
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
s=api.read_bytes('page-checklist.html').decode('utf-8-sig')
m=re.search(r'<script type="application/json" id="page-data">(.*?)</script>',s,re.S);p=json.loads(m.group(1))
root=ET.fromstring(api.read_bytes('sitemap.xml'));ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
locs={x.text.strip() for x in root.findall('.//s:loc',ns) if x.text}
registered={'https://stroy-garant1.ru'+x['url'] for x in p}
print(json.dumps({'registry_count':len(registered),'sitemap_count':len(locs),'sitemap_not_in_registry':sorted(locs-registered),'registry_not_in_sitemap':len(registered-locs)},ensure_ascii=False,indent=2))
print('TASK_FINISHED')