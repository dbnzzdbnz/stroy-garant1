import urllib.request,json,re
from bs4 import BeautifulSoup
urls=['/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/inzhenernyy-zamer/','/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/vertikalnoe-proektirovanie/','/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-shchebnya/']
for path in urls:
 req=urllib.request.Request('https://stroy-garant1.ru'+path,headers={'User-Agent':'Mozilla/5.0'})
 with urllib.request.urlopen(req,timeout=20) as r: html=r.read().decode('utf-8','replace')
 soup=BeautifulSoup(html,'html.parser')
 for tag in soup(['script','style','noscript','svg','iframe']):tag.decompose()
 print('URL',path)
 print('TITLE',soup.title.get_text(' ',strip=True) if soup.title else '')
 print('BODY TEXT',soup.body.get_text(' ',strip=True)[:900] if soup.body else '')
 for selector in ['main','article','#content','.content','.page-content','.service-content','.container']:
  nodes=soup.select(selector)
  if nodes:
   n=nodes[0]
   print('SELECTOR',selector,'CLASS',n.get('class'),'ID',n.get('id'),'TEXTLEN',len(n.get_text(' ',strip=True)),'TEXT',n.get_text(' ',strip=True)[:1000])
 print('DIVS',[(d.get('id'),d.get('class'),len(d.get_text(' ',strip=True))) for d in soup.find_all(['main','section','div'],limit=25) if len(d.get_text(' ',strip=True))>100][:15])
 print('---')