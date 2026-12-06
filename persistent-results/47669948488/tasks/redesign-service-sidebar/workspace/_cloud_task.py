from __future__ import annotations
import os, sys, json, re, hashlib, shutil
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru/"
TEST_URL = SITE + "uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/?sidebar-redesign=20261206"
CSS_PATH = "css/service-pages.css"
CSS_MARKER = "SG_SERVICE_SIDEBAR_REDESIGN_2026_12_06"

css_patch = r"""
/* SG_SERVICE_SIDEBAR_REDESIGN_2026_12_06 */
/* Cleaner service navigation hierarchy, wider nested links and clearer active states. */
.sg-service-sidebar:not(.sg-service-sidebar--info) {
  padding: 18px 14px;
  border-color: #dfe8dc;
  border-radius: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #fbfcfa 100%);
  box-shadow: 0 12px 30px rgba(27, 54, 34, .06);
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__heading {
  align-items: center;
  gap: 10px;
  padding-bottom: 12px;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__all {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 9px;
  border: 1px solid #e1eadc;
  border-radius: 999px;
  background: #f5f9f2;
  color: #315b37;
  font-size: 10px;
  line-height: 1;
  transition: background .16s ease, border-color .16s ease, color .16s ease;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__all:hover {
  border-color: #cbdcc3;
  background: #eaf3e5;
  color: #25482e;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__nav {
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
  padding: 11px 0 12px;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category {
  min-width: 0;
  gap: 4px;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__accordion {
  min-width: 0;
  overflow: hidden;
  border: 1px solid #e5ece1;
  border-radius: 12px;
  background: #fff;
  transition: border-color .16s ease, background .16s ease;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__accordion[open] {
  border-color: #d9e6d3;
  background: #f9fcf7;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 9px;
  min-height: 46px;
  padding: 8px 10px;
  border-radius: 10px;
  color: #354a39;
  font-size: 13px;
  line-height: 1.3;
  font-weight: 800;
  cursor: pointer;
  transition: background .16s ease, color .16s ease;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__summary > span:first-child {
  min-width: 0;
  flex: 1 1 auto;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__summary:hover {
  background: #f1f6ee;
  color: #294d32;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__accordion[open] > .sg-service-side-category__summary {
  border-radius: 10px 10px 0 0;
  background: #edf4e9;
  color: #274c30;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__toggle {
  flex: 0 0 28px;
  width: 28px;
  height: 28px;
  border-color: #d9e6d2;
  background: #fff;
  color: #547a45;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__children {
  display: grid;
  gap: 5px;
  min-width: 0;
  padding: 6px 7px 8px;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-group {
  display: grid;
  gap: 3px;
  min-width: 0;
  padding: 0;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-group__title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  min-height: 41px;
  padding: 7px 9px;
  border: 1px solid transparent;
  border-radius: 9px;
  color: #526357;
  font-size: 12px;
  line-height: 1.35;
  font-weight: 700;
  text-decoration: none;
  transition: background .16s ease, border-color .16s ease, color .16s ease, box-shadow .16s ease;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-group__title:hover {
  border-color: #e2ecdc;
  background: #f3f8f0;
  color: #315b37;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-group__title.is-active {
  border-color: #d7e5cf;
  background: #eaf3e6;
  color: #264b30;
  font-weight: 850;
  box-shadow: inset 3px 0 #668b45;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-group__icon {
  flex: 0 0 25px;
  width: 25px;
  height: 25px;
  background: #eef4ea;
  color: #638650;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-group__title.is-active .sg-service-side-group__icon {
  background: #dcebd5;
  color: #315e35;
}

/* The previous 36px/31px left margin was taking width away from the actual service links. */
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 4px;
  min-width: 0;
  margin: 2px 0 6px 8px;
  padding: 7px 0 7px 9px;
  border-left: 2px solid #dce8d6;
  border-radius: 0 10px 10px 0;
  background: #f7faf5;
  list-style: none;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list::before {
  content: "Услуги в разделе";
  display: block;
  margin: 0 0 2px 9px;
  color: #879687;
  font-size: 9px;
  line-height: 1.25;
  font-weight: 850;
  letter-spacing: .075em;
  text-transform: uppercase;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list li {
  min-width: 0;
  margin: 0;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list a {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
  padding: 8px 9px;
  border: 1px solid #e7eee3;
  border-radius: 8px;
  background: rgba(255, 255, 255, .86);
  color: #596b5e;
  font-size: 11.5px;
  line-height: 1.35;
  font-weight: 600;
  text-decoration: none;
  overflow-wrap: anywhere;
  transition: background .16s ease, border-color .16s ease, color .16s ease, box-shadow .16s ease;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list a::before {
  content: "";
  flex: 0 0 6px;
  width: 6px;
  height: 6px;
  margin-top: 5px;
  border-radius: 50%;
  background: #a7ba9b;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list a:hover {
  border-color: #d6e5cf;
  background: #eff6eb;
  color: #294f34;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list a[aria-current="page"] {
  border-color: #ccdfc3;
  background: #e6f0e0;
  color: #23482d;
  font-weight: 850;
  box-shadow: inset 3px 0 #668b45;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list a[aria-current="page"]::before {
  background: #568542;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__extra {
  gap: 6px;
  padding-top: 12px;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__extra a {
  padding: 6px 8px;
  border-radius: 8px;
  color: #627366;
  transition: background .16s ease, color .16s ease;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__extra a:hover {
  background: #f0f6ed;
  color: #315b37;
}
.sg-service-sidebar:not(.sg-service-sidebar--info) :is(.sg-service-side-category__summary, .sg-service-side-group__title, .sg-service-side-service-list a, .sg-service-sidebar__all):focus-visible {
  outline: 2px solid #739b5e;
  outline-offset: 2px;
}
@media (max-width: 640px) {
  .sg-service-sidebar:not(.sg-service-sidebar--info) {
    padding: 15px 12px;
    border-radius: 16px;
  }
  .sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__heading {
    padding-bottom: 10px;
  }
  .sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-sidebar__nav {
    grid-template-columns: minmax(0, 1fr);
    gap: 7px;
    padding: 10px 0;
  }
  .sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__summary {
    min-height: 46px;
    padding: 8px 9px;
  }
  .sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-category__children {
    padding: 5px 6px 8px;
  }
  .sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-group__title {
    min-height: 42px;
    font-size: 13px;
  }
  .sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list {
    margin-left: 5px;
    padding-left: 8px;
  }
  .sg-service-sidebar:not(.sg-service-sidebar--info) .sg-service-side-service-list a {
    padding: 8px 9px;
    font-size: 12px;
    line-height: 1.35;
  }
}
@media (prefers-reduced-motion: reduce) {
  .sg-service-sidebar:not(.sg-service-sidebar--info) * {
    transition: none !important;
  }
}
"""

api = SiteFilesApiClient.from_environment()
css_old = api.read_bytes(CSS_PATH)
css_old_sha = hashlib.sha256(css_old).hexdigest()
if CSS_MARKER.encode("ascii") in css_old:
    raise RuntimeError("The service sidebar redesign marker already exists; refusing duplicate insertion.")

# Find the exact current stylesheet cache-busting reference in PHP sources.
php_files = [
    str(item.get("path", ""))
    for item in api.walk_all("", limit=500, max_depth=7, max_entries=30000, include_hidden=False)
    if isinstance(item, dict)
    and str(item.get("type", item.get("kind", ""))).lower() in {"file", "f"}
    and str(item.get("path", "")).lower().endswith(".php")
    and not any(s in str(item.get("path", "")).lower() for s in ("/config/", "/cloud-agent/", "/backup", "/cache/", "/vendor/"))
]
ref_files = []
version_pattern = re.compile(rb"service-pages\.css\?v=[A-Za-z0-9._-]+")
for path in sorted(php_files):
    try:
        raw = api.read_bytes(path)
    except Exception:
        continue
    if b"service-pages.css" not in raw:
        continue
    old_refs = version_pattern.findall(raw)
    if old_refs:
        ref_files.append({
            "path": path,
            "original_bytes": raw,
            "original_sha256": hashlib.sha256(raw).hexdigest(),
            "old_refs": sorted(set(x.decode("ascii") for x in old_refs)),
        })

if not ref_files:
    raise RuntimeError("Could not locate the PHP cache-busting reference for css/service-pages.css; no files were changed.")
if any(len(x["old_refs"]) != 1 for x in ref_files):
    raise RuntimeError("Found multiple differing service-pages.css cache versions in one PHP file; no files were changed.")

new_css = css_old.rstrip() + b"\n\n" + css_patch.encode("utf-8").lstrip() + b"\n"
new_css_sha = hashlib.sha256(new_css).hexdigest()
if api.hash(CSS_PATH).get("sha256") != css_old_sha:
    raise RuntimeError("css/service-pages.css changed during audit; no files were changed.")

new_ref_files = []
for item in ref_files:
    raw = item["original_bytes"]
    old_ref = item["old_refs"][0]
    new_ref = "service-pages.css?v=20261206-1".encode("ascii")
    new_raw, count = re.subn(re.escape(old_ref.encode("ascii")), new_ref, raw)
    if count < 1:
        raise RuntimeError("The current CSS reference could not be safely replaced in " + item["path"])
    new_ref_files.append({**item, "new_bytes": new_raw, "new_sha256": hashlib.sha256(new_raw).hexdigest(), "replacement_count": count})

report = {
    "status": "preparing",
    "css_path": CSS_PATH,
    "css_old_sha256": css_old_sha,
    "css_new_sha256": new_css_sha,
    "cache_bust_updates": [{"path":x["path"],"old_refs":x["old_refs"],"replacement_count":x["replacement_count"],"old_sha256":x["original_sha256"],"new_sha256":x["new_sha256"]} for x in new_ref_files],
    "database_modified": False,
    "other_site_files_modified": False,
}
changed = []
def restore_all():
    rollback = []
    for item in reversed(changed):
        try:
            if item["path"] == CSS_PATH:
                result = api.write_bytes(item["path"], item["old_bytes"], create_parents=False)
                restored = api.read_bytes(item["path"])
            else:
                backup = item.get("backup_id")
                if backup:
                    result = api.backup_restore(backup, item["path"], expected_target_sha256=item["new_sha256"])
                    restored = api.read_bytes(item["path"])
                else:
                    restored = b""
                    result = {"error":"No verified backup id available"}
            rollback.append({"path":item["path"],"restored":restored == item["old_bytes"],"result":result})
        except Exception as exc:
            rollback.append({"path":item["path"],"error":repr(exc)[:300]})
    return rollback

try:
    if api.hash(CSS_PATH).get("sha256") != css_old_sha:
        raise RuntimeError("CSS file changed immediately before write.")
    css_write = api.write_bytes(CSS_PATH, new_css, create_parents=False)
    css_readback = api.read_bytes(CSS_PATH)
    if css_readback != new_css or hashlib.sha256(css_readback).hexdigest() != new_css_sha:
        raise RuntimeError("CSS readback did not match the written content.")
    changed.append({"path":CSS_PATH,"old_bytes":css_old,"old_sha256":css_old_sha,"new_sha256":new_css_sha,"backup_id":css_write.get("backup")})
    report["css_write"] = css_write

    for item in new_ref_files:
        path = item["path"]
        if api.hash(path).get("sha256") != item["original_sha256"]:
            raise RuntimeError("PHP reference file changed immediately before update: " + path)
        local_copy = Path(os.environ["CLOUD_TASK_ARTIFACTS"]) / ("cache-bust-" + Path(path).name)
        local_copy.parent.mkdir(parents=True, exist_ok=True)
        local_copy.write_bytes(item["new_bytes"])
        if len(item["new_bytes"]) <= 1024 * 1024:
            wr = api.write_bytes(path, item["new_bytes"], create_parents=False)
        else:
            wr = api.upload_file(path, local_copy, overwrite=True, expected_target_sha256=item["original_sha256"], create_parents=False, chunk_bytes=1024 * 1024)
        rb = api.read_bytes(path)
        if rb != item["new_bytes"] or hashlib.sha256(rb).hexdigest() != item["new_sha256"]:
            raise RuntimeError("PHP cache-busting reference readback mismatch: " + path)
        changed.append({"path":path,"old_bytes":item["original_bytes"],"old_sha256":item["original_sha256"],"new_sha256":item["new_sha256"],"backup_id":wr.get("backup")})
        report.setdefault("cache_bust_write_results",[]).append(wr)

    # Confirm the Site Handler backup list contains pre-update versions of all modified files.
    backup_data = api.backup_list(limit=100)
    backup_items = backup_data.get("items", backup_data.get("backups", []))
    backup_checks = []
    for item in changed:
        matched = []
        if isinstance(backup_items, list):
            for b in backup_items:
                if isinstance(b, dict) and b.get("sha256") == item["old_sha256"] and (b.get("original_path") == item["path"] or item["path"] in str(b.get("path",""))):
                    matched.append({k:b[k] for k in ("id","backup_id","original_path","path","sha256","created_at") if k in b})
        if not matched and not item.get("backup_id"):
            raise RuntimeError("A previous-version backup could not be confirmed for " + item["path"])
        backup_checks.append({"path":item["path"],"matches":matched,"write_backup_id":item.get("backup_id")})
    report["backup_checks"] = backup_checks

    # Browser QA on desktop and mobile, verifying actual geometry and navigation.
    browser_results = {}
    js_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        for label,width,height,mobile in [("desktop",1440,1100,False),("mobile",390,844,True)]:
            page = browser.new_page(viewport={"width":width,"height":height},is_mobile=mobile,has_touch=mobile)
            page.on("pageerror", lambda e: js_errors.append(str(e)[:250]))
            response = page.goto(TEST_URL + "-" + label, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(900)
            if response is None or response.status != 200:
                raise RuntimeError(label + " page did not return HTTP 200.")
            sidebar = page.locator(".sg-service-sidebar:not(.sg-service-sidebar--info)")
            if sidebar.count() != 1:
                raise RuntimeError(label + " service sidebar is missing or ambiguous.")
            metrics = sidebar.evaluate("""(root) => {
              const box=(e)=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {x:r.x,width:r.width,height:r.height,margin:s.margin,padding:s.padding,display:s.display,grid:s.gridTemplateColumns,gap:s.gap,border:s.border,bg:s.backgroundColor};};
              const list=root.querySelector('.sg-service-side-service-list');
              const group=root.querySelector('.sg-service-side-group__title');
              const links=list?Array.from(list.querySelectorAll('a')):[];
              return {
                root:box(root),
                categoryCount:root.querySelectorAll('.sg-service-side-category__summary').length,
                groupCount:root.querySelectorAll('.sg-service-side-group__title').length,
                currentGroupCount:root.querySelectorAll('.sg-service-side-group__title.is-active').length,
                serviceListCount:root.querySelectorAll('.sg-service-side-service-list').length,
                activeServiceCount:root.querySelectorAll('.sg-service-side-service-list a[aria-current="page"]').length,
                firstGroup:group?box(group):null,
                firstServiceList:list?box(list):null,
                firstServiceLinks:links.slice(0,8).map(a=>({text:(a.innerText||'').trim(),...box(a),current:a.getAttribute('aria-current')})),
                serviceListTitle:list?getComputedStyle(list,'::before').content:null
              };
            }""")
            if metrics["categoryCount"] != 8:
                raise RuntimeError(label + " category count changed: " + str(metrics["categoryCount"]))
            if metrics["groupCount"] != 25:
                raise RuntimeError(label + " subcategory count changed: " + str(metrics["groupCount"]))
            if metrics["currentGroupCount"] != 1:
                raise RuntimeError(label + " active group state was lost.")
            if metrics["serviceListCount"] < 1 or metrics["activeServiceCount"] != 1:
                raise RuntimeError(label + " active nested service list/current link is not present.")
            ul = metrics["firstServiceList"]
            if not ul or ul["width"] < (metrics["firstGroup"]["width"] - 25):
                raise RuntimeError(label + " nested service list is still compressed; geometry: " + json.dumps(ul))
            if "Услуги" not in str(metrics["serviceListTitle"]):
                raise RuntimeError(label + " nested list section label did not render.")
            overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
            if mobile and overflow:
                raise RuntimeError("Mobile page has horizontal overflow.")
            shot = Path(os.environ["CLOUD_TASK_ARTIFACTS"]) / ("service-sidebar-" + label + "-after.png")
            sidebar.screenshot(path=str(shot))
            browser_results[label] = {"http":response.status,"metrics":metrics,"horizontal_overflow":overflow,"screenshot":shot.name}
            page.close()
        browser.close()
    if js_errors:
        raise RuntimeError("Browser JavaScript errors detected: " + repr(js_errors[:5]))
    report.update({
        "status":"success",
        "final_css_sha256":hashlib.sha256(api.read_bytes(CSS_PATH)).hexdigest(),
        "browser":browser_results,
        "browser_js_errors":js_errors,
        "changed_files":[x["path"] for x in changed],
        "database_modified":False,
        "other_site_files_modified":False,
    })
except Exception as exc:
    report["status"] = "failed"
    report["error"] = repr(exc)[:1000]
    report["rollback"] = restore_all()
    report["final_hashes"] = {}
    for item in changed:
        try:
            report["final_hashes"][item["path"]] = api.hash(item["path"]).get("sha256")
        except Exception:
            pass
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "service-sidebar-redesign.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    raise SystemExit(1)

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "service-sidebar-redesign.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=True, indent=2))
