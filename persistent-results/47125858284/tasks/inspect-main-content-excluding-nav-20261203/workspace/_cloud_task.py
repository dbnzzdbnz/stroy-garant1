import urllib.request,re,json
from html.parser import HTMLParser
class P(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True);self.stack=[];self.skip=0;self.text=[];self.main=[];self.h1=[];self.h1on=0;self.h={}
 def handle_starttag(self,t,a):
  a=dict(a);self.stack.append(t)
  if t in ('script','style','noscript','svg','iframe','nav','header','footer','aside'):self.skip+=1
  if t=='main':self.inmain=True
  if t in ('h1','h2','h3','h4'):self.h[t]=self.h.get(t,0)+1
  if t=='h1':self.h1on+=1
 def handle_endtag(self,t):
  if t in ('script','style','noscript','svg','iframe','nav','header','footer','aside') and self.skip:self.skip-=1
  if t=='h1' and self.h1on:self.h1on-=1
  if t=='main':self.inmain=False
  for i in range(len(self.stack)-1,-1,-1):
   if self.stack[i]==t:del self.stack[i:];break
 def handle_data(self,d):
  s=' '.join(d.split())
  if not s or self.skip:return
  self.text.append(s)
  if 'main' in self.stack:self.main.append(s)
  if self.h1on:self.h1.append(s)
urls=['/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/inzhenernyy-zamer/','/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/vertikalnoe-proektirovanie/','/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-shchebnya/']
for path in urls:
 req=urllib.request.Request('https://stroy-garant1.ru'+path,headers={'User-Agent':'Mozilla/5.0'})
 with urllib.request.urlopen(req,timeout=20) as r:src=r.read().decode('utf-8','replace')
 p=P();p.feed(src)
 main=' '.join(p.main);alltext=' '.join(p.text)
 print(json.dumps({'url':path,'main_chars':len(main),'main_words':len(re.findall(r'[A-Za-zА-Яа-яЁё0-9]+',main)),'main_text':main[:2200],'body_chars_ex_layout':len(alltext),'body_words':len(re.findall(r'[A-Za-zА-Яа-яЁё0-9]+',alltext)),'headings':p.h,'h1':' '.join(p.h1)},ensure_ascii=False))
print('TASK_FINISHED')