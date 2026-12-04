from __future__ import annotations
import os, sys, json, socket, ssl, time, urllib.request, urllib.error
from pathlib import Path
from urllib.parse import urlencode

HOST="stroy-garant1.ru"
BASE=f"https://{HOST}"
HANDLER=f"{BASE}/cloud-agent/handler.php"
OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True,exist_ok=True)
result={"host":HOST,"mode":"read_only","site_files_modified":False,"database_modified":False,"checks":[]}

try:
    records=socket.getaddrinfo(HOST,443,type=socket.SOCK_STREAM)
    ips=sorted({x[4][0] for x in records})
    result["dns"]={"ok":True,"addresses":ips}
except Exception as exc:
    result["dns"]={"ok":False,"error_type":type(exc).__name__,"error":str(exc)[:400]}
    ips=[]

if ips:
    try:
        context=ssl.create_default_context()
        with socket.create_connection((HOST,443),timeout=15) as raw:
            with context.wrap_socket(raw,server_hostname=HOST) as tls:
                cert=tls.getpeercert()
                result["tls"]={
                    "ok":True,
                    "tls_version":tls.version(),
                    "cipher":tls.cipher()[0] if tls.cipher() else None,
                    "certificate_subject":cert.get("subject"),
                    "certificate_issuer":cert.get("issuer"),
                    "certificate_not_after":cert.get("notAfter")
                }
    except Exception as exc:
        result["tls"]={"ok":False,"error_type":type(exc).__name__,"error":str(exc)[:400]}
else:
    result["tls"]={"ok":False,"skipped":"DNS resolution failed"}

def request_check(name,url,method="GET",data=None,headers=None):
    item={"name":name,"method":method,"url":url}
    try:
        req=urllib.request.Request(url,data=data,headers=headers or {"User-Agent":"CloudSandbox-ReadOnly-Diagnostic/1.0"},method=method)
        with urllib.request.urlopen(req,timeout=20) as response:
            body=response.read(512)
            item.update({"ok":True,"reachable":True,"status":response.status,"content_type":response.headers.get("Content-Type",""),"body_bytes_sampled":len(body)})
    except urllib.error.HTTPError as exc:
        try: sample=exc.read(512).decode("utf-8","replace")
        except Exception: sample=""
        item.update({"ok":True,"reachable":True,"http_error":exc.code,"content_type":exc.headers.get("Content-Type",""),"body_sample":sample[:240]})
    except Exception as exc:
        item.update({"ok":False,"reachable":False,"error_type":type(exc).__name__,"error":str(exc)[:400]})
    result["checks"].append(item)

request_check("site_root",BASE+"/")
request_check("handler_get",HANDLER)
payload=urlencode({"dch_action":"site_files_v1","payload":json.dumps({"op":"ping"},separators=(",",":"))}).encode("ascii")
request_check("handler_post_without_key",HANDLER,"POST",payload,{"Content-Type":"application/x-www-form-urlencoded","User-Agent":"CloudSandbox-ReadOnly-Diagnostic/1.0"})

try:
    sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
    from site_handler import SiteFilesApiClient
    api=SiteFilesApiClient.from_environment()
    ping=api.ping()
    result["authenticated_site_handler_ping"]={
        "ok":True,
        "features":sorted(ping.get("features",{}).keys()) if isinstance(ping,dict) and isinstance(ping.get("features"),dict) else [],
        "handler_version":ping.get("handler_version") if isinstance(ping,dict) else None
    }
except Exception as exc:
    item={"ok":False,"error_type":type(exc).__name__,"error":str(exc)[:400]}
    for attr in ("http_status","error_code"):
        val=getattr(exc,attr,None)
        if val is not None:item[attr]=val
    result["authenticated_site_handler_ping"]=item

checks=result.get("checks",[])
result["site_root_reachable"]=bool(next((x.get("reachable") for x in checks if x.get("name")=="site_root"),False))
result["handler_http_reachable"]=bool(next((x.get("reachable") for x in checks if x.get("name")=="handler_get"),False))
result["diagnosis"]={
    "dns_ok":result.get("dns",{}).get("ok") is True,
    "tls_ok":result.get("tls",{}).get("ok") is True,
    "site_root_reachable":result["site_root_reachable"],
    "handler_http_reachable":result["handler_http_reachable"],
    "authenticated_ping_ok":result.get("authenticated_site_handler_ping",{}).get("ok") is True
}
(OUT/"site-handler-read-only-diagnostic.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
