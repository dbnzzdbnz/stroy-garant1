from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
caps=api.capabilities(refresh=True)
features=caps.get("features",{}) if isinstance(caps,dict) else {}
if not isinstance(ping,dict) or features.get("resumable_upload") is not True:
    raise RuntimeError("Site Handler preflight or resumable_upload check failed.")

expected_current={
 ".htaccess":"8db9edc01fdb3949a413ea434934b932b534f00677c369fd974cee996ae8a0a9",
 "site-page-router.php":"e7f2676ef056b9a53c817d048b7ffff400ddde6ca64d2056b650fc91e79dc5dd",
 "css/internal-pages.css":"7620efdb368d8a7fe0441785e4856b5fc01e258dde337e17f2b3338a84ddd521"
}
original_backups={
 ".htaccess":("private-backups/project-showcase-_htaccess-20261207_075307.bak","280063c2844f84dc9349559896fbb3192c7811fff65f3450a395c9da131a3c9d"),
 "site-page-router.php":("private-backups/project-showcase-site-page-router_php-20261207_075307.bak","44f073c12579c196983445e3c532ecf782a3227c509e735b64eca1a540a3962c"),
 "css/internal-pages.css":("private-backups/project-showcase-css_internal-pages_css-20261207_075307.bak","82f24304e2dd689a862137a76d1ce5b94d14e887ae6aa8e59e8bdc3b5e05abbc")
}
def sha(b): return hashlib.sha256(b).hexdigest()

stamp=datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
original_bytes={}
failed_copies={}
for path,(backup_path,backup_sha) in original_backups.items():
    current=api.read_bytes(path)
    if sha(current)!=expected_current[path]:
        raise RuntimeError("Current file changed after diagnostic; restore stopped safely: "+path)
    original=api.read_bytes(backup_path)
    if sha(original)!=backup_sha:
        raise RuntimeError("Verified original backup hash mismatch: "+backup_path)
    original_bytes[path]=original
    failed_path=f"private-backups/project-showcase-failed-{path.replace('/','_').replace('.','_')}-{stamp}.bak"
    api.copy(path,failed_path,create_parents=False)
    if api.hash(failed_path).get("sha256")!=expected_current[path]:
        raise RuntimeError("Could not preserve failed version before restore: "+path)
    failed_copies[path]=failed_path

restored={}
# Restore the PHP router first to remove the fatal syntax error; then its route and CSS companions.
order=["site-page-router.php",".htaccess","css/internal-pages.css"]
with tempfile.TemporaryDirectory(prefix="sg-project-showcase-restore-") as tmp:
    for i,path in enumerate(order):
        local=Path(tmp)/f"restore-{i}.bin"
        local.write_bytes(original_bytes[path])
        result=api.upload_file(path,local,overwrite=True,expected_target_sha256=expected_current[path],create_parents=False)
        final=api.hash(path).get("sha256")
        wanted=original_backups[path][1]
        if result.get("sha256")!=wanted or final!=wanted:
            raise RuntimeError("Restored file hash mismatch: "+path)
        restored[path]=final

php_lint={"available":False}
php_exe=shutil.which("php")
if php_exe:
    local=Path(tempfile.gettempdir())/"restored-site-page-router.php"
    local.write_bytes(original_bytes["site-page-router.php"])
    lint=subprocess.run([php_exe,"-l",str(local)],capture_output=True,text=True,timeout=60)
    php_lint={"available":True,"returncode":lint.returncode,"stdout":lint.stdout,"stderr":lint.stderr}
    if lint.returncode!=0:
        raise RuntimeError("Restored original PHP router failed local PHP lint.")

report={
 "status":"success",
 "restored_files":restored,
 "verified_original_backups":{p:{"path":original_backups[p][0],"sha256":original_backups[p][1]} for p in original_backups},
 "preserved_failed_versions":failed_copies,
 "php_lint":php_lint,
 "database_modified":False,
 "database_accessed":False,
 "purpose":"Restore known-good original site files after project showcase PHP parse error"
}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
(art/"project-showcase-restore-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False))
print("PROJECT_SHOWCASE_ORIGINAL_FILES_RESTORED")
print("TASK_FINISHED")