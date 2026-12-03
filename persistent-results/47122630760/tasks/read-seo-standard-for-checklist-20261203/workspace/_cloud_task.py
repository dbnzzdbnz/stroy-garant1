import os,sys
from pathlib import Path
sys.path.insert(0,os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
p='seo_standard_stroy_garant.md'
raw=api.read_bytes(p)
s=raw.decode('utf-8-sig',errors='replace')
out=Path(os.environ['CLOUD_TASK_ARTIFACTS']); out.mkdir(parents=True,exist_ok=True)
(out/'seo-standard-extract.md').write_text(s,encoding='utf-8')
print('PATH:',p,'BYTES:',len(raw))
print(s)
print('TASK_FINISHED')