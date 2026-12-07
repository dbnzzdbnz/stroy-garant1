from __future__ import annotations
import json, os, sys, hashlib
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
paths=[".htaccess","index.php","page-template.php","site-header.php"]
files={}
for path in paths:
    raw=api.read_bytes(path)
    files[path]=raw.decode("utf-8-sig",errors="replace")
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",headless=True)
    page=browser.new_page(viewport={"width":1440,"height":1000})
    page.goto("https://stroy-garant1.ru/proekty/",wait_until="domcontentloaded",timeout=60000)
    dom={
      "status":200,
      "main_html":page.locator("#main").inner_html()[:6000],
      "sidebar_html":page.locator(".sg-service-sidebar--info").inner_html()[:6000],
      "hero_classes":page.locator(".sg-page-hero, .sg-internal-hero, .sg-hero").evaluate_all("(els)=>els.map(e=>({cls:e.className,html:e.innerHTML.slice(0,1500)}))"),
      "breadcrumb_html":page.locator("nav[aria-label*=breadcrumb],.sg-breadcrumbs").evaluate_all("(els)=>els.map(e=>e.outerHTML.slice(0,3000))"),
      "body_scripts":page.locator("script[src]").evaluate_all("(els)=>els.map(e=>e.src)")
    }
    browser.close()
out={"status":"success","read_only":True,"database_modified":False,"site_files_modified":False,
     "handler_ping":ping,"files":{k:{"sha256":hashlib.sha256(v.encode()).hexdigest(),"bytes":len(v.encode()),"content":v} for k,v in files.items()},
     "proekty_dom":dom}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
(art/"routes-and-page-shell.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
for k,v in files.items():
    (art/(k.replace("/","_").replace(".","_")+".txt")).write_text(v,encoding="utf-8")
print(json.dumps({"status":"success","read_files":list(files),"hashes":{k:hashlib.sha256(v.encode()).hexdigest() for k,v in files.items()},"site_files_modified":False}))
print("TASK_FINISHED")