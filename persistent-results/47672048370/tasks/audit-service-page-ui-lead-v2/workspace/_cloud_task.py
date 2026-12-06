from __future__ import annotations
import os, sys, json, hashlib
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru/"
TEST_URL = SITE + "uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/?leadblock-audit=20261206"
api = SiteFilesApiClient.from_environment()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
walk = api.walk_all("", limit=500, max_depth=8, max_entries=40000, include_hidden=False)
entries = [x for x in walk if isinstance(x, dict)]
paths = sorted(
    str(x.get("path", "")) for x in entries
    if str(x.get("type", x.get("kind", ""))).lower() in {"file", "f"}
    and str(x.get("path", ""))
)
ext_counts = {}
for path in paths:
    ext = Path(path).suffix.lower() or "[none]"
    ext_counts[ext] = ext_counts.get(ext, 0) + 1
image_paths = [p for p in paths if Path(p).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".avif"}]
relevant_paths = [
    p for p in paths
    if Path(p).suffix.lower() in {".php", ".css", ".js", ".html"}
    and any(k in p.lower() for k in ("service", "router", "form", "contact", "lead", "header", "layout", "template", "mail", "callback", "internal", "style", "enhance"))
]
relevant_paths = sorted(set(relevant_paths + [p for p in paths if p.lower() in {
    "site-page-router.php", "site-header.php", "index.php", "css/service-pages.css",
    "css/style.css", "css/internal-pages.css", "css/site-enhancements.css",
    "js/site.js", "js/main.js", "js/forms.js"
}]))
tokens = ["sg-lead", "<form", "sg-svg", "<details", "summary", "consent", "privacy", "agreement", "checkbox", "formaction", "form-handler", "sendmail", "mail("]
source_matches = []
read_errors = []
for path in relevant_paths[:260]:
    try:
        raw = api.read_bytes(path)
        if len(raw) > 2_500_000:
            continue
        txt = raw.decode("utf-8-sig", errors="replace")
        found = []
        lower = txt.lower()
        for token in tokens:
            start = 0
            while len(found) < 16:
                idx = lower.find(token.lower(), start)
                if idx < 0:
                    break
                a, b = max(0, idx - 500), min(len(txt), idx + 1300)
                found.append({"token": token, "offset": idx, "context": txt[a:b]})
                start = idx + len(token)
            if len(found) >= 16:
                break
        if found:
            source_matches.append({"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "matches": found[:16]})
    except Exception as exc:
        read_errors.append({"path": path, "error": repr(exc)[:180]})

browser_report = {"test_url": TEST_URL}
browser_errors = []
screens = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    for label, width, height, mobile in [("desktop", 1440, 1050, False), ("mobile", 390, 844, True)]:
        page = browser.new_page(viewport={"width": width, "height": height}, is_mobile=mobile, has_touch=mobile)
        page.on("pageerror", lambda e: browser_errors.append(str(e)[:220]))
        response = page.goto(TEST_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(900)
        data = {"http": response.status if response else None, "title": page.title()}
        if response and response.status == 200:
            data["lead_blocks"] = page.locator(".sg-lead").count()
            data["lead_metrics"] = page.locator(".sg-lead").evaluate_all("""els => els.map(el => {
              const r=el.getBoundingClientRect(), p=el.parentElement?.getBoundingClientRect(), s=getComputedStyle(el);
              return {class:el.className,width:+r.width.toFixed(1),parentWidth:p?+p.width.toFixed(1):null,
                left:+r.left.toFixed(1),parentLeft:p?+p.left.toFixed(1):null,display:s.display,
                widthCSS:s.width,maxWidth:s.maxWidth,boxSizing:s.boxSizing,margin:s.margin};
            })""")
            data["forms"] = page.locator("form").evaluate_all("""forms => forms.map(f => ({
              id:f.id, class:f.className, action:f.getAttribute('action'), method:f.getAttribute('method')||'get',
              enctype:f.getAttribute('enctype'), submitter:f.querySelector('button[type=submit],input[type=submit]')?.innerText||f.querySelector('button[type=submit],input[type=submit]')?.value||null,
              fields:Array.from(f.querySelectorAll('input,textarea,select,button')).filter(x=>x.type!=='hidden').map(x=>({
                tag:x.tagName.toLowerCase(),type:x.type||null,name:x.name||null,id:x.id||null,
                required:x.required||false,placeholder:x.placeholder||null,
                label:(x.labels&&x.labels.length)?Array.from(x.labels).map(l=>l.innerText.trim()).join(' '):null,
                text:x.tagName==='BUTTON'?x.innerText.trim().slice(0,80):null
              })),
              consent:f.querySelectorAll('input[type=checkbox]').length,
              dataAttrs:Array.from(f.attributes).filter(a=>a.name.startsWith('data-')).reduce((o,a)=>(o[a.name]=a.value,o),{})
            }))""")
            data["details"] = page.locator("details summary").evaluate_all("""els => els.slice(0,16).map(el => {
              const r=el.getBoundingClientRect(),s=getComputedStyle(el),b=getComputedStyle(el,'::before'),a=getComputedStyle(el,'::after');
              return {text:el.innerText.trim().slice(0,120),html:el.innerHTML.slice(0,900),
                width:+r.width.toFixed(1),font:s.fontFamily,before:{content:b.content,background:b.backgroundImage},
                after:{content:a.content,background:a.backgroundImage},svgCount:el.querySelectorAll('svg').length};
            })""")
            data["sg_svg"] = page.locator("svg.sg-svg").evaluate_all("""els => els.slice(0,12).map(el => ({
              html:el.outerHTML.slice(0,900),parent:(el.parentElement?.innerText||'').trim().slice(0,140),
              width:getComputedStyle(el).width,height:getComputedStyle(el).height,color:getComputedStyle(el).color
            }))""")
            data["service_page_dom_markers"] = {
                "sg_service_main": page.locator(".sg-service-main").count(),
                "sg_service_layout": page.locator(".sg-service-layout").count(),
                "sg_service_page_intro": page.locator(".sg-service-page-intro").count()
            }
            data["contact_links"] = page.locator("a[href]").evaluate_all("""els => els.map(a => ({text:(a.innerText||'').trim(),href:a.href})).filter(x=>/контакт|заяв|обратн|связ/i.test(x.text+' '+x.href)).slice(0,15)""")
            if mobile:
                data["horizontal_overflow"] = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
            fn = Path(os.environ["CLOUD_TASK_ARTIFACTS"]) / f"service-page-{label}-audit.png"
            fn.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(fn), full_page=False)
            screens.append(fn.name)
        browser_report[label] = data
        page.close()
    browser.close()

report = {
    "status": "service_page_ui_audit_complete", "site": "stroy-garant1.ru",
    "handler_features": features, "file_count": len(paths), "extension_counts": ext_counts,
    "image_asset_count": len(image_paths), "image_asset_paths": image_paths[:160],
    "relevant_source_file_count": len(relevant_paths), "source_matches": source_matches,
    "read_errors": read_errors[:20], "browser": browser_report,
    "browser_js_errors": browser_errors, "screenshots": screens
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "service-page-ui-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if not any(v.get("http") == 200 for v in browser_report.values()):
    raise SystemExit("Service-page audit URL did not return HTTP 200.")
