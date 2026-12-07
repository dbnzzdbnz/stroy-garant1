from __future__ import annotations
import os, sys, json, re, hashlib, html
from pathlib import Path

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
handler_caps = api.handler_capabilities()
caps = api.capabilities(refresh=True)
items = api.walk_all("", limit=500, max_depth=18, max_entries=150000, include_hidden=True)

out = {
    "status": "success",
    "handler_capabilities": handler_caps,
    "site_capabilities": caps,
    "inventory_count": len(items),
    "inventory_sample": items[:30],
    "scan_terms": ["демонстр", "demonstrat", "demo"],
    "matches": [],
    "unreadable": [],
    "files_scanned": 0,
    "bytes_scanned": 0
}

text_ext = {".php",".phtml",".html",".htm",".shtml",".inc",".tpl",".twig",".js",".css",".json",".txt",".md",".xml",".svg",".webmanifest"}
needles = re.compile(r"демонстр|demonstrat|\\bdemo\\b|demo[-_ ]?(?:review|label|content|text|card)", re.I)
for item in items:
    if not isinstance(item, dict):
        continue
    path = item.get("path") or item.get("relative_path") or item.get("name")
    typ = str(item.get("type") or item.get("kind") or item.get("entry_type") or "").lower()
    is_dir = item.get("is_dir") is True or typ in {"dir","directory"}
    if not isinstance(path, str) or is_dir:
        continue
    suffix = Path(path).suffix.lower()
    if suffix not in text_ext:
        continue
    size = item.get("size_bytes", item.get("size", 0))
    if isinstance(size, bool) or not isinstance(size, int):
        size = 0
    if size > 5_000_000:
        out["unreadable"].append({"path":path,"reason":"over_5MB","size":size})
        continue
    try:
        raw = api.read_bytes(path)
        out["files_scanned"] += 1
        out["bytes_scanned"] += len(raw)
        if b"\\x00" in raw[:4096]:
            continue
        text = raw.decode("utf-8-sig", errors="replace")
        decoded = html.unescape(text)
        for m in needles.finditer(decoded):
            start=max(0,m.start()-280); end=min(len(decoded),m.end()+350)
            out["matches"].append({
                "path":path,
                "term":m.group(0),
                "offset":m.start(),
                "snippet":decoded[start:end].replace("\\r","")
            })
    except Exception as e:
        out["unreadable"].append({"path":path,"reason":type(e).__name__,"detail":str(e)[:250]})

artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
(artifacts/"live-site-content-audit.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({
    "status":out["status"],
    "inventory_count":out["inventory_count"],
    "files_scanned":out["files_scanned"],
    "bytes_scanned":out["bytes_scanned"],
    "matches_count":len(out["matches"]),
    "matches":out["matches"][:150],
    "unreadable_count":len(out["unreadable"]),
    "unreadable":out["unreadable"][:50],
    "handler_features":handler_caps.get("features") if isinstance(handler_caps,dict) else None,
    "site_features":caps.get("features") if isinstance(caps,dict) else None,
    "inventory_sample":items[:10]
},ensure_ascii=False,indent=2))
print("TASK_FINISHED")
