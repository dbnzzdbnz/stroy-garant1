from __future__ import annotations
import asyncio,json,os,re,hashlib
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlunsplit
from collections import Counter
import sys
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.async_api import async_playwright

BASE="https://stroy-garant1.ru"
def norm(u):
 p=urlsplit(u); return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip("/") or "/",p.query,""))
async def main():
 api=SiteFilesApiClient.from_environment()
 raw=api.read_bytes("service-pages.json")
 reg=json.loads(raw.decode("utf-8-sig"))
 targets=[{"kind":"home","url":BASE+"/","title":"Главная"}]
 seen={targets[0]["url"]}
 for c in reg.get("categories",[]):
  if isinstance(c.get("url"),str):
   u=norm(urljoin(BASE,c["url"]))
   if u not in seen:targets.append({"kind":"category","url":u,"title":c.get("title")});seen.add(u)
  for g in c.get("groups",[]):
   if isinstance(g.get("url"),str):
    u=norm(urljoin(BASE,g["url"]))
    if u not in seen:targets.append({"kind":"group","url":u,"title":g.get("title")});seen.add(u)
   for s in g.get("services",[]):
    if isinstance(s.get("url"),str):
     u=norm(urljoin(BASE,s["url"]))
     if u not in seen:targets.append({"kind":"service","url":u,"title":s.get("title")});seen.add(u)
 # Include contacts as a non-registry lead destination.
 contacts=norm(BASE+"/kontakty/")
 if contacts not in seen:targets.append({"kind":"contacts","url":contacts,"title":"Контакты"})
 rows=[]
 sem=asyncio.Semaphore(6)
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel="chrome",headless=True)
  context=await browser.new_context(viewport={"width":1365,"height":900})
  async def inspect(item):
   async with sem:
    page=await context.new_page()
    row=dict(item)
    try:
     response=await page.goto(item["url"],wait_until="domcontentloaded",timeout=45000)
     data=await page.evaluate("""() => {
       const scripts=Array.from(document.scripts);
       const srcs=scripts.map(s=>s.src).filter(Boolean);
       const inline=scripts.filter(s=>!s.src).map(s=>s.textContent||'').join('\\n');
       const forms=Array.from(document.forms);
       const formInfo=forms.map(f=>({
         action:f.getAttribute('action')||'',
         method:(f.getAttribute('method')||'get').toLowerCase(),
         names:Array.from(f.querySelectorAll('input,textarea,select')).map(x=>x.name).filter(Boolean)
       }));
       const links=Array.from(document.querySelectorAll('a[href]'));
       const tel=links.filter(a=>(a.getAttribute('href')||'').toLowerCase().startsWith('tel:')).map(a=>a.href);
       const cta=links.filter(a=>/заяв|заказ|рассчит|обсуд|контакт|позвон|вызвать|консультац/i.test((a.innerText||a.getAttribute('aria-label')||'').trim())).map(a=>({text:(a.innerText||a.getAttribute('aria-label')||'').trim().slice(0,100),href:a.href}));
       const ld=[];
       for(const s of scripts.filter(s=>(s.type||'').toLowerCase()==='application/ld+json')){
         try {
           const v=JSON.parse(s.textContent||'null');
           const walk=x=>{if(!x)return;if(Array.isArray(x)){x.forEach(walk);return;}if(typeof x==='object'){if(x['@type'])ld.push(...(Array.isArray(x['@type'])?x['@type']:[x['@type']]));if(x['@graph'])walk(x['@graph']);if(x.mainEntity)walk(x.mainEntity);}};
           walk(v);
         } catch(e) {}
       }
       const allText=inline.toLowerCase()+' '+srcs.join(' ').toLowerCase();
       const res=performance.getEntriesByType('resource').map(e=>e.name);
       const allResources=srcs.concat(res);
       const metrikaSrc=allResources.filter(x=>/mc\\.yandex\\.ru\\/metrika|yandex\\.ru\\/metrika|metrika\\/tag\\.js/i.test(x));
       const gtagSrc=allResources.filter(x=>/googletagmanager\\.com\\/gtag|google-analytics\\.com|googletagmanager\\.com\\/gtm/i.test(x));
       const breadcrumbNodes=Array.from(document.querySelectorAll('[aria-label*="хлеб"],[aria-label*="breadcrumb"],.breadcrumbs,.breadcrumb,.bread-crumbs')).length;
       return {
         title:document.title,
         robots:document.querySelector('meta[name="robots"]')?.content||'',
         xRobotsHeadersVisible:document.querySelector('meta[name="googlebot"]')?.content||'',
         scripts_count:scripts.length,
         script_srcs:srcs,
         metrika_srcs:[...new Set(metrikaSrc)],
         gtag_srcs:[...new Set(gtagSrc)],
         inline_has_ym_call:/\\bym\\s*\\(/.test(inline),
         inline_mentions_metrika:/metrika|yandex/i.test(inline),
         inline_has_datalayer:/dataLayer/.test(inline),
         inline_has_gtag:/\\bgtag\\s*\\(/.test(inline),
         form_count:forms.length,
         forms:formInfo,
         forms_with_utm:formInfo.filter(f=>['utm_source','utm_medium','utm_campaign','utm_content','utm_term'].every(n=>f.names.includes(n))).length,
         forms_with_yclid:formInfo.filter(f=>f.names.includes('yclid')).length,
         tel_link_count:tel.length,
         unique_tel_links:[...new Set(tel)],
         cta_links:cta.slice(0,10),
         jsonld_types:[...new Set(ld)],
         breadcrumb_jsonld:ld.includes('BreadcrumbList'),
         breadcrumb_dom_node_count:breadcrumbNodes,
         has_yandex_metrika:Boolean(metrikaSrc.length||/mc\\.yandex\\.ru\\/metrika|metrika\\.yandex/i.test(inline)),
         has_google_analytics:Boolean(gtagSrc.length||/gtag\\s*\\(|googletagmanager\\.com\\/gtm/i.test(inline))
       };
     }""")
     row["http_status"]=response.status if response else None
     row["dom"]=data
    except Exception as e:
     row["error"]=type(e).__name__+":"+str(e)[:200]
    finally: await page.close()
    return row
  rows=await asyncio.gather(*(inspect(x) for x in targets))
  await context.close();await browser.close()
 summary={
  "status":"success","mode":"read_only_analytics_form_and_breadcrumb_audit",
  "target_count":len(rows),
  "http_200_count":sum(x.get("http_status")==200 for x in rows),
  "pages_with_yandex_metrika":sum(x.get("dom",{}).get("has_yandex_metrika",False) for x in rows),
  "pages_with_google_analytics":sum(x.get("dom",{}).get("has_google_analytics",False) for x in rows),
  "pages_with_ym_function":sum(x.get("dom",{}).get("inline_has_ym_call",False) for x in rows),
  "pages_with_forms":sum(x.get("dom",{}).get("form_count",0)>0 for x in rows),
  "pages_with_tel_links":sum(x.get("dom",{}).get("tel_link_count",0)>0 for x in rows),
  "forms_total":sum(x.get("dom",{}).get("form_count",0) for x in rows),
  "forms_with_all_utm":sum(x.get("dom",{}).get("forms_with_utm",0) for x in rows),
  "forms_with_yclid":sum(x.get("dom",{}).get("forms_with_yclid",0) for x in rows),
  "pages_with_breadcrumb_jsonld":sum(x.get("dom",{}).get("breadcrumb_jsonld",False) for x in rows),
  "pages_with_breadcrumb_dom":sum(x.get("dom",{}).get("breadcrumb_dom_node_count",0)>0 for x in rows),
  "site_files_modified":[],"database_modified":False,"sitemap_modified":False,"credentials_emitted":False
 }
 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
 full={**summary,"pages":rows}
 (out/"analytics-forms-breadcrumbs-audit.json").write_text(json.dumps(full,ensure_ascii=False,indent=2),encoding="utf-8")
 (out/"analytics-forms-breadcrumbs-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps(summary,ensure_ascii=False,indent=2))
asyncio.run(main())