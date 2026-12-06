from __future__ import annotations
import asyncio, json, os, re, time, hashlib
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from collections import Counter, defaultdict
import xml.etree.ElementTree as ET
import sys
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.async_api import async_playwright

BASE = "https://stroy-garant1.ru"
DOMAIN = "stroy-garant1.ru"
OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)

def norm_url(s):
    try:
        p=urlsplit(s)
        return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip("/") or "/",p.query,""))
    except Exception:
        return s

def dupes(rows, key):
    groups=defaultdict(list)
    for r in rows:
        val=(r.get(key) or "").strip().lower()
        if val:
            groups[val].append(r["url"])
    return [{"value":k,"count":len(v),"urls":v[:20]} for k,v in groups.items() if len(v)>1]

async def main():
    api=SiteFilesApiClient.from_environment()
    raw=api.read_bytes("service-pages.json")
    registry=json.loads(raw.decode("utf-8-sig"))
    targets=[{"kind":"home","title":"Главная","url":BASE+"/"}]
    for cat in registry.get("categories",[]):
        if isinstance(cat.get("url"),str):
            targets.append({"kind":"category","title":cat.get("title"),"url":urljoin(BASE,cat["url"])})
        for group in cat.get("groups",[]):
            if isinstance(group.get("url"),str):
                targets.append({"kind":"group","title":group.get("title"),"url":urljoin(BASE,group["url"])})
            for service in group.get("services",[]):
                if isinstance(service.get("url"),str):
                    targets.append({"kind":"service","title":service.get("title"),"url":urljoin(BASE,service["url"])})
    unique=[]; seen=set()
    for x in targets:
        x["url"]=norm_url(x["url"])
        if x["url"] not in seen:
            unique.append(x); seen.add(x["url"])

    # Read the SEO standard and checklist from the hosted document root if present.
    ref_docs={}
    for path in ["seo_standard_stroy_garant.md","page-checklist.html","robots.txt","sitemap.xml"]:
        try:
            b=api.read_bytes(path)
            txt=b.decode("utf-8-sig","replace")
            ref_docs[path]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
                            "preview":txt[:16000]}
        except Exception as e:
            ref_docs[path]={"error":type(e).__name__+":"+str(e)[:180]}

    async with async_playwright() as p:
        browser=await p.chromium.launch(channel="chrome",headless=True)
        context=await browser.new_context(viewport={"width":1365,"height":900})
        # Probe robots.txt, sitemap and standard/checklist over public HTTPS too.
        tech={}
        for path in ["/robots.txt","/sitemap.xml","/seo_standard_stroy_garant.md","/page-checklist.html"]:
            try:
                resp=await context.request.get(BASE+path,timeout=20000,fail_on_status_code=False)
                body=await resp.text()
                tech[path]={"status":resp.status,"content_type":resp.headers.get("content-type",""),
                            "bytes":len(body.encode("utf-8")),"preview":body[:12000]}
                await resp.dispose()
            except Exception as e:
                tech[path]={"error":type(e).__name__+":"+str(e)[:180]}

        pages=[]
        sem=asyncio.Semaphore(6)
        async def inspect(item):
            async with sem:
                page=await context.new_page()
                row=dict(item)
                try:
                    t0=time.perf_counter()
                    response=await page.goto(item["url"],wait_until="domcontentloaded",timeout=45000)
                    dom=await page.evaluate("""() => {
                      const main=document.querySelector('main')||document.querySelector('[role=main]')||document.body;
                      const text=(main.innerText||'').trim();
                      const $=(s)=>document.querySelector(s);
                      const all=s=>Array.from(document.querySelectorAll(s));
                      const schema=[];
                      for (const script of all('script[type="application/ld+json"]')) {
                        try {
                          const data=JSON.parse(script.textContent||'null');
                          const walk=(x)=>{
                            if(!x) return;
                            if(Array.isArray(x)){x.forEach(walk);return;}
                            if(typeof x==='object'){
                              if(x['@type']) (Array.isArray(x['@type'])?x['@type']:[x['@type']]).forEach(t=>schema.push(String(t)));
                              if(x['@graph']) walk(x['@graph']);
                              if(x['mainEntity']) walk(x['mainEntity']);
                              if(x['itemListElement']) walk(x['itemListElement']);
                            }
                          };
                          walk(data);
                        } catch(e) {}
                      }
                      const headings=all('main h1,main h2,main h3,main h4,main h5,main h6').map(e=>({
                        tag:e.tagName.toLowerCase(),text:(e.innerText||'').trim().slice(0,240)
                      }));
                      const robots=$('meta[name="robots"]')?.content||'';
                      const viewport=$('meta[name="viewport"]')?.content||'';
                      const description=$('meta[name="description"]')?.content||'';
                      const canonical=$('link[rel="canonical"]')?.href||'';
                      const links=all('a[href]').map(a=>a.href||'').filter(Boolean);
                      const textLower=text.toLowerCase();
                      return {
                        html_lang:document.documentElement.lang||'',
                        title:document.title||'',
                        description,
                        meta_robots:robots,
                        viewport,
                        canonical,
                        h1:all('main h1').map(e=>(e.innerText||'').trim()),
                        headings,
                        word_count:(text.match(/[\\wЁё-]+/gu)||[]).length,
                        main_text:text,
                        schema_types:Array.from(new Set(schema)),
                        jsonld_count:all('script[type="application/ld+json"]').length,
                        faq_details:all('main details').length,
                        image_count:all('main img').length,
                        svg_count:all('main svg').length,
                        form_count:all('form').length,
                        button_count:all('button').length,
                        link_count:links.length,
                        internal_link_count:links.filter(u=>{try{return new URL(u).hostname===location.hostname}catch(e){return false}}).length,
                        external_link_count:links.filter(u=>{try{return new URL(u).hostname!==location.hostname}catch(e){return false}}).length,
                        has_phone:/\\+7|8\\s*\\(?\\d{3}\\)?[\\s-]*\\d{3}/.test(text),
                        has_email:/[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}/i.test(text),
                        has_price:/₽|руб\\.?|стоимость|цена/.test(textLower),
                        has_region:/москв|московск|област|сосенск|новая москва/.test(textLower),
                        og_title:$('meta[property="og:title"]')?.content||'',
                        og_description:$('meta[property="og:description"]')?.content||'',
                        og_type:$('meta[property="og:type"]')?.content||'',
                        twitter_card:$('meta[name="twitter:card"]')?.content||'',
                        hreflang_count:all('link[rel="alternate"][hreflang]').length,
                        viewport_width:window.innerWidth,
                        document_width:document.documentElement.scrollWidth,
                        image_alt_missing:all('main img').filter(i=>!i.hasAttribute('alt')||!i.getAttribute('alt').trim()).length,
                        title_h1_same:(all('main h1').length===1 && document.title.toLowerCase().includes(all('main h1')[0].innerText.trim().toLowerCase())),
                        text_start:text.slice(0,900)
                      };
                    }""")
                    elapsed=round(time.perf_counter()-t0,3)
                    text=dom.pop("main_text","")
                    row["http_status"]=response.status if response else None
                    row["response_time_seconds"]=elapsed
                    row["x_robots_tag"]=(response.headers.get("x-robots-tag","") if response else "")
                    row["robots_effective"]="noindex" if ("noindex" in dom.get("meta_robots","").lower() or "noindex" in row["x_robots_tag"].lower()) else "indexable_by_directive"
                    row["dom"]=dom
                    row["word_count_python"]=len(re.findall(r"\w+",text,flags=re.UNICODE))
                    row["main_text_for_similarity"]=" ".join(re.findall(r"[a-zа-яё0-9]+",text.lower(),flags=re.I|re.U))
                    # Mobile overflow probe on the same DOM.
                    await page.set_viewport_size({"width":390,"height":844})
                    row["mobile"]=await page.evaluate("""() => ({
                      viewport:window.innerWidth,
                      document:document.documentElement.scrollWidth,
                      body:document.body.scrollWidth,
                      overflow:document.documentElement.scrollWidth>window.innerWidth+2
                    })""")
                except Exception as e:
                    row["error"]=type(e).__name__+":"+str(e)[:240]
                    row["http_status"]=None
                    row["robots_effective"]="unknown"
                finally:
                    await page.close()
                return row
        pages=await asyncio.gather(*(inspect(x) for x in unique))

        # Parse sitemap URL count, including sitemap-index children.
        sitemap_urls=[]
        sitemap_notes=[]
        raw_map=tech.get("/sitemap.xml",{}).get("preview","")
        def parse_locs(xml_text):
            try:
                root=ET.fromstring(xml_text)
                return [e.text.strip() for e in root.iter() if e.tag.lower().endswith("loc") and e.text]
            except Exception:
                return []
        sitemap_urls=parse_locs(raw_map)
        if sitemap_urls and all(u.lower().endswith(".xml") for u in sitemap_urls[:10]):
            for child in sitemap_urls[:10]:
                try:
                    rr=await context.request.get(child,timeout=15000,fail_on_status_code=False)
                    sitemap_notes.append({"url":child,"status":rr.status,"url_count":len(parse_locs(await rr.text()))})
                    await rr.dispose()
                except Exception as e:
                    sitemap_notes.append({"url":child,"error":str(e)[:160]})
        await context.close()
        await browser.close()

    # Build diagnostic metrics.
    failed=[x for x in pages if x.get("http_status")!=200]
    noindex=[x for x in pages if x.get("robots_effective")=="noindex"]
    titles_empty=[x for x in pages if not x.get("dom",{}).get("title","").strip()]
    descriptions_empty=[x for x in pages if not x.get("dom",{}).get("description","").strip()]
    canonical_missing=[x for x in pages if not x.get("dom",{}).get("canonical","").strip()]
    canonical_mismatch=[x for x in pages if x.get("dom",{}).get("canonical") and norm_url(x["dom"]["canonical"])!=norm_url(x["url"])]
    h1_bad=[x for x in pages if len(x.get("dom",{}).get("h1",[]))!=1]
    title_dupes=dupes(pages,"title")
    desc_dupes=dupes(pages,"description")
    title_lengths=[len(x.get("dom",{}).get("title","")) for x in pages if x.get("dom",{}).get("title")]
    desc_lengths=[len(x.get("dom",{}).get("description","")) for x in pages if x.get("dom",{}).get("description")]
    words=[x.get("word_count_python",0) for x in pages]
    words_under_500=[x for x in pages if x.get("word_count_python",0)<500]
    words_under_300=[x for x in pages if x.get("word_count_python",0)<300]
    page_mobile=[x for x in pages if x.get("mobile",{}).get("overflow")]
    no_jsonld=[x for x in pages if x.get("dom",{}).get("jsonld_count",0)==0]
    no_og=[x for x in pages if not x.get("dom",{}).get("og_title") or not x.get("dom",{}).get("og_description")]
    no_viewport=[x for x in pages if not x.get("dom",{}).get("viewport")]
    no_lang=[x for x in pages if not x.get("dom",{}).get("html_lang")]
    no_phone=[x for x in pages if not x.get("dom",{}).get("has_phone")]
    no_cta=[x for x in pages if x.get("dom",{}).get("button_count",0)==0 and x.get("dom",{}).get("form_count",0)==0]
    no_price=[x for x in pages if not x.get("dom",{}).get("has_price")]
    no_region=[x for x in pages if not x.get("dom",{}).get("has_region")]
    word_hist={"min":min(words) if words else None,"median":sorted(words)[len(words)//2] if words else None,"max":max(words) if words else None}
    # Similarity by word trigrams; report pairs over 0.80 Jaccard.
    shingles=[]
    for x in pages:
        toks=x.get("main_text_for_similarity","").split()
        shingles.append(set(tuple(toks[i:i+3]) for i in range(max(0,len(toks)-2))))
    similar=[]
    for i in range(len(pages)):
        if not shingles[i]: continue
        for j in range(i+1,len(pages)):
            if not shingles[j]: continue
            inter=len(shingles[i]&shingles[j])
            union=len(shingles[i]|shingles[j])
            sim=inter/union if union else 0
            if sim>=0.80:
                similar.append({"similarity":round(sim,3),"url_a":pages[i]["url"],"url_b":pages[j]["url"],
                                "title_a":pages[i].get("dom",{}).get("title"),"title_b":pages[j].get("dom",{}).get("title")})
    similar.sort(key=lambda x:x["similarity"],reverse=True)
    summary={
      "status":"success","mode":"read_only_full_seo_audit","registry_sha256":hashlib.sha256(raw).hexdigest(),
      "target_pages_including_home":len(pages),"target_registry_urls":len(unique)-1,
      "http_200_count":sum(1 for x in pages if x.get("http_status")==200),"failed_pages_count":len(failed),
      "noindex_count":len(noindex),"noindex_urls":[x["url"] for x in noindex],
      "empty_title_count":len(titles_empty),"empty_description_count":len(descriptions_empty),
      "canonical_missing_count":len(canonical_missing),"canonical_mismatch_count":len(canonical_mismatch),
      "h1_not_exactly_one_count":len(h1_bad),"duplicate_title_groups":len(title_dupes),"duplicate_description_groups":len(desc_dupes),
      "title_length":{"min":min(title_lengths) if title_lengths else None,"median":sorted(title_lengths)[len(title_lengths)//2] if title_lengths else None,"max":max(title_lengths) if title_lengths else None},
      "description_length":{"min":min(desc_lengths) if desc_lengths else None,"median":sorted(desc_lengths)[len(desc_lengths)//2] if desc_lengths else None,"max":max(desc_lengths) if desc_lengths else None},
      "main_content_word_count":word_hist,"pages_under_500_words_count":len(words_under_500),"pages_under_300_words_count":len(words_under_300),
      "mobile_overflow_count":len(page_mobile),"pages_without_jsonld_count":len(no_jsonld),
      "pages_without_og_title_or_description_count":len(no_og),"pages_without_viewport_count":len(no_viewport),
      "pages_without_html_lang_count":len(no_lang),"pages_without_phone_count":len(no_phone),
      "pages_without_button_or_form_count":len(no_cta),"pages_without_price_or_price_term_count":len(no_price),
      "pages_without_local_region_signal_count":len(no_region),"high_similarity_pairs_over_80pct":len(similar),
      "robots_txt":tech.get("/robots.txt",{}),"sitemap_xml":tech.get("/sitemap.xml",{}),
      "sitemap_root_url_count":len(sitemap_urls),"sitemap_child_files":sitemap_notes,
      "reference_files":ref_docs,
      "site_files_modified":[],"database_modified":False,"sitemap_modified":False,"credentials_emitted":False
    }
    out={
      **summary,"duplicate_titles":title_dupes,"duplicate_descriptions":desc_dupes,
      "noindex_pages":[{"url":x["url"],"title":x.get("dom",{}).get("title"),"meta_robots":x.get("dom",{}).get("meta_robots"),"x_robots_tag":x.get("x_robots_tag")} for x in noindex],
      "failed_pages":[{"url":x["url"],"status":x.get("http_status"),"error":x.get("error")} for x in failed],
      "canonical_mismatch_pages":[{"url":x["url"],"canonical":x.get("dom",{}).get("canonical")} for x in canonical_mismatch],
      "titles_empty_pages":[x["url"] for x in titles_empty],"descriptions_empty_pages":[x["url"] for x in descriptions_empty],
      "h1_issues":[{"url":x["url"],"h1":x.get("dom",{}).get("h1")} for x in h1_bad],
      "pages_under_500_words":[{"url":x["url"],"title":x.get("dom",{}).get("title"),"words":x.get("word_count_python")} for x in words_under_500],
      "mobile_overflow_pages":[{"url":x["url"],"mobile":x.get("mobile")} for x in page_mobile],
      "duplicate_content_pairs":similar[:150],
      "pages":[{k:v for k,v in x.items() if k!="main_text_for_similarity"} for x in pages],
      "technical_probes":tech
    }
    (OUT/"full-seo-audit.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"full-seo-audit-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=[
      "# SEO-аудит stroy-garant1.ru — read-only",
      "",
      f"- Проверено URL включая главную: {len(pages)}",
      f"- HTTP 200: {summary['http_200_count']}; ошибок: {len(failed)}",
      f"- URL с noindex: {len(noindex)}",
      f"- Пустой title / description: {len(titles_empty)} / {len(descriptions_empty)}",
      f"- Нет canonical / canonical не совпадает с URL: {len(canonical_missing)} / {len(canonical_mismatch)}",
      f"- Не ровно один H1: {len(h1_bad)}",
      f"- Групп дублирующихся title / description: {len(title_dupes)} / {len(desc_dupes)}",
      f"- Основной текст, слов — min/median/max: {word_hist['min']} / {word_hist['median']} / {word_hist['max']}",
      f"- Страниц с менее 500 / 300 слов: {len(words_under_500)} / {len(words_under_300)}",
      f"- Mobile overflow: {len(page_mobile)}",
      f"- Без JSON-LD / OG: {len(no_jsonld)} / {len(no_og)}",
      f"- Без phone / CTA: {len(no_phone)} / {len(no_cta)}",
      f"- Без ценового сигнала / локального сигнала: {len(no_price)} / {len(no_region)}",
      f"- Высокосходных пар текста (>80% Jaccard): {len(similar)}",
      "",
      "## Критические выводы",
      f"- noindex: {len(noindex)} из {len(pages)} проверенных URL",
      f"- Базовая ошибка загрузки: {len(failed)} страниц",
      "",
      "Полные постраничные данные и списки исключений находятся в full-seo-audit.json."
    ]
    (OUT/"full-seo-audit-summary.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))

asyncio.run(main())