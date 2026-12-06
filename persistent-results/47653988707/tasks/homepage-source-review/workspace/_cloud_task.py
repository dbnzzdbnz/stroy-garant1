from __future__ import annotations
import json, os, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, os.environ['CLOUD_SANDBOX_HELPERS'])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
targets = ['.htaccess','index.php','index.html','site-header.php','css/homepage-system.css','css/style.css','css/site-enhancements.css','css/site-floating-ui.css','js/main.js','js/mobile-navigation.js']
report = {'files': [], 'live_homepage': {}}
for path in targets:
    try:
        raw = api.read_bytes(path)
        source = raw.decode('utf-8', errors='replace')
        entry = {'path': path, 'bytes': len(raw), 'sha256': api.hash(path).get('sha256'), 'title': (re.search(r'<title[^>]*>(.*?)</title>', source, re.I|re.S).group(1).strip() if re.search(r'<title[^>]*>(.*?)</title>', source, re.I|re.S) else None)}
        entry['include_lines'] = [line.strip()[:500] for line in source.splitlines() if re.search(r'include|require|stylesheet|homepage-system|site-header|index\.html|index\.php', line, re.I)][:35]
        entry['matches'] = {}
        for needle in ['mega-menu','service-grid']:
            positions = [m.start() for m in re.finditer(re.escape(needle), source, re.I)]
            entry['matches'][needle] = {'count': len(positions), 'snippets': [source[max(0,p-650):min(len(source),p+1150)] for p in positions[:8]]}
        report['files'].append(entry)
    except Exception as exc:
        report['files'].append({'path':path,'error':str(exc)[:400]})
try:
    req = urllib.request.Request('https://stroy-garant1.ru/', headers={'User-Agent':'Mozilla/5.0 (compatible; SiteDesignAudit/1.0)'})
    with urllib.request.urlopen(req, timeout=25) as response:
        live = response.read(400000).decode('utf-8', errors='replace')
        report['live_homepage'] = {'status': response.status, 'final_url': response.geturl(), 'content_type': response.headers.get('Content-Type'), 'bytes_sampled': len(live), 'title': (re.search(r'<title[^>]*>(.*?)</title>', live, re.I|re.S).group(1).strip() if re.search(r'<title[^>]*>(.*?)</title>', live, re.I|re.S) else None), 'stylesheet_links': re.findall(r'<link[^>]+(?:href=[\"\']([^\"\']+\.css[^\"\']*)[\"\'])[^>]*>', live, re.I)[:30], 'mega_menu_count': len(re.findall('mega-menu', live, re.I)), 'service_grid_count': len(re.findall('service-grid', live, re.I)), 'snippet': live[:2500]}
except Exception as exc:
    report['live_homepage'] = {'error': str(exc)[:500]}
out = Path(os.environ['CLOUD_TASK_ARTIFACTS']); out.mkdir(parents=True, exist_ok=True)
(out/'homepage-source-review.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('HOMEPAGE_SOURCE_REVIEW_COMPLETE', len(report['files']))