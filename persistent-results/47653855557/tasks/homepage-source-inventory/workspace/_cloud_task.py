from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
root = api.list_dir('', limit=500)
walk = api.walk_all('', limit=500, max_depth=4, max_entries=30000, include_hidden=False)
result = {'root': root, 'walk_count': len(walk), 'walk_sample': walk[:1000]}
out = Path(os.environ['CLOUD_TASK_ARTIFACTS'])
out.mkdir(parents=True, exist_ok=True)
(out / 'site-root-inventory.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print('SITE_ROOT_INVENTORY_COMPLETE', len(walk))