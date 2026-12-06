from __future__ import annotations
import os,sys,json,re
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
result={}
for path in ["page-template.php","site-header.php","js/contact-ui.js","css/service-pages.css","css/internal-pages.css"]:
 try:
  raw=api.read_bytes(path); txt=raw.decode("utf-8-sig",errors="replace")
  patterns = {
   "page-template.php":[r"<script",r"contact-ui",r"contact",r"\$pageBodyHtml",r"</body>"],
   "site-header.php":[r"<script",r"contact-ui",r"contact",r"</body>"],
   "js/contact-ui.js":[r"const phoneFields",r"phoneFields\s*=",r"querySelectorAll\(['\"]input\[type.?tel",r"const form =",r"mailForms"],
   "css/service-pages.css":[r"sg-service-layout",r"sg-service-main",r"@media"],
   "css/internal-pages.css":[r"\.sg-lead\s*\{",r"sg-interior-hero"]
  }[path]
  matches=[]
  for pat in patterns:
   for m in list(re.finditer(pat,txt,re.I))[:12]:
    a=max(0,m.start()-350);b=min(len(txt),m.end()+1100)
    matches.append({"pattern":pat,"offset":m.start(),"context":txt[a:b]})
  result[path]={"bytes":len(raw),"sha256":__import__("hashlib").sha256(raw).hexdigest(),"matches":matches,"tail":txt[-6000:] if path=="page-template.php" else ""}
 except Exception as e:result[path]={"error":repr(e)[:250]}
# actual page output script srcs and CTA insertion baseline
url="https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/?cta-audit=20261206"
with sync_playwright() as p:
 b=p.chromium.launch(channel="msedge",headless=True)
 page=b.new_page(viewport={"width":1440,"height":1100})
 errs=[]
 page.on("pageerror",lambda e:errs.append(str(e)[:220]))
 resp=page.goto(url,wait_until="domcontentloaded",timeout=60000)
 page.wait_for_timeout(1200)
 result["browser"]={"http":resp.status if resp else None,"scripts":page.locator("script[src]").evaluate_all("els=>els.map(x=>x.src)"),
 "pageBodyMain":page.locator(".sg-service-main").count(),"serviceText":page.locator(".sg-text-service").count(),
 "FAQ":page.locator(".sg-text-service .sg-faq details").count(),"sgLead":page.locator(".sg-text-service .sg-lead").evaluate_all("""els=>els.map(e=>{let r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect();return {w:r.width,pw:p.width,max:getComputedStyle(e).maxWidth}})"""),
 "jsErrors":errs}
 b.close()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"final-hook-audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
if result.get("browser",{}).get("http")!=200:raise SystemExit("Service landing did not return HTTP 200.")
