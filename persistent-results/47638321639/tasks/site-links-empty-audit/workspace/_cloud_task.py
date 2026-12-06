from __future__ import annotations
import asyncio, json, os, re, time, hashlib
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, unquote
from collections import Counter
from playwright.async_api import async_playwright
import sys
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

BASE = "https://stroy-garant1.ru"
DOMAIN = "stroy-garant1.ru"
OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
PLACEHOLDER_TERMS = (
    "страница создана и подготовлена для последующего наполнения",
    "раздел готовится",
    "страница находится в разработке",
    "контент будет добавлен позже",
    "содержание будет добавлено позже",
)

def clean_url(value: str) -> str | None:
    try:
        p = urlsplit(value)
        if p.scheme.lower() not in ("http", "https") or not p.hostname:
            return None
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))
    except Exception:
        return None

def same_site(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host == DOMAIN or host.endswith("." + DOMAIN)

def page_key(url: str) -> tuple[str, str]:
    p = urlsplit(url)
    return ((p.hostname or "").lower(), (p.path or "/").rstrip("/") or "/")

async def main():
    api = SiteFilesApiClient.from_environment()
    raw = api.read_bytes("service-pages.json")
    registry = json.loads(raw.decode("utf-8-sig"))
    targets = []
    for cat in registry.get("categories", []):
        if isinstance(cat.get("url"), str):
            targets.append({"kind":"category","category":cat.get("title"),"group":None,
                            "title":cat.get("title"),"url":urljoin(BASE,cat["url"])})
        for group in cat.get("groups", []):
            if isinstance(group.get("url"), str):
                targets.append({"kind":"group","category":cat.get("title"),"group":group.get("title"),
                                "title":group.get("title"),"url":urljoin(BASE,group["url"])})
            for service in group.get("services", []):
                if isinstance(service.get("url"), str):
                    targets.append({"kind":"service","category":cat.get("title"),"group":group.get("title"),
                                    "title":service.get("title"),"url":urljoin(BASE,service["url"])})
    unique = []
    seen_pages = set()
    for item in targets:
        item["url"] = clean_url(item["url"])
        if item["url"] and item["url"] not in seen_pages:
            unique.append(item)
            seen_pages.add(item["url"])

    page_rows = []
    sem_pages = asyncio.Semaphore(6)
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome", headless=True)
        context = await browser.new_context(viewport={"width":1365,"height":900})
        async def inspect_page(item):
            async with sem_pages:
                page = await context.new_page()
                row = dict(item)
                try:
                    response = await page.goto(item["url"], wait_until="domcontentloaded", timeout=45000)
                    dom = await page.evaluate("""() => {
                      const main = document.querySelector('main') || document.body;
                      const text = (main.innerText || '').trim();
                      const anchors = Array.from(document.querySelectorAll('a[href]')).map(a => ({
                        href: a.href || '',
                        raw_href: a.getAttribute('href') || '',
                        text: (a.innerText || a.getAttribute('aria-label') || a.getAttribute('title') || '').trim().slice(0,120)
                      }));
                      return {
                        title: document.title || '',
                        canonical: document.querySelector('link[rel="canonical"]')?.href || null,
                        h1: Array.from(main.querySelectorAll('h1')).map(e => (e.innerText || '').trim()),
                        word_count: (text.match(/[\\wЁё-]+/gu) || []).length,
                        text_start: text.slice(0,400),
                        anchors,
                        ids: Array.from(document.querySelectorAll('[id]')).map(e => e.id).filter(Boolean),
                        placeholder: (""" + json.dumps(PLACEHOLDER_TERMS, ensure_ascii=False) + """).some(t => text.toLowerCase().includes(t))
                      };
                    }""")
                    row["http_status"] = response.status if response else None
                    row["dom"] = dom
                except Exception as e:
                    row["http_status"] = None
                    row["error"] = type(e).__name__ + ":" + str(e)[:250]
                finally:
                    await page.close()
                return row

        page_rows = await asyncio.gather(*(inspect_page(item) for item in unique))
        page_ids = {page_key(r["url"]): set(r.get("dom",{}).get("ids",[])) for r in page_rows if r.get("dom")}

        # Deduplicate every HTTP(S) anchor and retain representative source pages.
        link_map = {}
        for row in page_rows:
            for a in row.get("dom",{}).get("anchors",[]):
                target = clean_url(urljoin(row["url"], a.get("href","")))
                if not target:
                    continue
                entry = link_map.setdefault(target, {"url":target,"internal":same_site(target),"sources":[],"anchor_texts":[]})
                if len(entry["sources"]) < 4 and row["url"] not in entry["sources"]:
                    entry["sources"].append(row["url"])
                label = a.get("text","")
                if label and label not in entry["anchor_texts"] and len(entry["anchor_texts"]) < 4:
                    entry["anchor_texts"].append(label)

        # Check local fragment targets against the DOM already collected for registry pages.
        missing_fragments = []
        fragment_seen = set()
        for row in page_rows:
            for a in row.get("dom",{}).get("anchors",[]):
                absolute = urljoin(row["url"], a.get("href",""))
                parsed = urlsplit(absolute)
                if not parsed.fragment or not same_site(absolute):
                    continue
                frag_key = (clean_url(absolute), unquote(parsed.fragment))
                if frag_key in fragment_seen:
                    continue
                fragment_seen.add(frag_key)
                dest_key = page_key(absolute)
                if dest_key in page_ids and unquote(parsed.fragment) not in page_ids[dest_key]:
                    missing_fragments.append({
                      "source":row["url"],"target":clean_url(absolute),
                      "fragment":unquote(parsed.fragment)
                    })

        links = list(link_map.values())
        # Keep complete internal coverage; cap only unusually large external link sets.
        internal_links = [x for x in links if x["internal"]]
        external_links = [x for x in links if not x["internal"]]
        external_cap = 2500
        external_sampled = len(external_links) > external_cap
        links_to_check = internal_links + external_links[:external_cap]
        sem_links = asyncio.Semaphore(10)
        async def check_link(item):
            async with sem_links:
                result = dict(item)
                try:
                    response = await context.request.get(
                        item["url"], timeout=18000, max_redirects=8, fail_on_status_code=False
                    )
                    result["status"] = response.status
                    result["final_url"] = response.url
                    result["content_type"] = response.headers.get("content-type","")
                    result["redirected"] = response.url.rstrip("/") != item["url"].rstrip("/")
                    await response.dispose()
                except Exception as e:
                    result["status"] = None
                    result["final_url"] = None
                    result["error"] = type(e).__name__ + ":" + str(e)[:220]
                return result

        link_rows = await asyncio.gather(*(check_link(x) for x in links_to_check))
        await context.close()
        await browser.close()

    internal_broken = [
        x for x in link_rows if x["internal"] and
        (x.get("status") is None or x.get("status",0) >= 400)
    ]
    external_http_errors = [
        x for x in link_rows if not x["internal"] and x.get("status") is not None and x["status"] >= 400
    ]
    external_unreachable = [
        x for x in link_rows if not x["internal"] and x.get("status") is None
    ]
    page_failures = [x for x in page_rows if x.get("http_status") != 200]
    empty_pages = [x for x in page_rows if x.get("dom",{}).get("word_count",0) < 10]
    short_pages = [x for x in page_rows if x.get("dom",{}).get("word_count",0) < 100]
    placeholder_pages = [x for x in page_rows if x.get("dom",{}).get("placeholder")]
    missing_h1 = [x for x in page_rows if not x.get("dom",{}).get("h1")]
    redirects = [x for x in link_rows if x.get("redirected") and x.get("status",0) < 400]
    internal_status_counts = dict(Counter(str(x.get("status")) for x in link_rows if x["internal"]))
    external_status_counts = dict(Counter(str(x.get("status")) for x in link_rows if not x["internal"]))
    summary = {
      "status":"success",
      "mode":"read_only_page_and_link_audit",
      "registry_sha256":hashlib.sha256(raw).hexdigest(),
      "target_pages":len(page_rows),
      "page_http_status_counts":dict(Counter(str(x.get("http_status")) for x in page_rows)),
      "empty_pages_count":len(empty_pages),
      "short_pages_under_100_words_count":len(short_pages),
      "placeholder_pages_count":len(placeholder_pages),
      "missing_h1_count":len(missing_h1),
      "unique_http_link_targets_found":len(links),
      "links_checked":len(link_rows),
      "internal_links_found":len(internal_links),
      "internal_links_checked":sum(1 for x in link_rows if x["internal"]),
      "internal_link_status_counts":internal_status_counts,
      "internal_broken_count":len(internal_broken),
      "external_links_found":len(external_links),
      "external_links_checked":sum(1 for x in link_rows if not x["internal"]),
      "external_link_status_counts":external_status_counts,
      "external_http_error_count":len(external_http_errors),
      "external_unreachable_count":len(external_unreachable),
      "external_links_sampled":external_sampled,
      "redirected_links_count":len(redirects),
      "missing_internal_fragments_count":len(missing_fragments),
      "page_failures_count":len(page_failures),
      "empty_pages":[{"url":x["url"],"title":x.get("title"),"words":x.get("dom",{}).get("word_count")} for x in empty_pages],
      "short_pages":[{"url":x["url"],"title":x.get("title"),"words":x.get("dom",{}).get("word_count")} for x in short_pages],
      "placeholder_pages":[{"url":x["url"],"title":x.get("title")} for x in placeholder_pages],
      "missing_h1":[{"url":x["url"],"title":x.get("title")} for x in missing_h1],
      "page_failures":[{"url":x["url"],"status":x.get("http_status"),"error":x.get("error")} for x in page_failures],
      "internal_broken":internal_broken,
      "external_http_errors":external_http_errors,
      "external_unreachable":external_unreachable,
      "redirects":redirects,
      "missing_internal_fragments":missing_fragments,
      "site_files_modified":[],
      "database_modified":False,
      "sitemap_modified":False,
      "credentials_emitted":False
    }
    full_report = {
      **summary,
      "pages":[{**x,"dom":{k:v for k,v in x.get("dom",{}).items() if k != "anchors" and k != "ids"}} for x in page_rows],
      "links":link_rows
    }
    (OUT/"site-link-and-empty-page-audit.json").write_text(json.dumps(full_report,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"site-link-and-empty-page-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    lines = [
      "# Отчёт: проверка ссылок и пустых страниц stroy-garant1.ru","",
      f"- Страниц в реестре и проверено: {len(page_rows)}",
      f"- Ошибки загрузки страниц (не HTTP 200): {len(page_failures)}",
      f"- Пустые страницы (менее 10 слов основного текста): {len(empty_pages)}",
      f"- Подозрительно короткие страницы (менее 100 слов): {len(short_pages)}",
      f"- Страницы с признаками заглушек: {len(placeholder_pages)}",
      f"- Уникальные HTTP(S)-ссылки найдено: {len(links)}",
      f"- Внутренние ссылки проверено: {sum(1 for x in link_rows if x['internal'])}",
      f"- Битые внутренние ссылки (ошибка или недоступность): {len(internal_broken)}",
      f"- Внешние ссылки проверено: {sum(1 for x in link_rows if not x['internal'])}",
      f"- Внешние HTTP-ошибки: {len(external_http_errors)}",
      f"- Внешние ссылки без ответа: {len(external_unreachable)}",
      f"- Ссылки с рабочим редиректом: {len(redirects)}",
      f"- Не найденные фрагменты на страницах реестра: {len(missing_fragments)}",
      "",
      "## Битые внутренние ссылки"
    ]
    if internal_broken:
      for x in internal_broken:
        lines.append(f"- {x['url']} — status={x.get('status')}; source={', '.join(x.get('sources',[]))}; error={x.get('error','')}")
    else:
      lines.append("- Не обнаружены.")
    lines += ["","## Пустые или короткие страницы"]
    if short_pages:
      for x in short_pages:
        lines.append(f"- {x['url']} — {x.get('dom',{}).get('word_count',0)} слов")
    else:
      lines.append("- Не обнаружены.")
    lines += ["","## Ошибки внешних ссылок"]
    if external_http_errors or external_unreachable:
      for x in external_http_errors + external_unreachable:
        lines.append(f"- {x['url']} — status={x.get('status')}; error={x.get('error','')}; source={', '.join(x.get('sources',[]))}")
    else:
      lines.append("- Не обнаружены.")
    lines += ["","## Фрагменты (#anchor)"]
    if missing_fragments:
      for x in missing_fragments:
        lines.append(f"- {x['source']} → {x['target']}#{x['fragment']}")
    else:
      lines.append("- Не обнаружены на страницах реестра.")
    (OUT/"site-link-and-empty-page-summary.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))

asyncio.run(main())