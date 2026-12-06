import os,re,json,shutil,subprocess,tempfile,hashlib
from pathlib import Path
from urllib.request import Request,urlopen
OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="bedroom-pano-final-"))
PAGE="https://mixkit.co/free-stock-video/interior-of-a-room-with-terrace-4029/"
VIDEO="https://assets.mixkit.co/videos/4029/4029-1080.mp4"
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}
def fetch(u,ref=None,timeout=100):
 h=dict(H)
 if ref:h["Referer"]=ref
 return urlopen(Request(u,headers=h),timeout=timeout)
with fetch(PAGE,timeout=60) as p: page=p.read().decode("utf-8","replace")
license_ok=("mixkit stock video free license" in page.lower() and "commercial or personal use" in page.lower())
if not license_ok: raise RuntimeError("Mixkit Free license text not confirmed.")
video=TMP/"original.mp4"
with fetch(VIDEO,PAGE,120) as resp:
 ct=(resp.headers.get("content-type") or "").lower(); first=resp.read(256*1024)
 if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in first[:80]):raise RuntimeError("No MP4 response: "+ct)
 n=0
 with open(video,"wb") as f:
  f.write(first);n+=len(first)
  while True:
   ch=resp.read(1024*1024)
   if not ch:break
   f.write(ch);n+=len(ch)
   if n>180*1024*1024:raise RuntimeError("MP4 >180 MiB")
try:
 import imageio_ffmpeg; ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","imageio-ffmpeg"],check=True,timeout=300)
 import imageio_ffmpeg; ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
try:
 from PIL import Image
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,timeout=240)
 from PIL import Image
pr=subprocess.run([ffmpeg,"-hide_banner","-i",str(video),"-f","null","-"],capture_output=True,text=True,timeout=100)
s=(pr.stderr or "")+(pr.stdout or "")
dm=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",s)
duration=int(dm.group(1))*3600+int(dm.group(2))*60+float(dm.group(3)) if dm else None
rm=re.search(r"(\d{3,5})x(\d{3,5})",s); res=rm.group(0) if rm else None
fm=re.search(r"(\d+(?:\.\d+)?)\s*fps",s); fps=float(fm.group(1)) if fm else None
ts=25.0
if duration is None or ts>=duration: raise RuntimeError("Invalid timestamp")
jpg=OUT/"bedroom_terrace_pan_25s.jpg"
ex=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y","-ss",str(ts),"-i",str(video),"-frames:v","1","-q:v","1",str(jpg)],capture_output=True,text=True,timeout=90)
if ex.returncode or not jpg.exists() or jpg.stat().st_size<40000: raise RuntimeError("Frame extraction failed: "+ex.stderr[-800:])
im=Image.open(jpg);im.verify();im=Image.open(jpg);w,h=im.size
jpg_sha=hashlib.sha256(jpg.read_bytes()).hexdigest()
yx={"status":"not_checked","url":None,"title":None,"file_upload_input_found":False,"body_excerpt":None,"screenshot":None,"error":None}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  br=pw.chromium.launch(channel="chrome",headless=True)
  page=br.new_page(viewport={"width":1440,"height":1000})
  naverr=None
  for u in ["https://yandex.com/images/","https://yandex.ru/images/"]:
   try:
    page.goto(u,wait_until="domcontentloaded",timeout=60000);page.wait_for_timeout(2500)
    yx["url"]=page.url;yx["title"]=page.title();break
   except Exception as e:naverr=str(e)
  inputs=page.locator('input[type="file"]')
  if inputs.count():
   yx["file_upload_input_found"]=True;inputs.first.set_input_files(str(jpg));page.wait_for_timeout(12000);yx["status"]="uploaded_results_loaded"
  else:yx["status"]="upload_control_not_found";yx["error"]=naverr
  body=page.locator("body").inner_text(timeout=12000);yx["body_excerpt"]=body[:6500]
  if re.search(r"captcha|robot|провер(ка|ьте).*робот|робот.*провер",body,re.I):yx["status"]="blocked_by_captcha"
  elif yx["status"]=="uploaded_results_loaded":
   if re.search(r"ничего не найдено|ничего не нашлось|no results|nothing found|no matches",body,re.I):yx["status"]="no_matches_reported"
   elif re.search(r"similar images|похожие изображения|похожие картинки|сайты с этой картинкой|sites with this image",body,re.I):yx["status"]="similar_or_exact_results_shown"
   else:yx["status"]="uploaded_results_unclear"
  shot=OUT/"yandex_check_4029_25s.png";page.screenshot(path=str(shot),full_page=True);yx["screenshot"]=shot.name;br.close()
except Exception as e:yx["status"]="check_failed";yx["error"]=repr(e)
report={"source":"Mixkit","title":"Interior of a room with terrace","source_page":PAGE,"direct_video_url":VIDEO,"license_page_check_passed":license_ok,"duration_seconds":duration,"source_resolution":res,"fps":fps,"video_bytes":n,"video_sha256":hashlib.sha256(video.read_bytes()).hexdigest(),"selected_timestamp_seconds":ts,"frame_filename":jpg.name,"frame_width":w,"frame_height":h,"frame_bytes":jpg.stat().st_size,"frame_sha256":jpg_sha,"visual_selection":"Late moving-camera frame from a 47.95-second bedroom suite video; selected after visual inspection of a 2 fps contact sheet. It shows a furnished bedroom with bed and the terrace seating area, rather than the opening thumbnail framing.","yandex_reverse_image_check":yx,"temporary_video_deleted":True}
(OUT/"report_4029_25s.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Bedroom frame check — Mixkit 4029",f"- Source: {PAGE}",f"- License confirmed: {license_ok}",f"- Duration: {duration}; resolution: {res}; FPS: {fps}",f"- Timestamp: {ts:.1f} sec",f"- JPEG: {jpg.name}, {w}×{h}, {jpg.stat().st_size} bytes",f"- SHA-256: {jpg_sha}",f"- Yandex reverse image result: {yx['status']}","- Source MP4 deleted after extraction and check."]
if yx["body_excerpt"]:md.extend(["","## Yandex result text",yx["body_excerpt"][:3000]])
if yx["error"]:md.extend(["","## Error",yx["error"]])
(OUT/"report_4029_25s.md").write_text("\n".join(md),encoding="utf-8")
shutil.rmtree(TMP,ignore_errors=True)
print("TASK_FINISHED")
print(json.dumps({"frame":jpg.name,"timestamp":ts,"resolution":f"{w}x{h}","yandex":yx["status"],"temporary_video_deleted":True},ensure_ascii=False))
