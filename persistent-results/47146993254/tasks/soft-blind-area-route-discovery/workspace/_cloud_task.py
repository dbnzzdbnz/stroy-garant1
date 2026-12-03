from pathlib import Path
import json, os, re, sys, hashlib
helpers=os.environ.get("CLOUD_SANDBOX_HELPERS")
if helpers: sys.path.insert(0,helpers)
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
root=api.list_dir("",limit=500)
root_items=root.get("items") or root.get("entries") or root.get("files") or []
root_names=[x.get("name") or x.get("path","").split("/")[-1] for x in root_items if isinstance(x,dict)]
wanted=["service-pages.json","site-page-router.php","page-template.php","site-header.php","site-footer.php","css/service-pages.css","js/contact-ui.js","robots.txt","sitemap.xml"]
docs={}
meta={}
for p in wanted:
    if api.exists(p):
        st=api.stat(p); raw=api.read_bytes(p)
        if len(raw)<=2*1024*1024:
            docs[p]=raw.decode("utf-8-sig",errors="replace")
            meta[p]={"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"modified":st.get("modified") or st.get("modified_at") or st.get("mtime")}
tree=[]
try:
    tree=api.walk_all("uslugi/blagoustroystvo/otmostka-vokrug-doma",limit=500,max_depth=8,max_entries=2000)
except Exception as e:
    tree=[{"walk_error":type(e).__name__+":"+str(e)}]
relevant=[]
for x in tree:
    p=x.get("path","")
    if "myagkaya-otmostka-vokrug-doma" in p or "otmostka" in p.lower() or x.get("walk_error"):
        relevant.append(x)
routes=None
if "service-pages.json" in docs:
    try:
        routes=json.loads(docs["service-pages.json"])
    except Exception as e:
        routes={"parse_error":str(e)}
hits=[]
def scan(obj,path="$"):
    if isinstance(obj,dict):
        s=json.dumps(obj,ensure_ascii=False)
        if "myagkaya-otmostka-vokrug-doma" in s:
            hits.append({"path":path,"record":obj})
        for k,v in obj.items(): scan(v,path+"."+str(k))
    elif isinstance(obj,list):
        for i,v in enumerate(obj): scan(v,f"{path}[{i}]")
if routes is not None: scan(routes)
router_info={}
for p in ("site-page-router.php","page-template.php","css/service-pages.css"):
    if p in docs:
        text=docs[p]
        router_info[p]={
            "length":len(text),
            "matches":[text[max(0,m.start()-250):min(len(text),m.end()+350)] for m in list(re.finditer(r"service-pages|page-template|service-content|content_html|body_html|page-data|robots|canonical",text,re.I))[:30]]
        }
out={
 "status":"success","mode":"read_only","root_names":root_names,
 "files":meta,"tree_entries":relevant,"route_hits":hits,"router_excerpts":router_info,
 "note":"No site files or database records were modified."
}
a=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);a.mkdir(parents=True,exist_ok=True)
(a/"soft-blind-area-route-discovery.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print("ROUTE_DISCOVERY=SUCCESS")
print("ROOT_FILES="+json.dumps(root_names,ensure_ascii=False))
print("TREE_MATCHES="+json.dumps(relevant,ensure_ascii=False))
print("ROUTE_HITS="+json.dumps(hits,ensure_ascii=False)[:12000])
print("ROUTER_INFO="+json.dumps(router_info,ensure_ascii=False)[:12000])
