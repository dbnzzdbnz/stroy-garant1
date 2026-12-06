from __future__ import annotations
import os, sys, json, hashlib, re
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []
    def text(self):
        parts=[]
        for item in self.children:
            parts.append(item.text() if isinstance(item, Node) else item)
        return " ".join(" ".join(parts).split())
    def findall(self, pred):
        out=[]
        if pred(self): out.append(self)
        for item in self.children:
            if isinstance(item, Node): out.extend(item.findall(pred))
        return out

class TreeParser(HTMLParser):
    VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root=Node("document", [])
        self.stack=[self.root]
    def handle_starttag(self, tag, attrs):
        node=Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in self.VOID: self.stack.append(node)
    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, attrs, self.stack[-1]))
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:
                self.stack=self.stack[:i]
                break
    def handle_data(self, data):
        if data.strip(): self.stack[-1].children.append(data.strip())

def cls(node):
    return node.attrs.get("class","").split()

def descendants(node):
    return node.findall(lambda n: True)

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
caps=api.capabilities(refresh=True)
features=caps.get("features",{}) if isinstance(caps.get("features"),dict) else {}
db={"configured":features.get("database") is True,"checked":False,"connected":None,"driver":None}
if db["configured"]:
    q=api.db_ping()
    db.update({"checked":True,"connected":q.get("connected") is True,"driver":q.get("driver")})
hm=handler.get("capabilities",{}) if isinstance(handler,dict) else {}
hmeta=hm.get("handler",{}) if isinstance(hm,dict) else {}
preflight={"status":"success","handler_version":hmeta.get("version") if isinstance(hmeta,dict) else None,
           "site_files_api_reachable":isinstance(ping,dict),"available_features":sorted(k for k,v in features.items() if v is True),
           "database":db,"credentials_emitted":False,"database_modified":False,"site_files_modified":False}

paths=["site-header.php","index.php","css/homepage-system.css"]
files={}
texts={}
for path in paths:
    try:
        raw=api.read_bytes(path)
        txt=raw.decode("utf-8-sig")
        texts[path]=txt
        files[path]={"exists":True,"size_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    except Exception as exc:
        files[path]={"exists":False,"error_type":type(exc).__name__,"error":str(exc)[:240]}

header=texts.get("site-header.php","")
index=texts.get("index.php","")
header_tree=TreeParser(); header_tree.feed(header)
menu_nodes=[n for n in header_tree.root.findall(lambda n: "mega-menu" in cls(n))]
menu=menu_nodes[0] if menu_nodes else None
categories=[]
if menu:
    for cat in menu.findall(lambda n: "mega-category" in cls(n)):
        links=cat.findall(lambda n: n.tag=="a")
        categories.append({
            "class": " ".join(cls(cat)),
            "heading": next((n.text() for n in cat.findall(lambda n:n.tag in {"h2","h3","h4","h5"})), ""),
            "links":[{"text":a.text(),"href":a.attrs.get("href"),"title":a.attrs.get("title","")} for a in links]
        })
menu_summary={"found":bool(menu),"class": " ".join(cls(menu)) if menu else None,
              "category_count":len(categories),"anchor_count":len(menu.findall(lambda n:n.tag=="a")) if menu else 0,
              "categories":categories}

index_tree=TreeParser(); index_tree.feed(index)
headings=index_tree.root.findall(lambda n:n.tag in {"h1","h2","h3","h4","h5"} and "создаем пространство для жизни" in n.text().lower())
section=None
if headings:
    n=headings[0]
    while n and n.tag not in {"section","main"}: n=n.parent
    section=n
image_items=[]
if section:
    for img in section.findall(lambda n:n.tag=="img"):
        image_items.append({"src":img.attrs.get("src"),"alt":img.attrs.get("alt"),"class":img.attrs.get("class","")})
    card_nodes=section.findall(lambda n:any("service" in c or "card" in c for c in cls(n)) and n.tag in {"article","a","div","li"})
    # keep only likely card roots, avoiding nested duplicate containers
    for card in card_nodes:
        direct_parent=card.parent
        if direct_parent and any("service" in c or "grid" in c for c in cls(direct_parent)):
            links=card.findall(lambda x:x.tag=="a")
            imgs=card.findall(lambda x:x.tag=="img")
            image_items.append({"card_class":" ".join(cls(card)),"title":card.text()[:180],
                                "hrefs":[a.attrs.get("href") for a in links],
                                "images":[i.attrs.get("src") for i in imgs]})
section_summary={"heading_found":bool(headings),"section_class":" ".join(cls(section)) if section else None,
                 "images_and_cards":image_items}
# Useful raw excerpts to inspect real markup without exposing unrelated PHP.
def block_excerpt(source, needle, before=800, after=18000):
    pos=source.lower().find(needle.lower())
    return source[max(0,pos-before):pos+after] if pos>=0 else None
report={"preflight":preflight,"files":files,"menu":menu_summary,"homepage_section":section_summary,
        "menu_excerpt":block_excerpt(header,'class="mega-menu',0,22000),
        "homepage_heading_excerpt":block_excerpt(index,"Создаем пространство для жизни",900,13000)}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"mega-menu-source-inspection.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"preflight":preflight,"files":files,"menu":{"found":menu_summary["found"],"category_count":len(categories),"anchor_count":menu_summary["anchor_count"],"categories":[{"heading":x["heading"],"hrefs":[y["href"] for y in x["links"][:3]],"link_count":len(x["links"])} for x in categories]},
                  "homepage_section":section_summary},ensure_ascii=False,indent=2))
