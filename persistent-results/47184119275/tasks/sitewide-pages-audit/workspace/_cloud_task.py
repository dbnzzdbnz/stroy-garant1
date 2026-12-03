from __future__ import annotations
import os, re, json, time, urllib.request, urllib.error, xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse, urldefrag

BASE="https://stroy-garant1.ru/"
HOST="stroy-garant1.ru"
OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
HEADERS={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxReadOnlyAudit/1.0; +https://stroy-garant1.ru/)"}

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title=""; self.title_on=False
        self.description=None; self.robots=None; self.canonical=None
        self.headings=[]; self.images=[]; self.links=[]
        self.details=0; self.faq_markers=0
        self.body_parts=[]; self.main_parts=[]
        self.in_main=0; self.in_article=0
        self.active_heading=None; self.heading_buf=[]
        self.skip_depth=0
        self.in_body=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("script","style","noscript","svg"): self.skip_depth+=1
        if tag=="body": self.in_body=1
        if tag in ("main","article"):
            self.in_main+=1
        if tag=="title": self.title_on=True
        if tag in ("h1","h2","h3"):
            self.active_heading=tag; self.heading_buf=[]
        if tag=="meta":
            n=(a.get("name") or "").lower()
            if n=="description": self.description=a.get("content")
            if n=="robots": self.robots=a.get("content")
        if tag=="link" and (a.get("rel") or "").lower()=="canonical": self.canonical=a.get("href")
        if tag=="img":
            src=a.get("src") or a.get("data-src") or a.get("data-lazy-src")
            if src and self.in_main: self.images.append({"src":src,"alt":a.get("alt") or ""})
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="details": self.details+=1
        cls=(a.get("class") or "").lower()
        if "faq" in cls or "question" in cls: self.faq_markers+=1
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript","svg") and self.skip_depth: self.skip_depth-=1
        if tag=="title": self.title_on=False
        if tag in ("main","article") and self.in_main: self.in_main-=1
        if tag==self.active_heading:
            v=" ".join(self.heading_buf).strip()
            if v: self.headings.append({"tag":tag,"text":v})
            self.active_heading=None; self.heading_buf=[]
        if tag=="body": self.in_body=0
    def handle_data(self,data):
        if self.skip_depth: return
        s=data.strip()
        if not s: return
        if self.title_on: self.title+=s+" "
        if self.active_heading: self.heading_buf.append(s)
        if self.in_main: self.main_parts.append(s)
        elif self.in_body: self.body_parts.append(s)

def get(url,timeout=35):
    req=urllib.request.Request(url,headers=HEADERS)
    with urllib.request.urlopen(req,timeout=timeout) as r:
        raw=r.read(8*1024*1024+1)
        if len(raw)>8*1024*1024: raise RuntimeError("response_too_large")
        charset="utf-8"
        ct=r.headers.get("content-type","")
        m=re.search(r"charset=([A-Za-z0-9._-]+)",ct,re.I)
        if m: charset=m.group(1)
        try: text=raw.decode(charset,errors="replace")
        except LookupError: text=raw.decode("utf-8",errors="replace")
        return int(r.status),ct,text

def norm(u):
    u=urldefrag(urljoin(BASE,u.strip()))[0]
    p=urlparse(u)
    if p.scheme not in ("http","https") or p.hostname not in (HOST,"www."+HOST): return None
    return p._replace(scheme="https",netloc=HOST).geturl()

def get_page(url):
    try:
        status,ct,html=get(url)
        parser=PageParser(); parser.feed(html)
        main=" ".join(parser.main_parts) or " ".join(parser.body_parts)
        words=len(re.findall(r"[\wЁё-]+",main,re.UNICODE))
        h1=[x["text"] for x in parser.headings if x["tag"]=="h1"]
        h2=[x["text"] for x in parser.headings if x["tag"]=="h2"]
        h3=[x["text"] for x in parser.headings if x["tag"]=="h3"]
        low=main.lower()
        markers=[
          "страница создана и подготовлена для последующего наполнения",
          "контент будет добавлен позже",
          "страница находится в разработке",
          "раздел находится в разработке"
        ]
        explicit=any(x in low for x in markers)
        thin_placeholder=(words<180 and len(h2)<2 and len(parser.images)<2)
        if explicit and words<400 and len(h2)<4: status_class="placeholder"
        elif thin_placeholder: status_class="placeholder"
        elif words>=400 and len(h2)>=5 and len(parser.images)>=3: status_class="substantive"
        else: status_class="thin_or_partial"
        img_urls=[]
        for im in parser.images:
            img_urls.append(norm(im["src"]) or im["src"])
        return {
          "url":url,"http_status":status,"content_type":ct.split(";")[0],
          "title":parser.title.strip() or None,"description":parser.description,
          "robots":parser.robots,"canonical":norm(parser.canonical) if parser.canonical else None,
          "h1":h1,"h2_count":len(h2),"h3_count":len(h3),
          "main_word_count":words,"main_image_count":len(parser.images),
          "image_sources":img_urls,"faq_details_count":parser.details,
          "faq_class_markers":parser.faq_markers,"classification":status_class,
          "explicit_placeholder_marker":explicit,
          "internal_links_count":sum(1 for x in parser.links if norm(x)),
          "error":None
        }
    except urllib.error.HTTPError as e:
        return {"url":url,"http_status":int(e.code),"classification":"http_error","error":"HTTPError"}
    except Exception as e:
        return {"url":url,"http_status":None,"classification":"fetch_error","error":type(e).__name__+":"+str(e)[:250]}

seeds=[BASE+"page-checklist.html",BASE+"sitemap.xml",BASE+"sitemap_index.xml",BASE+"robots.txt"]
discovered=set()
source_status={}
sitemap_urls=[]
for u in seeds:
    try:
        status,ct,body=get(u,timeout=30); source_status[u]={"status":status,"content_type":ct.split(";")[0]}
        if u.endswith("page-checklist.html"):
            p=PageParser(); p.feed(body)
            for href in p.links:
                x=norm(href)
                if x and x!=norm(BASE+"page-checklist.html"): discovered.add(x)
        elif u.endswith(".xml") or "xml" in ct:
            try:
                root=ET.fromstring(body)
                for el in root.iter():
                    if el.tag.endswith("loc") and el.text:
                        x=norm(el.text)
                        if x: sitemap_urls.append(x)
            except Exception: pass
        elif u.endswith("robots.txt"):
            for line in body.splitlines():
                if line.lower().startswith("sitemap:"):
                    sm=norm(line.split(":",1)[1].strip())
                    if sm: sitemap_urls.append(sm)
    except Exception as e:
        source_status[u]={"status":None,"error":type(e).__name__}
# Process discovered sitemap URLs and possible sitemap index children.
sitemap_urls=list(dict.fromkeys(sitemap_urls))
for sm in sitemap_urls[:20]:
    if sm.endswith(".xml") or "sitemap" in sm:
        try:
            status,ct,body=get(sm,timeout=30)
            root=ET.fromstring(body)
            for el in root.iter():
                if el.tag.endswith("loc") and el.text:
                    x=norm(el.text)
                    if x: discovered.add(x)
        except Exception: pass
for u in sitemap_urls:
    if norm(u): discovered.add(norm(u))
urls=sorted(discovered)
if not urls: raise RuntimeError("No audit URLs discovered from checklist or sitemap.")
results=[]
with ThreadPoolExecutor(max_workers=8) as pool:
    futs={pool.submit(get_page,u):u for u in urls}
    for fut in as_completed(futs): results.append(fut.result())
results.sort(key=lambda x:x["url"])
counts={}
for r in results: counts[r["classification"]]=counts.get(r["classification"],0)+1
byrobots={}
for r in results:
    key=r.get("robots") or "(missing)"
    byrobots[key]=byrobots.get(key,0)+1
report={
 "status":"success","mode":"read_only_sitewide_page_audit","site":BASE,
 "source_status":source_status,"discovered_url_count":len(urls),
 "classification_counts":counts,"robots_counts":byrobots,
 "pages":results,"site_files_modified":[],"database_modified":False,"sitemap_modified":False
}
(OUT/"sitewide-pages-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
# Concise triage CSV and markdown
import csv
with (OUT/"sitewide-pages-audit.csv").open("w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f); w.writerow(["classification","http_status","main_word_count","h1_count","h2_count","image_count","robots","title","url","error"])
    for r in results: w.writerow([r.get("classification"),r.get("http_status"),r.get("main_word_count"),len(r.get("h1",[])),r.get("h2_count"),r.get("main_image_count"),r.get("robots"),r.get("title"),r["url"],r.get("error")])
lines=["# Общий аудит страниц сайта","",f"- Найдено URL: {len(urls)}",f"- HTTP/classification: {json.dumps(counts,ensure_ascii=False)}","", "## Страницы-заглушки"]
for r in results:
    if r["classification"]=="placeholder": lines.append(f"- {r.get('main_word_count',0)} слов; H2 {r.get('h2_count',0)}; изображений {r.get('main_image_count',0)} — {r['url']}")
lines += ["","## Тонкие или частично заполненные страницы"]
for r in results:
    if r["classification"]=="thin_or_partial": lines.append(f"- {r.get('main_word_count',0)} слов; H2 {r.get('h2_count',0)}; изображений {r.get('main_image_count',0)} — {r['url']}")
lines += ["","Была только проверка чтением HTTP-страниц. Изменений сайта, базы данных и sitemap не выполнялось. Классификация является предварительным фильтром по объёму текста, заголовкам и изображениям; перед подготовкой контента нужно проверить назначение каждой страницы и исключить архивные/служебные URL."]
(OUT/"sitewide-pages-audit-summary.md").write_text("\n".join(lines),encoding="utf-8")
print(json.dumps({"status":"success","discovered_url_count":len(urls),"classification_counts":counts,"robots_counts":byrobots,"source_status":source_status,"placeholder_urls":[r["url"] for r in results if r["classification"]=="placeholder"],"thin_urls":[r["url"] for r in results if r["classification"]=="thin_or_partial"],"artifacts":["sitewide-pages-audit.json","sitewide-pages-audit.csv","sitewide-pages-audit-summary.md"],"site_files_modified":[],"database_modified":False,"sitemap_modified":False},ensure_ascii=False,indent=2))
