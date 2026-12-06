from __future__ import annotations
import os,sys,json,re,urllib.request
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

class N:
 def __init__(self,t,a,p=None): self.tag=t;self.attrs=dict(a);self.parent=p;self.children=[]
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
  if d.strip():self.st[-1].children.append(d.strip())
api=SiteFilesApiClient.from_environment()
h=api.read_bytes("site-header.php").decode("utf-8-sig")
p=P();p.feed(h)
nodes=p.root.findall(lambda n:n.tag in {"button","nav","details","summary"} and any(k in (n.attrs.get("class","")+" "+n.attrs.get("id","")).lower() for k in ["menu","nav","burger","toggle"]))
buttons=[{"tag":n.tag,"class":n.attrs.get("class"),"id":n.attrs.get("id"),"aria_controls":n.attrs.get("aria-controls"),"aria_expanded":n.attrs.get("aria-expanded"),"text":n.text()[:120],"parent_class":n.parent.attrs.get("class") if n.parent else None} for n in nodes]
terms=[".main-nav","nav.main-nav",".nav-services","menu-open","mobile-menu","mobile-nav","nav-toggle","aria-expanded"]
contexts={}
for term in terms:
 hits=[m.start() for m in re.finditer(re.escape(term),h,re.I)]
 contexts[term]=[h[max(0,x-180):x+420] for x in hits[:18]]
jsfiles=[]
for item in api.list_dir("js",limit=200).get("items",[]):
 name=item.get("name") or item.get("path")
 path="js/"+name if name and not str(name).startswith("js/") else name
 if isinstance(path,str) and path.lower().endswith(".js"):
  try:
   content=api.read_bytes(path).decode("utf-8-sig")
   matches={}
   for term in ["main-nav","nav-services","menu-open","mobile-menu","aria-expanded","nav-toggle","menu-burger"]:
    hs=[m.start() for m in re.finditer(re.escape(term),content,re.I)]
    if hs:matches[term]=[content[max(0,x-220):x+420] for x in hs[:6]]
   jsfiles.append({"path":path,"size":len(content),"matches":matches})
  except Exception as exc:jsfiles.append({"path":path,"read_error":type(exc).__name__})
req=urllib.request.Request("https://stroy-garant1.ru/?mobile-menu-inspect=20261206",headers={"User-Agent":"Mozilla/5.0"})
with urllib.request.urlopen(req,timeout=30) as resp:
 live=resp.read().decode("utf-8","replace"); status=resp.status
lp=P();lp.feed(live)
live_nav=[]
for n in lp.root.findall(lambda n:n.tag in {"button","nav","details","summary"} and any(k in (n.attrs.get("class","")+" "+n.attrs.get("id","")).lower() for k in ["menu","nav","burger","toggle"])):
 live_nav.append({"tag":n.tag,"class":n.attrs.get("class"),"id":n.attrs.get("id"),"aria_controls":n.attrs.get("aria-controls"),"aria_expanded":n.attrs.get("aria-expanded"),"text":n.text()[:120],"parent_class":n.parent.attrs.get("class") if n.parent else None})
result={"source_nav_controls":buttons,"source_contexts":contexts,"javascript_files":jsfiles,"live_status":status,"live_nav_controls":live_nav}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"mobile-navigation-controls.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
