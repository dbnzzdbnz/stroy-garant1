from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, tempfile, urllib.request, urllib.error, ssl
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
paths=[".htaccess","site-page-router.php","css/internal-pages.css"]
hashes={}
for path in paths:
    hashes[path]=api.hash(path).get("sha256")
backups=[]
try:
    listing=api.list_dir("private-backups",limit=1000)
    for item in listing.get("items",[]):
        name=item.get("name") or ""
        if name.startswith("project-showcase-") and name.endswith(".bak"):
            path="private-backups/"+name
            backups.append({"path":path,"sha256":api.hash(path).get("sha256")})
except Exception as exc:
    backups=[{"error":type(exc).__name__}]

router=api.read_bytes("site-page-router.php")
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
(artifacts/"site-page-router.php").write_bytes(router)
php_exe=shutil.which("php")
php_lint={"available":bool(php_exe)}
if php_exe:
    result=subprocess.run([php_exe,"-l",str(artifacts/"site-page-router.php")],capture_output=True,text=True,timeout=60)
    php_lint={"available":True,"returncode":result.returncode,"stdout":result.stdout[-3000:],"stderr":result.stderr[-3000:]}

urls=["https://stroy-garant1.ru/proekty/","https://stroy-garant1.ru/raboty/","https://stroy-garant1.ru/uslugi/"]
http_results={}
ctx=ssl.create_default_context()
for url in urls:
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 CloudSandboxProjectQA"})
        with urllib.request.urlopen(req,timeout=30,context=ctx) as resp:
            body=resp.read(12000)
            http_results[url]={"status":resp.status,"content_type":resp.headers.get("Content-Type"),"body_head":body.decode("utf-8","replace")[:4000]}
    except urllib.error.HTTPError as exc:
        body=exc.read(12000)
        http_results[url]={"status":exc.code,"reason":str(exc.reason),"body_head":body.decode("utf-8","replace")[:5000]}
    except Exception as exc:
        http_results[url]={"error_type":type(exc).__name__,"error":str(exc)[:1000]}

browser_results={}
CHROME=Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(CHROME),headless=True)
    for url in urls:
        page=browser.new_page(viewport={"width":1280,"height":900})
        try:
            response=page.goto(url,wait_until="domcontentloaded",timeout=45000)
            browser_results[url]={"status":response.status if response else None,"title":page.title(),"h1":page.locator("h1").all_text_contents()[:4],"body":page.locator("body").inner_text()[:2500]}
        except Exception as exc:
            body=""
            try: body=page.locator("body").inner_text()[:3000]
            except Exception: pass
            browser_results[url]={"error_type":type(exc).__name__,"error":str(exc)[:1200],"body":body}
        page.close()
    browser.close()

result={"status":"diagnostic_complete","site_files_modified":False,"database_modified":False,
        "handler_ping":ping,"current_hashes":hashes,"project_backups":backups,
        "php_lint":php_lint,"http_results":http_results,"browser_results":browser_results}
(artifacts/"project-showcase-diagnostic.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False))
print("TASK_FINISHED")