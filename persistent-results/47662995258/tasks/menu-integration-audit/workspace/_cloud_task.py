from __future__ import annotations
import os,json,re
from pathlib import Path
import sys
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
s=api.read_bytes("site-header.php").decode("utf-8-sig")
def around(term,before=700,after=1200,occ=0):
    hits=[m.start() for m in re.finditer(re.escape(term),s)]
    if not hits:return None
    p=hits[occ]
    return {"offset":p,"excerpt":s[max(0,p-before):p+after]}
styles=[m.start() for m in re.finditer(r"</style\s*>",s,re.I)]
scripts=[m.start() for m in re.finditer(r"<script\b",s,re.I)]
script_ends=[m.start() for m in re.finditer(r"</script\s*>",s,re.I)]
result={
 "size":len(s),"sha256":api.hash("site-header.php").get("sha256"),
 "style_close_count":len(styles),"style_closes":[{"offset":p,"excerpt":s[max(0,p-450):p+80]} for p in styles[-5:]],
 "script_open_count":len(scripts),"script_close_count":len(script_ends),
 "script_open_positions":scripts[-15:],"script_close_positions":script_ends[-15:],
 "last_5000":s[-5000:],
 "menu_start":around('<div class="mega-menu"',200,1300),
 "menu_grid":around('<div class="mega-menu__grid">',300,1700),
 "menu_bottom":around('class="mega-menu__bottom"',300,1600),
 "services_nav":around('class="nav-services"',300,1300),
 "old_menu_css":around('.mega-menu__grid',800,1600,0),
 "menu_marker":around('modern, readable mega-menu',200,1500)
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"integration-points.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in result.items() if k not in {"last_5000","old_menu_css","menu_start","menu_grid","menu_bottom","services_nav","menu_marker"}},ensure_ascii=False,indent=2))
for k in ["menu_start","menu_grid","menu_bottom","services_nav","old_menu_css","menu_marker"]:
 print("\n---"+k+"---")
 print(json.dumps(result[k],ensure_ascii=False))
print("\n---last_5000---\n"+result["last_5000"])
