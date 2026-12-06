import os, re, json, shutil, subprocess, tempfile, hashlib, html, time
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="bedroom-video-scan-"))

candidates = [
    {"source":"Pexels","title":"Elegant Minimalist Bedroom Interior Design","page":"https://www.pexels.com/video/elegant-minimalist-bedroom-interior-design-36778208/","download":"https://www.pexels.com/download/video/36778208/"},
    {"source":"Pexels","title":"Cozy Modern Bedroom Interior with Soft Lighting","page":"https://www.pexels.com/video/cozy-modern-bedroom-interior-with-soft-lighting-35364127/","download":"https://www.pexels.com/download/video/35364127/"},
    {"source":"Pexels","title":"Modern Minimalist Luxury Bedroom Interior Design","page":"https://www.pexels.com/video/modern-minimalist-luxury-bedroom-interior-design-40807492/","download":"https://www.pexels.com/download/video/40807492/"},
    {"source":"Pexels","title":"Cozy Modern Bedroom Interior with Plush Bedding","page":"https://www.pexels.com/video/cozy-modern-bedroom-interior-with-plush-bedding-36991696/","download":"https://www.pexels.com/download/video/36991696/"},
    {"source":"Pexels","title":"Cozy Modern Bedroom with Elegant Decor","page":"https://www.pexels.com/video/cozy-modern-bedroom-with-elegant-decor-34955075/","download":"https://www.pexels.com/download/video/34955075/"},
    {"source":"Mixkit","title":"Master bedroom and window","page":"https://mixkit.co/free-stock-video/master-bedroom-and-window-3111/","download":None}
]

HEADERS = {"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
def fetch(url, referer=None, timeout=60):
    h=dict(HEADERS)
    if referer: h["Referer"]=referer
    req=Request(url,headers=h)
    return urlopen(req,timeout=timeout)

def parse_media_urls(page_html, page_url):
    s=html.unescape(page_html).replace("\\/", "/").replace("\\u0026", "&")
    found=[]
    patterns=[
        r'https?://[^"\'\s<>]+?\.mp4(?:\?[^"\'\s<>]*)?',
        r'https?://videos\.pexels\.com/[^"\'\s<>]+',
        r'https?://assets\.mixkit\.co/[^"\'\s<>]+?\.mp4(?:\?[^"\'\s<>]*)?'
    ]
    for pat in patterns:
        for u in re.findall(pat,s,flags=re.I):
            u=u.rstrip("),;\\")
            if u not in found: found.append(u)
    for m in re.findall(r'<(?:source|video)[^>]+(?:src|data-src)=["\']([^"\']+)["\']',s,flags=re.I):
        u=urljoin(page_url,m)
        if u not in found: found.append(u)
    return found[:30]

# Tools: install only the small media libraries needed by this temporary task.
try:
    from PIL import Image, ImageDraw
except Exception:
    subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,timeout=240)
    from PIL import Image, ImageDraw
ffmpeg=shutil.which("ffmpeg")
if not ffmpeg:
    try:
        subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","imageio-ffmpeg"],check=True,timeout=300)
        import imageio_ffmpeg
        ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:
        raise RuntimeError("Cannot obtain ffmpeg: "+str(e))

results=[]
for i,c in enumerate(candidates,1):
    rec={**c,"page_status":None,"download_status":"not_attempted","video_bytes":0,"video_url":None,"video_sha256":None,"duration_seconds":None,"resolution":None,"fps":None,"frame_count":0,"contact_sheet":None,"license_free_seen":False,"error":None}
    try:
        with fetch(c["page"],timeout=60) as p:
            rec["page_status"]=p.status
            body=p.read().decode("utf-8","replace")
        low=body.lower()
        rec["license_free_seen"]=("license" in low and "free" in low) or "free download" in low
        urls=[]
        if c.get("download"): urls.append(c["download"])
        urls.extend(parse_media_urls(body,c["page"]))
        # Use Playwright (already installed by the runner) as a second way to inspect video-player sources.
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                page=browser.new_page()
                page.goto(c["page"],wait_until="domcontentloaded",timeout=45000)
                page.wait_for_timeout(1500)
                player_sources=page.locator("video").evaluate_all("(els) => els.flatMap(v => [v.currentSrc, v.src, ...Array.from(v.querySelectorAll('source')).map(s => s.src)]).filter(Boolean)")
                for u in player_sources:
                    if u not in urls: urls.append(u)
                browser.close()
        except Exception as e:
            rec["browser_source_probe_error"]=str(e)[:400]

        saved=None
        last_error=None
        for u in dict.fromkeys(urls):
            try:
                with fetch(u,referer=c["page"],timeout=90) as resp:
                    final_url=resp.geturl()
                    ctype=(resp.headers.get("Content-Type") or "").lower()
                    first=resp.read(256*1024)
                    isvideo=("video/" in ctype or "octet-stream" in ctype or ".mp4" in final_url.lower() or b"ftyp" in first[:80])
                    if not isvideo:
                        last_error="not video: "+ctype+" "+final_url
                        continue
                    target=TMP/(f"source_{i}.mp4")
                    total=0
                    with open(target,"wb") as f:
                        f.write(first); total+=len(first)
                        while True:
                            chunk=resp.read(1024*1024)
                            if not chunk: break
                            f.write(chunk); total+=len(chunk)
                            if total>180*1024*1024: raise RuntimeError("video exceeded 180 MiB cap")
                if total<50000:
                    last_error="download too small: "+str(total)
                    target.unlink(missing_ok=True)
                    continue
                saved=target
                rec["video_url"]=final_url
                rec["video_bytes"]=total
                rec["video_sha256"]=hashlib.sha256(target.read_bytes()).hexdigest()
                rec["download_status"]="downloaded"
                break
            except Exception as e:
                last_error=str(e)
        if not saved:
            rec["download_status"]="failed"
            rec["error"]=last_error or "No direct MP4 URL could be obtained"
            results.append(rec)
            continue

        # Probe technical properties and sample visual frames every 0.5 seconds.
        probe=subprocess.run([ffmpeg,"-hide_banner","-i",str(saved),"-f","null","-"],capture_output=True,text=True,timeout=90)
        probe_text=(probe.stderr or "")+(probe.stdout or "")
        dm=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",probe_text)
        if dm: rec["duration_seconds"]=int(dm.group(1))*3600+int(dm.group(2))*60+float(dm.group(3))
        rm=re.search(r"(\d{3,5})x(\d{3,5})",probe_text)
        if rm: rec["resolution"]=rm.group(0)
        fm=re.search(r"(\d+(?:\.\d+)?)\s*fps",probe_text)
        if fm: rec["fps"]=float(fm.group(1))
        frame_dir=TMP/(f"frames_{i}")
        frame_dir.mkdir()
        q=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-i",str(saved),"-vf","fps=2,scale=360:-2","-q:v","3",str(frame_dir/"frame_%03d.jpg")],capture_output=True,text=True,timeout=150)
        if q.returncode!=0:
            rec["error"]="frame extraction error: "+q.stderr[-500:]
            results.append(rec)
            continue
        frames=sorted(frame_dir.glob("frame_*.jpg"))
        rec["frame_count"]=len(frames)
        if frames:
            tw,th,cols=300,190,4
            rows=(len(frames)+cols-1)//cols
            sheet=Image.new("RGB",(cols*tw,rows*th),(245,245,245))
            draw=ImageDraw.Draw(sheet)
            for k,fp in enumerate(frames):
                im=Image.open(fp).convert("RGB")
                im.thumbnail((tw-8,th-32))
                x=(k%cols)*tw+4; y=(k//cols)*th+4
                sheet.paste(im,(x,y))
                draw.text((x,y+th-26),f"{k*0.5:.1f}s",fill=(20,20,20))
            contact=OUT/(f"contact_sheet_{i}.jpg")
            sheet.save(contact,quality=88)
            rec["contact_sheet"]=contact.name
        results.append(rec)
    except Exception as e:
        rec["download_status"]="failed"
        rec["error"]=repr(e)
        results.append(rec)

# Delete source MP4s and all raw sampled frames; only contact sheets and reports survive.
shutil.rmtree(TMP,ignore_errors=True)
report={
 "task":"Bedroom interior video search and frame-sampling",
 "candidates_checked":len(candidates),
 "videos_downloaded":sum(x["download_status"]=="downloaded" for x in results),
 "frames_sampled":sum(x.get("frame_count",0) for x in results),
 "temporary_mp4_and_raw_frames_deleted":True,
 "results":results
}
(OUT/"discovery_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Результат проверки видео спален","",f"- Источников проверено: {len(candidates)}",f"- Видео скачано: {report['videos_downloaded']}",f"- Превью-кадров извлечено: {report['frames_sampled']}", "- Исходные MP4 и сырые кадры удалены из временной папки; оставлены только контакт-листы и отчёт.",""]
for r in results:
 md += [f"## {r['source']}: {r['title']}",f"- Видео: {r['download_status']}",f"- Страница: {r['page']}",f"- Лицензия Free обнаружена в HTML: {r['license_free_seen']}"]
 if r.get("video_bytes"): md += [f"- Размер MP4: {r['video_bytes']} bytes",f"- SHA-256: {r['video_sha256']}",f"- Длительность: {r['duration_seconds']}",f"- Разрешение: {r['resolution']}",f"- FPS: {r['fps']}",f"- Кадров при выборке 2 fps: {r['frame_count']}",f"- Контакт-лист: {r['contact_sheet']}"]
 if r.get("error"): md += [f"- Ошибка: {r['error']}"]
 md += [""]
(OUT/"discovery_report.md").write_text("\n".join(md),encoding="utf-8")
print("TASK_FINISHED")
print(json.dumps({k:report[k] for k in ("candidates_checked","videos_downloaded","frames_sampled","temporary_mp4_and_raw_frames_deleted")},ensure_ascii=False))
