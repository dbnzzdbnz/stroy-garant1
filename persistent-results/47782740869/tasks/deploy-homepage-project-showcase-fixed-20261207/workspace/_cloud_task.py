from __future__ import annotations
import base64, hashlib, json, os, re, sys, shutil, subprocess
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode, unquote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/"sandbox"))
from site_handler import SiteFilesApiClient

EXPECTED={
 "index.php":"7ce0c03a02044fc0f69715e3f11a27a4ac5972d0cfed751f1bbe3c88a36de0c8",
 "site-header.php":"d1fe44e6438a6e64799611d0451de73b07718508d3c4edcb871a460891654d43",
}
NEW_CSS="css/home-projects.css"
NEW_CSS_TEXT=r"""/* Homepage project showcase — 2026-12-07 */
.sg-home-projects-section .showcase-heading { margin-bottom: 22px; }
.sg-home-projects__note {
  max-width: 860px; margin: 14px 0 0; padding: 12px 15px;
  border: 1px solid #e3eadc; border-radius: 12px;
  background: #f7faf4; color: #647261; font-size: 12px; line-height: 1.55;
}
.sg-home-projects-grid {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px; align-items: stretch;
}
.sg-home-project-card {
  min-width: 0; overflow: hidden; border: 1px solid #dfe8e2;
  border-radius: 18px; background: #fff;
  box-shadow: 0 8px 26px rgba(20, 45, 31, .07);
}
.sg-home-project-card__media {
  position: relative; display: block; aspect-ratio: 16 / 9;
  overflow: hidden; background: #e8eee9;
}
.sg-home-project-card__media img {
  display: block; width: 100%; height: 100%; object-fit: cover;
  transition: transform .28s ease;
}
.sg-home-project-card__media:hover img { transform: scale(1.035); }
.sg-home-project-card__tag {
  position: absolute; left: 13px; top: 13px; padding: 7px 10px;
  border: 1px solid rgba(255,255,255,.35); border-radius: 8px;
  background: rgba(17, 39, 27, .78); color: #fff;
  font-size: 10px; font-weight: 800; letter-spacing: .04em;
}
.sg-home-project-card__body {
  display: flex; flex-direction: column; min-height: 190px; padding: 19px 20px 20px;
}
.sg-home-project-card__body h3 {
  margin: 0 0 9px; color: #193d2b;
  font-size: clamp(18px, 2vw, 22px); line-height: 1.25; letter-spacing: -.02em;
}
.sg-home-project-card__body h3 a { color: inherit; text-decoration: none; }
.sg-home-project-card__body h3 a:hover { color: #34724c; }
.sg-home-project-card__description {
  margin: 0 0 18px; color: #586b60; font-size: 14px; line-height: 1.58;
}
.sg-home-project-card__button {
  display: inline-flex; min-height: 42px; align-items: center; justify-content: center;
  align-self: flex-start; gap: 10px; margin-top: auto; padding: 0 16px;
  border: 1px solid #1d5638; border-radius: 10px;
  background: #1d5638; color: #fff; font-size: 13px; font-weight: 750;
  text-decoration: none; transition: background .18s ease, transform .18s ease;
}
.sg-home-project-card__button:hover { background: #16452d; transform: translateY(-1px); }
.sg-home-project-card__button svg {
  width: 17px; height: 17px; fill: none; stroke: currentColor;
  stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round;
}
.sg-home-project-card__media:focus-visible,
.sg-home-project-card__button:focus-visible {
  outline: 3px solid #d7aa41; outline-offset: 3px;
}
.sg-home-projects-footer {
  display: flex; align-items: center; justify-content: space-between;
  flex-wrap: wrap; gap: 16px; margin-top: 24px;
}
.sg-home-projects-footer p { margin: 0; color: #647268; font-size: 13px; line-height: 1.5; }
.sg-home-projects-footer .btn { flex: 0 0 auto; }
@media (max-width: 760px) {
  .sg-home-projects-grid { grid-template-columns: 1fr; gap: 16px; }
  .sg-home-project-card__body { min-height: 0; padding: 16px; }
  .sg-home-projects-footer { align-items: stretch; flex-direction: column; }
  .sg-home-projects-footer .btn { justify-content: center; }
}
@media (prefers-reduced-motion: reduce) {
  .sg-home-project-card__media img, .sg-home-project-card__button { transition: none; }
}
"""
PROJECTS=[
 {"slug":"asfaltovyy-vyezd-petrovskoe","title":"Асфальтирование въездной дороги к частному дому","description":"Подготовка въездной зоны и устройство аккуратного асфальтового покрытия.","image":"/assets/portfolio/raboty-25.webp","alt":"Готовый асфальтированный въезд к частному дому"},
 {"slug":"shchebenochnyy-proezd-sosny","title":"Щебёночный проезд и площадка","description":"Формирование въезда и площадки с подготовкой и уплотнением основания.","image":"/assets/portfolio/raboty-18.webp","alt":"Подготовленный щебёночный проезд и площадка на участке"},
 {"slug":"pesochnoe-osnovanie-tashirovo","title":"Формирование песчаного основания дороги","description":"Послойное распределение и уплотнение песка при подготовке проезда.","image":"/assets/portfolio/raboty-13.webp","alt":"Подготовка песчаного основания дороги с выравниванием поверхности"},
 {"slug":"betonnye-borty-deulino","title":"Монтаж бетонных бортов на внутреннем проезде","description":"Установка бетонных бортов и подготовка границ будущего покрытия.","image":"/assets/portfolio/raboty-10.webp","alt":"Бетонные борта по краям подготовленного внутреннего проезда"}
]
def save_json(name,obj):
 (ART/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
def sha(data): return hashlib.sha256(data).hexdigest()
def svg_arrow():
 return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"/></svg>'
def build_section():
 cards=[]
 for p in PROJECTS:
  url="/proekty/"+p["slug"]+"/"
  cards.append(
   '<article class="sg-home-project-card" data-project-slug="'+p["slug"]+'">'
   '<a class="sg-home-project-card__media" href="'+url+'" aria-label="Подробнее о проекте: '+p["title"]+'">'
   '<img src="'+p["image"]+'" alt="'+p["alt"]+'" loading="lazy" decoding="async">'
   '<span class="sg-home-project-card__tag">Пример объекта</span></a>'
   '<div class="sg-home-project-card__body"><h3><a href="'+url+'">'+p["title"]+'</a></h3>'
   '<p class="sg-home-project-card__description">'+p["description"]+'</p>'
   '<a class="sg-home-project-card__button" href="'+url+'">Подробнее'+svg_arrow()+'</a></div></article>'
  )
 return (
  '<section class="section showcase-section sg-home-projects-section" id="works" aria-labelledby="works-title">'
  '<div class="wrap">'
  '<div class="showcase-heading"><div class="showcase-heading__copy">'
  '<div class="section-kicker">Портфолио объектов</div>'
  '<h2 id="works-title">Наши работы <span>и идеи для участка</span></h2>'
  '<p>Посмотрите примеры земляных, дорожных и благоустроительных работ — с фотографиями и описанием каждого объекта.</p>'
  '<p class="sg-home-projects__note">В каталоге представлены демонстрационные примеры: названия объектов и локации используются как образцы оформления проектных страниц.</p>'
  '</div></div>'
  '<div class="sg-home-projects-grid">'+"".join(cards)+'</div>'
  '<div class="sg-home-projects-footer"><p>В каталоге «Проекты» собраны все 13 демонстрационных объектов.</p>'
  '<a class="btn btn--shine" href="/proekty/"><span>Все проекты</span>'+svg_arrow()+'</a></div>'
  '</div></section>'
 )

report={
 "started_utc":datetime.now(timezone.utc).isoformat(),"status":"starting",
 "database_accessed":False,"database_modified":False,"site_files_modified":False,
 "files":{},"backup_paths":{},"changes":{},"qa":{},"rollback":{}
}
api=SiteFilesApiClient.from_environment()
caps=api.capabilities(refresh=True)
report["site_handler_connected"]=True
if not caps.get("features",{}).get("resumable_upload"):
 raise RuntimeError("Resumable upload and hash-guarded compare-and-swap is not available.")
# Compare the live state with the exact source snapshot used for inspection.
original={}
for path,expected in EXPECTED.items():
 h=api.hash(path); live_hash=h.get("sha256")
 if live_hash!=expected:
  raise RuntimeError(f"Compare-and-swap preflight stopped: {path} hash changed since inspection.")
 data=api.read_bytes(path)
 if sha(data)!=expected:
  raise RuntimeError(f"Downloaded bytes for {path} do not match the inspected SHA-256.")
 original[path]=data
 report["files"][path]={"old_sha256":expected,"size":len(data)}
# Verify the existing project imagery is present before editing.
for p in PROJECTS:
 image_path=p["image"].lstrip("/")
 st=api.stat(image_path)
 if st.get("type")!="file" or not st.get("size"):
  raise RuntimeError("Required project photo is missing or empty: "+image_path)
 report["files"].setdefault("project_images",[]).append({"path":image_path,"size":st.get("size")})
# Verify the old markup is present exactly once and project detail routes are represented in current HTML.
index_text=original["index.php"].decode("utf-8-sig")
header_text=original["site-header.php"].decode("utf-8-sig")
if index_text.count('<section class="section showcase-section" id="works"')!=1:
 raise RuntimeError("Expected exactly one homepage showcase section; no change made.")
if index_text.count('<section class="section section--soft review-section"')!=1:
 raise RuntimeError("Could not locate the end boundary of the homepage showcase.")
if "$pageCanonicalUrl = 'https://stroy-garant1.ru/';" not in index_text:
 raise RuntimeError("Homepage stylesheet insertion point not found.")
desktop_pattern=r'(<a href="/raboty/">\s*Примеры работ\s*</a>)'
desktop_matches=list(re.finditer(desktop_pattern,header_text))
mobile_old='<a class="sg-mobile-nav-link" href="/raboty/">Примеры работ</a>'
if len(desktop_matches)!=1 or header_text.count(mobile_old)!=1:
 raise RuntimeError("Could not uniquely identify desktop and mobile primary nav links.")
if api.exists(NEW_CSS):
 raise RuntimeError("Refusing to overwrite an existing homepage stylesheet: "+NEW_CSS)
# Confirm new nav destination routes currently return HTTP 200 before the update.
from urllib.request import Request, urlopen
for p in PROJECTS:
 url="https://stroy-garant1.ru/proekty/"+p["slug"]+"/"
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxQA/1.0)"})
 with urlopen(req,timeout=18) as r:
  if r.status!=200: raise RuntimeError(f"Project route preflight failed: {url} -> {r.status}")
# Build modified content without normalizing untouched file bytes.
new_index=index_text
old_showcase_start='<section class="section showcase-section" id="works"'
old_showcase_end='<section class="section section--soft review-section"'
start=new_index.index(old_showcase_start)
end=new_index.index(old_showcase_end,start)
new_index=new_index[:start]+build_section()+"\n\n"+new_index[end:]
style_needle="$pageCanonicalUrl = 'https://stroy-garant1.ru/';"
new_index=new_index.replace(style_needle,style_needle+"\n$pageStylesheetUrl = '/css/home-projects.css?v=20261207-1';",1)
new_header,n=re.subn(desktop_pattern,lambda m:m.group(1)+'\n        <a href="/proekty/">Проекты</a>',header_text,count=1)
if n!=1: raise RuntimeError("Desktop menu insertion failed.")
new_header=new_header.replace(mobile_old,mobile_old+'<a class="sg-mobile-nav-link" href="/proekty/">Проекты</a>',1)
if new_header.count('href="/proekty/">Проекты</a>')!=2 or new_header.count('class="sg-mobile-nav-link" href="/proekty/">Проекты</a>')!=1:
 raise RuntimeError("Post-edit menu structure validation failed.")
if new_index.count('data-project-slug=')!=4 or any(p["slug"] not in new_index for p in PROJECTS):
 raise RuntimeError("Project card construction did not produce all four expected slugs.")
new_files={
 "index.php":new_index.encode("utf-8"),
 "site-header.php":new_header.encode("utf-8"),
 NEW_CSS:NEW_CSS_TEXT.encode("utf-8")
}
# Save immutable local originals/new versions and durable private site backups before writes.
stamp=datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
local_backups={}
local_new={}
for path,data in original.items():
 safe=path.replace("/","__")
 local=ART/(safe+".original.bak"); local.write_bytes(data); local_backups[path]=local
 backup_path=f"private-backups/homepage-projects-{safe}-{stamp}.bak"
 api.upload_file(backup_path,local,overwrite=False,create_parents=True)
 backup_hash=api.hash(backup_path).get("sha256")
 if backup_hash!=sha(data):
  raise RuntimeError("Backup hash verification failed for "+path)
 report["backup_paths"][path]=backup_path
for path,data in new_files.items():
 local=ART/(path.replace("/","__")+".new")
 local.write_bytes(data); local_new[path]=local
# Persist a human-readable pre-write patch report.
report["changes"]={
 "homepage_section_replaced":True,
 "project_cards":PROJECTS,
 "desktop_primary_nav_projects_added":True,
 "mobile_primary_nav_projects_added":True,
 "contact_anchor_changed":False,
 "stylesheet_created":NEW_CSS,
 "old_sha256":{p:sha(v) for p,v in original.items()},
 "new_sha256":{p:sha(v) for p,v in new_files.items()},
 "private_backups":report["backup_paths"]
}
save_json("homepage-projects-patch-plan.json",report)
changed=[]
css_created=False
try:
 # Hash-guarded CAS updates on existing files.
 for path in ("index.php","site-header.php"):
  old_hash=sha(original[path]); new_hash=sha(new_files[path])
  up=api.upload_file(path,local_new[path],overwrite=True,expected_target_sha256=old_hash,create_parents=False)
  verified=api.hash(path).get("sha256")
  if verified!=new_hash: raise RuntimeError("Remote SHA-256 verification failed after updating "+path)
  changed.append(path)
  report["files"][path].update({"new_sha256":new_hash,"upload":up,"verified":True})
 # Create new stylesheet only if still absent.
 if api.exists(NEW_CSS): raise RuntimeError("Stylesheet path appeared during deployment; refusing overwrite.")
 up=api.upload_file(NEW_CSS,local_new[NEW_CSS],overwrite=False,create_parents=True)
 css_created=True
 css_hash=api.hash(NEW_CSS).get("sha256")
 if css_hash!=sha(new_files[NEW_CSS]): raise RuntimeError("New stylesheet hash verification failed.")
 report["files"][NEW_CSS]={"new_sha256":css_hash,"upload":up,"verified":True}
 changed.append(NEW_CSS)
 report["site_files_modified"]=True
 # Optional local PHP lint if PHP is installed on runner.
 php=shutil.which("php")
 if php:
  lint={}
  for path in ("index.php","site-header.php"):
   pth=ART/(path.replace("/","__")+".lint.php"); pth.write_bytes(new_files[path])
   proc=subprocess.run([php,"-l",str(pth)],capture_output=True,text=True,timeout=30)
   lint[path]={"returncode":proc.returncode,"stdout":proc.stdout[-1000:],"stderr":proc.stderr[-1000:]}
   if proc.returncode!=0: raise RuntimeError("PHP syntax validation failed for "+path)
  report["qa"]["php_lint"]=lint
 else: report["qa"]["php_lint"]="PHP CLI not installed; live PHP response/browser checks will be used."
 # Live browser QA: homepage, nav (desktop/mobile), card grid, images, projects, and #contacts anchor.
 from playwright.sync_api import sync_playwright
 page_errors=[]; http_errors=[]
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel="chrome",headless=True)
  context=browser.new_context(viewport={"width":1440,"height":1000},ignore_https_errors=False)
  page=context.new_page()
  page.on("pageerror",lambda e: page_errors.append(str(e)[:300]))
  def response_watch(resp):
   try:
    if urlsplit(resp.url).hostname and urlsplit(resp.url).hostname.lower().removeprefix("www.")=="stroy-garant1.ru" and resp.status>=400:
     http_errors.append({"url":resp.url,"status":resp.status})
   except Exception: pass
  page.on("response",response_watch)
  response=page.goto("https://stroy-garant1.ru/",wait_until="domcontentloaded",timeout=35000)
  if response is None or response.status!=200: raise RuntimeError(f"Homepage HTTP status after deploy: {response.status if response else None}")
  page.wait_for_selector(".sg-home-projects-grid .sg-home-project-card",timeout=15000)
  if page.locator(".sg-home-projects-grid .sg-home-project-card").count()!=4: raise RuntimeError("Homepage does not render exactly four project cards.")
  desktop_cols=page.locator(".sg-home-projects-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
  if desktop_cols!=2: raise RuntimeError("Homepage project grid must have two columns on desktop.")
  if page.locator('.main-nav a[href="/proekty/"]').count()!=1: raise RuntimeError("Desktop primary menu is missing the Projects link.")
  if page.locator('.sg-mobile-nav-primary a[href="/proekty/"]').count()!=1: raise RuntimeError("Mobile primary menu is missing the Projects link.")
  card_data=page.locator(".sg-home-project-card").evaluate_all("""els=>els.map(e=>({slug:e.getAttribute('data-project-slug'),href:e.querySelector('.sg-home-project-card__button')?.getAttribute('href'),image:e.querySelector('img')?.getAttribute('src'),imageLoaded:!!e.querySelector('img')?.naturalWidth,title:e.querySelector('h3')?.innerText}))""")
  if len(card_data)!=4 or any(not x["href"] or not x["image"] for x in card_data): raise RuntimeError("Project card links or images are missing.")
  for x in card_data:
   img=page.request.get(urljoin("https://stroy-garant1.ru/",x["image"]),timeout=20000)
   if img.status!=200: raise RuntimeError(f"Project preview image failed: {x['image']} -> {img.status}")
   pr=page.request.get(urljoin("https://stroy-garant1.ru/",x["href"]),timeout=20000)
   if pr.status!=200: raise RuntimeError(f"Project preview link failed: {x['href']} -> {pr.status}")
  if page.locator("#contacts").count()!=1: raise RuntimeError("Contact section anchor id is missing or duplicated.")
  contact_anchor_count=page.locator('#main a[href="#contacts"]').count()
  if contact_anchor_count:
   page.locator('#main a[href="#contacts"]').first.click(timeout=12000)
   if page.evaluate("location.hash")!="#contacts": raise RuntimeError("Homepage #contacts link did not navigate to its target.")
  page.screenshot(path=str(ART/"homepage-projects-desktop.png"),full_page=True)
  page.set_viewport_size({"width":390,"height":844})
  page.reload(wait_until="domcontentloaded",timeout=30000)
  page.wait_for_selector(".sg-home-projects-grid .sg-home-project-card",timeout=10000)
  mobile_cols=page.locator(".sg-home-projects-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
  if mobile_cols!=1: raise RuntimeError("Homepage project grid must stack to one column on mobile.")
  page.locator("#sg-mobile-nav-toggle").click(timeout=10000)
  mobile_menu_visible=page.locator("#sg-mobile-nav").get_attribute("aria-hidden")=="false"
  if not mobile_menu_visible: raise RuntimeError("Mobile menu did not open.")
  if page.locator('.sg-mobile-nav-primary a[href="/proekty/"]').count()!=1: raise RuntimeError("Projects link is missing in open mobile navigation.")
  page.screenshot(path=str(ART/"homepage-projects-mobile.png"),full_page=True)
  context.close(); browser.close()
  report["qa"].update({"homepage_http_status":response.status,"desktop_grid_columns":desktop_cols,"mobile_grid_columns":mobile_cols,"project_cards":card_data,"project_target_status":200,"project_image_status":200,"desktop_projects_link":True,"mobile_projects_link":True,"mobile_menu_opened":mobile_menu_visible,"contacts_anchor_id_count":1,"contacts_anchor_links_in_main":contact_anchor_count,"page_errors":page_errors,"same_origin_http_errors":http_errors})
  if page_errors or http_errors: raise RuntimeError("Browser recorded JavaScript or same-origin HTTP errors.")
except Exception as exc:
 report["qa"]["failure"]={"type":type(exc).__name__,"message":str(exc)[:1000]}
 # Restore any updated existing files using CAS against the exact deployed hash.
 rollback_errors=[]
 for path in reversed(changed):
  try:
   if path==NEW_CSS:
    api.delete(path)
    continue
   deployed_hash=sha(new_files[path])
   res=api.upload_file(path,local_backups[path],overwrite=True,expected_target_sha256=deployed_hash,create_parents=False)
   restored=api.hash(path).get("sha256")
   if restored!=sha(original[path]): raise RuntimeError("Restored file hash mismatch.")
   report["rollback"][path]={"restored":True,"sha256":restored,"upload":res}
  except Exception as rexc: rollback_errors.append({"path":path,"error":type(rexc).__name__+": "+str(rexc)[:500]})
 report["rollback"]["errors"]=rollback_errors
 report["rollback"]["complete"]=not rollback_errors
 report["site_files_modified"]=bool(rollback_errors)
 report["status"]="rolled_back" if not rollback_errors else "rollback_incomplete"
 report["completed_utc"]=datetime.now(timezone.utc).isoformat()
 save_json("homepage-projects-deployment-report.json",report)
 raise RuntimeError("Deployment QA failed; rollback attempted. "+str(exc)[:800])
# Post-deploy full bounded site crawl: unique internal pages, page fragments and same-origin resources.
class Parser(HTMLParser):
 def __init__(self): super().__init__(convert_charrefs=True); self.ids=set(); self.links=[]; self.resources=[]; self._a=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get("id"): self.ids.add(a["id"])
  if tag.lower()=="a" and "href" in a: self._a={"href":a["href"],"txt":[]}
  if tag.lower() in ("img","script","iframe","source","video","audio") and a.get("src"): self.resources.append(a["src"])
  if tag.lower()=="link" and a.get("href") and any(x in (a.get("rel") or "").lower() for x in ("stylesheet","icon")): self.resources.append(a["href"])
  if a.get("srcset"):
   for piece in a["srcset"].split(","):
    v=piece.strip().split()[0]
    if v: self.resources.append(v)
 def handle_data(self,data):
  if self._a is not None:self._a["txt"].append(data)
 def handle_endtag(self,tag):
  if tag.lower()=="a" and self._a is not None:
   self.links.append({"href":self._a["href"],"text":" ".join(" ".join(self._a["txt"]).split())[:120]}); self._a=None
def normalize(raw,base):
 raw=(raw or "").strip()
 if not raw or raw=="#" or raw.lower().startswith(("javascript:","mailto:","tel:","data:","sms:")):return None
 p=urlsplit(urljoin(base,raw))
 if p.scheme not in ("http","https") or not p.hostname:return None
 if p.hostname.lower() not in ("stroy-garant1.ru","www.stroy-garant1.ru"):return ("external",urlunsplit((p.scheme,p.netloc,p.path,p.query,p.fragment)))
 q=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if k.lower() not in ("utm_source","utm_medium","utm_campaign","utm_term","utm_content","fbclid","gclid","yclid")]
 path=re.sub(r"/{2,}","/",p.path or "/")
 return ("internal",urlunsplit(("https","stroy-garant1.ru",path,urlencode(q,doseq=True),"" )),unquote(p.fragment))
def fetch(url,timeout=8):
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; SiteLinkAudit/1.2)","Accept":"text/html,application/xhtml+xml,*/*","Accept-Encoding":"identity"})
 with urlopen(req,timeout=timeout) as r:
  data=r.read(5*1024*1024+1)[:5*1024*1024]
  enc=r.headers.get_content_charset() or "utf-8"
  return {"status":r.status,"final_url":r.geturl(),"ctype":r.headers.get("Content-Type",""),"text":data.decode(enc,errors="replace")}
crawl={"pages":[],"broken_internal_links":[],"broken_fragments":[],"resource_errors":[],"external_links":[]}
seen=set(); discovered={ "https://stroy-garant1.ru/" }; page_data={}; fragments=[]; assets=set(); MAX=300; workers=12
while discovered and len(seen)<MAX:
 batch=[]
 while discovered and len(batch)<workers and len(seen)+len(batch)<MAX:
  u=discovered.pop()
  if u not in seen: batch.append(u); seen.add(u)
 with ThreadPoolExecutor(max_workers=workers) as pool:
  futs={pool.submit(fetch,u):u for u in batch}
  for fut in as_completed(futs):
   u=futs[fut]; item={"url":u,"status":None}
   try:
    res=fut.result(); item.update({"status":res["status"],"final_url":res["final_url"]})
    if res["status"]>=400:crawl["broken_internal_links"].append({"source":"crawl","url":u,"status":res["status"]})
    else:
     p=Parser();p.feed(res["text"]);page_data[u]={"ids":p.ids,"links":p.links,"resources":p.resources}; item["links_found"]=len(p.links)
     for raw in p.resources:
      z=normalize(raw,res["final_url"])
      if z and z[0]=="internal":assets.add(z[1])
     for a in p.links:
      z=normalize(a["href"],res["final_url"])
      if not z:continue
      if z[0]=="external":crawl["external_links"].append({"source":u,"url":z[1]});continue
      if z[2]:fragments.append({"source":u,"target":z[1],"fragment":z[2],"href":a["href"]})
      if z[1] not in seen:discovered.add(z[1])
   except HTTPError as e:item.update({"status":e.code});crawl["broken_internal_links"].append({"source":"crawl","url":u,"status":e.code})
   except Exception as e:item.update({"error_type":type(e).__name__});crawl["broken_internal_links"].append({"source":"crawl","url":u,"error_type":type(e).__name__})
   crawl["pages"].append(item)
for x in fragments:
 if x["fragment"] not in page_data.get(x["target"],{}).get("ids",set()):crawl["broken_fragments"].append(x)
def check_asset(u):
 try:
  req=Request(u,headers={"User-Agent":"Mozilla/5.0 (compatible; SiteLinkAudit/1.2)","Range":"bytes=0-0","Accept-Encoding":"identity"})
  with urlopen(req,timeout=7) as r:return {"url":u,"status":r.status}
 except HTTPError as e:return {"url":u,"status":e.code}
 except Exception as e:return {"url":u,"error_type":type(e).__name__}
with ThreadPoolExecutor(max_workers=workers) as pool:
 for x in pool.map(check_asset,sorted(assets)):
  if x.get("status",200)>=400 or "error_type" in x:crawl["resource_errors"].append(x)
crawl["summary"]={"pages_checked":len(crawl["pages"]),"pages_http_errors":sum(1 for p in crawl["pages"] if isinstance(p.get("status"),int) and p["status"]>=400),"broken_internal_links":len(crawl["broken_internal_links"]),"broken_fragments":len(crawl["broken_fragments"]),"fragment_links_checked":len(fragments),"same_origin_resources_checked":len(assets),"resource_errors":len(crawl["resource_errors"]),"external_links_observed":len(crawl["external_links"]),"page_limit":MAX,"unique_urls_queued_or_seen":len(seen)+len(discovered),"queue_remaining":len(discovered)}
report["post_deploy_crawl"]=crawl
report["status"]="success" if not crawl["broken_internal_links"] and not crawl["broken_fragments"] and not crawl["resource_errors"] else "success_with_link_findings"
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
save_json("homepage-projects-deployment-report.json",report)
print(json.dumps({
 "status":report["status"],
 "site_files_modified":report["site_files_modified"],
 "database_accessed":report["database_accessed"],
 "database_modified":report["database_modified"],
 "modified_files":{k:v.get("new_sha256") for k,v in report["files"].items()},
 "backup_paths":report["backup_paths"],
 "qa":report["qa"],
 "post_deploy_crawl":crawl["summary"],
 "broken_internal_links":crawl["broken_internal_links"][:50],
 "broken_fragments":crawl["broken_fragments"][:50],
 "resource_errors":crawl["resource_errors"][:50]
},ensure_ascii=False,indent=2))
print("DEPLOYMENT_REPORT_WRITTEN")
