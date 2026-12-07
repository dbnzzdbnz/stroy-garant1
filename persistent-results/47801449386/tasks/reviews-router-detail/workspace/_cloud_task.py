from __future__ import annotations
import json,os,sys,base64,re
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
def read(path,chunk=262144):
    data=bytearray();off=0
    while True:
        r=api.read_chunk(path,offset=off,limit=chunk); b=base64.b64decode(r["content_base64"])
        data.extend(b);off+=len(b)
        if r.get("eof") is True:return bytes(data)
        if not b:raise RuntimeError("empty chunk")
router=read("site-page-router.php").decode("utf-8",errors="replace")
home=read("index.html").decode("utf-8-sig",errors="replace")
terms=["Отзывы о работах","$visualGallery","sg-demo-reviews","$demoReviewTexts","$objectVisuals","otzyvy","Примеры отзывов по направлениям работ","Демонстрационные отзывы"]
out={"status":"success","router":{},"home":{},"database_modified":False,"site_files_modified":False,"credentials_emitted":False}
for term in terms:
    ms=[m.start() for m in re.finditer(re.escape(term),router,re.I)]
    out["router"][term]=[{"offset":i,"context":router[max(0,i-1300):min(len(router),i+2400)]} for i in ms[:12]]
for term in ["portfolio-card","showcase-heading","<section class=\"section section--soft review-section\"","id=\"about\""]:
    ms=[m.start() for m in re.finditer(re.escape(term),home,re.I)]
    out["home"][term]=[{"offset":i,"context":home[max(0,i-650):min(len(home),i+1200)]} for i in ms[:5]]
p=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);p.mkdir(parents=True,exist_ok=True)
(p/"reviews-router-detail.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_ROUTER_DETAIL=SUCCESS")
print(json.dumps(out,ensure_ascii=False,indent=2))