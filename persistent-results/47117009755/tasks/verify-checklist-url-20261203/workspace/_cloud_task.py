import json, urllib.request, urllib.error
urls=['https://stroy-garant1.ru/seo_standard_stroy_garant.md','https://www.stroy-garant1.ru/seo_standard_stroy_garant.md']
out=[]
for url in urls:
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'},method='GET')
  with urllib.request.urlopen(req,timeout=20) as r:
   body=r.read(4096)
   out.append({'url':url,'status':r.status,'final_url':r.geturl(),'content_type':r.headers.get('Content-Type'),'sample_bytes':len(body),'looks_like_markdown':b'# ' in body or b'check' in body.lower()})
 except urllib.error.HTTPError as e: out.append({'url':url,'status':e.code})
 except Exception as e: out.append({'url':url,'error':type(e).__name__})
print(json.dumps(out,ensure_ascii=False,indent=2))