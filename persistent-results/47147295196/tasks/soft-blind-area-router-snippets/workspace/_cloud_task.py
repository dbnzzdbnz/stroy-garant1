from pathlib import Path
import json, os, re, sys, hashlib
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
targets=["site-page-router.php","page-template.php","css/service-pages.css","js/contact-ui.js","site-header.php","site-footer.php"]
report={}
for p in targets:
    if not api.exists(p): continue
    st=api.stat(p); raw=api.read_bytes(p)
    report[p]={"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"modified":st.get("modified") or st.get("modified_at") or st.get("mtime")}
router=api.read_bytes("site-page-router.php").decode("utf-8-sig",errors="replace")
patterns=[
 "if (($service['slug'] ?? '') === 'vertikalnoe-proektirovanie')",
 "snos-starykh-domov",
 "myagkaya-otmostka-vokrug-doma",
 "pageHeroEyebrow = 'СТРОЙ ГАРАНТ · РАЗДЕЛ ГОТОВИТСЯ'",
 "$pageBodyHtml = ''",
]
snippets={}
for key in patterns:
    positions=[m.start() for m in re.finditer(re.escape(key),router)]
    snippets[key]=[]
    for pos in positions[:10]:
        snippets[key].append(router[max(0,pos-1800):min(len(router),pos+9000)])
template=api.read_bytes("page-template.php").decode("utf-8-sig",errors="replace")
report["page-template.php"]["excerpt"]=template[:9000]
css=api.read_bytes("css/service-pages.css").decode("utf-8-sig",errors="replace")
selectors=[".sg-service-content",".sg-service-page",".sg-service-hero",".sg-service-faq"]
css_snippets={}
for sel in selectors:
    m=re.search(re.escape(sel),css)
    css_snippets[sel]=css[max(0,m.start()-250):m.start()+1600] if m else None
out={"status":"success","mode":"read_only","files":report,"router_snippets":snippets,"css_snippets":css_snippets,"note":"Read-only inspection; no files or database modified."}
a=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);a.mkdir(parents=True,exist_ok=True)
(a/"soft-blind-area-router-snippets.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
for k,v in snippets.items():
    print("\n=== MATCH "+k+" ("+str(len(v))+") ===")
    for s in v: print(s[:7000])
print("\n=== PAGE TEMPLATE ===\n"+template[:8000])
print("\n=== CSS ===\n"+json.dumps(css_snippets,ensure_ascii=False))
print("ROUTER_SNIPPETS=SUCCESS")
