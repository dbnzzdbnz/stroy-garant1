from __future__ import annotations
import html, json, os, re, sys
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
header = api.read_bytes("site-header.php").decode("utf-8", errors="replace")
home = api.read_bytes("index.php").decode("utf-8", errors="replace")

class MegaParser(HTMLParser):
    void = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__()
        self.active=False; self.depth=0; self.links=[]; self.headings=[]; self.current=None
    def handle_starttag(self, tag, attrs):
        a=dict(attrs); classes=(a.get("class") or "").split()
        if not self.active and tag=="div" and "mega-menu" in classes:
            self.active=True; self.depth=1; return
        if not self.active: return
        if tag not in self.void: self.depth += 1
        if tag in ("h3","h4","h5"): self.current={"tag":tag,"text":""}
        if tag=="a":
            item={"href":html.unescape(a.get("href") or ""),"class":a.get("class") or "",
                  "title":html.unescape(a.get("title") or ""),"aria":html.unescape(a.get("aria-label") or ""),
                  "text":""}
            self.links.append(item)
            self.anchor=item
    def handle_data(self, data):
        if self.active:
            if self.links and getattr(self,"anchor",None) is self.links[-1]:
                self.links[-1]["text"] += data
            if self.current is not None: self.current["text"] += data
    def handle_endtag(self, tag):
        if not self.active or tag in self.void: return
        if tag=="a": self.anchor=None
        if self.current is not None and tag==self.current["tag"]:
            text=re.sub(r"\s+"," ",self.current["text"]).strip()
            if text:self.headings.append(text)
            self.current=None
        self.depth-=1
        if self.depth<=0:self.active=False

def css_rules_with_mega(source):
    rules=[]
    # Pull inline style blocks and retain only rules whose selector contains "mega".
    for style in re.findall(r"<style\b[^>]*>(.*?)</style\s*>",source,re.I|re.S):
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}",style,re.S):
            selector=re.sub(r"\s+"," ",m.group(1)).strip()
            if "mega" in selector.lower():
                rules.append({"selector":selector,"declarations":re.sub(r"\s+"," ",m.group(2)).strip()})
    return rules

parser=MegaParser(); parser.feed(header)
long=[x for x in parser.links if len(re.sub(r"\s+"," ",x["text"]).strip())>=21]
cards=[]
gridpos=home.find('class="service-grid')
if gridpos>=0:
    start=home.rfind("<div",0,gridpos)
    section=home[start:start+30000]
    for article in re.findall(r"<article\b[^>]*class=['\"][^'\"]*service-card[^'\"]*['\"][^>]*>.*?</article\s*>",section,re.I|re.S):
        title=re.search(r"<h[2-5]\b[^>]*>(.*?)</h[2-5]\s*>",article,re.I|re.S)
        link=re.search(r"<a\b([^>]*)class=['\"]round-link['\"]([^>]*)>",article,re.I|re.S)
        attrs=""
        if link: attrs=link.group(1)+" "+link.group(2)
        href=re.search(r"href=['\"]([^'\"]+)['\"]",attrs,re.I)
        cards.append({"title":re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",html.unescape(title.group(1)))).strip() if title else "",
                      "href":html.unescape(href.group(1)) if href else None})
report={
 "header_sha256":api.hash("site-header.php").get("sha256"),
 "index_sha256":api.hash("index.php").get("sha256"),
 "menu_link_count":len(parser.links),
 "menu_heading_count":len(parser.headings),
 "menu_headings":parser.headings,
 "long_menu_links":[{"text":re.sub(r"\s+"," ",x["text"]).strip(),"href":x["href"],"title":x["title"]} for x in long],
 "all_menu_links":[{"text":re.sub(r"\s+"," ",x["text"]).strip(),"href":x["href"],"class":x["class"]} for x in parser.links],
 "mega_css_rules":css_rules_with_mega(header),
 "service_cards":cards,
 "service_grid_css":{sel:(lambda p: home[p:p+800])(home.find(sel)) for sel in [".service-grid {",".service-card__body {",".round-link {"] if home.find(sel)>=0},
 "header_closings":{"style_count":len(re.findall(r"</style\s*>",header,re.I)),"header_end":header[-1000:]}
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"mega-menu-detail.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("MEGA_MENU_DETAIL_READY",len(parser.links),len(cards))
