from __future__ import annotations
import os,sys,json,re,hashlib,time
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
BASE="https://stroy-garant1.ru"
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("service-pages.json")
registry=json.loads(raw.decode("utf-8-sig"))
targets=[]
for ci,cat in enumerate(registry.get("categories",[])):
    if isinstance(cat.get("url"),str):
        targets.append({"kind":"category","category":cat.get("title"),"slug":cat.get("slug"),"title":cat.get("title"),"url":BASE+cat["url"]})
    for gi,group in enumerate(cat.get("groups",[])):
        if isinstance(group.get("url"),str):
            targets.append({"kind":"group","category":cat.get("title"),"slug":group.get("slug"),"title":group.get("title"),"url":BASE+group["url"]})
        for service in group.get("services",[]):
            if isinstance(service.get("url"),str):
                targets.append({"kind":"service","category":cat.get("title"),"group":group.get("title"),"slug":service.get("slug"),"title":service.get("title"),"url":BASE+service["url"]})
seen=set(); unique=[]
for item in targets:
    if item["url"] not in seen:
        unique.append(item);seen.add(item["url"])
rows=[]
started=time.time()
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1365,"height":900})
    for i,item in enumerate(unique,1):
        row=dict(item)
        try:
            response=page.goto(item["url"],wait_until="domcontentloaded",timeout=45000)
            data=page.evaluate("""() => {
              const main=document.querySelector('main')||document.body;
              const text=(main.innerText||'').trim();
              const lower=text.toLowerCase();
              return {
                title:document.title,
                robots:document.querySelector('meta[name="robots"]')?.content||null,
                canonical:document.querySelector('link[rel="canonical"]')?.href||null,
                h1:Array.from(main.querySelectorAll('h1')).map(e=>e.innerText.trim()),
                h2:Array.from(main.querySelectorAll('h2')).map(e=>e.innerText.trim()),
                faq_count:main.querySelectorAll('details').length,
                image_count:main.querySelectorAll('img').length,
                text:text,
                placeholder_creation:lower.includes('страница создана и подготовлена для последующего наполнения'),
                placeholder_development:lower.includes('раздел готовится')||lower.includes('страница находится в разработке')||lower.includes('контент будет добавлен позже'),
                has_unique_content_later:lower.includes('содержание будет добавлено'),
                viewport_width:window.innerWidth,
                document_width:document.documentElement.scrollWidth
              };
            }""")
            text=data.pop("text")
            wc=len(re.findall(r"[\wЁё-]+",text,re.UNICODE))
            data["word_count"]=wc
            data["text_start"]=text[:650]
            data["likely_placeholder"]=bool(data["placeholder_creation"] or data["placeholder_development"])
            row["http_status"]=response.status if response else None
            row["dom"]=data
        except Exception as e:
            row["error"]=type(e).__name__+":"+str(e)[:250]
        rows.append(row)
    browser.close()
report={
 "status":"success",
 "mode":"read_only_full_service_registry_chrome_dom_audit",
 "registry_sha256":hashlib.sha256(raw).hexdigest(),
 "target_count":len(unique),
 "duration_seconds":round(time.time()-started,2),
 "targets":rows,
 "likely_placeholder_count":sum(1 for x in rows if x.get("dom",{}).get("likely_placeholder")),
 "failed_count":sum(1 for x in rows if x.get("http_status")!=200),
 "site_files_modified":[],
 "database_modified":False,
 "sitemap_modified":False
}
(OUT/"full-service-registry-dom-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
placeholder_rows=[x for x in rows if x.get("dom",{}).get("likely_placeholder")]
summary={
 "status":"success",
 "target_count":len(unique),
 "placeholder_count":len(placeholder_rows),
 "failed_count":report["failed_count"],
 "placeholders":[{"kind":x["kind"],"category":x.get("category"),"group":x.get("group"),"slug":x.get("slug"),"title":x.get("title"),"url":x["url"],"http_status":x.get("http_status"),"words":x.get("dom",{}).get("word_count"),"h2_count":len(x.get("dom",{}).get("h2",[])),"images":x.get("dom",{}).get("image_count")} for x in placeholder_rows],
 "failed":[{"url":x["url"],"error":x.get("error"),"http_status":x.get("http_status")} for x in rows if x.get("http_status")!=200],
 "site_files_modified":[],
 "database_modified":False,
 "sitemap_modified":False
}
(OUT/"full-service-registry-dom-audit-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
lines=["# Полный аудит реестра услуг по DOM Chrome","",f"- Проверено URL: {len(unique)}",f"- Вероятные заглушки: {len(placeholder_rows)}",f"- Ошибки загрузки: {report['failed_count']}",""]
for x in placeholder_rows:
 d=x.get("dom",{})
 lines += [f"## {x['kind']} — {x.get('title')}",f"- Категория: {x.get('category')}",f"- Группа: {x.get('group')}",f"- URL: {x['url']}",f"- HTTP: {x.get('http_status')}",f"- Слов в main: {d.get('word_count')}; H2: {len(d.get('h2',[]))}; FAQ: {d.get('faq_count')}; изображений: {d.get('image_count')}",f"- Причина: creation={d.get('placeholder_creation')}; development={d.get('placeholder_development')}",""]
(OUT/"full-service-registry-dom-audit-summary.md").write_text("\n".join(lines),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
