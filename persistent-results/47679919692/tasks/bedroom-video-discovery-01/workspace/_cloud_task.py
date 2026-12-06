import os, re, json, time, shutil, subprocess, tempfile, hashlib, html
from pathlib import Path
from urllib.parse import urljoin
import requests

OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="bedroom-video-scan-"))
session = requests.Session()
session.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"})

candidates = [
    {"source":"Pexels","title":"Elegant Minimalist Bedroom Interior Design","page":"https://www.pexels.com/video/elegant-minimalist-bedroom-interior-design-36778208/","download":"https://www.pexels.com/download/video/36778208/"},
    {"source":"Pexels","title":"Cozy Modern Bedroom Interior with Soft Lighting","page":"https://www.pexels.com/video/cozy-modern-bedroom-interior-with-soft-lighting-35364127/","download":"https://www.pexels.com/download/video/35364127/"},
    {"source":"Pexels","title":"Modern Minimalist Luxury Bedroom Interior Design","page":"https://www.pexels.com/video/modern-minimalist-luxury-bedroom-interior-design-40807492/","download":"https://www.pexels.com/download/video/40807492/"},
    {"source":"Pexels","title":"Cozy Modern Bedroom Interior with Plush Bedding","page":"https://www.pexels.com/video/cozy-modern-bedroom-interior-with-plush-bedding-36991696/","download":"https://www.pexels.com/download/video/36991696/"},
    {"source":"Pexels","title":"Cozy Modern Bedroom with Elegant Decor","page":"https://www.pexels.com/video/cozy-modern-bedroom-with-elegant-decor-34955075/","download":"https://www.pexels.com/download/video/34955075/"},
    {"source":"Mixkit","title":"Master bedroom and window","page":"https://mixkit.co/free-stock-video/master-bedroom-and-window-3111/","download":None}
]

def is_mp4_response(resp, prefix):
    ct = (resp.headers.get("content-type") or "").lower()
    return ("video/" in ct or "octet-stream" in ct or ".mp4" in resp.url.lower() or b"ftyp" in prefix[:80])

def parse_media_urls(page_html, page_url):
    s = html.unescape(page_html).replace("\\/", "/").replace("\\u0026", "&")
    found = []
    patterns = [
        r'https?://[^"\'\s<>]+?\.mp4(?:\?[^"\'\s<>]*)?',
        r'https?://videos\.pexels\.com/[^"\'\s<>]+',
        r'https?://assets\.mixkit\.co/[^"\'\s<>]+?\.mp4(?:\?[^"\'\s<>]*)?'
    ]
    for pat in patterns:
        for u in re.findall(pat, s, flags=re.I):
            u = u.rstrip("),;\\")
            if u not in found:
                found.append(u)
    for m in re.findall(r'<(?:source|video)[^>]+(?:src|data-src)=["\']([^"\']+)["\']', s, flags=re.I):
        u = urljoin(page_url, m)
        if u not in found:
            found.append(u)
    return found[:30]

results=[]
for i,c in enumerate(candidates,1):
    rec={**c,"page_status":None,"license_free_seen":False,"download_status":"not_attempted","video_path":None,"video_bytes":0,"video_url":None,"video_sha256":None,"ffprobe":None,"frame_count":0,"contact_sheet":None,"error":None}
    try:
        p=session.get(c["page"],timeout=(15,40))
        rec["page_status"]=p.status_code
        body=p.text if p.status_code==200 else ""
        low=body.lower()
        rec["license_free_seen"]=("license" in low and ("free" in low or "royalty" in low)) or ("free download" in low)
        media=parse_media_urls(body,c["page"])
        urls=[]
        if c.get("download"):
            urls.append(c["download"])
        urls.extend(media)
        saved=None
        last_error=None
        for j,u in enumerate(dict.fromkeys(urls)):
            try:
                resp=session.get(u,stream=True,allow_redirects=True,timeout=(20,90))
                if resp.status_code!=200:
                    last_error="HTTP "+str(resp.status_code)+" from "+resp.url
                    resp.close()
                    continue
                it=resp.iter_content(chunk_size=1024*1024)
                first=next(it,b"")
                if not is_mp4_response(resp, first):
                    last_error="not a video response: "+str(resp.headers.get("content-type"))+" "+resp.url
                    resp.close()
                    continue
                target=TMP/(f"source_{i}.mp4")
                total=0
                with open(target,"wb") as f:
                    f.write(first); total+=len(first)
                    for chunk in it:
                        if chunk:
                            f.write(chunk); total+=len(chunk)
                            if total>180*1024*1024:
                                raise RuntimeError("video exceeded 180 MiB safety cap")
                resp.close()
                if total < 50000:
                    last_error="download too small ("+str(total)+" bytes)"
                    target.unlink(missing_ok=True)
                    continue
                saved=target
                rec["video_url"]=resp.url
                rec["video_bytes"]=total
                rec["video_sha256"]=hashlib.sha256(target.read_bytes()).hexdigest()
                rec["download_status"]="downloaded"
                rec["video_path"]=str(target)
                break
            except Exception as e:
                last_error=str(e)
        if not saved:
            rec["download_status"]="failed"
            rec["error"]=last_error or "No direct video URL was exposed by the page"
            results.append(rec)
            continue

        ffmpeg=shutil.which("ffmpeg")
        ffprobe=shutil.which("ffprobe")
        rec["ffmpeg_available"]=bool(ffmpeg)
        rec["ffprobe_available"]=bool(ffprobe)
        if not ffmpeg:
            try:
                import imageio_ffmpeg
                ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
                rec["ffmpeg_available"]=True
            except Exception as e:
                rec["error"]="Video downloaded but ffmpeg unavailable: "+str(e)
                results.append(rec)
                continue
        if ffprobe:
            q=subprocess.run([ffprobe,"-v","error","-show_entries","format=duration:stream=width,height,r_frame_rate","-of","json",str(saved)],capture_output=True,text=True,timeout=45)
            if q.returncode==0:
                rec["ffprobe"]=json.loads(q.stdout)
        frame_dir=TMP/(f"frames_{i}")
        frame_dir.mkdir()
        cmd=[ffmpeg,"-hide_banner","-loglevel","error","-i",str(saved),"-vf","fps=2,scale=360:-2","-q:v","3",str(frame_dir/"frame_%03d.jpg")]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
        if q.returncode!=0:
            rec["error"]="ffmpeg frame extraction failed: "+q.stderr[-800:]
            results.append(rec)
            continue
        frames=sorted(frame_dir.glob("frame_*.jpg"))
        rec["frame_count"]=len(frames)
        try:
            from PIL import Image, ImageDraw, ImageFont
            thumb_w,thumb_h=300,190
            cols=4
            rows=(len(frames)+cols-1)//cols
            sheet=Image.new("RGB",(cols*thumb_w,rows*thumb_h),(245,245,245))
            draw=ImageDraw.Draw(sheet)
            for k,fp in enumerate(frames):
                im=Image.open(fp).convert("RGB")
                im.thumbnail((thumb_w-8,thumb_h-32))
                x=(k%cols)*thumb_w+4
                y=(k//cols)*thumb_h+4
                sheet.paste(im,(x,y))
                draw.text((x,y+thumb_h-29),f"{k*0.5:.1f}s",fill=(20,20,20))
            contact=OUT/(f"contact_sheet_{i}.jpg")
            sheet.save(contact,quality=88)
            rec["contact_sheet"]=contact.name
        except Exception as e:
            rec["error"]="frames extracted, contact sheet failed: "+str(e)
        results.append(rec)
    except Exception as e:
        rec["error"]=repr(e)
        results.append(rec)

# Remove all source videos and raw sampled frames; keep only contact sheets and report.
shutil.rmtree(TMP,ignore_errors=True)
for rec in results:
    rec.pop("video_path",None)

report={
    "task":"Bedroom interior video search and frame-sampling probe",
    "candidates_checked":len(candidates),
    "videos_downloaded":sum(x["download_status"]=="downloaded" for x in results),
    "frames_sampled":sum(x.get("frame_count",0) for x in results),
    "temporary_downloads_deleted":True,
    "results":results
}
(OUT/"discovery_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Результат проверки видео спален","",f"- Источников проверено: {len(candidates)}",f"- Видео скачано: {report['videos_downloaded']}",f"- Кадров-превью извлечено: {report['frames_sampled']}", "- MP4 и сырые промежуточные кадры удалены из временной папки после сканирования.",""]
for r in results:
    md += [f"## {r['source']}: {r['title']}",f"- Видео: {r['download_status']}",f"- Страница: {r['page']}",f"- Free license text detected: {r['license_free_seen']}"]
    if r.get("video_bytes"): md += [f"- Размер MP4: {r['video_bytes']} bytes",f"- SHA-256: {r['video_sha256']}",f"- Кадров по 2 fps: {r['frame_count']}",f"- Контакт-лист: {r['contact_sheet']}"]
    if r.get("error"): md += [f"- Ошибка: {r['error']}"]
    md += [""]
(OUT/"discovery_report.md").write_text("\n".join(md),encoding="utf-8")
print("TASK_FINISHED")
print(json.dumps({k:report[k] for k in ("candidates_checked","videos_downloaded","frames_sampled","temporary_downloads_deleted")},ensure_ascii=False))
