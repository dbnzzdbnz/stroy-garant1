import os,sys,json
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
root=api.list_dir("",limit=1000,cursor=0)
candidates=["index.php","site-page-router.php","reviews.php","otzyvy.php",".htaccess","robots.txt","sitemap.xml","site-map.php","page-router.php"]
stats={}
for p in candidates:
    try: stats[p]=api.stat(p)
    except Exception as e: stats[p]={"error":type(e).__name__,"detail":str(e)[:200]}
result={"status":"success","root_listing":root,"candidate_stats":stats,"handler":api.handler_capabilities(),"capabilities":api.capabilities(refresh=True)}
Path(os.environ["CLOUD_TASK_ARTIFACTS"],"site-root-quick-check.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2)[:25000])
print("TASK_FINISHED")
