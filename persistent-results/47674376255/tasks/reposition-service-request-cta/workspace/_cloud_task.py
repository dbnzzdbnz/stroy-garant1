from __future__ import annotations
import os,sys,json,re,hashlib,datetime
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
FILES=["site-header.php","site-footer.php","css/service-pages.css","js/contact-ui.js"]
originals={p:api.read_bytes(p) for p in FILES}
def sha(b): return hashlib.sha256(b).hexdigest()
header=originals["site-header.php"].decode("utf-8-sig")
footer=originals["site-footer.php"].decode("utf-8-sig")
css=originals["css/service-pages.css"].decode("utf-8-sig")
js=originals["js/contact-ui.js"].decode("utf-8-sig")

old_logic="""    let insertionPoint = null;
    if (textRoot) {
      insertionPoint = textRoot.querySelector('.sg-lead') ||
        textRoot.querySelector('.sg-service-page-intro') ||
        textRoot.firstElementChild;
    } else {
      insertionPoint = serviceMain.querySelector('.sg-service-page-intro') ||
        serviceMain.firstElementChild;
    }
    if (insertionPoint?.parentNode) {
      insertionPoint.parentNode.insertBefore(requestBlock, insertionPoint.nextSibling);
    } else {
      serviceMain.prepend(requestBlock);
    }"""
new_logic="""    // Put the request block in a full-width grid row before the sidebar and page content.
    // On mobile this prevents the long service navigation from pushing the form far below the fold.
    const serviceLayout = serviceMain.closest('.sg-service-layout');
    const serviceSidebar = serviceLayout
      ? Array.from(serviceLayout.children).find(child =>
          child.matches('.sg-service-sidebar:not(.sg-service-sidebar--info)'))
      : null;
    if (serviceLayout && !serviceLayout.classList.contains('sg-service-layout--catalog')) {
      serviceLayout.insertBefore(requestBlock, serviceSidebar || serviceMain);
    } else {
      serviceMain.prepend(requestBlock);
    }"""
if js.count(old_logic)!=1:
 raise SystemExit("Expected single CTA insertion logic not found; no writes performed.")
if "SG_SERVICE_REQUEST_AND_SVG_REFRESH_20261206" not in js:
 raise SystemExit("Previously deployed JS marker not found.")
if css.count(".sg-service-request {")!=1:
 raise SystemExit("Expected single service request CSS block not found.")
if header.count("/css/service-pages.css?v=20261206-2")!=1:
 raise SystemExit("Expected current service stylesheet cache marker not found.")
if footer.count("/js/contact-ui.js?v=20261206-service-cta1")!=1:
 raise SystemExit("Expected current contact UI cache marker not found.")

new_js=js.replace(old_logic,new_logic,1)
new_css=css.replace(
 ".sg-service-request {\n  display: grid;",
 ".sg-service-request {\n  display: grid;\n  grid-column: 1 / -1;\n  box-sizing: border-box;",
 1
)
if new_css==css:
 raise SystemExit("Could not add full-width grid placement to CTA block.")
new_header=header.replace("/css/service-pages.css?v=20261206-2","/css/service-pages.css?v=20261206-3",1)
new_footer=footer.replace("/js/contact-ui.js?v=20261206-service-cta1","/js/contact-ui.js?v=20261206-service-cta2",1)

stamp=datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
backups={}
for path in FILES:
 target=f"private-backups/{path.replace('/','_')}.{stamp}.{sha(originals[path])[:10]}.bak"
 result=api.copy(path,target,create_parents=True)
 backups[path]={"path":target,"result":result}

updated={
 "site-header.php":new_header.encode("utf-8"),
 "site-footer.php":new_footer.encode("utf-8"),
 "css/service-pages.css":new_css.encode("utf-8"),
 "js/contact-ui.js":new_js.encode("utf-8")
}
changed=[]
try:
 for path in FILES:
  wr=api.write_bytes(path,updated[path],create_parents=True)
  rb=api.read_bytes(path)
  if rb!=updated[path]: raise RuntimeError("Read-back mismatch for "+path)
  changed.append({"path":path,"sha256_before":sha(originals[path]),"sha256_after":sha(rb),"bytes":len(rb),"write_result":wr})
except Exception:
 for entry in reversed(changed):
  api.write_bytes(entry["path"],originals[entry["path"]],create_parents=True)
 raise

urls=[
 ("driveways_group","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/?sg-request-position-qa=20261206"),
 ("gravel_service","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-shchebnya/?sg-request-position-qa=20261206"),
 ("topographic_service","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/?sg-request-position-qa=20261206")
]
qa={"pages":{},"browser_errors":[],"real_form_submissions":0}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 browser=p.chromium.launch(channel="msedge",headless=True)
 for slug,url in urls:
  qa["pages"][slug]={}
  for name,width,height,mobile in [("desktop",1440,1050,False),("mobile",390,844,True)]:
   page=browser.new_page(viewport={"width":width,"height":height},is_mobile=mobile,has_touch=mobile)
   page.on("pageerror",lambda e:qa["browser_errors"].append(str(e)[:220]))
   response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
   page.wait_for_timeout(900)
   item={"http":response.status if response else None,"title":page.title()}
   if response and response.status==200:
    item["layout_order"]=page.locator(".sg-service-layout").evaluate_all("""els=>els.map(el=>Array.from(el.children).map(c=>c.className))""")
    item["request_block_count"]=page.locator(".sg-service-layout > [data-sg-service-request]").count()
    item["request_block"]=page.locator(".sg-service-layout > .sg-service-request").evaluate_all("""els=>els.map(el=>{
      const r=el.getBoundingClientRect(),p=el.parentElement.getBoundingClientRect(),v=el.querySelector('.sg-service-request__visual'),c=el.querySelector('.sg-service-request__content');
      return {width:+r.width.toFixed(1),parentWidth:+p.width.toFixed(1),top:+r.top.toFixed(1),gridColumn:getComputedStyle(el).gridColumn,
        visualWidth:+v.getBoundingClientRect().width.toFixed(1),contentWidth:+c.getBoundingClientRect().width.toFixed(1),
        columns:getComputedStyle(el).gridTemplateColumns,background:getComputedStyle(v).backgroundImage};
    })""")
    item["form"]=page.locator("#sg-service-request-form").evaluate_all("""els=>els.map(f=>({
      registered:f.hasAttribute('data-sg-mail-form'),action:f.action,method:f.method,
      pageUrl:f.querySelector('[name="page_url"]')?.value,
      nameRequired:f.querySelector('[name="name"]')?.required,
      phoneRequired:f.querySelector('[name="phone"]')?.required,
      consentRequired:f.querySelector('[name="personal_data_consent"]')?.required,
      honeypot:!!f.querySelector('[name="website']")
    }))""")
    item["lead_width"]=page.locator(".sg-service-main .sg-lead").evaluate_all("""els=>els.map(e=>{
      const r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect();
      return {width:+r.width.toFixed(1),parentWidth:+p.width.toFixed(1),maxWidth:getComputedStyle(e).maxWidth};
    })""")
    item["faq"]=page.locator(".sg-text-service .sg-faq details").evaluate_all("""els=>({
      count:els.length,svgCount:els.filter(d=>d.querySelector('summary [data-sg-faq-toggle]')).length,
      pseudo:Array.from(els).slice(0,2).map(d=>getComputedStyle(d.querySelector('summary'),'::after').content)
    })""")
    item["horizontal_overflow"]=page.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth") if mobile else False
    shot=out/f"{slug}-{name}-top-cta.png"
    page.screenshot(path=str(shot),full_page=False)
    item["screenshot"]=shot.name

    if slug=="driveways_group" and name=="desktop":
     intercepted={"count":0}
     def fake(route):
      intercepted["count"]+=1
      route.fulfill(status=422,content_type="application/json",body=json.dumps({"success":False,"message":"QA: тестовая отправка перехвачена браузером."},ensure_ascii=False))
     page.route("**/form-handler.php",fake)
     page.locator("#sg-service-request-form [name='name']").fill("Тест проверки формы")
     page.locator("#sg-service-request-form [name='phone']").fill("+7 (999) 555-00-11")
     page.locator("#sg-service-request-form [name='personal_data_consent']").check()
     page.locator("#sg-service-request-form button[type='submit']").click()
     page.wait_for_timeout(350)
     item["form_handler_test"]={"intercepted":intercepted["count"],"statusVisible":page.locator("#sg-service-request-form [data-sg-form-status]").is_visible(),"state":page.locator("#sg-service-request-form [data-sg-form-status]").get_attribute("data-state"),"message":page.locator("#sg-service-request-form [data-sg-status-message]").inner_text()}
     page.unroute("**/form-handler.php",fake)
   qa["pages"][slug][name]=item
   page.close()
 browser.close()

fail=[]
for slug,variants in qa["pages"].items():
 for name,item in variants.items():
  if item.get("http")!=200:fail.append(f"{slug}/{name}: HTTP != 200")
  if item.get("request_block_count")!=1:fail.append(f"{slug}/{name}: CTA not first full-width layout child")
  if not item.get("form") or not item["form"][0].get("registered") or not item["form"][0].get("consentRequired"):fail.append(f"{slug}/{name}: form integration/consent missing")
  if not item.get("faq") or item["faq"]["svgCount"]!=item["faq"]["count"]:fail.append(f"{slug}/{name}: FAQ svg missing")
  if name=="mobile" and item.get("horizontal_overflow"):fail.append(f"{slug}: mobile horizontal overflow")
  for m in item.get("lead_width",[]):
   if abs(m["width"]-m["parentWidth"])>2:fail.append(f"{slug}/{name}: sg-lead width")
test=qa["pages"].get("driveways_group",{}).get("desktop",{}).get("form_handler_test",{})
if test.get("intercepted")!=1 or test.get("statusVisible") is not True or test.get("state")!="error":
 fail.append("Existing AJAX form handler test failed")
if qa["browser_errors"]:fail.append("JavaScript errors detected")

report={"status":"success" if not fail else "failed","site":"https://stroy-garant1.ru/","updated_files":changed,"backups":backups,
 "placement":"A full-width first row inside each service page .sg-service-layout, before the sidebar and main content. It therefore appears before the long mobile sidebar.",
 "qa":qa,"failures":fail,"real_form_submissions":0}
(out/"service-cta-early-placement-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if fail: raise SystemExit("; ".join(fail))
