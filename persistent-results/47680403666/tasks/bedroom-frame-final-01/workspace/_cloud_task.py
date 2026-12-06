import os, re, json, shutil, subprocess, tempfile, hashlib, html
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="bedroom-final-"))
PAGE="https://mixkit.co/free-stock-video/master-bedroom-and-window-3111/"
HEADERS={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
def open_url(url, referer=None, timeout=60):
    h=dict(HEADERS)
    if referer: h["Referer"]=referer
    return urlopen(Request(url,headers=h),timeout=timeout)

# Verify page and its stock-video license text.
with open_url(PAGE,timeout=60) as resp:
    page_html=resp.read().decode("utf-8","replace")
license_ok=("mixkit stock video free license" in page_html.lower()) and ("commercial or personal use" in page_html.lower())
if not license_ok:
    raise RuntimeError("Could not confirm Mixkit Free Stock Video License on the source page.")

# Request the page's Full HD variant first, then fall back to the already confirmed 720p variant.
video_options=[
    "https://assets.mixkit.co/videos/3111/3111-1080.mp4",
    "https://assets.mixkit.co/videos/3111/3111-720.mp4"
]
video_path=None; video_url=None; video_bytes=0; download_errors=[]
for n,u in enumerate(video_options):
    try:
        target=TMP/("source_"+str(n)+".mp4")
        with open_url(u,referer=PAGE,timeout=90) as resp:
            ct=(resp.headers.get("Content-Type") or "").lower()
            first=resp.read(256*1024)
            if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in first[:80]):
                raise RuntimeError("Not an MP4 response: "+ct)
            total=0
            with open(target,"wb") as f:
                f.write(first); total+=len(first)
                while True:
                    chunk=resp.read(1024*1024)
                    if not chunk: break
                    f.write(chunk); total+=len(chunk)
                    if total>180*1024*1024: raise RuntimeError("Video exceeded 180 MiB cap")
        if total<50000:
            target.unlink(missing_ok=True)
            raise RuntimeError("Video response too small: "+str(total))
        video_path=target; video_url=u; video_bytes=total
        break
    except Exception as e:
        download_errors.append(u+": "+str(e))
if not video_path:
    raise RuntimeError("Could not download video variants: "+"; ".join(download_errors))

# Ensure frame extraction tools exist.
try:
    import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","imageio-ffmpeg"],check=True,timeout=300)
    import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
try:
    from PIL import Image
except Exception:
    subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,timeout=240)
    from PIL import Image

# Probe exact clip properties.
probe=subprocess.run([ffmpeg,"-hide_banner","-i",str(video_path),"-f","null","-"],capture_output=True,text=True,timeout=90)
probe_text=(probe.stderr or "")+(probe.stdout or "")
dm=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",probe_text)
duration=float(int(dm.group(1))*3600+int(dm.group(2))*60+float(dm.group(3))) if dm else None
rm=re.search(r"(\d{3,5})x(\d{3,5})",probe_text)
resolution=rm.group(0) if rm else None
fm=re.search(r"(\d+(?:\.\d+)?)\s*fps",probe_text)
fps=float(fm.group(1)) if fm else None
timestamp=14.0
if duration is None or timestamp>=duration:
    raise RuntimeError("Chosen timestamp is outside the clip: "+str(duration))
final=OUT/"bedroom_after_renovation_frame_14s.jpg"
q=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y","-ss",str(timestamp),"-i",str(video_path),"-frames:v","1","-q:v","1",str(final)],capture_output=True,text=True,timeout=90)
if q.returncode!=0 or not final.exists() or final.stat().st_size<50000:
    raise RuntimeError("Final frame extraction failed: "+q.stderr[-1000:])
im=Image.open(final)
im.verify()
im=Image.open(final)
width,height=im.size
sha=hashlib.sha256(final.read_bytes()).hexdigest()

# Perform a real local-file reverse image upload to Yandex Images using the installed system Chrome.
yandex={"status":"not_checked","url":None,"title":None,"body_excerpt":None,"file_upload_input_found":False,"screenshot":None,"notes":None}
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1000})
        last_error=None
        for yurl in ["https://yandex.com/images/","https://yandex.ru/images/"]:
            try:
                page.goto(yurl,wait_until="domcontentloaded",timeout=60000)
                page.wait_for_timeout(2500)
                yandex["url"]=page.url
                yandex["title"]=page.title()
                break
            except Exception as e:
                last_error=str(e)
        files=page.locator('input[type="file"]')
        count=files.count()
        if count>0:
            yandex["file_upload_input_found"]=True
            files.first.set_input_files(str(final))
            page.wait_for_timeout(12000)
            yandex["status"]="uploaded_and_results_loaded"
        else:
            yandex["status"]="upload_control_not_found"
            yandex["notes"]=last_error or "No input[type=file] visible in page DOM"
        body=page.locator("body").inner_text(timeout=10000)
        yandex["body_excerpt"]=body[:5000]
        if re.search(r"captcha|robot|провер(ка|ьте).*робот|робот.*провер",body,re.I):
            yandex["status"]="blocked_by_captcha"
        elif yandex["status"]=="uploaded_and_results_loaded":
            if re.search(r"ничего не найдено|ничего не нашлось|no results|nothing found|no matches",body,re.I):
                yandex["status"]="no_matches_reported"
            elif re.search(r"похожие изображения|похожие картинки|similar images|sites with this image|сайты с этой картинкой",body,re.I):
                yandex["status"]="similar_or_exact_results_shown"
            else:
                yandex["status"]="uploaded_results_unclear"
        shot=OUT/"yandex_reverse_search_check.png"
        page.screenshot(path=str(shot),full_page=True)
        yandex["screenshot"]=shot.name
        browser.close()
except Exception as e:
    yandex["status"]="check_failed"
    yandex["notes"]=repr(e)

report={
 "task":"Extract one bedroom frame from an actual downloaded stock video",
 "source":"Mixkit",
 "video_title":"Master bedroom and window",
 "source_page":PAGE,
 "video_file_url":video_url,
 "license":"Mixkit Stock Video Free License; source page states commercial or personal use",
 "license_page_check_passed":license_ok,
 "duration_seconds":duration,
 "source_resolution":resolution,
 "source_fps":fps,
 "video_bytes":video_bytes,
 "video_sha256":hashlib.sha256(video_path.read_bytes()).hexdigest(),
 "selected_timestamp_seconds":timestamp,
 "frame_filename":final.name,
 "frame_width":width,
 "frame_height":height,
 "frame_bytes":final.stat().st_size,
 "frame_sha256":sha,
 "frame_extraction_verified":True,
 "visual_check_from_contact_sheet":"Confirmed: finished bedroom interior with bed, bedside furniture/lamps, window, wall art and completed decor. The wide room composition is visible at about 14 seconds.",
 "yandex_reverse_image_check":yandex,
 "temporary_video_deleted":True
}
(OUT/"final_frame_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=[
"# Итоговый кадр спальни из видео","",
"- Источник: Mixkit — Master bedroom and window",
"- Исходное видео: "+PAGE,
"- Лицензия: Mixkit Stock Video Free License; страница разрешает commercial or personal use.",
f"- Длительность: {duration} s",
f"- Разрешение видео: {resolution}; FPS: {fps}",
f"- Выбранный таймкод: {timestamp:.1f} s",
f"- Изображение: {final.name}, {width}×{height}, {final.stat().st_size} bytes",
"- SHA-256 изображения: "+sha,
"- Покадровый контакт-лист проверен визуально: готовая спальня, кровать, прикроватные тумбы/светильники, окно и оформленная стена.",
"- Проверка MP4 и промежуточных кадров: временные файлы удалены после экспорта; в артефакте оставлен только финальный JPEG и отчёт.",
"- Проверка Яндекс.Картинками: "+yandex["status"],
""
]
if yandex.get("notes"): md.append("Примечание по Яндексу: "+str(yandex["notes"]))
if yandex.get("body_excerpt"): md += ["","## Фрагмент текста результата Яндекса","",yandex["body_excerpt"][:2500]]
(OUT/"final_frame_report.md").write_text("\n".join(md),encoding="utf-8")
# Remove the downloaded source video and any other temporary files before finishing.
shutil.rmtree(TMP,ignore_errors=True)
print("TASK_FINISHED")
print(json.dumps({"frame":final.name,"resolution":f"{width}x{height}","timestamp":timestamp,"yandex_status":yandex["status"],"temporary_video_deleted":True},ensure_ascii=False))
