from __future__ import annotations
import json,os,sys,base64,re,urllib.request
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
def read(path,limit=262144):
    data=bytearray();off=0
    while True:
        r=api.read_chunk(path,offset=off,limit=limit)
        b=base64.b64decode(r["content_base64"]);data.extend(b);off+=len(b)
        if r.get("eof") is True:return bytes(data)
        if not b:raise RuntimeError("empty chunk "+path)
router=read("site-page-router.php").decode("utf-8",errors="replace")
home=read("index.html").decode("utf-8-sig",errors="replace")
css=read("css/internal-pages.css").decode("utf-8",errors="replace")
sitemap=read("sitemap.xml").decode("utf-8",errors="replace")
out={"status":"success","routes":{},"home_links":{},"css_examples":{},"router_helpers":{},"http_status":{},"database_modified":False,"site_files_modified":False,"credentials_emitted":False}
for term in ["if ($slug === 'otzyvy')","function sgp_placeholder_section","function sgp_info_sidebar","sg-service-page-cta","$visualGallery =","$visualGallery;"]:
    ms=[m.start() for m in re.finditer(re.escape(term),router,re.I)]
    out["router_helpers"][term]=[{"offset":i,"context":router[max(0,i-1500):min(len(router),i+3600)]} for i in ms[:5]]
for term in ["О компании","id=\"about\"","class=\"section showcase-section\"","href=\"#contacts\""]:
    ms=[m.start() for m in re.finditer(re.escape(term),home,re.I)]
    out["home_links"][term]=[{"offset":i,"context":home[max(0,i-600):min(len(home),i+1100)]} for i in ms[:12]]
for selector in [".sg-service-page-cta",".sg-service-main",".sg-section",".sg-content",".sg-object-row",".sg-demo-reviews"]:
    ms=[m.start() for m in re.finditer(re.escape(selector),css,re.I)]
    out["css_examples"][selector]=[css[max(0,i-120):min(len(css),i+700)] for i in ms[:4]]
surls=re.findall(r'<loc>(.*?)</loc>',sitemap,re.I|re.S)
for url in ["https://stroy-garant1.ru/raboty/","https://stroy-garant1.ru/company-information.html","https://stroy-garant1.ru/o-kompanii/","https://stroy-garant1.ru/kontakty/","https://stroy-garant1.ru/otzyvy/"]:
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 CloudSandboxReviewQA/1.0"})
        with urllib.request.urlopen(req,timeout=25) as r:
            body=r.read(600000).decode("utf-8",errors="replace")
            title=re.search(r"<title[^>]*>(.*?)</title>",body,re.I|re.S)
            out["http_status"][url]={"status":r.status,"title":re.sub(r"\s+"," ",title.group(1)).strip() if title else None}
    except Exception as e:out["http_status"][url]={"status":None,"error":type(e).__name__+": "+str(e)[:160]}
out["sitemap_paths"]=[u for u in surls if any(k in u for k in ["raboty","company","o-kompanii","otzyvy"])]
p=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);p.mkdir(parents=True,exist_ok=True)
(p/"reviews-page-design-inspection.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_PAGE_DESIGN_INSPECTION=SUCCESS")
print(json.dumps(out,ensure_ascii=False,indent=2))