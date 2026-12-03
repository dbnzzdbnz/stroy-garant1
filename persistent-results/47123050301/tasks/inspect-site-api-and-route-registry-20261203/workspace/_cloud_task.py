import os,sys,json,inspect,re,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
print('API_METHODS')
for n in dir(api):
 if not n.startswith('_') and callable(getattr(api,n)):
  try: sig=str(inspect.signature(getattr(api,n)))
  except: sig='(?)'
  print(n,sig)
raw=api.read_bytes('service-pages.json'); d=json.loads(raw.decode('utf-8-sig'))
routes=[]
def walk(node,cat='',group=''):
 if isinstance(node,dict):
  cat2=node.get('title',cat) if 'categories' in node or 'groups' in node else cat
  group2=node.get('title',group) if 'services' in node or 'groups' in node else group
  if isinstance(node.get('url'),str): routes.append({'title':node.get('title',''), 'url':node['url'], 'type':'category/group', 'category':cat2, 'group':group2})
  for s in node.get('services',[]):
   if isinstance(s,dict): routes.append({'title':s.get('title',''), 'url':s.get('url',''), 'type':'service','category':cat2,'group':group2})
  for k in ('categories','groups'):
   for x in node.get(k,[]): walk(x,cat2,group2)
for c in d.get('categories',[]): walk(c,c.get('title',''),'')
# Deduplicate by URL
uniq={x['url']:x for x in routes if x.get('url')}
routes=list(uniq.values())
print('ROUTE_COUNT',len(routes))
print('ROUTES',json.dumps(routes,ensure_ascii=False))
print('TASK_FINISHED')