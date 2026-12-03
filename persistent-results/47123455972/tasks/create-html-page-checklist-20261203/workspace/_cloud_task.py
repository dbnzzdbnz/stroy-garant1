import os,sys,json,re,html,hashlib,urllib.request,urllib.error,concurrent.futures,datetime
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
target='page-checklist.html'
if api.exists(target):
 print('ABORT: target already exists; no overwrite performed:',target)
 raise SystemExit(2)
base='https://stroy-garant1.ru'
catalog=json.loads(api.read_bytes('service-pages.json').decode('utf-8-sig'))
sitemap=api.read_bytes('sitemap.xml').decode('utf-8-sig',errors='replace')
sitemap_urls=set(re.findall(r'<loc>\\s*(https?://[^<]+?)\\s*</loc>',sitemap,re.I))
pages=[]
def walk(node,category='',group=''):
 if not isinstance(node,dict): return
 cat=node.get('title',category) if ('categories' in node or 'groups' in node) else category
 grp=node.get('title',group) if ('services' in node or 'groups' in node) else group
 if isinstance(node.get('url'),str) and node['url'].startswith('/'):
  pages.append({'title':node.get('title') or node['url'],'url':node['url'],'kind':'Раздел','category':cat,'group':grp})
 for svc in node.get('services',[]):
  if isinstance(svc,dict) and isinstance(svc.get('url'),str) and svc['url'].startswith('/'):
   pages.append({'title':svc.get('title') or svc['url'],'url':svc['url'],'kind':'Услуга','category':cat,'group':grp})
 for key in ('categories','groups'):
  for child in node.get(key,[]): walk(child,cat,grp)
for cat in catalog.get('categories',[]): walk(cat,cat.get('title',''),'')
# Add known core/legal pages found in the hosting file tree.
extras=[
 {'title':'Главная','url':'/','kind':'Основная страница','category':'Основные страницы','group':'Основные страницы'},
 {'title':'Контакты','url':'/kontakty/','kind':'Основная страница','category':'Основные страницы','group':'Основные страницы'},
 {'title':'Сведения об исполнителе','url':'/company-information.html','kind':'Служебная страница','category':'Документы','group':'Документы'},
 {'title':'Согласие на обработку персональных данных','url':'/personal-data-consent.html','kind':'Служебная страница','category':'Документы','group':'Документы'},
 {'title':'Политика обработки персональных данных','url':'/privacy-policy.html','kind':'Служебная страница','category':'Документы','group':'Документы'},
 {'title':'Условия оказания услуг','url':'/service-terms.html','kind':'Служебная страница','category':'Документы','group':'Документы'},
 {'title':'Style Guide','url':'/styleguide.html','kind':'Служебная страница','category':'Документы','group':'Документы'}
]
pages.extend(extras)
dedup={}
for p in pages: dedup[p['url']]=p
pages=list(dedup.values())
def probe(p):
 url=urljoin(base,p['url'])
 req=urllib.request.Request(url,headers={'User-Agent':'StroyGarant-PageChecklist/1.0','Accept':'text/html,*/*'},method='GET')
 try:
  with urllib.request.urlopen(req,timeout=18) as resp:
   code=resp.getcode(); final=resp.geturl()
 except urllib.error.HTTPError as e:
  code=e.code; final=e.geturl()
 except Exception as e:
  return {'code':None,'final':url,'error':str(e)[:180]}
 return {'code':code,'final':final,'error':None}
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
 results=list(ex.map(probe,pages))
for p,r in zip(pages,results):
 p['http']=r['code'];p['final_url']=r['final'];p['probe_error']=r['error']
 p['in_sitemap']=(base+p['url'] in sitemap_urls) or (p['url']=='/' and base+'/' in sitemap_urls)
 if r['code']==200: p['detected']='exists'
 elif r['code']==404: p['detected']='missing'
 elif r['code'] is not None and 300<=r['code']<400: p['detected']='exists'
 else: p['detected']='unknown'
# Stable sorting by section/category, then route order.
pages.sort(key=lambda p:(p['category'],p['group'],p['kind']!='Раздел',p['title'].casefold()))
data=json.dumps(pages,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
template=r'''<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Реестр страниц — Строй Гарант</title>
<meta name="description" content="Рабочий HTML-чек-лист существующих, созданных и запланированных страниц сайта Строй Гарант.">
<style>
:root{color-scheme:light;--bg:#f4f6f3;--card:#fff;--ink:#1d2922;--muted:#66736b;--line:#dfe6df;--green:#246b45;--green2:#e8f3eb;--amber:#9a6518;--amber2:#fff4df;--red:#a23a35;--red2:#fff0ee;--shadow:0 10px 32px rgba(27,48,35,.07)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif}
header{background:#183c2b;color:white;padding:34px max(22px,calc((100vw - 1380px)/2)) 30px}
header .eyebrow{font-size:12px;letter-spacing:.13em;text-transform:uppercase;opacity:.72;font-weight:700}
h1{font-size:clamp(25px,4vw,38px);line-height:1.15;margin:9px 0 8px}header p{max-width:780px;color:#dce9df;margin:0}
main{max-width:1380px;margin:24px auto;padding:0 20px 60px}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:16px}
.stat,.panel{background:var(--card);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}
.stat{padding:16px 18px}.stat b{display:block;font-size:27px;line-height:1.1}.stat span{color:var(--muted);font-size:13px}
.panel{padding:16px;margin-bottom:16px}.progress{height:9px;border-radius:20px;background:#e8ede8;overflow:hidden;margin-top:12px}.progress>i{display:block;height:100%;width:0;background:#39865a;transition:width .2s}
.controls{display:grid;grid-template-columns:minmax(220px,1fr) 220px 220px auto;gap:10px;align-items:center}
input,select,button{font:inherit;border:1px solid #cfd9d0;border-radius:9px;padding:10px 12px;background:white;color:var(--ink);min-height:42px}
button{cursor:pointer;font-weight:650}button:hover{background:#f0f5f0}.hint{font-size:12px;color:var(--muted);margin:10px 0 0}
.group{margin:18px 0 8px;font-size:16px;font-weight:750}.table-wrap{overflow:auto;background:white;border:1px solid var(--line);border-radius:13px;box-shadow:var(--shadow)}
table{width:100%;border-collapse:collapse;min-width:880px}th,td{text-align:left;padding:11px 13px;border-bottom:1px solid #edf1ed;vertical-align:middle}
th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);background:#f9fbf9;position:sticky;top:0;z-index:1}
td a{color:#215e3e;text-decoration:none;font-weight:650}td a:hover{text-decoration:underline}
small{display:block;color:var(--muted);font-size:12px}.status{min-width:190px}.status.exists{border-color:#b9d8c3;background:var(--green2);color:#205d39}.status.created{border-color:#c5d5ef;background:#edf3ff;color:#2d4d7c}.status.missing{border-color:#f0d7a8;background:var(--amber2);color:#80520d}.status.unknown{border-color:#d6dce0;background:#f1f3f4;color:#59636b}
.badge{display:inline-block;border-radius:99px;padding:3px 8px;font-size:11px;background:#eef2ee;color:#526057;white-space:nowrap}.code{font-variant-numeric:tabular-nums;color:var(--muted);white-space:nowrap}
footer{color:var(--muted);font-size:12px;margin-top:18px}
@media(max-width:850px){.stats{grid-template-columns:repeat(2,1fr)}.controls{grid-template-columns:1fr 1fr}.controls input{grid-column:1/-1}}
@media(max-width:520px){main{padding:0 12px 40px}.stats{gap:8px}.stat{padding:12px}.stat b{font-size:23px}.controls{grid-template-columns:1fr}.controls input{grid-column:auto}header{padding:26px 18px}}
</style></head><body>
<header><div class="eyebrow">Рабочий реестр сайта</div><h1>Чек-лист страниц «Строй Гарант»</h1>
<p>Единый список разделов, услуг и служебных страниц. Отмечайте состояние каждой страницы по мере создания и проверки. Ваши отметки сохраняются в этом браузере.</p></header>
<main>
<section class="stats">
<div class="stat"><b id="total">—</b><span>Всего страниц в реестре</span></div>
<div class="stat"><b id="exists">—</b><span>Существует · HTTP 200</span></div>
<div class="stat"><b id="created">—</b><span>Отмечено как создано</span></div>
<div class="stat"><b id="missing">—</b><span>Ещё не создано</span></div>
</section>
<section class="panel"><div><strong>Общий прогресс</strong> <span id="percent" style="float:right;font-weight:750">0%</span></div><div class="progress"><i id="bar"></i></div><p class="hint">В прогресс входят страницы со статусом «Существует» или «Создана». Состояние HTTP — снимок на дату формирования реестра; после публикации проверяйте ссылку повторно.</p></section>
<section class="panel"><div class="controls">
<input id="search" type="search" placeholder="Поиск по названию или URL…">
<select id="filter"><option value="all">Все статусы</option><option value="exists">Существует</option><option value="created">Создана</option><option value="missing">Ещё не создана</option><option value="unknown">Не проверено</option></select>
<select id="kind"><option value="all">Все типы страниц</option><option>Раздел</option><option>Услуга</option><option>Основная страница</option><option>Служебная страница</option></select>
<button id="reset" type="button">Сбросить мои отметки</button></div><p class="hint">Статус можно менять вручную. «Создана» используйте для новой страницы, которую только что опубликовали; «Существует» — для уже существующей страницы.</p></section>
<div id="listing"></div>
<footer>Источники реестра: service-pages.json, sitemap.xml и обнаруженные HTML-файлы хостинга. HTTP-проверка выполнена при создании. Данные отметок хранятся локально в браузере (localStorage) и не передаются на сервер.</footer>
</main>
<script type="application/json" id="page-data">__DATA__</script>
<script>
const pages=JSON.parse(document.getElementById('page-data').textContent);
const key='sg-page-checklist-v1';
let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch(e){}
const $=id=>document.getElementById(id);
const labels={exists:'Существует',created:'Создана',missing:'Ещё не создана',unknown:'Не проверено'};
function status(p){return saved[p.url]||p.detected}
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function save(){localStorage.setItem(key,JSON.stringify(saved));render()}
function render(){
 const counts={exists:0,created:0,missing:0,unknown:0};
 pages.forEach(p=>counts[status(p)]++);
 const done=counts.exists+counts.created, total=pages.length, pct=total?Math.round(done/total*100):0;
 $('total').textContent=total;$('exists').textContent=counts.exists;$('created').textContent=counts.created;$('missing').textContent=counts.missing;
 $('percent').textContent=pct+'%';$('bar').style.width=pct+'%';
 const q=$('search').value.trim().toLowerCase(), f=$('filter').value, k=$('kind').value;
 const shown=pages.filter(p=>(f==='all'||status(p)===f)&&(k==='all'||p.kind===k)&&(!q||(p.title+' '+p.url+' '+p.category+' '+p.group).toLowerCase().includes(q)));
 const groups=new Map();
 shown.forEach(p=>{const g=p.category+' / '+p.group;if(!groups.has(g))groups.set(g,[]);groups.get(g).push(p)});
 let out='';
 for(const [g,arr] of groups){
  out+='<h2 class="group">'+esc(g)+' <small>'+arr.length+' страниц</small></h2><div class="table-wrap"><table><thead><tr><th>Страница</th><th>Тип</th><th>HTTP</th><th>Sitemap</th><th>Статус</th></tr></thead><tbody>';
  for(const p of arr){
   const s=status(p), code=p.http===null?'—':p.http;
   out+='<tr><td><a href="'+esc(p.final_url||('https://stroy-garant1.ru'+p.url))+'" target="_blank" rel="noopener">'+esc(p.title)+'</a><small>'+esc(p.url)+'</small></td><td>'+esc(p.kind)+'</td><td class="code">'+esc(code)+(p.probe_error?' <small title="'+esc(p.probe_error)+'">ошибка проверки</small>':'')+'</td><td><span class="badge">'+(p.in_sitemap?'В sitemap':'Нет в sitemap')+'</span></td><td><select class="status '+s+'" data-url="'+esc(p.url)+'">'+Object.entries(labels).map(([v,l])=>'<option value="'+v+'" '+(v===s?'selected':'')+'>'+l+'</option>').join('')+'</select></td></tr>';
  }
  out+='</tbody></table></div>';
 }
 $('listing').innerHTML=out||'<div class="panel">По заданным условиям страницы не найдены.</div>';
 document.querySelectorAll('select[data-url]').forEach(el=>el.addEventListener('change',()=>{saved[el.dataset.url]=el.value;save()}));
}
['search','filter','kind'].forEach(id=>$(id).addEventListener(id==='search'?'input':'change',render));
$('reset').addEventListener('click',()=>{if(confirm('Удалить все сохранённые отметки в этом браузере?')){saved={};localStorage.removeItem(key);render()}});
render();
</script></body></html>'''
page=template.replace('__DATA__',data)
content=page.encode('utf-8')
write_result=api.write_bytes(target,content,create_parents=True)
readback=api.read_bytes(target)
sha=hashlib.sha256(readback).hexdigest()
expected=hashlib.sha256(content).hexdigest()
if sha!=expected: raise RuntimeError('Read-back SHA-256 mismatch')
stat=api.stat(target)
print('CREATED',target,'BYTES',len(readback),'SHA256',sha,'MATCH',sha==expected)
print('WRITE_RESULT',json.dumps(write_result,ensure_ascii=False,default=str))
print('STAT',json.dumps(stat,ensure_ascii=False,default=str))
print('PAGE_COUNT',len(pages))
print('HTTP_200',sum(1 for p in pages if p['http']==200))
print('HTTP_404',sum(1 for p in pages if p['http']==404))
print('UNKNOWN',sum(1 for p in pages if p['detected']=='unknown'))
print('SITEMAP_COUNT',len(sitemap_urls))
print('SAMPLE',json.dumps(pages[:8],ensure_ascii=False))
print('TASK_FINISHED')