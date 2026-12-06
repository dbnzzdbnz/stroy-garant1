from __future__ import annotations
import json, os, re, urllib.request
from pathlib import Path
from html.parser import HTMLParser

class Node:
    def __init__(self,tag,attrs,parent=None):
        self.tag,self.attrs,self.parent=tag,dict(attrs),parent
        self.children=[]
    def text(self):
        parts=[]
        for x in self.children: parts.append(x.text() if isinstance(x,Node) else x)
        return " ".join(" ".join(parts).split())
    def findall(self,pred):
        out=[self] if pred(self) else []
        for x in self.children:
            if isinstance(x,Node): out.extend(x.findall(pred))
        return out
class Parser(HTMLParser):
    VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True); self.root=Node("document",[]); self.stack=[self.root]
    def handle_starttag(self,t,a):
        n=Node(t,a,self.stack[-1]); self.stack[-1].children.append(n)
        if t not in self.VOID: self.stack.append(n)
    def handle_startendtag(self,t,a): self.stack[-1].children.append(Node(t,a,self.stack[-1]))
    def handle_endtag(self,t):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==t: self.stack=self.stack[:i]; break
    def handle_data(self,d):
        if d.strip(): self.stack[-1].children.append(d.strip())
def cls(n): return n.attrs.get("class","").split()
req=urllib.request.Request("https://stroy-garant1.ru/?mega-menu-audit=20261206",headers={"User-Agent":"Mozilla/5.0 CloudSandboxMenuAudit/1.0"})
with urllib.request.urlopen(req,timeout=30) as resp:
    page=resp.read().decode("utf-8","replace"); status=resp.status
p=Parser(); p.feed(page)
menus=p.root.findall(lambda n:"mega-menu" in cls(n))
menu=menus[0] if menus else None
cats=[]
if menu:
 for cat in menu.findall(lambda n:"mega-category" in cls(n)):
    h3=cat.findall(lambda n:n.tag=="h3")
    parent_a=h3[0].findall(lambda n:n.tag=="a") if h3 else []
    groups=[]
    for group in cat.findall(lambda n:"mega-subgroup" in cls(n)):
      h4=group.findall(lambda n:n.tag=="h4")
      a=h4[0].findall(lambda n:n.tag=="a") if h4 else []
      services=group.findall(lambda n:n.tag=="a")
      groups.append({"title":a[0].text() if a else (h4[0].text() if h4 else ""),
                     "href":a[0].attrs.get("href") if a else None,
                     "service_labels":[x.text() for x in group.findall(lambda n:n.tag=="li")]})
    cats.append({"title":h3[0].text() if h3 else "",
                 "href":parent_a[0].attrs.get("href") if parent_a else None,
                 "subcategories":groups})
all_links=menu.findall(lambda n:n.tag=="a") if menu else []
# Locate the actual homepage section by its rendered heading and read each card's real image URL.
headings=p.root.findall(lambda n:n.tag in {"h1","h2","h3","h4"} and "пространство" in n.text().lower())
section=None
if headings:
 n=headings[0]
 while n and "section" not in cls(n) and n.tag not in {"main","body"}: n=n.parent
 section=n
cards=[]
if section:
 for c in section.findall(lambda n:"service-card" in cls(n)):
    # select card roots only
    if c.parent and "service-grid" in cls(c.parent):
      imgs=c.findall(lambda n:n.tag=="img")
      hs=c.findall(lambda n:n.tag=="h3")
      links=c.findall(lambda n:n.tag=="a")
      cards.append({"title":hs[0].text() if hs else "",
                    "image":imgs[0].attrs.get("src") if imgs else None,
                    "image_alt":imgs[0].attrs.get("alt") if imgs else None,
                    "href":links[0].attrs.get("href") if links else None})
result={"http_status":status,"page_bytes":len(page.encode("utf-8")),"menu_found":bool(menu),
        "menu_link_count":len(all_links),"categories":cats,
        "homepage_section_found":bool(section),"homepage_cards":cards,
        "expected_parent_category_counts": {"categories":len(cats),"cards":len(cards)}}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"rendered-menu-and-home-images.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"http_status":status,"menu_found":bool(menu),"menu_link_count":len(all_links),
                  "categories":[{"title":c["title"],"subcategories":[{"title":s["title"],"href":s["href"]} for s in c["subcategories"]]} for c in cats],
                  "homepage_section_found":bool(section),"homepage_cards":cards},ensure_ascii=False,indent=2))
