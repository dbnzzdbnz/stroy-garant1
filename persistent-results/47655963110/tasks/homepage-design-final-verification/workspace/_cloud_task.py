from __future__ import annotations
import html, json, os, re, sys, urllib.request, hashlib
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
class AnchorParser(HTMLParser):
    void={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active=False; self.depth=0; self.current=None; self.anchors=[]; self.stack=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        cls=(a.get("class") or "").split()
        if not self.active and tag=="div" and "mega-menu" in cls:
            self.active=True; self.depth=1; return
        if not self.active:return
        if tag not in self.void:self.depth+=1
        if tag=="a":
            self.current={"href":a.get("href"),"title":a.get("title"),"aria":a.get("aria-label"),"text":""}
    def handle_data(self,data):
        if self.active and self.current is not None:self.current["text"]+=data
    def handle_endtag(self,tag):
        if not self.active or tag in self.void:return
        if tag=="a" and self.current is not None:
            self.current["text"]=re.sub(r"\s+"," ",self.current["text"]).strip()
            self.anchors.append(self.current); self.current=None
        self.depth-=1
        if self.depth<=0:self.active=False

url="https://stroy-garant1.ru/?design-check=20261206-verify"
req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"})
with urllib.request.urlopen(req,timeout=35) as response:
    page_html=response.read(900000).decode("utf-8",errors="replace")
    home_status=int(response.status)

parser=AnchorParser();parser.feed(page_html)
visible=[a["text"] for a in parser.anchors]
required={
 "Вспашка земли на дачном участке":"Вспашка участка",
 "Ливневая канализация и водоотведение":"Ливневая канализация",
 "Проектирование малых архитектурных форм":"Проект МАФ",
 "Демонтаж домов и сооружений":"Демонтаж домов",
}
short_checks={}
for full,short in required.items():
    matches=[a for a in parser.anchors if a["text"]==short and (a["title"]==full or a["aria"]==full)]
    short_checks[full]={"short_visible_text_count":visible.count(short),"preserved_full_accessible_label":bool(matches)}
shorts_preserved=all(x["preserved_full_accessible_label"] for x in short_checks.values())
no_old_visible=all(full not in visible for full in required)
cta_count=page_html.count('class="service-card__more"')
route_paths=[
"/uslugi/landshaftnyy-dizayn/","/uslugi/landshaftnye-raboty/","/uslugi/inzhenernye-kommunikatsii/",
"/uslugi/ozelenenie/","/uslugi/blagoustroystvo/","/uslugi/uborka-i-raschistka/",
"/uslugi/snos-i-demontazh/","/uslugi/inzhenernyy-zamer/"]
route_count=sum(1 for path in route_paths if path in page_html)
css_url="https://stroy-garant1.ru/css/homepage-system.css?v=20261206-1"
css_req=urllib.request.Request(css_url,headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"})
with urllib.request.urlopen(css_req,timeout=30) as response:
    css=response.read(250000).decode("utf-8",errors="replace")
    css_status=int(response.status)
results={
 "homepage":{"status":home_status,"url":url},
 "mega_menu":{
  "anchor_count":len(parser.anchors),
  "short_label_examples":short_checks,
  "sample_visible_short_labels":["Вспашка участка","Ливневая канализация","Проект МАФ","Демонтаж домов"],
  "full_original_labels_absent_from_visible_menu":no_old_visible,
  "full_original_labels_kept_for_accessibility":shorts_preserved,
  "custom_scrollbar_marker":"mega-menu::-webkit-scrollbar" in page_html,
  "category_card_marker":".mega-category:hover" in page_html,
 },
 "service_grid":{
  "more_button_count":cta_count,
  "old_round_button_count":page_html.count('class="round-link"'),
  "route_count":route_count,
 },
 "stylesheet":{"status":css_status,"url":css_url,"cta_marker":"2026-12-06: clear service-card CTA buttons linked to the matching sections" in css,"button_style":".service-card__more" in css},
 "file_hashes":{
  "site-header.php":api.hash("site-header.php").get("sha256"),
  "index.php":api.hash("index.php").get("sha256"),
  "css/homepage-system.css":api.hash("css/homepage-system.css").get("sha256"),
 },
 "database_operations":0,
}
results["verified"]=(
 home_status==200 and css_status==200 and cta_count==8 and route_count==8
 and results["stylesheet"]["cta_marker"] and results["stylesheet"]["button_style"]
 and no_old_visible and shorts_preserved
 and results["mega_menu"]["custom_scrollbar_marker"]
)
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"homepage-design-final-verification.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
print("HOMEPAGE_FINAL_VERIFICATION",results["verified"],"menu anchors",len(parser.anchors),"buttons",cta_count)
if not results["verified"]:raise RuntimeError("Final verification has unresolved checks; inspect artifact.")
