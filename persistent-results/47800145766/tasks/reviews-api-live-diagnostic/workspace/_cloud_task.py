from __future__ import annotations
import json, os, re, sys, urllib.request, hashlib
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
result={"status":"success","api_checks":{},"live_pages":{},"database_modified":False,"site_files_modified":False,"credentials_emitted":False}
for path in ["index.html","otzyvy/index.html"]:
    entry={"path":path}
    for op,fn in [("stat",lambda p:path and api.stat(p)),("hash",lambda p:api.hash(p)),("read_chunk",lambda p:api.read_chunk(p,offset=0,limit=262144))]:
        try:
            r=fn(path)
            if op=="read_chunk":
                entry["read_chunk"]={k:v for k,v in r.items() if k not in ("content_base64","content")}
                entry["read_chunk"]["content_base64_present"]=isinstance(r.get("content_base64"),str)
                if isinstance(r.get("content_base64"),str):
                    import base64
                    raw=base64.b64decode(r["content_base64"])
                    entry["read_chunk"]["bytes"]=len(raw)
                    entry["read_chunk"]["text_preview"]=raw[:700].decode("utf-8",errors="replace")
            else: entry[op]=r
        except Exception as e: entry[op+"_error"]=type(e).__name__+": "+str(e)[:280]
    result["api_checks"][path]=entry

class P(HTMLParser):
    void={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self): super().__init__(convert_charrefs=True); self.stack=[]; self.out=[]; self.anchors=[]; self.sections=[]; self.titles=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        n={"tag":tag,"attrs":a,"text":"","start":len(self.out),"children":[]}
        if self.stack: self.stack[-1]["children"].append(n)
        self.stack.append(n)
        if tag=="a": self.anchors.append(n)
        if tag in ("section","main","article"): self.sections.append(n)
        if tag in ("h1","h2","h3"): self.titles.append(n)
        if tag in self.void: self.handle_endtag(tag)
    def handle_startendtag(self,tag,attrs): self.handle_starttag(tag,attrs); self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i]["tag"]==tag:
                self.stack=self.stack[:i]; break
    def handle_data(self,data):
        t=" ".join(data.split())
        if not t:return
        self.out.append(t)
        for n in self.stack:n["text"]+=(" " if n["text"] else "")+t

def get(url):
    q=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 CloudSandboxReviewCheck/1.0"})
    with urllib.request.urlopen(q,timeout=35) as r:
        return r.status,r.read(6*1024*1024).decode("utf-8",errors="replace")

for url in ["https://stroy-garant1.ru/","https://stroy-garant1.ru/otzyvy/"]:
    try:
        status,body=get(url); p=P();p.feed(body)
        anchors=[]
        for a in p.anchors:
            attrs=a["attrs"]; txt=re.sub(r"\s+"," ",a["text"]).strip()
            if "btn--shine" in attrs.get("class","").split() or txt=="Подробнее":
                anchors.append({"href":attrs.get("href"),"class":attrs.get("class"),"text":txt,
                                "nearby":body[max(0,body.find("<a",0)+0):0] if False else None})
        sections=[]
        for s in p.sections:
            txt=re.sub(r"\s+"," ",s["text"]).strip()
            if ("review-card" in str(s["attrs"]) or "отзыв" in txt.lower() or "review-card" in body[max(0,0):0]):
                sections.append({"tag":s["tag"],"id":s["attrs"].get("id"),"class":s["attrs"].get("class"),
                                 "text":txt[:1600]})
        titles=[re.sub(r"\s+"," ",x["text"]).strip() for x in p.titles]
        review_card_count=len(re.findall(r'class=["\'][^"\']*\breview-card\b',body,re.I))
        result["live_pages"][url]={"status":status,"title":titles[:30],"review_card_count":review_card_count,
                                   "anchors":anchors,"sections":sections[:40],
                                   "demo_terms":{t:len(re.findall(re.escape(t),body,re.I)) for t in
                                   ["ИИ‑иллюстрация","не фото заказчика","Макет текста","демонстрационные отзывы","примеры отзывов","Демонстрационный пример","демонстрационные макеты","Пример формулировки"]}}
    except Exception as e: result["live_pages"][url]={"error":type(e).__name__+": "+str(e)[:280]}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"reviews-api-live-diagnostic.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_API_LIVE_DIAGNOSTIC")
print(json.dumps(result,ensure_ascii=False,indent=2))