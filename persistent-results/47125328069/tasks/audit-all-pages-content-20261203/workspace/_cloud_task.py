import os,sys,re,json,hashlib,urllib.request,urllib.error,concurrent.futures,datetime,collections
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
base='https://stroy-garant1.ru'
raw=api.read_bytes('page-checklist.html').decode('utf-8-sig')
m=re.search(r'<script type="application/json" id="page-data">(.*?)</script>',raw,re.S)
if not m: raise RuntimeError('Checklist page-data not found')
pages=json.loads(m.group(1))
class Extract(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True); self.stack=[];self.skip=0;self.text=[];self.main_text=[];self.in_main=0
  self.tags=collections.Counter();self.h=collections.Counter();self.p=0;self.img=0;self.img_no_alt=0;self.links=0;self.internal=0;self.external=0;self.main_tags=collections.Counter();self.title=[];self.meta={};self.canonical='';self.robots='';self.h1text=[];self.h1depth=0
 def handle_starttag(self,tag,attrs):
  a=dict(attrs);self.tags[tag]+=1
  if tag in ('script','style','noscript','svg','iframe','template'): self.skip+=1
  if tag in ('main','article'): self.in_main+=1
  if self.in_main: self.main_tags[tag]+=1
  if tag in ('h1','h2','h3','h4','h5','h6'): self.h[tag]+=1
  if tag=='p': self.p+=1
  if tag=='img':
   self.img+=1
   if not a.get('alt','').strip(): self.img_no_alt+=1
  if tag=='a' and a.get('href'):
   self.links+=1
   u=a['href'].strip()
   if u.startswith('/') or 'stroy-garant1.ru' in u: self.internal+=1
   elif u.startswith('http'): self.external+=1
  if tag=='meta':
   k=(a.get('name') or a.get('property') or '').lower()
   if k in ('description','robots','og:description'): self.meta[k]=a.get('content','')
  if tag=='link' and 'canonical' in (a.get('rel') or '').lower().split(): self.canonical=a.get('href','')
  if tag=='title': self._intitle=True
  if tag=='h1': self.h1depth+=1
  if tag in ('header','nav','footer','aside'): self.stack.append(('layout',tag))
  else:self.stack.append(('tag',tag))
 def handle_endtag(self,tag):
  if tag in ('script','style','noscript','svg','iframe','template') and self.skip:self.skip-=1
  if tag in ('main','article') and self.in_main:self.in_main-=1
  if tag=='title': self._intitle=False
  if tag=='h1' and self.h1depth:self.h1depth-=1
  # pop to matching tag
  for i in range(len(self.stack)-1,-1,-1):
   if self.stack[i][1]==tag:
    del self.stack[i:];break
 def handle_data(self,data):
  s=' '.join(data.split())
  if not s or self.skip:return
  self.text.append(s)
  if self.in_main or self.h1depth:self.main_text.append(s)
  if getattr(self,'_intitle',False):self.title.append(s)
  if self.h1depth:self.h1text.append(s)
def inspect(p):
 path=p.get('url','')
 url=urljoin(base,path)
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; StroyGarantContentAudit/1.0)','Accept':'text/html,application/xhtml+xml'})
 try:
  with urllib.request.urlopen(req,timeout=22) as r:
   status=r.status; final=r.geturl(); ctype=r.headers.get('Content-Type',''); body=r.read(3_000_000)
 except urllib.error.HTTPError as e:
  return {'title_registry':p.get('title'),'url':path,'http':e.code,'final_url':e.geturl(),'error':'HTTPError'}
 except Exception as e:
  return {'title_registry':p.get('title'),'url':path,'http':None,'error':str(e)[:200]}
 try:
  txt=body.decode('utf-8-sig',errors='replace')
  parser=Extract();parser.feed(txt)
  alltext=' '.join(parser.text); maintext=' '.join(parser.main_text) if parser.main_text else alltext
  words=re.findall(r'[A-Za-zА-Яа-яЁё0-9]+',maintext)
  norm=re.sub(r'[^a-zа-яё0-9]+',' ',maintext.lower())
  norm=re.sub(r'\s+',' ',norm).strip()
  # Boilerplate and likely unfinished content signals
  signals=[]
  for pat,label in [(r'lorem ipsum','lorem ipsum'),(r'рыба текст|текст рыба','заглушка «рыба»'),(r'заполнить позже|в разработке|coming soon','заглушка/в разработке'),(r'ошибка 404|страница не найдена','текст 404'),(r'undefined|null|null null','технический маркер'),(r'ваш текст|текст заглушка|пример текста','пример/заглушка'),(r'\[.*?\]','квадратные шаблонные вставки')]:
   if re.search(pat,maintext,re.I):signals.append(label)
  title=' '.join(parser.title).strip()
  h1=' '.join(parser.h1text).strip()
  desc=parser.meta.get('description','').strip()
  words_n=len(words)
  main_chars=len(maintext)
  statusq='ok'
  if status!=200: statusq='http_error'
  elif words_n<80: statusq='very_thin'
  elif words_n<180: statusq='thin'
  elif words_n<300: statusq='moderate'
  else: statusq='substantial'
  if not title:signals.append('нет title')
  if not h1:signals.append('нет H1')
  if not desc:signals.append('нет meta description')
  if words_n<80:signals.append('менее 80 слов')
  elif words_n<180:signals.append('менее 180 слов')
  if parser.img and parser.img_no_alt:signals.append('у изображений отсутствует alt')
  return {'title_registry':p.get('title'),'url':path,'kind':p.get('kind'),'category':p.get('category'),'http':status,'final_url':final,'content_type':ctype,'title':title[:240],'h1':h1[:240],'meta_description':desc[:320],'words':words_n,'main_chars':main_chars,'paragraphs':parser.p,'headings':dict(parser.h),'images':parser.img,'images_without_alt':parser.img_no_alt,'links':parser.links,'internal_links':parser.internal,'external_links':parser.external,'canonical':parser.canonical,'robots':parser.meta.get('robots',''),'text_sha256':hashlib.sha256(norm.encode()).hexdigest(),'quality_band':statusq,'signals':signals,'sample':maintext[:380]}
 except Exception as e:
  return {'title_registry':p.get('title'),'url':path,'http':status,'error':'parse: '+str(e)[:200]}
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
 results=list(ex.map(inspect,pages))
# Duplicate body hash groups
hashgroups=collections.defaultdict(list)
for r in results:
 if r.get('text_sha256'):hashgroups[r['text_sha256']].append(r['url'])
dups=[v for v in hashgroups.values() if len(v)>1]
for r in results:
 r['duplicate_content_urls']=next((g for g in dups if r.get('url') in g),[])
# Sort weakest first
results.sort(key=lambda r:(0 if r.get('http')!=200 else 1, r.get('words',0),r.get('url','')))
counts=collections.Counter(r.get('quality_band','error') for r in results)
summary={'site':base,'audited_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'registry_pages':len(pages),'audited_pages':len(results),'http_statuses':dict(collections.Counter(str(r.get('http')) for r in results)),'quality_bands':dict(counts),'missing_title':sum(1 for r in results if 'нет title' in r.get('signals',[])),'missing_h1':sum(1 for r in results if 'нет H1' in r.get('signals',[])),'missing_meta_description':sum(1 for r in results if 'нет meta description' in r.get('signals',[])),'pages_with_under_80_words':sum(1 for r in results if r.get('words',0)<80),'pages_with_under_180_words':sum(1 for r in results if r.get('words',0)<180),'pages_with_placeholders':sum(1 for r in results if any(x in r.get('signals',[]) for x in ['lorem ipsum','заглушка «рыба»','заглушка/в разработке','технический маркер','пример/заглушка'])),'exact_duplicate_body_groups':dups}
outdir=os.environ.get('CLOUD_TASK_ARTIFACTS','.')
os.makedirs(outdir,exist_ok=True)
with open(os.path.join(outdir,'content-audit-summary.json'),'w',encoding='utf-8') as f:json.dump(summary,f,ensure_ascii=False,indent=2)
with open(os.path.join(outdir,'content-audit-all-pages.json'),'w',encoding='utf-8') as f:json.dump(results,f,ensure_ascii=False,indent=2)
import csv
with open(os.path.join(outdir,'content-audit-all-pages.csv'),'w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['title_registry','url','kind','category','http','words','quality_band','title','h1','meta_description','paragraphs','images','images_without_alt','links','canonical','robots','signals','sample'])
 w.writeheader()
 for r in results:w.writerow({k:json.dumps(r.get(k),ensure_ascii=False) if isinstance(r.get(k),(list,dict)) else r.get(k,'') for k in w.fieldnames})
print('SUMMARY',json.dumps(summary,ensure_ascii=False,indent=2))
print('WEAKEST_40',json.dumps(results[:40],ensure_ascii=False,indent=2))
print('ARTIFACTS',outdir)
print('TASK_FINISHED')