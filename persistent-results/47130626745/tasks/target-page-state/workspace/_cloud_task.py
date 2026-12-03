from __future__ import annotations
import json, os, sys, re, urllib.request, hashlib
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
result={"status":"started","read_only":True,"site_files_modified":False,"database_modified":False}
def read(path): return api.read_bytes(path).decode("utf-8-sig",errors="replace")
registry=json.loads(read("service-pages.json"))
slug="myagkaya-otmostka-vokrug-doma"
found=[]
def walk(node, ancestors=None):
    ancestors=ancestors or []
    if isinstance(node,dict):
        if node.get("slug")==slug:
            found.append({"ancestors":ancestors,"item":node})
        for k,v in node.items():
            if isinstance(v,(dict,list)):
                walk(v,ancestors+[{"key":k,"title":node.get("title"),"slug":node.get("slug")}])
    elif isinstance(node,list):
        for i,v in enumerate(node): walk(v,ancestors+[{"index":i}])
walk(registry)
result["registry_matches"]=found
page_url="https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/"+slug+"/"
parent_url="https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/"
class MetaParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.title=False; self.title_text=[]; self.h1=False; self.h1_text=[]; self.h2=False; self.h2_text=[]; self.meta=[]; self.links=[]; self.imgs=[]; self.robots=[]; self.canonical=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="title": self.title=True
        if tag=="h1": self.h1=True
        if tag=="h2": self.h2=True
        if tag=="meta" and a.get("name","").lower() in ("description","robots"): self.meta.append(a)
        if tag=="link" and a.get("rel","").lower()=="canonical": self.canonical.append(a.get("href"))
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="img": self.imgs.append({"src":a.get("src"),"alt":a.get("alt"),"width":a.get("width"),"height":a.get("height")})
    def handle_endtag(self,tag):
        if tag=="title": self.title=False
        if tag=="h1": self.h1=False
        if tag=="h2": self.h2=False
    def handle_data(self,data):
        t=data.strip()
        if not t:return
        if self.title:self.title_text.append(t)
        if self.h1:self.h1_text.append(t)
        if self.h2:self.h2_text.append(t)
for label,url in [("target",page_url),("parent",parent_url)]:
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"CloudSandboxReadOnlyAudit/1.0"})
        with urllib.request.urlopen(req,timeout=35) as resp:
            html=resp.read().decode("utf-8",errors="replace")
            parser=MetaParser();parser.feed(html)
            text=re.sub(r"<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>"," ",html,flags=re.I|re.S)
            text=re.sub(r"<[^>]+>"," ",text); text=re.sub(r"\s+"," ",text).strip()
            result[label]={"http":resp.status,"final_url":resp.geturl(),"bytes":len(html.encode("utf-8")),"sha256":hashlib.sha256(html.encode("utf-8")).hexdigest(),"title":" ".join(parser.title_text),"h1":" ".join(parser.h1_text),"meta":parser.meta,"canonical":parser.canonical,"h2":parser.h2_text,"images":parser.imgs[:30],"links":parser.links[:80],"text_sample":text[:8000]}
    except Exception as e: result[label]={"error":type(e).__name__+":"+str(e)}
result["page_template"]=read("page-template.php")
result["status"]="success"
(out/"target-page-current-state.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in result.items() if k not in ["page_template","target","parent"]},ensure_ascii=False,indent=2))
