import os,sys,json,hashlib,zipfile
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
root=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
backup=root/"prechange-backup"
backup.mkdir(parents=True,exist_ok=True)
paths=["index.php","site-page-router.php","styleguide.html","css/internal-pages.css",".htaccess","sitemap.xml"]
report={"status":"success","files":{},"matches":{},"sitemap_urls":[]}
for path in paths:
    raw=api.read_bytes(path)
    dest=backup/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(raw)
    content=raw.decode("utf-8-sig",errors="replace")
    low=content.lower()
    found={}
    for term in ["демонстр","demo","пример","макет"]:
        hits=[]
        start=0
        while True:
            pos=low.find(term,start)
            if pos<0:
                break
            hits.append({"offset":pos,"snippet":content[max(0,pos-260):min(len(content),pos+420)]})
            start=pos+len(term)
            if len(hits)>=100:
                break
        if hits:
            found[term]=hits
    report["files"][path]={"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    report["matches"][path]=found
    if path=="sitemap.xml":
        for line in content.splitlines():
            if "<loc>" in line:
                url=line.split("<loc>",1)[1].split("</loc>",1)[0].strip()
                report["sitemap_urls"].append(url)
report["project_urls"]=[u for u in report["sitemap_urls"] if "/proekty/" in u]
report["router_otzyvy_snippets"]=report["matches"]["site-page-router.php"].get("демонстр",[])
(root/"full-site-source-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
zip_path=root/"site-prechange-source-backup.zip"
with zipfile.ZipFile(zip_path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    for f in backup.rglob("*"):
        if f.is_file():
            z.write(f,f.relative_to(backup).as_posix())
print(json.dumps({
 "status":report["status"],
 "files":report["files"],
 "matches":report["matches"],
 "sitemap_urls_count":len(report["sitemap_urls"]),
 "project_urls":report["project_urls"],
 "backup_zip":str(zip_path)
},ensure_ascii=False,indent=2)[:60000])
print("TASK_FINISHED")
