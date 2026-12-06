from __future__ import annotations
import asyncio,json,re,os,hashlib
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlunsplit
import xml.etree.ElementTree as ET
import sys
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.async_api import async_playwright

BASE="https://stroy-garant1.ru"
def norm(u):
 p=urlsplit(u); return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip("/") or "/",p.query,""))
def extract_context(text, patterns, radius=2):
 lines=text.splitlines()
 result=[]
 for i,line in enumerate(lines):
  if any(re.search(p,line,re.I) for p in patterns):
   start=max(0,i-radius); end=min(len(lines),i+radius+1)
   result.append({"line":i+1,"text":"\n".join(f"{n+1}: {lines[n]}" for n in range(start,end))})
 return result[:50]

async def main():
 api=SiteFilesApiClient.from_environment()
 rawreg=api.read_bytes("service-pages.json")
 registry=json.loads(rawreg.decode("utf-8-sig"))
 seo=api.read_bytes("seo_standard_stroy_garant.md").decode("utf-8-sig","replace")
 checklist=api.read_bytes("page-checklist.html").decode("utf-8-sig","replace")
 sitemap=api.read_bytes("sitemap.xml")
 root=ET.fromstring(sitemap)
 urls=[e.text.strip() for e in root.iter() if e.tag.lower().endswith("loc") and e.text]
 sitemap_set={norm(u) for u in urls}
 registry_urls=[]
 samples=[{"kind":"home","title":"Главная","url":BASE+"/"}]
 for cat in registry.get("categories",[]):
  if isinstance(cat.get("url"),str):
   u=norm(urljoin(BASE,cat["url"])); registry_urls.append({"kind":"category","title":cat.get("title"),"url":u})
   samples.append({"kind":"category","title":cat.get("title"),"url":u})
  for group in cat.get("groups",[]):
   if isinstance(group.get("url"),str):
    u=norm(urljoin(BASE,group["url"])); registry_urls.append({"kind":"group","title":group.get("title"),"url":u})
   services=group.get("services",[])
   if services and isinstance(services[0].get("url"),str):
    s=services[0]
    samples.append({"kind":"service_sample","title":s.get("title"),"url":norm(urljoin(BASE,s["url"]))})
   if isinstance(group.get("url"),str): registry_urls.append({"kind":"group","title":group.get("title"),"url":norm(urljoin(BASE,group["url"]))})
   for s in services:
    if isinstance(s.get("url"),str): registry_urls.append({"kind":"service","title":s.get("title"),"url":norm(urljoin(BASE,s["url"]))})
 # Remove duplicates in registry list.
 reg_unique={x["url"]:x for x in registry_urls}
 reg_set=set(reg_unique)
 missing_in_sitemap=sorted(reg_set-sitemap_set)
 extra_in_sitemap=sorted(sitemap_set-reg_set)
 # Checklist status from embedded page-data.
 check_status={}
 m=re.search(r'<script type="application/json" id="page-data">(.*?)</script>',checklist,re.S)
 if m:
  try:
   check_data=json.loads(m.group(1))
   check_status={"count":len(check_data),
     "in_sitemap_count":sum(1 for x in check_data if x.get("in_sitemap")),
     "not_in_sitemap_count":sum(1 for x in check_data if not x.get("in_sitemap")),
     "not_in_sitemap":[{"title":x.get("title"),"url":x.get("url"),"kind":x.get("kind"),"http":x.get("http")} for x in check_data if not x.get("in_sitemap")][:100]}
  except Exception as e: check_status={"parse_error":str(e)}
 else: check_status={"page_data_script_not_found":True}
 patterns=["robots","noindex","BreadcrumbList","FAQPage","Service","canonical","title","description","Яндекс Директ","Директ","регион","географ","цена","телефон","заявк","форма","UTM","микроразметк","контакт"]
 seo_context=extract_context(seo,patterns,2)
 # Sample CTA/contact structures from home plus category and one service per each category.
 samples_unique=[]; seen=set()
 for x in samples:
  if x["url"] not in seen: samples_unique.append(x); seen.add(x["url"])
 sample_results=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel="chrome",headless=True)
  context=await browser.new_context(viewport={"width":1365,"height":900})
  for item in samples_unique:
   page=await context.new_page()
   row=dict(item)
   try:
    resp=await page.goto(item["url"],wait_until="domcontentloaded",timeout=45000)
    dom=await page.evaluate("""() => {
      const links=Array.from(document.querySelectorAll('a[href]')).map(a=>({
        text:(a.innerText||a.getAttribute('aria-label')||a.getAttribute('title')||'').trim().slice(0,120),
        href:a.href||''
      }));
      const buttons=Array.from(document.querySelectorAll('button,[role="button"]')).map(b=>(b.innerText||b.getAttribute('aria-label')||'').trim().slice(0,100)).filter(Boolean);
      const forms=Array.from(document.querySelectorAll('form')).map(f=>({
        action:f.getAttribute('action')||'',
        method:f.getAttribute('method')||'get',
        inputs:Array.from(f.querySelectorAll('input,textarea,select')).map(x=>({
          type:x.getAttribute('type')||x.tagName.toLowerCase(),
          name:x.getAttribute('name')||'',
          placeholder:x.getAttribute('placeholder')||''
        }))
      }));
      const tel=links.filter(x=>x.href.toLowerCase().startsWith('tel:'));
      const mail=links.filter(x=>x.href.toLowerCase().startsWith('mailto:'));
      const mess=links.filter(x=>/wa\\.me|whatsapp|t\\.me|telegram|max\\.ru/i.test(x.href));
      const cta=links.filter(x=>/заяв|заказ|рассчит|консультац|позвон|обратн|связат|оставит/i.test(x.text));
      const call=links.filter(x=>/tel:|позвон|набрат|звон/i.test(x.href+' '+x.text));
      const schema=[];
      for(const s of Array.from(document.querySelectorAll('script[type="application/ld+json"]'))){
        try{const x=JSON.parse(s.textContent||'null');const walk=v=>{if(!v)return;if(Array.isArray(v)){v.forEach(walk);return;}if(typeof v==='object'){if(v['@type'])schema.push(...(Array.isArray(v['@type'])?v['@type']:[v['@type']]));if(v['@graph'])walk(v['@graph']);}};walk(x);}catch(e){}
      }
      return {title:document.title,robots:document.querySelector('meta[name="robots"]')?.content||'',
        tel_links:tel,mailto_links:mail,messenger_links:mess,cta_links:cta,call_links:call,
        buttons,forms,anchor_count:links.length,schema_types:Array.from(new Set(schema))};
    }""")
    row["http_status"]=resp.status if resp else None
    row["dom"]=dom
   except Exception as e: row["error"]=type(e).__name__+":"+str(e)[:160]
   await page.close()
   sample_results.append(row)
  await context.close(); await browser.close()
 result={
  "status":"success","mode":"read_only_sitemap_seo_standard_contact_audit",
  "registry_url_count":len(reg_set),"sitemap_url_count":len(sitemap_set),
  "registry_urls_missing_from_sitemap":missing_in_sitemap,
  "sitemap_urls_not_in_registry":extra_in_sitemap,
  "sitemap_sha256":hashlib.sha256(sitemap).hexdigest(),
  "sitemap_bytes":len(sitemap),"page_checklist":check_status,
  "seo_standard":{"bytes":len(seo.encode("utf-8")),"sha256":hashlib.sha256(seo.encode("utf-8")).hexdigest(),
                  "heading_lines":[x for x in seo.splitlines() if x.startswith("#")][:120],
                  "relevant_context":seo_context},
  "samples":sample_results,
  "site_files_modified":[],"database_modified":False,"sitemap_modified":False
 }
 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
 (out/"seo-standard-sitemap-cta-audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({k:v for k,v in result.items() if k not in ("seo_standard","samples","registry_urls_missing_from_sitemap","sitemap_urls_not_in_registry")}|{
   "missing_sitemap_count":len(missing_in_sitemap),"extra_sitemap_count":len(extra_in_sitemap),
   "missing_sitemap_sample":missing_in_sitemap[:15],"extra_sitemap_sample":extra_in_sitemap[:15],
   "seo_standard_context":seo_context[:20],"samples":sample_results
 },ensure_ascii=False,indent=2))

asyncio.run(main())