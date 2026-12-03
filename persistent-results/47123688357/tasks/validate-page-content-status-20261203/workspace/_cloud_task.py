import urllib.request,re,json
from html import unescape
urls=[
'/','/kontakty/','/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/vertikalnoe-proektirovanie/',
'/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-avtopoliva/',
'/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/3d-vizualizatsiya/',
'/uslugi/landshaftnye-raboty/obustroystvo-gazona/ustroystvo-posevnogo-gazona/',
'/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-betona/',
'/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-starykh-domov/',
'/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/inzhenernyy-zamer/',
'/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/podnyatie-zemelnogo-uchastka/'
]
out=[]
for path in urls:
 req=urllib.request.Request('https://stroy-garant1.ru'+path,headers={'User-Agent':'Mozilla/5.0'})
 try:
  with urllib.request.urlopen(req,timeout=20) as r:
   s=r.read(800000).decode('utf-8','replace'); status=r.status; final=r.geturl()
 except Exception as e:
  out.append({'url':path,'error':str(e)});continue
 title=re.search(r'<title[^>]*>(.*?)</title>',s,re.I|re.S)
 h1=re.search(r'<h1[^>]*>(.*?)</h1>',s,re.I|re.S)
 robots=re.search(r'<meta[^>]+name=[\"\']robots[\"\'][^>]+content=[\"\']([^\"\']+)',s,re.I)
 # Strip scripts/styles/tags for meaningful text length
 t=re.sub(r'<(script|style)[^>]*>.*?</\\1>',' ',s,flags=re.I|re.S);t=unescape(re.sub(r'<[^>]+>',' ',t));t=' '.join(t.split())
 out.append({'url':path,'status':status,'final':final,'title':unescape(re.sub('<.*?>','',title.group(1)).strip()) if title else None,'h1':unescape(re.sub('<.*?>','',h1.group(1)).strip()) if h1 else None,'robots':robots.group(1) if robots else None,'text_chars':len(t),'sample':t[:300]})
print(json.dumps(out,ensure_ascii=False,indent=2));print('TASK_FINISHED')