from __future__ import annotations
import html, json, os, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
def clean_text(markup):
    markup=re.sub(r"<script\b.*?</script\s*>"," ",markup,flags=re.I|re.S)
    markup=re.sub(r"<style\b.*?</style\s*>"," ",markup,flags=re.I|re.S)
    markup=re.sub(r"<[^>]+>"," ",markup)
    return re.sub(r"\s+"," ",html.unescape(markup)).strip()
def attrs_dict(source):
    attrs={}
    for m in re.finditer(r"""([\w:-]+)\s*=\s*(["'])(.*?)\2""",source,re.I|re.S):
        attrs[m.group(1).lower()]=html.unescape(m.group(3))
    return attrs

url="https://stroy-garant1.ru/?design-check=20261206-verify2"
req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"})
with urllib.request.urlopen(req,timeout=35) as response:
    page_html=response.read(900000).decode("utf-8",errors="replace")
    home_status=int(response.status)

# A raw anchor scan avoids stopping early on older nested legacy div wrappers.
anchors=[]
for m in re.finditer(r"<a\b([^>]*)>(.*?)</a\s*>",page_html,re.I|re.S):
    attrs=attrs_dict(m.group(1))
    href=attrs.get("href","")
    if href.startswith("/uslugi/"):
        anchors.append({
            "href":href,
            "visible":clean_text(m.group(2)),
            "title":attrs.get("title",""),
            "aria":attrs.get("aria-label",""),
        })
short_pairs={
 "Вспашка земли на дачном участке":"Вспашка участка",
 "Ливневая канализация и водоотведение":"Ливневая канализация",
 "Проектирование малых архитектурных форм":"Проект МАФ",
 "Демонтаж домов и сооружений":"Демонтаж домов",
 "Укладка тротуарной плитки на готовое основание":"Плитка на готовом основании",
 "Отмостка вокруг свайно-винтового фундамента":"Отмостка у свайного фундамента",
}
label_checks={}
for full,short in short_pairs.items():
    matches=[a for a in anchors if a["visible"]==short and (a["title"]==full or a["aria"]==full)]
    label_checks[full]={
       "short_visible_link_count":sum(1 for a in anchors if a["visible"]==short),
       "matching_href_count":len(matches),
       "full_label_preserved_accessibly":bool(matches),
       "original_not_displayed_as_link_text":not any(a["visible"]==full for a in anchors),
    }
link_labels=[a["visible"] for a in anchors]
cta_count=len(re.findall(r"<a\b[^>]*class=['\"][^'\"]*\bservice-card__more\b[^'\"]*['\"][^>]*>",page_html,re.I))
old_round_count=len(re.findall(r"<a\b[^>]*class=['\"][^'\"]*\bround-link\b[^'\"]*['\"][^>]*>",page_html,re.I))
routes=[
"/uslugi/landshaftnyy-dizayn/","/uslugi/landshaftnye-raboty/","/uslugi/inzhenernye-kommunikatsii/",
"/uslugi/ozelenenie/","/uslugi/blagoustroystvo/","/uslugi/uborka-i-raschistka/",
"/uslugi/snos-i-demontazh/","/uslugi/inzhenernyy-zamer/"]
route_count=sum(1 for route in routes if route in page_html)
css_url="https://stroy-garant1.ru/css/homepage-system.css?v=20261206-1"
css_req=urllib.request.Request(css_url,headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"})
with urllib.request.urlopen(css_req,timeout=30) as response:
    css=response.read(250000).decode("utf-8",errors="replace")
    css_status=int(response.status)
results={
 "homepage":{"status":home_status,"url":url},
 "mega_menu":{
  "service_link_count":len(anchors),
  "short_label_examples":label_checks,
  "original_labels_not_visible_as_link_text":all(x["original_not_displayed_as_link_text"] for x in label_checks.values()),
  "full_original_labels_preserved_for_accessibility":all(x["full_label_preserved_accessibly"] for x in label_checks.values()),
  "custom_scrollbar_css_present":"mega-menu::-webkit-scrollbar" in page_html and "scrollbar-color: #5b9e16 #edf4e8" in page_html,
  "category_card_hover_css_present":".mega-category:hover" in page_html,
  "short_labels_sample_visible":all(any(a["visible"]==short for a in anchors) for short in short_pairs.values()),
 },
 "service_grid":{
  "more_button_count":cta_count,
  "old_round_button_count":old_round_count,
  "service_routes_found":route_count,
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
 home_status==200 and css_status==200 and cta_count==8 and old_round_count==0 and route_count==8
 and results["stylesheet"]["cta_marker"] and results["stylesheet"]["button_style"]
 and results["mega_menu"]["original_labels_not_visible_as_link_text"]
 and results["mega_menu"]["full_original_labels_preserved_for_accessibility"]
 and results["mega_menu"]["short_labels_sample_visible"]
 and results["mega_menu"]["custom_scrollbar_css_present"]
 and results["mega_menu"]["category_card_hover_css_present"]
)
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"homepage-design-final-verification.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
print("HOMEPAGE_FINAL_VERIFICATION",results["verified"],"menu links",len(anchors),"buttons",cta_count)
if not results["verified"]:raise RuntimeError("The live verification found an unresolved item; inspect its artifact.")
