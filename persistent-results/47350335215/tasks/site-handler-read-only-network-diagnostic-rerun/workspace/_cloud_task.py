from __future__ import annotations
import json, socket, ssl, time, urllib.request, urllib.error
from urllib.parse import urlencode

HOST="stroy-garant1.ru"
BASE=f"https://{HOST}"
HANDLER=f"{BASE}/cloud-agent/handler.php"
result={"host":HOST,"checks":[]}

try:
    records=socket.getaddrinfo(HOST,443,type=socket.SOCK_STREAM)
    ips=sorted({x[4][0] for x in records})
    result["dns"]={"ok":True,"addresses":ips}
except Exception as exc:
    result["dns"]={"ok":False,"error_type":type(exc).__name__,"error":str(exc)[:300]}

def request_check(name,url,method="GET",data=None,headers=None):
    item={"name":name,"method":method,"url":url}
    try:
        req=urllib.request.Request(url,data=data,headers=headers or {"User-Agent":"CloudSandbox-ReadOnly-Diagnostic/1.0"},method=method)
        with urllib.request.urlopen(req,timeout=20) as response:
            body=response.read(512)
            item.update({"ok":True,"status":response.status,"content_type":response.headers.get("Content-Type",""),"body_bytes_sampled":len(body)})
    except urllib.error.HTTPError as exc:
        try: sample=exc.read(512).decode("utf-8","replace")
        except Exception: sample=""
        item.update({"ok":True,"http_error":exc.code,"reachable":True,"content_type":exc.headers.get("Content-Type",""),"body_sample":sample[:240]})
    except Exception as exc:
        item.update({"ok":False,"reachable":False,"error_type":type(exc).__name__,"error":str(exc)[:400]})
    result["checks"].append(item)

request_check("site_root",BASE+"/")
request_check("handler_get",HANDLER)
payload=urlencode({"dch_action":"site_files_v1","payload":json.dumps({"op":"ping"},separators=(",",":"))}).encode("ascii")
request_check("handler_post_without_key",HANDLER,"POST",payload,{"Content-Type":"application/x-www-form-urlencoded","User-Agent":"CloudSandbox-ReadOnly-Diagnostic/1.0"})

# The authenticated Site Handler ping uses the repository secret in-memory only.
try:
    import os, sys
    sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
    from site_handler import SiteFilesApiClient
    api=SiteFilesApiClient.from_environment()
    ping=api.ping()
    result["authenticated_site_handler_ping"]={"ok":True,"features":sorted(ping.get("features",{}).keys()) if isinstance(ping,dict) and isinstance(ping.get("features"),dict) else []}
except Exception as exc:
    item={"ok":False,"error_type":type(exc).__name__,"error":str(exc)[:300]}
    for attr in ("http_status","error_code"):
        val=getattr(exc,attr,None)
        if val is not None:item[attr]=val
    result["authenticated_site_handler_ping"]=item

print(json.dumps(result,ensure_ascii=False,indent=2))
if not result.get("dns",{}).get("ok") or not result.get("authenticated_site_handler_ping",{}).get("ok"):
    raise SystemExit(2)
