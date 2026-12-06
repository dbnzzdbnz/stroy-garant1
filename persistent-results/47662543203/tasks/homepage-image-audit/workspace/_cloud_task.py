from __future__ import annotations
import os, sys, json, re, hashlib
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
root=api.list_dir("",limit=1000)
entries=root.get("items",[])
paths=[x.get("path") or x.get("name") for x in entries]
root_items=[{"name":x.get("name"),"path":x.get("path"),"type":x.get("type"),"size":x.get("size")} for x in entries]
idx=api.read_bytes("index.php").decode("utf-8-sig")
header=api.read_bytes("site-header.php").decode("utf-8-sig")
terms=["пространство для жизни","создаём пространство","создаем пространство","urban-service-parent","service-grid","service-card","homepage","hero"]
matches={}
for term in terms:
    source=idx.lower()
    positions=[m.start() for m in re.finditer(re.escape(term.lower()),source)]
    matches[term]=[idx[max(0,p-300):p+700] for p in positions[:8]]
includes=[m.group(0) for m in re.finditer(r"(?im)^\s*(?:include|include_once|require|require_once)\s*(?:\(?[^;\r\n]{1,300})",idx)]
# Verify the eight parent-category image paths previously identified from the homepage section.
asset_names=[
"urban-service-parent-01-landscape-design-2026.png",
"urban-service-parent-02-landscape-works-2026.png",
"urban-service-parent-03-engineering-communications-2026.png",
"urban-service-parent-04-greening-2026.png",
"urban-service-parent-05-site-improvement-2026.png",
"urban-service-parent-06-cleanup-clearing-2026.png",
"urban-service-parent-07-demolition-2026.png",
"urban-service-parent-08-engineering-survey-2026.png",
]
asset_results=[]
try:
    asset_dir=api.list_dir("assets",limit=1000)
    asset_map={x.get("name"):x for x in asset_dir.get("items",[])}
except Exception as exc:
    asset_map={}
    asset_error=type(exc).__name__+": "+str(exc)[:200]
else:
    asset_error=None
for name in asset_names:
    path="assets/"+name
    try:
        st=api.stat(path)
        hs=api.hash(path)
        asset_results.append({"path":path,"exists":True,"size":st.get("size"),"sha256":hs.get("sha256")})
    except Exception as exc:
        asset_results.append({"path":path,"exists":False,"error_type":type(exc).__name__,"error":str(exc)[:160]})
# Inspect how the existing header emits leaf services and subgroup links.
child_terms=["Вертикальное проектирование","Устройство дренажа","Посадка деревьев"]
child_contexts={}
for term in child_terms:
    pos=header.find(term)
    child_contexts[term]=header[max(0,pos-260):pos+320] if pos>=0 else None
report={"root_items":root_items,"index_include_statements":includes,"index_matches":matches,
        "expected_parent_images":asset_results,"assets_listing_error":asset_error,
        "header_child_source_contexts":child_contexts,
        "root_php_candidates":[p for p in paths if isinstance(p,str) and p.lower().endswith(".php")]}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"homepage-images-and-includes.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"root_items":root_items,"index_include_statements":includes,"index_match_counts":{k:len(v) for k,v in matches.items()},
                  "image_files":asset_results,"root_php_candidates":report["root_php_candidates"],
                  "assets_listing_error":asset_error},ensure_ascii=False,indent=2))
