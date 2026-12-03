import os, sys
from pathlib import Path
sys.path.insert(0, os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes('seo_standard_stroy_garant.md')
text=raw.decode('utf-8-sig')
# Export the original hosting document without modifying the website.
out=Path(os.environ['CLOUD_TASK_ARTIFACTS'])
out.mkdir(parents=True, exist_ok=True)
(out/'seo_standard_stroy_garant.md').write_text(text, encoding='utf-8')
print(f'Exported seo_standard_stroy_garant.md: {len(raw)} bytes, {len(text.splitlines())} lines')
print('TASK_FINISHED')