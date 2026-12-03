from pathlib import Path
import json, os, re, sys, hashlib
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("site-page-router.php")
text=raw.decode("utf-8-sig",errors="replace")
needles=["myagkaya-otmostka-vokrug-doma","$pageBodyHtml","$main","page-template.php","require __DIR__"]
matches={}
for n in needles:
    poss=[m.start() for m in re.finditer(re.escape(n),text)]
    matches[n]=[]
    for p in poss[-25:]:
        matches[n].append({"offset":p,"context":text[max(0,p-700):min(len(text),p+1800)]})
# Isolate actual target if block (find conditional and brace-balance)
key="if (($service['slug'] ?? '') === 'myagkaya-otmostka-vokrug-doma')"
start=text.find(key)
target=""
if start>=0:
    brace=text.find("{",start); depth=0; quote=None; esc=False
    for i in range(brace,len(text)):
        ch=text[i]
        if quote:
            if esc: esc=False
            elif ch=="\\": esc=True
            elif ch==quote: quote=None
            continue
        if ch in ("'",'"'): quote=ch; continue
        if ch=="{": depth+=1
        elif ch=="}":
            depth-=1
            if depth==0:
                target=text[start:i+1]
                break
out={"status":"success","site_file_sha256":hashlib.sha256(raw).hexdigest(),"size":len(raw),"target_branch":target,"matches":matches,"file_tail":text[-16000:],"note":"Read-only trace; no site file changes."}
a=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);a.mkdir(parents=True,exist_ok=True)
(a/"soft-blind-area-router-variable-trace.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print("MATCH_COUNTS="+json.dumps({k:len(v) for k,v in matches.items()},ensure_ascii=True))
print("TARGET_BRANCH_BEGIN\n"+target[:18000]+"\nTARGET_BRANCH_END")
print("PAGEBODY_CONTEXT="+json.dumps(matches["$pageBodyHtml"][-20:],ensure_ascii=False)[:18000])
print("ROUTER_TAIL_BEGIN\n"+text[-12000:]+"\nROUTER_TAIL_END")
print("VARIABLE_TRACE=SUCCESS")
