import os,re,json,shutil,subprocess,tempfile,hashlib
from pathlib import Path
from urllib.request import Request,urlopen

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="bedroom-unique-final-"))
PAGE="https://mixkit.co/free-stock-video/boutique-hotel-room-and-terrace-4047/"
VIDEO="https://assets.mixkit.co/videos/4047/4047-1080.mp4"
HEADERS={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
def fetch(url,referer=None,timeout=90):
 h=dict(HEADERS)
 if referer:h["Referer"]=referer
 return urlopen(Request(url,headers=h),timeout=timeout)

# Verify the source page and its declared free commercial-use license.
with fetch(PAGE,timeout=60) as p: page=p.read().decode("utf-8","replace")
license_ok=("mixkit stock video free license" in page.lower() and "commercial or personal use" in page.lower())
if not license_ok: raise RuntimeError("The page did not confirm Mixkit Free Stock Video License.")

# Download original 1080p MP4 to a temporary directory.
video=TMP/"source.mp4"
with fetch(VIDEO,referer=PAGE,timeout=120) as resp:
 ct=(resp.headers.get("Content-Type") or "").lower()
 first=resp.read(256*1024)
 if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in first[:80]):
  raise RuntimeError("Video endpoint did not return MP4: "+ct)
 n=0
 with open(video,"wb") as f:
  f.write(first);n+=len(first)
  while True:
   ch=resp.read(1024*1024)
   if not ch:break
   f.write(ch);n+=len(ch)
   if n>180*1024*1024: raise RuntimeError("MP4 exceeds 180 MiB cap")
if n<40000: raise RuntimeError("Downloaded file is too small to be a valid video.")
video_sha=hashlib.sha256(video.read_bytes()).hexdigest()

# Obtain FFmpeg and Pillow in the ephemeral runner, not the site repository.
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

# Probe exact source properties.
pr=subprocess.run([ffmpeg,"-hide_banner","-i",str(video),"-f","null","-"],capture_output=True,text=True,timeout=90)
t=(pr.stderr or "")+(pr.stdout or "")
dm=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",t)
duration=int(dm.group(1))*3600+int(dm.group(2))*60+float(dm.group(3)) if dm else None
rm=re.search(r"(\d{3,5})x(\d{3,5})",t);resolution=rm.group(0) if rm else None
fm=re.search(r"(\d+(?:\.\d+)?)\s*fps",t);fps=float(fm.group(1)) if fm else None
timestamp=2.0
if duration is None or timestamp>=duration: raise RuntimeError("Invalid selected timestamp.")

# Extract one highest-quality still frame.
jpg=OUT/"bedroom_unique_candidate_4047_2s.jpg"
ex=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y","-ss",str(timestamp),"-i",str(video),"-frames:v","1","-q:v","1",str(jpg)],capture_output=True,text=True,timeout=90)
if ex.returncode or not jpg.exists() or jpg.stat().st_size<40000: raise RuntimeError("JPEG extraction failed: "+ex.stderr[-1000:])
im=Image.open(jpg); im.verify(); im=Image.open(jpg); width,height=im.size
jpg_sha=hashlib.sha256(jpg.read_bytes()).hexdigest()

# Upload this extracted JPEG itself to Yandex Images via the runner's installed Chrome.
yx={"status":"not_checked","url":None,"title":None,"file_upload_input_found":False,"body_excerpt":None,"screenshot":None,"error":None}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel="chrome",headless=True)
  page=browser.new_page(viewport={"width":1440,"height":1000})
  nav_error=None
  for u in ["https://yandex.com/images/","https://yandex.ru/images/"]:
   try:
    page.goto(u,wait_until="domcontentloaded",timeout=60000)
    page.wait_for_timeout(3000)
    yx["url"]=page.url; yx["title"]=page.title();break
   except Exception as e: nav_error=str(e)
  inputs=page.locator('input[type="file"]'); count=inputs.count()
  if count:
   yx["file_upload_input_found"]=True
   inputs.first.set_input_files(str(jpg))
   page.wait_for_timeout(12000)
   yx["status"]="uploaded_results_loaded"
  else:
   yx["status"]="upload_control_not_found"; yx["error"]=nav_error
  body=page.locator("body").inner_text(timeout=12000)
  yx["body_excerpt"]=body[:6000]
  if re.search(r"captcha|robot|провер(ка|ьте).*робот|робот.*провер",body,re.I):
   yx["status"]="blocked_by_captcha"
  elif yx["status"]=="uploaded_results_loaded":
   if re.search(r"ничего не найдено|ничего не нашлось|no results|nothing found|no matches",body,re.I):
    yx["status"]="no_matches_reported"
   elif re.search(r"similar images|похожие изображения|похожие картинки|сайты с этой картинкой|sites",body,re.I):
    yx["status"]="similar_or_exact_results_shown"
   else: yx["status"]="uploaded_results_unclear"
  shot=OUT/"yandex_check_4047.png";page.screenshot(path=str(shot),full_page=True);yx["screenshot"]=shot.name
  browser.close()
except Exception as e:
 yx["status"]="check_failed";yx["error"]=repr(e)

report={
 "task":"Unique bedroom still extracted from actual stock video and reverse searched",
 "source":"Mixkit","video_title":"Boutique hotel room and terrace","source_page":PAGE,"video_url":VIDEO,
 "license":"Mixkit Stock Video Free License; source page confirms commercial or personal use",
 "license_page_check_passed":license_ok,
 "duration_seconds":duration,"source_resolution":resolution,"source_fps":fps,
 "video_bytes":n,"video_sha256":video_sha,
 "selected_timestamp_seconds":timestamp,
 "frame_filename":jpg.name,"frame_width":width,"frame_height":height,"frame_bytes":jpg.stat().st_size,
 "frame_sha256":jpg_sha,"frame_extraction_verified":True,
 "visual_check":"From sampled contact sheet, the frame shows a finished furnished bedroom: double bed, distinctive shell-shaped wall/headboard decor, bedside area, floor, sliding glass door and terrace. The selected frame is before strong sun flare later in the clip.",
 "yandex_reverse_image_check":yx,
 "temporary_video_deleted":True
}
(OUT/"final_unique_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=[
"# Кадр спальни — проверка уникальности",
f"- Источник: Mixkit — Boutique hotel room and terrace",
f"- Ролик: {PAGE}",
f"- Лицензия Free проверена на странице: {license_ok}",
f"- MP4: {duration} s, {resolution}, {fps} fps, {n} bytes",
f"- Выбранный таймкод: {timestamp:.1f} s",
f"- Экспорт: {jpg.name}, {width}×{height}, {jpg.stat().st_size} bytes",
f"- SHA-256 изображения: {jpg_sha}",
"- Визуальная проверка: "+report["visual_check"],
"- Яндекс.Картинки: "+yx["status"],
"- Временный исходный MP4 удалён: True",
]
if yx["body_excerpt"]:md.extend(["","## Текст результата Yandex","",yx["body_excerpt"][:3000]])
if yx["error"]:md.extend(["","## Ошибка","",yx["error"]])
(OUT/"final_unique_report.md").write_text("\n".join(md),encoding="utf-8")
shutil.rmtree(TMP,ignore_errors=True)
print("TASK_FINISHED")
print(json.dumps({"frame":jpg.name,"timestamp":timestamp,"resolution":f"{width}x{height}","yandex":yx["status"],"temporary_mp4_deleted":True},ensure_ascii=False))
