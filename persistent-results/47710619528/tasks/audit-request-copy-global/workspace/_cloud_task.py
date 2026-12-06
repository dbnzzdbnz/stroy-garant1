from __future__ import annotations
import base64, hashlib, json, os, re, urllib.request
from pathlib import Path
from sandbox.site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if not isinstance(features, dict):
    features = {}
handler_caps = handler.get("capabilities", {}) if isinstance(handler, dict) else {}
handler_meta = handler_caps.get("handler", {}) if isinstance(handler_caps, dict) else {}
db = {"configured": features.get("database") is True, "checked": False, "connected": None}
if db["configured"]:
    db_ping = api.db_ping()
    db.update({"checked": True, "connected": db_ping.get("connected") is True})
if not isinstance(ping, dict) or not isinstance(caps, dict):
    raise RuntimeError("Site Handler preflight did not return valid responses")

phrase = "Обсудим задачу, условия объекта и подходящий состав работ — без лишних операций в смете."
walk = api.walk_all("", limit=500, max_depth=30, max_entries=150000, include_hidden=False)
def item_path(item):
    for key in ("path", "relative_path", "name"):
        value = item.get(key) if isinstance(item, dict) else None
        if isinstance(value, str) and value:
            return value
    return ""
def item_size(item):
    for key in ("size", "bytes", "size_bytes"):
        value = item.get(key) if isinstance(item, dict) else None
        if isinstance(value, int):
            return value
    return 0
text_items = []
for item in walk:
    path = item_path(item)
    if path.lower().endswith((".php", ".html", ".htm", ".css", ".js")):
        size = item_size(item)
        if size <= 3 * 1024 * 1024:
            text_items.append((path, size))
matches = []
css_files = []
read_errors = []
for path, size in text_items:
    try:
        raw = api.read_bytes(path)
        text = raw.decode("utf-8-sig", errors="replace")
        if phrase in text:
            at = text.find(phrase)
            matches.append({"path": path, "size": size, "context": text[max(0,at-700):min(len(text),at+len(phrase)+400)]})
        if path.lower().endswith(".css") and ("sg-service-request__visual-copy" in text or "sg-service-request" in text):
            css_files.append({"path": path, "size": size, "mentions_visual_copy": "sg-service-request__visual-copy" in text,
                              "selectors": re.findall(r"[^{}]*sg-service-request[^{}]*\{[^{}]*\}", text, flags=re.I)[:30]})
    except Exception as exc:
        read_errors.append({"path": path, "error": type(exc).__name__ + ": " + str(exc)[:180]})

url = "https://stroy-garant1.ru/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukhod-za-gazonom/"
http_page = {"url": url, "status": None, "phrase_present": False, "block_context": ""}
try:
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 CloudSandboxAudit/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read(4 * 1024 * 1024).decode("utf-8", errors="replace")
        http_page["status"] = resp.status
        http_page["phrase_present"] = phrase in body
        idx = body.find(phrase)
        if idx >= 0:
            http_page["block_context"] = body[max(0,idx-900):idx+len(phrase)+500]
except Exception as exc:
    http_page["error"] = type(exc).__name__ + ": " + str(exc)[:240]

report = {
 "status":"success",
 "preflight":{"handler_version":handler_meta.get("version") if isinstance(handler_meta,dict) else None,
              "site_files_api_reachable":True, "credentials_emitted":False,
              "database":db, "database_modified":False, "site_files_modified":False,
              "available_features":sorted(k for k,v in features.items() if v is True)},
 "inventory":{"total_items":len(walk),"text_files_scanned":len(text_items),
              "read_errors_count":len(read_errors),"read_errors":read_errors[:50]},
 "phrase":phrase, "source_matches":matches[:100], "source_match_count":len(matches),
 "css_files":css_files[:100], "css_file_count":len(css_files), "target_page":http_page
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"request-copy-global-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("REQUEST_COPY_AUDIT=SUCCESS")
print(json.dumps({k:v for k,v in report.items() if k not in ("source_matches","css_files","inventory")},ensure_ascii=False,indent=2))
print("INVENTORY",json.dumps(report["inventory"],ensure_ascii=False))
print("SOURCE_MATCHES",json.dumps(report["source_matches"][:20],ensure_ascii=False))
print("CSS_RULES",json.dumps(report["css_files"][:20],ensure_ascii=False))
