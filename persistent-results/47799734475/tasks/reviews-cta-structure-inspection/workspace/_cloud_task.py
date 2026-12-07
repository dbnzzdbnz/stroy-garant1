from __future__ import annotations
import json, os, re, sys, hashlib
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
files=["index.html","otzyvy/index.html"]
report={"status":"success","files":{},"database_modified":False,"site_files_modified":False,"credentials_emitted":False}
for path in files:
    raw=api.read_bytes(path)
    text=raw.decode("utf-8-sig",errors="replace")
    class Node:
        def __init__(self,tag,attrs,start):
            self.tag=tag; self.attrs=dict(attrs); self.start=start; self.end=None; self.children=[]; self.data=[]
        @property
        def content(self): return "".join(self.data)+"".join(c.content for c in self.children)
    class P(HTMLParser):
        void={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
        def __init__(self,src):
            super().__init__(convert_charrefs=False); self.src=src; self.root=Node("root",[],0); self.stack=[self.root]
            self.offsets=[0]
            for m in re.finditer("\n",src): self.offsets.append(m.end())
        def off(self):
            line,col=self.getpos(); return self.offsets[line-1]+col
        def handle_starttag(self,tag,attrs):
            n=Node(tag,attrs,self.off()); self.stack[-1].children.append(n)
            if tag not in self.void: self.stack.append(n)
            else: n.end=self.off()+len(self.get_starttag_text() or "")
        def handle_startendtag(self,tag,attrs):
            n=Node(tag,attrs,self.off()); n.end=self.off()+len(self.get_starttag_text() or ""); self.stack[-1].children.append(n)
        def handle_endtag(self,tag):
            for i in range(len(self.stack)-1,0,-1):
                if self.stack[i].tag==tag:
                    self.stack[i].end=self.off()
                    self.stack=self.stack[:i]
                    break
        def handle_data(self,data):
            self.stack[-1].data.append(data)
        def handle_entityref(self,name): self.stack[-1].data.append("&"+name+";")
        def handle_charref(self,name): self.stack[-1].data.append("&#"+name+";")
    p=P(text); p.feed(text)
    nodes=[]
    def walk(n,ancestors):
        for c in n.children:
            nodes.append((c,ancestors))
            walk(c,ancestors+[c])
    walk(p.root,[])
    review_nodes=[]
    for n,anc in nodes:
        cls=n.attrs.get("class","").split()
        if "review-card" in cls:
            ancestors=[]
            for a in anc:
                if a.tag in ("section","main","div","article"):
                    ancestors.append({"tag":a.tag,"id":a.attrs.get("id"),"class":a.attrs.get("class","")[:160],
                                      "aria-label":a.attrs.get("aria-label"),"text":re.sub(r"\s+"," ",a.content)[:260]})
            review_nodes.append({"start":n.start,"end":n.end,"text":re.sub(r"\s+"," ",n.content)[:500],"ancestors":ancestors[-6:]})
    anchors=[]
    for n,anc in nodes:
        if n.tag=="a":
            txt=re.sub(r"\s+"," ",n.content).strip()
            cls=n.attrs.get("class","")
            if "btn--shine" in cls.split() and txt=="Подробнее":
                start=n.start
                parent=anc[-1] if anc else p.root
                context_start=max(0,start-800)
                context_end=min(len(text),(n.end or start)+400)
                anchors.append({"start":start,"end":n.end,"href":n.attrs.get("href"),"class":cls,"text":txt,
                                "ancestor_titles":[re.sub(r"\s+"," ",a.content).strip()[:160] for a in anc[-5:] if a.tag in ("article","div","section")],
                                "raw_context":text[context_start:context_end]})
    id_sections=[]
    for n,anc in nodes:
        if n.tag in ("section","main") and ("review-card" in n.content or "review-track" in n.content):
            id_sections.append({"tag":n.tag,"id":n.attrs.get("id"),"class":n.attrs.get("class"),"start":n.start,"end":n.end,
                                "text":re.sub(r"\s+"," ",n.content)[:1500],
                                "raw_start":text[max(0,n.start-160):n.start+180]})
    report["files"][path]={
      "size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
      "review_card_count":len(review_nodes),"review_cards":review_nodes,
      "review_containers":id_sections,"home_details_buttons":anchors,
      "title":re.search(r"<title[^>]*>(.*?)</title>",text,re.I|re.S).group(1).strip() if re.search(r"<title[^>]*>(.*?)</title>",text,re.I|re.S) else None,
      "demo_terms":{term:len(re.findall(re.escape(term),text,re.I)) for term in
                    ["ИИ‑иллюстрация","не фото заказчика","Макет текста","демонстрационные отзывы","примеры отзывов","Демонстрационный пример","демонстрационные макеты","Пример формулировки"]}
    }
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"reviews-and-cta-structure.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_CTA_STRUCTURE=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))