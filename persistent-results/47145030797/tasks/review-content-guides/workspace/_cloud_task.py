from pathlib import Path
import json
import os
import re
import hashlib
from collections import Counter, defaultdict
from urllib.parse import urlparse
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
root = api.list_dir("", limit=500)
root_entries = root.get("entries") or root.get("items") or root.get("files") or []
root_names = {x.get("name") or x.get("path","").split("/")[-1] for x in root_entries if isinstance(x,dict)}

targets = ["page-checklist.html", "seo_standard_stroy_garant.md", "sitemap.xml"]
if "service-pages.json" in root_names:
    targets.append("service-pages.json")

documents = {}
metadata = {}
for path in targets:
    stat = api.stat(path)
    raw = api.read_bytes(path)
    text = raw.decode("utf-8-sig", errors="replace")
    documents[path] = text
    metadata[path] = {
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "modified": stat.get("modified") or stat.get("modified_at") or stat.get("mtime"),
        "type": stat.get("type"),
    }

html = documents["page-checklist.html"]
match = re.search(r'<script\b[^>]*\bid=["\']page-data["\'][^>]*>(.*?)</script\s*>', html, re.I | re.S)
if not match:
    raise RuntimeError("The page-checklist.html page-data JSON block was not found.")
page_data = json.loads(match.group(1).strip())
if not isinstance(page_data, list):
    raise RuntimeError("The page checklist data is not a JSON array.")

def norm_url(value):
    if not isinstance(value, str) or not value:
        return None
    parsed = urlparse(value)
    return (parsed.path.rstrip("/") or "/").lower()

sitemap_urls = []
if "sitemap.xml" in documents:
    sitemap_urls = re.findall(r"<loc>\s*(.*?)\s*</loc>", documents["sitemap.xml"], re.I | re.S)
sitemap_paths = {norm_url(x) for x in sitemap_urls if norm_url(x)}

checklist = []
for item in page_data:
    if not isinstance(item, dict):
        continue
    url = item.get("url") or ""
    path = norm_url(url)
    listed = bool(item.get("in_sitemap")) or (path in sitemap_paths if path else False)
    checklist.append({
        "title": item.get("title"),
        "url": url,
        "kind": item.get("kind"),
        "category": item.get("category"),
        "group": item.get("group"),
        "http_snapshot": item.get("http"),
        "probe_error": item.get("probe_error"),
        "detected": item.get("detected"),
        "in_sitemap": listed,
    })

detected_counts = Counter(str(x["detected"] or "unknown") for x in checklist)
kind_counts = Counter(str(x["kind"] or "unknown") for x in checklist)
category_counts = Counter(str(x["category"] or "Без категории") for x in checklist)
http_counts = Counter(str(x["http_snapshot"] if x["http_snapshot"] is not None else "not_checked") for x in checklist)
sitemap_count = sum(1 for x in checklist if x["in_sitemap"])
missing_candidates = [x for x in checklist if x["detected"] in ("missing","unknown") or x["http_snapshot"] != 200 or x["probe_error"]]
out_of_sitemap = [x for x in checklist if not x["in_sitemap"] and x["http_snapshot"] == 200]

seo = documents["seo_standard_stroy_garant.md"]
seo_headings = [line.strip() for line in seo.splitlines() if re.match(r"^#{1,4}\s+", line)]
seo_rules = [line.strip() for line in seo.splitlines() if re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", line)]

registry = None
if "service-pages.json" in documents:
    try:
        registry = json.loads(documents["service-pages.json"])
    except json.JSONDecodeError:
        registry = {"parse_error": True, "text_excerpt": documents["service-pages.json"][:3000]}

report = {
    "status": "success",
    "mode": "read_only",
    "site_domain": "stroy-garant1.ru",
    "files": metadata,
    "checklist": {
        "total_pages": len(checklist),
        "detected_status_counts": dict(detected_counts),
        "kind_counts": dict(kind_counts),
        "category_counts": dict(category_counts),
        "http_snapshot_counts": dict(http_counts),
        "in_sitemap_count": sitemap_count,
        "not_in_sitemap_count": len(checklist) - sitemap_count,
        "missing_or_unverified_count": len(missing_candidates),
        "pages": checklist,
        "missing_or_unverified": missing_candidates,
        "http_200_not_in_sitemap": out_of_sitemap,
    },
    "sitemap": {
        "url_count": len(sitemap_urls),
        "urls": sitemap_urls,
    },
    "seo_standard": {
        "characters": len(seo),
        "headings": seo_headings,
        "list_rule_count": len(seo_rules),
        "text": seo,
    },
    "service_pages_registry": registry,
    "caveats": [
        "The checklist embedded page-data is a point-in-time site scan; its interactive localStorage checkmarks are browser-local and are not readable through Site Handler.",
        "A page returning HTTP 200 but missing from sitemap is not automatically considered unfinished; content completeness and internal linking must be assessed separately.",
        "This task only read site files and metadata; it did not write, delete, publish, or modify site files or database records."
    ],
}
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
(artifacts / "content-guides-review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
lines = [
    "# Read-only review: page checklist and SEO standard",
    "",
    f"- Domain: {report['site_domain']}",
    f"- Checklist pages: {len(checklist)}",
    f"- Checklist detected status: {json.dumps(dict(detected_counts), ensure_ascii=False)}",
    f"- Checklist kind counts: {json.dumps(dict(kind_counts), ensure_ascii=False)}",
    f"- Pages found in sitemap: {sitemap_count}/{len(checklist)}",
    f"- Sitemap URLs: {len(sitemap_urls)}",
    f"- SEO standard: {len(seo)} characters, {len(seo_headings)} headings, {len(seo_rules)} list rules",
    "",
    "## SEO standard headings",
    *[f"- {h}" for h in seo_headings],
    "",
    "## Pages needing verification",
    *([f"- {x['title']} — {x['url']} (detected={x['detected']}, HTTP snapshot={x['http_snapshot']}, error={x['probe_error']})" for x in missing_candidates] or ["- No page has a missing/unverified snapshot flag."]),
    "",
    "## HTTP 200 pages absent from sitemap",
    *([f"- {x['title']} — {x['url']}" for x in out_of_sitemap] or ["- None."]),
    "",
    "## Full SEO standard",
    seo,
    "",
    "## Safety",
    "Read-only task. No site files or database records were modified.",
]
(artifacts / "content-guides-review.md").write_text("\n".join(lines), encoding="utf-8")
print("CONTENT_GUIDES_REVIEW=SUCCESS")
print("CHECKLIST_TOTAL=" + str(len(checklist)))
print("DETECTED=" + json.dumps(dict(detected_counts), ensure_ascii=True))
print("IN_SITEMAP=" + str(sitemap_count) + "/" + str(len(checklist)))
print("SITEMAP_URLS=" + str(len(sitemap_urls)))
print("SEO_HEADINGS=" + str(len(seo_headings)))
print("MISSING_OR_UNVERIFIED=" + str(len(missing_candidates)))
print("HTTP_200_NOT_IN_SITEMAP=" + str(len(out_of_sitemap)))
print("SEO_STANDARD_BEGIN")
print(seo[:12000])
print("SEO_STANDARD_END")
