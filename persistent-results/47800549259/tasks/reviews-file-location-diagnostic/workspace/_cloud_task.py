from __future__ import annotations
import json, os, sys, re, base64, hashlib
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={"status":"success","paths":{},"root_entries":None,"otzyvy_entries":None,"database_modified":False,"site_files_modified":False,"credentials_emitted":False}
for path in ["index.html","site-page-router.php","site-page-content.php","otzyvy/index.html","otzyvy"]:
    x={"path":path}
    try:
        h=api.hash(path); x["hash"]=h
    except Exception as e:x["hash_error"]=type(e).__name__+": "+str(e)[:250]
    try:
        s=api.stat(path); x["stat"]=s
    except Exception as e:x["stat_error"]=type(e).__name__+": "+str(e)[:250]
    if path=="index.html":
        try:
            r=api.read_chunk(path,offset=0,limit=262144)
            raw=base64.b64decode(r["content_base64"])
            txt=raw.decode("utf-8-sig",errors="replace")
            x["text_sha256"]=hashlib.sha256(raw).hexdigest()
            x["bytes_read"]=len(raw)
            x["anchors"]=[]
            for m in re.finditer(r'<a\b[^>]*>.*?</a>',txt,re.I|re.S):
                s0=m.group(0)
                if 'class="btn btn--shine"' in s0 and re.search(r'>\s*Подробнее\s*<',s0,re.I):
                    pos=m.start()
                    x["anchors"].append({"offset":pos,"tag":s0[:400],"context":txt[max(0,pos-800):min(len(txt),m.end()+300)]})
            # Find cards/proposal links and review section
            for term in ["href=\"#contacts\"","id=\"reviews\"","review-track"]:
                x.setdefault("term_offsets",{})[term]=[m.start() for m in list(re.finditer(re.escape(term),txt,re.I))[:40]]
            x["reviews_section_context"]=None
            pos=txt.find('id="reviews"')
            if pos>=0:
                x["reviews_section_context"]=txt[max(0,pos-200):min(len(txt),pos+1200)]
        except Exception as e:x["read_error"]=type(e).__name__+": "+str(e)[:300]
    result["paths"][path]=x
try: result["root_entries"]=api.list_dir("",limit=1000,cursor=0)
except Exception as e:result["root_entries_error"]=type(e).__name__+": "+str(e)[:250]
try: result["otzyvy_entries"]=api.list_dir("otzyvy",limit=1000,cursor=0)
except Exception as e:result["otzyvy_entries_error"]=type(e).__name__+": "+str(e)[:250]
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"reviews-file-location-diagnostic.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_FILE_LOCATION_DIAGNOSTIC")
print(json.dumps(result,ensure_ascii=False,indent=2))