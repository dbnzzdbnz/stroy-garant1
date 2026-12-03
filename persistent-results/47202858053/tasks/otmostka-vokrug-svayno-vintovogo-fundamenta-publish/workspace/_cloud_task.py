from __future__ import annotations
import os,sys,json,hashlib,base64,io,subprocess,urllib.request,urllib.error,html,time,re
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient,SiteUploadInterruptedError
from playwright.sync_api import sync_playwright
try:
 from PIL import Image
except ModuleNotFoundError:
 subprocess.run([sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,timeout=240,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 from PIL import Image

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);OUT.mkdir(parents=True,exist_ok=True)
BASE_URL="https://stroy-garant1.ru"
PAGE=json.loads(Path("page.json").read_text(encoding="utf-8"))
PAGE_URL=PAGE["url"].rstrip("/")+"/"
TARGET="site-page-router.php"
SLUG=PAGE["slug"]
EXPECTED_PATH=urlparse(PAGE_URL).path if False else "/"+"/".join(PAGE_URL.split("/")[3:])
ASSETS=[
 (SLUG+"-overview.webp","assets/"+SLUG+"-overview.webp","Отмостка вокруг приподнятого дома на свайно-винтовом фундаменте"),
 (SLUG+"-preparation.webp","assets/"+SLUG+"-preparation.webp","Подготовка покрытия вокруг дома с сохранением доступа к оголовкам свай"),
 (SLUG+"-layers.webp","assets/"+SLUG+"-layers.webp","Слои отмостки и водоотведения рядом со свайно-винтовым основанием"),
 (SLUG+"-finished.webp","assets/"+SLUG+"-finished.webp","Готовая отмостка вокруг дома на винтовых сваях с сохранённой вентиляцией подполья")
]
report={"status":"running","site":BASE_URL,"repository":"dbnzzdbnz/stroy-garant1","mode":"targeted_page_publish","page_url":PAGE_URL,"database_modified":False,"credentials_emitted":False,"robots_policy":"preserved_noindex_follow","sitemap_modified":False,"image_provider":"Crazyrouter","image_model":"gpt-image-2.5-flare","image_generation":{},"images":[],"router_backup":None,"router_before_sha256":None,"router_after_sha256":None,"browser_qa":{},"rollback":None}
api=None;created_assets=[];router_written=False;backup_id=None;candidate_sha=None
def sha(x):return hashlib.sha256(x).hexdigest()
def retry(label,fn,attempts=4,base_pause=2):
 last=None
 for i in range(1,attempts+1):
  try:return fn()
  except Exception as e:
   last=e;report.setdefault("retries",[]).append({"operation":label,"attempt":i,"error_type":type(e).__name__})
   if i<attempts:time.sleep(min(base_pause*i,8))
 raise RuntimeError(label+" failed after bounded retries: "+type(last).__name__) from last
def save(): (OUT/(SLUG+"-deployment-report.json")).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
def esc(v):return html.escape(str(v),quote=True)
def phpq(v):return "'"+str(v).replace("\\","\\\\").replace("'","\\'").replace("\r","").replace("\n","\\n")+"'"
try:
 if not SLUG or PAGE.get("url") is None or PAGE.get("title") is None: raise RuntimeError("The page draft is missing its registry identity.")
 if len(PAGE.get("sections",[]))<10 or len(PAGE.get("faqs",[]))<8: raise RuntimeError("The approved draft failed its structure gate.")
 api=SiteFilesApiClient.from_environment()
 ping=retry("Site Handler ping",api.ping)
 caps=retry("Site Handler capabilities",lambda:api.capabilities(refresh=True))
 features=caps.get("features",{}) if isinstance(caps,dict) else {}
 if features.get("resumable_upload") is not True or features.get("sha256") is not True:raise RuntimeError("Site Handler lacks required resumable upload/SHA-256 features.")
 report["site_handler"]={"reachable":isinstance(ping,dict),"resumable_upload":True,"sha256":True,"handler_version":caps.get("handler_version")}
 live=retry("read current PHP router",lambda:api.read_bytes(TARGET))
 router_before=sha(live);report["router_before_sha256"]=router_before
 source=live.decode("utf-8-sig")
 route_marker="    if (($service['slug'] ?? '') === '"+SLUG+"') {"
 route_count=source.count(route_marker)
 if route_count>1:raise RuntimeError("The target slug has multiple dedicated routes; refusing ambiguous replacement.")
 if route_count==1:
  branch_start=source.find(route_marker)
  closing_marker=chr(10)+"    }"+chr(10)
  branch_close=source.find(closing_marker,branch_start+len(route_marker))
  if branch_close<0:raise RuntimeError("Could not locate the end of the existing page route block.")
  branch_end=branch_close+len(closing_marker)
  next_route=source.find("    if (($service['slug'] ?? '') === '",branch_start+len(route_marker))
  if next_route>=0 and next_route<branch_end:raise RuntimeError("Nested route marker found; refusing branch replacement.")
  route_update_mode="replace_existing"
 else:
  anchor="    if (($service['slug'] ?? '') === 'demontazhnye-raboty-zimoy') {"
  if source.count(anchor)!=1:raise RuntimeError("Could not uniquely locate the reviewed route insertion anchor.")
  route_update_mode="insert_new"
 registry_raw=retry("read service registry",lambda:api.read_bytes("service-pages.json"))
 registry=json.loads(registry_raw.decode("utf-8-sig"))
 categories={};groups={};services={}
 for cat in registry.get("categories",[]):
  categories[cat.get("slug")]=cat
  for group in cat.get("groups",[]):
   groups[group.get("slug")]=group
   for svc in group.get("services",[]):services[svc.get("slug")]=svc
 svc=services.get(SLUG)
 if not isinstance(svc,dict) or svc.get("url")!=EXPECTED_PATH:raise RuntimeError("Live service registry URL does not match the reviewed draft.")
 report["service_registry_title"]=svc.get("title")
 rel_candidates=[
  ("otmostka-vokrug-doma","Отмостка вокруг дома"),
  ("otmostka-vokrug-lentochnogo-fundamenta","Отмостка вокруг ленточного фундамента"),
  ("otmostka-vokrug-plity-fundamenta","Отмостка вокруг плиты фундамента"),
  ("otmostka-vokrug-tsokolnogo-etazha","Отмостка вокруг цокольного этажа"),
  ("otmostka-iz-trotuarnoy-plitki","Отмостка из тротуарной плитки"),
  ("myagkaya-otmostka-vokrug-doma","Мягкая отмостка вокруг дома")
 ]
 related=[];seen=set()
 for s,label in rel_candidates:
  item=groups.get(s) or categories.get(s) or services.get(s)
  if isinstance(item,dict):
   u=item.get("url")
   if isinstance(u,str) and u.startswith("/") and u!=EXPECTED_PATH and u not in seen:
    related.append((u,label));seen.add(u)
 if len(related)<3:raise RuntimeError("Insufficient related pages confirmed by live registry.")
 report["related_pages_from_registry"]=[{"url":u,"label":t} for u,t in related]
 related_html="\n".join('<li><a href="'+esc(u)+'">'+esc(t)+'</a></li>' for u,t in related)
 # Compose safe HTML content from the reviewed content JSON.
 parts=['<main>',"<p>"+esc(PAGE["intro"])+"</p>",'<div class="service-gallery">']
 captions=[
  "Дом на свайно-винтовом фундаменте",
  "Подготовка периметра вокруг опор",
  "Слои покрытия и направление водоотвода",
  "Готовая отмостка с сохранением вентиляции подполья"
 ]
 for i,(filename,remote,alt) in enumerate(ASSETS):
  load='eager' if i==0 else 'lazy'
  parts.append('<figure><img src="/'+esc(remote)+'" alt="'+esc(alt)+'" width="512" height="512" loading="'+load+'" decoding="async"><figcaption>'+esc(captions[i])+'</figcaption></figure>')
 parts.append("</div>")
 for heading,body in PAGE["sections"]:
  parts.extend(["<h2>"+esc(heading)+"</h2>","<p>"+esc(body)+"</p>"])
 parts.append("<h2>Связанные услуги</h2><ul id=\"service-related\">"+related_html+"</ul>")
 parts.append("<h2>Частые вопросы</h2>")
 for question,answer in PAGE["faqs"]:
  parts.append("<details><summary>"+esc(question)+"</summary><p>"+esc(answer)+"</p></details>")
 parts.extend(["<h2>Запросить расчёт</h2>","<p>Для предварительной оценки сообщите габариты дома и ширину планируемой отмостки, количество и расположение видимых свай, высоту пола над грунтом и устройство нижней обвязки. Подготовьте фотографии оголовков, подпольного пространства, участка и водостоков. Укажите, какие элементы должны оставаться доступными и как организована вентиляция под домом.</p>","<p><a href=\"/kontakty/\">Связаться и обсудить объект</a></p>","</main>"])
 main_html="\n".join(parts)
 page_title=PAGE.get("meta_title") or PAGE["title"]
 page_desc=PAGE["description"]
 hero_intro=PAGE["intro"][:360].rsplit(" ",1)[0].rstrip(" ,;:")+"."
 hero_img="/"+ASSETS[0][1]
 schema_name=PAGE["title"]
 schema_type=PAGE["title"]
 php_branch=(
 "    if (($service['slug'] ?? '') === "+phpq(SLUG)+") {\n"+
 "        $pageTitle = "+phpq(page_title)+";\n"+
 "        $pageDescription = "+phpq(page_desc)+";\n"+
 "        $pageHeroTitle = "+phpq(PAGE["title"])+";\n"+
 "        $pageHeroEyebrow = 'БЛАГОУСТРОЙСТВО · ОТМОСТКА';\n"+
 "        $pageHeroIntro = "+phpq(hero_intro)+";\n"+
 "        $pageHeroImage = "+phpq(hero_img)+";\n"+
 "        $pageSocialImage = $pageHeroImage;\n"+
 "        $pageRobots = 'noindex,follow';\n"+
 "        $pageCanonicalUrl = 'https://' . $host . $service['url'];\n"+
 "        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "+phpq(schema_name)+", 'serviceType' => "+phpq(schema_type)+", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];\n"+
 "        $main = <<<'SGFOUNDATIONPAGE'\n"+main_html+"\nSGFOUNDATIONPAGE;\n"+
 "    }\n\n"
 )
 report["route_update_mode"]=route_update_mode
 if route_update_mode=="replace_existing":
  candidate_text=source[:branch_start]+php_branch+source[branch_end:]
 else:
  candidate_text=source.replace(anchor,php_branch+anchor,1)
 if candidate_text.count(route_marker)!=1 or candidate_text.count("$pageCanonicalUrl")<1 or "Землечист" in php_branch:
  raise RuntimeError("Candidate route validation failed.")
 candidate_bytes=candidate_text.encode("utf-8");candidate_sha=sha(candidate_bytes)
 candidate_path=OUT/("site-page-router-"+SLUG+"-candidate.php");candidate_path.write_bytes(candidate_bytes)
 php=subprocess.run(["php","-l",str(candidate_path)],capture_output=True,text=True,timeout=90)
 report["php_lint"]={"exit_code":php.returncode,"stdout":php.stdout.strip(),"stderr":php.stderr.strip()}
 if php.returncode!=0:raise RuntimeError("Candidate PHP failed php -l.")
 # Generate one 2x2 contact sheet through Crazyrouter.
 api_key=os.environ.get("CRAZYROUTER_API_KEY","").strip()
 if not api_key:raise RuntimeError("CRAZYROUTER_API_KEY is unavailable; image generation was not attempted.")
 prompt=r"""
Create ONE photorealistic documentary residential construction-photography CONTACT SHEET on a perfectly square 1:1 canvas. It is an exact 2 by 2 grid of FOUR equally sized square photographs, no gutters, no border, no labels, no text, no numbers, no logos, no watermark. Each photograph fills its own quadrant, and objects do not cross the center lines.
Show a neat perimeter ground-cover and water-management strip around an elevated private wooden house on screw piles. Natural daylight, realistic metal screw piles, raised floor, visible ventilated underfloor space and soil. Keep pile heads accessible and do not block ventilation. Workers wear PPE.
TOP LEFT: wide view of an elevated wooden house on visible screw piles, showing the ground perimeter and underfloor clearance before construction.
TOP RIGHT: careful preparation of a sloped perimeter strip around the house, with workers working between visible pile supports without covering or damaging them.
BOTTOM LEFT: close documentary cross-section of a permeable or layered ground-cover system with geotextile, aggregate and drainage path, while preserving ventilation under the raised house.
BOTTOM RIGHT: completed neat perimeter strip around the screw-pile house, visible access to pile locations, open underfloor ventilation and surface water directed away from the building.
All four photographs must be distinct, documentary and realistic, with every important object inside its own quadrant.
The central vertical and horizontal boundaries align exactly with the canvas midlines. Keep all important objects fully inside each quadrant.
"""
 payload={"model":"gpt-image-2.5-flare","prompt":prompt,"size":"1024x1024","n":1,"quality":"high","output_format":"png"}
 req=urllib.request.Request("https://api.crazyrouter.com/v1/images/generations",data=json.dumps(payload,ensure_ascii=False).encode("utf-8"),method="POST",headers={"Authorization":"Bearer "+api_key,"Content-Type":"application/json","Accept":"application/json"})
 try:
  with urllib.request.urlopen(req,timeout=720) as resp:
   raw=resp.read(64*1024*1024+1);api_status=int(resp.status)
 except urllib.error.HTTPError as e:
  report["image_generation"]={"status":"api_error","http_status":int(e.code),"response_body_logged":False}
  raise RuntimeError("Crazyrouter image request failed with HTTP "+str(e.code)+".")
 except Exception as e:
  report["image_generation"]={"status":"request_error","error_type":type(e).__name__,"credentials_logged":False}
  raise RuntimeError("Crazyrouter image request failed: "+type(e).__name__)
 if len(raw)>64*1024*1024:raise RuntimeError("Crazyrouter response exceeded size limit.")
 result=json.loads(raw.decode("utf-8"));data=result.get("data") if isinstance(result,dict) else None
 if not isinstance(data,list) or not data or not isinstance(data[0],dict):raise RuntimeError("Crazyrouter response did not contain an image.")
 item=data[0]
 if item.get("b64_json"):image_bytes=base64.b64decode(item["b64_json"],validate=True)
 elif isinstance(item.get("url"),str) and item["url"].startswith("https://"):
  with urllib.request.urlopen(item["url"],timeout=180) as rr:image_bytes=rr.read(32*1024*1024+1)
 else:raise RuntimeError("Crazyrouter returned no usable image payload.")
 if len(image_bytes)>32*1024*1024:raise RuntimeError("Generated image exceeded 32 MiB.")
 sheet=Image.open(io.BytesIO(image_bytes));sheet.load()
 returned=sheet.format
 if sheet.size!=(1024,1024):raise RuntimeError("Crazyrouter output is not 1024x1024.")
 rgb=sheet.convert("RGB");sheet_file=OUT/(SLUG+"-contact-sheet.png");rgb.save(sheet_file,format="PNG",optimize=True)
 report["image_generation"]={"status":"success","provider":"Crazyrouter","model":"gpt-image-2.5-flare","http_status":api_status,"requested_format":"PNG","returned_format":returned,"dimensions":[1024,1024],"api_key_value_logged":False,"sheet_sha256":sha(sheet_file.read_bytes())}
 crops=[(0,0,508,508),(516,0,1024,508),(0,516,508,1024),(516,516,1024,1024)]
 image_data={}
 for spec,bounds in zip(ASSETS,crops):
  filename,remote,alt=spec
  cell=rgb.crop(bounds).resize((512,512),Image.Resampling.LANCZOS)
  path=OUT/filename;cell.save(path,format="WEBP",quality=88,method=6)
  with Image.open(path) as check:
   check.load()
   if check.format!="WEBP" or check.size!=(512,512):raise RuntimeError("Invalid generated WEBP: "+filename)
  rawfile=path.read_bytes();digest=sha(rawfile);image_data[remote]=rawfile
  report["images"].append({"filename":filename,"path":remote,"alt":alt,"dimensions":[512,512],"bytes":len(rawfile),"sha256":digest})
 if len(report["images"])!=4:raise RuntimeError("Expected exactly four generated images.")
 asset_states=[]
 for filename,remote,alt in ASSETS:
  expected=sha(image_data[remote]);exists=retry("asset existence "+remote,lambda remote=remote:api.exists(remote))
  if exists:
   meta=retry("asset hash "+remote,lambda remote=remote:api.hash(remote))
   if meta.get("sha256")!=expected or meta.get("size")!=len(image_data[remote]):raise RuntimeError("Existing asset has different content: "+remote)
   state="already_correct"
  else:state="missing"
  asset_states.append({"path":remote,"state":state,"sha256":expected})
 report["asset_preflight"]=asset_states
 for state in asset_states:
  remote=state["path"]
  if state["state"]=="missing":
   try:wr=api.write_bytes(remote,image_data[remote],create_parents=True);created_assets.append(remote)
   except Exception:
    if not retry("reconcile asset write "+remote,lambda remote=remote:api.exists(remote)):raise
    wr={"response_lost":True}
   meta=retry("verify asset "+remote,lambda remote=remote:api.hash(remote))
   if meta.get("sha256")!=state["sha256"] or meta.get("size")!=len(image_data[remote]):raise RuntimeError("Asset SHA-256 mismatch: "+remote)
   state["write_result"]={"written":True,"bytes":meta.get("size"),"sha256":meta.get("sha256"),"response_lost":wr.get("response_lost",False)}
  else:
   meta=retry("recheck asset "+remote,lambda remote=remote:api.hash(remote))
   state["write_result"]={"written":False,"bytes":meta.get("size"),"sha256":meta.get("sha256")}
  state["verified"]=True
 upload=None
 try:
  upload=api.upload_file(TARGET,io.BytesIO(candidate_bytes),overwrite=True,expected_target_sha256=router_before,create_parents=False,chunk_bytes=1024*1024)
 except SiteUploadInterruptedError as e:
  report["upload_id"]=e.upload_id
  for attempt in range(1,5):
   try:
    upload=api.resume_upload(e.upload_id,io.BytesIO(candidate_bytes),chunk_bytes=1024*1024);break
   except SiteUploadInterruptedError as rexc:
    report.setdefault("resume_attempts",[]).append({"attempt":attempt,"received_bytes":rexc.received_bytes,"error_type":type(rexc).__name__})
    cur=retry("check router after interrupted upload",lambda:api.hash(TARGET),attempts=3)
    if cur.get("sha256")==candidate_sha:
     router_written=True;report["router_upload"]={"committed":True,"commit_response_lost":True,"sha256":candidate_sha};break
    if attempt==4:raise
    time.sleep(min(attempt*3,8))
  if not router_written and upload is None:raise RuntimeError("Could not resume router upload.")
 except Exception:
  cur=retry("check router after upload error",lambda:api.hash(TARGET),attempts=3)
  if cur.get("sha256")==candidate_sha:
   router_written=True;report["router_upload"]={"committed":True,"commit_response_lost":True,"sha256":candidate_sha}
  else:raise
 if upload is not None:
  backup_id=upload.get("backup");router_written=upload.get("committed") is True and upload.get("sha256")==candidate_sha
  report["router_upload"]={"committed":router_written,"bytes":upload.get("bytes"),"sha256":upload.get("sha256"),"backup_created":bool(backup_id)}
  if not router_written or not backup_id:raise RuntimeError("Site Handler did not confirm both commit and private backup.")
  report["router_backup"]=backup_id
 installed=retry("verify installed router",lambda:api.hash(TARGET))
 report["router_after_sha256"]=installed.get("sha256")
 if installed.get("sha256")!=candidate_sha:raise RuntimeError("Installed router SHA-256 differs from candidate.")
 browser={}
 with sync_playwright() as p:
  browser_obj=p.chromium.launch(channel="chrome",headless=True)
  page=browser_obj.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
  response=page.goto(PAGE_URL,wait_until="domcontentloaded",timeout=60000)
  browser["http_status"]=response.status if response else None
  if not response or response.status!=200:browser_obj.close();raise RuntimeError("Published page did not return HTTP 200.")
  page.wait_for_load_state("networkidle",timeout=30000)
  imgs=page.locator("main .service-gallery img");imgs.first.wait_for(state="attached",timeout=15000)
  for i in range(imgs.count()):imgs.nth(i).scroll_into_view_if_needed()
  page.wait_for_function("Array.from(document.querySelectorAll('main .service-gallery img')).every(i=>i.complete&&i.naturalWidth>0)",timeout=30000)
  desktop=page.evaluate("""() => {
   const meta=n=>document.querySelector('meta[name="'+n+'"]')?.content||null;
   const main=document.querySelector('main')||document.body;const tx=(main.innerText||'').trim();
   return {title:document.title,description:meta('description'),robots:meta('robots'),
    canonical:document.querySelector('link[rel="canonical"]')?.href||null,
    h1:Array.from(document.querySelectorAll('h1')).map(x=>x.innerText.trim()),
    h2:Array.from(main.querySelectorAll('h2')).map(x=>x.innerText.trim()),
    faq_count:main.querySelectorAll('details').length,
    main_words:tx.split(/\\s+/).filter(Boolean).length,
    gallery:Array.from(main.querySelectorAll('.service-gallery img')).map(i=>({src:i.getAttribute('src'),width:i.naturalWidth,height:i.naturalHeight,linked:!!i.closest('a'),alt:i.alt})),
    placeholder:tx.includes('Страница создана и подготовлена для последующего наполнения'),
    has_cta:tx.includes('Запросить расчёт')||tx.includes('Связаться и обсудить объект'),
    has_old_brand:document.body.innerText.includes('Землечист'),
    related_links:Array.from(document.querySelectorAll('#service-related a[href]')).map(a=>a.getAttribute('href')),
    viewport_width:window.innerWidth,document_width:document.documentElement.scrollWidth
   };
  }""")
  browser["desktop"]=desktop
  page.screenshot(path=str(OUT/(SLUG+"-desktop.png")),full_page=True)
  canon_ok=bool(desktop["canonical"]) and desktop["canonical"].rstrip("/") == PAGE_URL.rstrip("/")
  robots=(desktop["robots"] or "").lower()
  ok=(len(desktop["h1"])==1 and len(desktop["h2"])>=10 and desktop["faq_count"]>=8 and desktop["main_words"]>=650 and len(desktop["gallery"])==4 and all(x["width"]==512 and x["height"]==512 and not x["linked"] and x["alt"] for x in desktop["gallery"]) and not desktop["placeholder"] and not desktop["has_old_brand"] and desktop["has_cta"] and canon_ok and "noindex" in robots and "follow" in robots)
  if not ok:browser_obj.close();raise RuntimeError("Published page failed content/metadata/robots/gallery QA.")
  asset_http=[]
  for state in asset_states:
   url=urljoin(BASE_URL,"/"+state["path"]);res=page.request.get(url,timeout=30000)
   asset_http.append({"url":url,"status":res.status,"content_type":res.headers.get("content-type")})
  browser["asset_http"]=asset_http
  if any(x["status"]!=200 or "image/webp" not in (x["content_type"] or "") for x in asset_http):browser_obj.close();raise RuntimeError("A generated asset did not return image/webp HTTP 200.")
  links=[]
  for href in desktop["related_links"]:
   res=page.request.get(urljoin(BASE_URL,href),timeout=20000);links.append({"href":href,"status":res.status})
  browser["related_link_checks"]=links
  if len(links)<3 or any(x["status"]!=200 for x in links):browser_obj.close();raise RuntimeError("Related service links failed HTTP verification.")
  page.set_viewport_size({"width":390,"height":844});page.reload(wait_until="domcontentloaded",timeout=60000);page.wait_for_load_state("networkidle",timeout=30000)
  mobile=page.evaluate("() => ({viewport_width:window.innerWidth,document_width:document.documentElement.scrollWidth,horizontal_overflow:document.documentElement.scrollWidth>window.innerWidth+1,h1_count:document.querySelectorAll('h1').length,gallery_count:document.querySelectorAll('main .service-gallery img').length})")
  browser["mobile"]=mobile;page.screenshot(path=str(OUT/(SLUG+"-mobile.png")),full_page=True);browser_obj.close()
  if mobile["horizontal_overflow"]:raise RuntimeError("Mobile layout has horizontal overflow.")
 report["browser_qa"]=browser;report["status"]="success";report["site_files_modified"]=created_assets+[TARGET];report["database_modified"]=False;report["robots_preserved"]="noindex,follow";report["sitemap_modified"]=False
 save()
 print("SERVICE_PAGE_PUBLISH=SUCCESS")
 print(json.dumps({"url":PAGE_URL,"router_sha256":report["router_after_sha256"],"backup_created":bool(backup_id),"images":len(report["images"]),"h1":len(browser["desktop"]["h1"]),"h2":len(browser["desktop"]["h2"]),"faq":browser["desktop"]["faq_count"],"words":browser["desktop"]["main_words"],"asset_http":[x["status"] for x in browser["asset_http"]],"related_links":len(browser["related_link_checks"]),"mobile_horizontal_overflow":browser["mobile"]["horizontal_overflow"],"database_modified":False},ensure_ascii=False,indent=2))
except Exception as exc:
 report["status"]="failed";report["error"]=type(exc).__name__+": "+str(exc)
 if api is not None and router_written and backup_id:
  try:
   cur=retry("check router before rollback",lambda:api.hash(TARGET),attempts=3)
   if cur.get("sha256")==candidate_sha:
    restored=api.backup_restore(backup_id,TARGET,expected_target_sha256=candidate_sha)
    chk=retry("verify router rollback",lambda:api.hash(TARGET),attempts=3)
    report["rollback"]={"attempted":True,"handler_result":restored,"restored_sha256":chk.get("sha256"),"success":chk.get("sha256")==router_before}
  except Exception as rexc:report["rollback"]={"attempted":True,"success":False,"error_type":type(rexc).__name__}
 if api is not None and (not router_written or report.get("rollback",{}).get("success")):
  for path in created_assets:
   try:api.delete(path)
   except Exception:pass
 report["site_files_modified"]=created_assets+([TARGET] if router_written else [])
 report["database_modified"]=False
 save();print("FOUNDATION_PAGE_PUBLISH=FAILED");print(json.dumps(report,ensure_ascii=False,indent=2));raise
