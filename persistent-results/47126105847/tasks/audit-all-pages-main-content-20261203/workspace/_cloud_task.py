import os,sys,re,json,hashlib,urllib.request,urllib.error,concurrent.futures,datetime,collections,csv
from html.parser import HTMLParser
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment(); base='https://stroy-garant1.ru'
raw=api.read_bytes('page-checklist.html').decode('utf-8-sig')
m=re.search(r'<script type="application/json" id="page-data">(.*?)</script>',raw,re.S); pages=json.loads(m.group(1))
class PageParser(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True);self.stack=[];self.excluded=0;self.main=[];self.body=[];self.title=[];self.in_title=False;self.h1=[];self.in_h1=False;self.headings=collections.Counter();self.p=0;self.images=0;self.no_alt=0;self.links=0;self.meta={};self.canonical='';self.in_main=0
 def handle_starttag(self,t,attrs):
  a=dict(attrs);self.stack.append(t)
  if t in ('script','style','noscript','svg','iframe','nav','header','footer','aside','template'):self.excluded+=1
  if t=='main':self.in_main+=1
  if t in ('h1','h2','h3','h4','h5','h6'):self.headings[t]+=1
  if t=='h1':self.in_h1=True
  if t=='title':self.in_title=True
  if t=='p':self.p+=1
  if t=='img':
   self.images+=1
   if not a.get('alt','').strip():self.no_alt+=1
  if t=='a' and a.get('href'):self.links+=1
  if t=='meta':
   k=(a.get('name') or a.get('property') or '').lower()
   if k in ('description','robots','og:description'):self.meta[k]=a.get('content','').strip()
  if t=='link' and 'canonical' in (a.get('rel') or '').lower().split():self.canonical=a.get('href','')
 def handle_endtag(self,t):
  if t in ('script','style','noscript','svg','iframe','nav','header','footer','aside','template') and self.excluded:self.excluded-=1
  if t=='main' and self.in_main:self.in_main-=1
  if t=='h1':self.in_h1=False
  if t=='title':self.in_title=False
  for i in range(len(self.stack)-1,-1,-1):
   if self.stack[i]==t:del self.stack[i:];break
 def handle_data(self,d):
  s=' '.join(d.split())
  if not s or self.excluded:return
  self.body.append(s)
  if self.in_main:self.main.append(s)
  if self.in_title:self.title.append(s)
  if self.in_h1:self.h1.append(s)
def audit(p):
 path=p.get('url','');url=base+path
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; StroyGarantContentAudit/2.0)'})
  with urllib.request.urlopen(req,timeout=22) as r:status=r.status;final=r.geturl();ctype=r.headers.get('Content-Type','');src=r.read(3_000_000).decode('utf-8-sig','replace')
 except urllib.error.HTTPError as e:return {'name':p.get('title'),'url':path,'http':e.code,'error':'HTTP error'}
 except Exception as e:return {'name':p.get('title'),'url':path,'http':None,'error':str(e)[:160]}
 q=PageParser();q.feed(src)
 content=' '.join(q.main) if q.main else ' '.join(q.body)
 content=re.sub(r'\s+',' ',content).strip()
 words=re.findall(r'[A-Za-zА-Яа-яЁё0-9]+',content)
 clean=re.sub(r'[^a-zа-яё0-9]+',' ',content.lower());clean=re.sub(r'\s+',' ',clean).strip()
 title=' '.join(q.title).strip();h1=' '.join(q.h1).strip();desc=q.meta.get('description','')
 markers=[]
 if len(words)<80:markers.append('пустая/почти пустая страница')
 elif len(words)<250:markers.append('мало основного текста')
 if 'Страница создана и подготовлена для последующего наполнения' in content:markers.append('есть текст о последующем наполнении')
 if not title:markers.append('нет title')
 if not h1:markers.append('нет H1')
 if not desc:markers.append('нет meta description')
 if len(desc)<80:markers.append('короткий meta description')
 if q.no_alt:markers.append('есть изображения без alt')
 robots=q.meta.get('robots','')
 if 'noindex' in robots.lower():markers.append('noindex')
 return {'name':p.get('title'),'url':path,'kind':p.get('kind'),'category':p.get('category'),'http':status,'title':title,'h1':h1,'meta_description':desc,'robots':robots,'canonical':q.canonical,'main_words':len(words),'main_chars':len(content),'paragraphs':q.p,'headings':dict(q.headings),'images':q.images,'images_without_alt':q.no_alt,'links':q.links,'quality':'empty' if len(words)<80 else 'thin' if len(words)<250 else 'filled','flags':markers,'content_sample':content[:520],'content_hash':hashlib.sha256(clean.encode()).hexdigest()}
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex: results=list(ex.map(audit,pages))
results.sort(key=lambda x:(0 if x.get('http')!=200 else 1,x.get('main_words',0),x.get('url','')))
counts=collections.Counter(x.get('quality','error') for x in results)
robots=collections.Counter(x.get('robots','(missing)') for x in results)
meta=collections.Counter(x.get('meta_description','') for x in results)
summary={'site':base,'audited_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'registry':len(pages),'audited':len(results),'http':dict(collections.Counter(str(x.get('http')) for x in results)),'main_content_bands':dict(counts),'under_80_words':sum(x.get('main_words',0)<80 for x in results),'under_250_words':sum(x.get('main_words',0)<250 for x in results),'missing_title':sum(not x.get('title') for x in results),'missing_h1':sum(not x.get('h1') for x in results),'missing_description':sum(not x.get('meta_description') for x in results),'generic_or_reused_descriptions':[(k,v) for k,v in meta.most_common(10) if v>1],'robots_distribution':dict(robots),'noindex_pages':sum('noindex' in x.get('robots','').lower() for x in results),'images_without_alt_total':sum(x.get('images_without_alt',0) for x in results)}
out=os.environ.get('CLOUD_TASK_ARTIFACTS','.')
with open(os.path.join(out,'content-audit-refined-summary.json'),'w',encoding='utf-8') as f:json.dump(summary,f,ensure_ascii=False,indent=2)
with open(os.path.join(out,'content-audit-refined-all-pages.json'),'w',encoding='utf-8') as f:json.dump(results,f,ensure_ascii=False,indent=2)
with open(os.path.join(out,'content-audit-refined-all-pages.csv'),'w',encoding='utf-8-sig',newline='') as f:
 cols=['name','url','kind','category','http','main_words','quality','title','h1','meta_description','robots','canonical','paragraphs','images','images_without_alt','links','flags','content_sample']
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for x in results:w.writerow({k:json.dumps(x.get(k),ensure_ascii=False) if isinstance(x.get(k),(list,dict)) else x.get(k,'') for k in cols})
print('SUMMARY',json.dumps(summary,ensure_ascii=False,indent=2))
print('THIN_PAGES',json.dumps([{'name':x['name'],'url':x['url'],'words':x.get('main_words'),'robots':x.get('robots'),'meta':x.get('meta_description'),'sample':x.get('content_sample')} for x in results if x.get('quality') in ('empty','thin')],ensure_ascii=False,indent=2))
print('TASK_FINISHED')