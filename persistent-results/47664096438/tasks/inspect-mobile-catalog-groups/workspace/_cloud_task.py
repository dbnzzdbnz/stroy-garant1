from __future__ import annotations
import os,sys,json,re
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

class N:
 def __init__(self,t,a,p=None):self.tag=t;self.attrs=dict(a);self.parent=p;self.children=[]
 def text(self):
  return " ".join(" ".join((x.text() if isinstance(x,N) else x) for x in self.children).split())
 def findall(self,pred):
  o=[self] if pred(self) else []
  for x in self.children:
   if isinstance(x,N):o.extend(x.findall(pred))
  return o
class P(HTMLParser):
 VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
 def __init__(self):super().__init__(convert_charrefs=True);self.root=N("doc",[]);self.st=[self.root]
 def handle_starttag(self,t,a):
  n=N(t,a,self.st[-1]);self.st[-1].children.append(n)
  if t not in self.VOID:self.st.append(n)
 def handle_startendtag(self,t,a):self.st[-1].children.append(N(t,a,self.st[-1]))
 def handle_endtag(self,t):
  for i in range(len(self.st)-1,0,-1):
   if self.st[i].tag==t:self.st=self.st[:i];break
 def handle_data(self,d):
  if d:self.st[-1].children.append(d)
api=SiteFilesApiClient.from_environment()
h=api.read_bytes("site-header.php").decode("utf-8-sig")
p=P();p.feed(h)
groups=[]
for g in p.root.findall(lambda n:n.tag=="details" and "sg-mobile-service-group" in n.attrs.get("class","").split()):
 sm=next(iter(g.findall(lambda n:n.tag=="summary")),None)
 links=g.findall(lambda n:n.tag=="a")
 groups.append({"summary":sm.text() if sm else None,
                "links":[{"class":a.attrs.get("class"),"text":a.text(),"href":a.attrs.get("href"),"title":a.attrs.get("title"),"aria_label":a.attrs.get("aria-label")} for a in links]})
mobile=api.read_bytes("js/mobile-navigation.js").decode("utf-8-sig")
idx=api.read_bytes("index.php").decode("utf-8-sig")
idx=re.sub(r"<\?php.*?\?>","",idx,flags=re.S|re.I)
ip=P();ip.feed(idx)
cards=[]
for c in ip.root.findall(lambda n:n.tag=="article" and "service-card" in n.attrs.get("class","").split()):
 if c.parent and "service-grid" in c.parent.attrs.get("class","").split():
  h3=next(iter(c.findall(lambda n:n.tag=="h3")),None); im=next(iter(c.findall(lambda n:n.tag=="img")),None); a=next(iter(c.findall(lambda n:n.tag=="a")),None)
  cards.append({"title":h3.text() if h3 else None,"image":im.attrs.get("src") if im else None,"alt":im.attrs.get("alt") if im else None,"href":a.attrs.get("href") if a else None})
terms=["sg-mobile-nav","sg-mobile-nav-catalog","sg-mobile-service-groups","sg-mobile-menu-toggle"]
css={}
for t in terms:
 hits=[m.start() for m in re.finditer(re.escape(t),h,re.I)]
 css[t]=[h[max(0,x-200):x+700] for x in hits[:10]]
result={"current_header_sha256":api.hash("site-header.php").get("sha256"),
        "mobile_group_count":len(groups),"mobile_groups":groups,"homepage_cards":cards,
        "mobile_nav_script":mobile,"css_contexts":css}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"mobile-catalog-structure.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"header_sha256":result["current_header_sha256"],"mobile_group_count":len(groups),"mobile_groups":groups,"homepage_cards":cards,"mobile_js":mobile},ensure_ascii=False,indent=2))
