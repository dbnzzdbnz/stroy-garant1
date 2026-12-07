from __future__ import annotations
import json, os, sys, re, base64, hashlib
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, MAX_FILE_CHUNK_BYTES
api=SiteFilesApiClient.from_environment()

def read_limited(path,chunk=262144):
    data=bytearray();off=0
    while True:
        r=api.read_chunk(path,offset=off,limit=chunk)
        b=base64.b64decode(r["content_base64"])
        data.extend(b);off+=len(b)
        if r.get("eof") is True:return bytes(data)
        if not b: raise RuntimeError("empty non-eof chunk "+path)

home_bytes=read_limited("index.html")
home=home_bytes.decode("utf-8-sig",errors="replace")
router_meta=api.stat("site-page-router.php")
router_hash=api.hash("site-page-router.php")
# Scan the router in chunks without altering any file.
router_raw=read_limited("site-page-router.php",chunk=262144)
router=router_raw.decode("utf-8",errors="replace")
result={"status":"success","home":{"size":len(home_bytes),"sha256":hashlib.sha256(home_bytes).hexdigest(),
                                   "cta_blocks":[],"review_section":None},
        "router":{"size":len(router_raw),"sha256":hashlib.sha256(router_raw).hexdigest(),
                  "stat":router_meta,"hash":router_hash,"matches":{}},
        "database_modified":False,"site_files_modified":False,"credentials_emitted":False}
for m in re.finditer(r'<a\b[^>]*class=["\'][^"\']*\bbtn--shine\b[^"\']*["\'][^>]*>.*?</a>',home,re.I|re.S):
    block=m.group(0)
    tx=re.sub(r"<[^>]+>"," ",block);tx=re.sub(r"\s+"," ",tx).strip()
    if tx=="Подробнее":
        before=home[max(0,m.start()-2200):m.start()]
        after=home[m.end():min(len(home),m.end()+300)]
        headings=re.findall(r'<(?:div|p)[^>]*class=["\'][^"\']*(?:section-kicker|sect-kicker|showcase-heading__copy|section-title|eyebrow)[^"\']*["\'][^>]*>.*?</(?:div|p)>|<h[1-4][^>]*>.*?</h[1-4]>',before,re.I|re.S)
        result["home"]["cta_blocks"].append({"offset":m.start(),"href":re.search(r'href=["\']([^"\']*)',block,re.I).group(1),
           "heading_candidates":[re.sub(r"<[^>]+>"," ",h).strip()[:300] for h in headings[-5:]],
           "before_context":before[-1300:],"button":block,"after_context":after})
for q in ['id="reviews"','review-card','href="#contacts"','Доверие начинается с опыта']:
    result["home"].setdefault("term_offsets",{})[q]=[m.start() for m in list(re.finditer(re.escape(q),home,re.I))[:40]]
pos=home.find('id="reviews"')
if pos>=0:
    end=home.find('</section>',pos)
    result["home"]["review_section"]={"start":pos,"end":end+10 if end>=0 else None,
      "before":home[max(0,pos-250):pos],"start_context":home[pos:pos+850],
      "tail":home[max(pos,end-900):end+10] if end>=0 else ""}
for term in ["Примеры отзывов по направлениям работ","демонстрационные отзывы","СТРОЙ ГАРАНТ · ДЕМОНСТРАЦИОННЫЕ ОТЗЫВЫ","sg-demo-reviews","review-card__label","ИИ‑иллюстрация · не фото заказчика"]:
    idxs=[m.start() for m in list(re.finditer(re.escape(term),router,re.I))[:40]]
    wins=[]
    for i in idxs[:10]: wins.append({"offset":i,"context":router[max(0,i-550):i+1000]})
    result["router"]["matches"][term]={"count":len(idxs),"examples":wins}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"reviews-router-and-home-context.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_ROUTER_AND_HOME_CONTEXT=SUCCESS")
print(json.dumps(result,ensure_ascii=False,indent=2))