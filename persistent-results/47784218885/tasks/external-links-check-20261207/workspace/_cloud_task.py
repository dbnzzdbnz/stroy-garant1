import json, os
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit

ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
URLS=[
 "https://m.vk.ru/avastroygarant",
 "https://max.ru/u/f9LHodD0cOK4omZ6rqSaYRT_SvM6MMbjWTgczc88l3mH_JtbC2G6n6eNlQs",
 "https://t.me/u_darbina",
 "https://wa.me/79150887040",
 "https://www.consultant.ru/document/cons_doc_LAW_305/",
 "https://www.consultant.ru/document/cons_doc_LAW_61801/",
 "https://yandex.ru/maps/?text=%D0%B3.%20%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0%2C%20%D0%BF%D0%BE%D1%81.%20%D0%A1%D0%BE%D1%81%D0%B5%D0%BD%D1%81%D0%BA%D0%BE%D0%B5%2C%20%D0%B1-%D1%80%20%D0%A1%D0%BA%D0%B0%D0%BD%D0%B4%D0%B8%D0%BD%D0%B0%D0%B2%D1%81%D0%BA%D0%B8%D0%B9%2C%20%D0%B4.%204%2C%20%D0%BA.%201",
 "https://yandex.ru/maps/?text=%D0%B3.%20%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0%2C%20%D0%BF%D0%BE%D1%81.%20%D0%A1%D0%BE%D1%81%D0%B5%D0%BD%D1%81%D0%BA%D0%BE%D0%B5%2C%20%D0%B1-%D1%80%20%D0%A1%D0%BA%D0%B0%D0%BD%D0%B4%D0%B8%D0%BD%D0%B0%D0%B2%D1%81%D0%BA%D0%B8%D0%B9%2C%20%D0%B4.%204%2C%20%D0%BA.%201%2C%20%D0%BA%D0%B2.%20150&z=16",
]
def check(url):
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36","Accept":"text/html,application/xhtml+xml,*/*","Accept-Encoding":"identity"})
 try:
  with urlopen(req,timeout=12) as r:
   sample=r.read(1024)
   status=r.status
   return {"url":url,"status":status,"final_url":r.geturl(),"redirected":r.geturl()!=url,"content_type":r.headers.get("Content-Type",""),"bytes_sampled":len(sample),"result":"reachable" if 200<=status<400 else "http_error"}
 except HTTPError as e:
  return {"url":url,"status":e.code,"final_url":e.geturl(),"result":"restricted_or_http_error","detail":str(e.reason)[:200]}
 except Exception as e:
  return {"url":url,"result":"unverified_network_error","error_type":type(e).__name__,"detail":str(e)[:250]}
results=[]
with ThreadPoolExecutor(max_workers=8) as pool:
 futs=[pool.submit(check,u) for u in URLS]
 for f in as_completed(futs): results.append(f.result())
results.sort(key=lambda x:URLS.index(x["url"]))
summary={"checked":len(results),"reachable":sum(1 for x in results if x["result"]=="reachable"),"restricted_or_http_error":sum(1 for x in results if x["result"]=="restricted_or_http_error"),"unverified":sum(1 for x in results if x["result"]=="unverified_network_error")}
report={"completed_utc":datetime.now(timezone.utc).isoformat(),"external_links":results,"summary":summary,"database_accessed":False,"database_modified":False,"site_files_modified":False}
(ART/"external-links-check.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
