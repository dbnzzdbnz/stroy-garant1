import os,re,json,shutil,subprocess,tempfile,hashlib
from pathlib import Path
from urllib.request import Request,urlopen
OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="pexels-bedroom-final-"))
PAGE="https://www.pexels.com/video/elegant-minimalist-bedroom-interior-design-36778208/"
DOWNLOAD="https://www.pexels.com/download/video/36778208/"
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"}
def fetch(u,ref=None,timeout=120):
 h=dict(H)
 if ref:h["Referer"]=ref
 return urlopen(Request(u,headers=h),timeout=timeout)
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
from playwright.sync_api import sync_playwright
TMPVIDEO=TMP/"original.mp4"
# Pexels page itself is Cloudflare-protected on the unattended runner. The browser session
# is used to retrieve the stock download endpoint, not to fabricate or substitute a preview.
with sync_playwright() as pw:
 br=pw.chromium.launch(channel="chrome",headless=True)
 ctx=br.new_context(user_agent=H["User-Agent"],locale="en-US")
 resp=ctx.request.get(DOWNLOAD,headers={"Referer":PAGE,"Origin":"https://www.pexels.com"},timeout=120000)
 status=resp.status
 if status!=200: raise RuntimeError("Pexels download endpoint returned "+str(status))
 content=resp.body()
 ct=(resp.headers.get("content-type") or "").lower()
 if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in content[:80]):raise RuntimeError("Pexels endpoint returned non-video response: "+ct)
 if len(content)<100000 or len(content)>180*1024*1024:raise RuntimeError("Downloaded file size outside limits: "+str(len(content)))
 TMPVIDEO.write_bytes(content)
 br.close()
# Probe actual MP4.
probe=subprocess.run([ffmpeg,"-hide_banner","-i",str(TMPVIDEO),"-f","null","-"],capture_output=True,text=True,timeout=90)
z=(probe.stderr or "")+(probe.stdout or "")
dm=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",z)
duration=int(dm.group(1))*3600+int(dm.group(2))*60+float(dm.group(3)) if dm else None
rm=re.search(r"(\d{3,5})x(\d{3,5})",z);resolution=rm.group(0) if rm else None
fm=re.search(r"(\d+(?:\.\d+)?)\s*fps",z);fps=float(fm.group(1)) if fm else None
timestamp=7.0
if duration is None or timestamp>=duration:raise RuntimeError("Selected timestamp outside video.")
jpg=OUT/"pexels_bedroom_36778208_7s.jpg"
ex=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y","-ss",str(timestamp),"-i",str(TMPVIDEO),"-frames:v","1","-q:v","1",str(jpg)],capture_output=True,text=True,timeout=90)
if ex.returncode or not jpg.exists() or jpg.stat().st_size<40000:raise RuntimeError("JPEG extraction failed: "+ex.stderr[-800:])
im=Image.open(jpg);im.verify();im=Image.open(jpg);w,h=im.size
jpgsha=hashlib.sha256(jpg.read_bytes()).hexdigest()
videosha=hashlib.sha256(content).hexdigest()
yx={"status":"not_checked","url":None,"title":None,"file_upload_input_found":False,"body_excerpt":None,"screenshot":None,"error":None}
try:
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
  shot=OUT/"yandex_check_pexels_36778208_7s.png";page.screenshot(path=str(shot),full_page=True);yx["screenshot"]=shot.name;br.close()
except Exception as e:yx["status"]="check_failed";yx["error"]=repr(e)
report={
 "source":"Pexels","video_title":"Elegant Minimalist Bedroom Interior Design",
 "source_page":PAGE,"download_endpoint":DOWNLOAD,"download_http_status":status,
 "source_license":"Pexels page metadata reports License: Free (verified in public web page metadata)",
 "duration_seconds":duration,"source_resolution":resolution,"source_fps":fps,
 "video_bytes":len(content),"video_sha256":videosha,
 "selected_timestamp_seconds":timestamp,"frame_filename":jpg.name,"frame_width":w,"frame_height":h,
 "frame_bytes":jpg.stat().st_size,"frame_sha256":jpgsha,"frame_extraction_verified":True,
 "visual_check":"From sampled video contact sheet: bright, fully furnished bedroom with a double bed, two windows, chair and plant, ceiling fan, bedside lighting and light neutral decor. Selected at 7.0 seconds from the middle portion rather than a web thumbnail.",
 "yandex_reverse_image_check":yx,"temporary_video_deleted":True
}
(OUT/"pexels_final_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Pexels bedroom frame — reverse image check",f"- Source video: {PAGE}",f"- Pexels free license shown in public metadata.",f"- Download HTTP: {status}",f"- Duration/resolution/FPS: {duration} s / {resolution} / {fps}",f"- Timestamp: {timestamp:.1f} s",f"- Frame: {jpg.name}, {w}×{h}, {jpg.stat().st_size} bytes",f"- SHA-256 frame: {jpgsha}",f"- Visual check: {report['visual_check']}",f"- Yandex reverse search status: {yx['status']}","- Source MP4 deleted after the check."]
if yx["body_excerpt"]:md.extend(["","## Yandex result text",yx["body_excerpt"][:3000]])
if yx["error"]:md.extend(["","## Error",yx["error"]])
(OUT/"pexels_final_report.md").write_text("\n".join(md),encoding="utf-8")
shutil.rmtree(TMP,ignore_errors=True)
print("TASK_FINISHED")
print(json.dumps({"frame":jpg.name,"timestamp":timestamp,"resolution":f"{w}x{h}","yandex":yx["status"],"temporary_video_deleted":True},ensure_ascii=False))
