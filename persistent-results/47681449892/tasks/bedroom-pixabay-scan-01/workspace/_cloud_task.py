import os,re,json,shutil,subprocess,tempfile,hashlib,html
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import URLError,HTTPError
from urllib.parse import unquote

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="pixabay-bedroom-scan-"))
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
candidates=[
 {"slug":"315091","title":"Bedroom, furniture, interior","page":"https://pixabay.com/videos/bedroom-furniture-interior-home-315091/"},
 {"slug":"127112","title":"Bedroom, furniture, house interior","page":"https://pixabay.com/videos/bedroom-furniture-house-interior-127112/"},
 {"slug":"291048","title":"Bedroom, sleep, furniture","page":"https://pixabay.com/videos/bedroom-sleep-furniture-291048/"},
 {"slug":"290943","title":"Cozy bedroom, modern bedroom, fireplace","page":"https://pixabay.com/videos/cozy-bedroom-modern-bedroom-290943/"},
 {"slug":"140274","title":"Room, bed, fireplace","page":"https://pixabay.com/videos/room-bed-fireplace-cozy-rain-140274/"},
 {"slug":"228180","title":"Bed, room, window, rain","page":"https://pixabay.com/videos/bed-room-window-rain-book-reading-228180/"},
 {"slug":"172144","title":"Room, bedroom, bed, storm","page":"https://pixabay.com/videos/room-bedroom-bed-rain-wind-storm-172144/"},
 {"slug":"153296","title":"House, room, furniture, interior","page":"https://pixabay.com/videos/house-room-furniture-interior-153296/"}
]
def openurl(u,ref=None,timeout=60):
 h=dict(H)
 if ref:h["Referer"]=ref
 return urlopen(Request(u,headers=h),timeout=timeout)
try:
 import imageio_ffmpeg
 ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","imageio-ffmpeg"],check=True,timeout=300)
 import imageio_ffmpeg
 ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
try:
 from PIL import Image,ImageDraw
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,timeout=240)
 from PIL import Image,ImageDraw
# Chromium is installed by the Cloud Sandbox workflow; use it to inspect actual player sources.
try:
 from playwright.sync_api import sync_playwright
except Exception:
 sync_playwright=None

results=[]
for i,c in enumerate(candidates,1):
 r={**c,"license_page_check_passed":False,"download_status":"failed","video_url":None,"bytes":0,"sha256":None,"duration":None,"resolution":None,"fps":None,"sampled_frames":0,"contact_sheet":None,"media_url_candidates":0,"error":None}
 try:
  with openurl(c["page"],timeout=60) as p: pagehtml=p.read().decode("utf-8","replace")
  low=pagehtml.lower()
  r["license_page_check_passed"]=("pixabay content license" in low and ("free download" in low or "free for use" in low)) or "pixabay content license" in low
  pagehtml=html.unescape(pagehtml).replace("\\/","/").replace("\\u0026","&")
  urls=[]
  patterns=[
   r'https?://cdn\.pixabay\.com/video/[^"\'\s<>]+?\.mp4(?:\?[^"\'\s<>]*)?',
   r'https?://[^"\'\s<>]+?\.mp4(?:\?[^"\'\s<>]*)?',
   r'"(?:url|src|contentUrl|videoUrl)"\s*:\s*"(https?[^"]+)"'
  ]
  for pat in patterns:
   for raw in re.findall(pat,pagehtml,flags=re.I):
    u=unquote(raw).replace("\\u0026","&").rstrip("),;\\")
    if ".mp4" in u.lower() and u not in urls:urls.append(u)
  # Browser player source and performance resource URLs.
  if sync_playwright:
   try:
    with sync_playwright() as pw:
     browser=pw.chromium.launch(channel="chrome",headless=True)
     page=browser.new_page()
     page.goto(c["page"],wait_until="domcontentloaded",timeout=45000)
     page.wait_for_timeout(2500)
     found=page.evaluate("""() => {
       const a = Array.from(document.querySelectorAll('video')).flatMap(v => [v.currentSrc,v.src,...Array.from(v.querySelectorAll('source')).map(s=>s.src)]).filter(Boolean);
       const b = performance.getEntriesByType('resource').map(x=>x.name).filter(x=>/\\.mp4(\\?|$)/i.test(x));
       return [...new Set([...a,...b])];
     }""")
     for u in found:
      u=unquote(u)
      if u not in urls:urls.append(u)
     browser.close()
   except Exception as e:r["browser_probe_error"]=str(e)[:350]
  r["media_url_candidates"]=len(urls)
  saved=None;errors=[]
  for u in urls[:25]:
   try:
    with openurl(u,ref=c["page"],timeout=90) as resp:
     ct=(resp.headers.get("Content-Type") or "").lower()
     first=resp.read(256*1024)
     if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in first[:80]):
      errors.append("Not video response "+ct);continue
     target=TMP/f"video_{i}.mp4";n=0
     with open(target,"wb") as f:
      f.write(first);n+=len(first)
      while True:
       ch=resp.read(1024*1024)
       if not ch:break
       f.write(ch);n+=len(ch)
       if n>180*1024*1024:raise RuntimeError("exceeded 180 MiB cap")
    if n<40000:target.unlink(missing_ok=True);raise RuntimeError("MP4 too small")
    saved=target;r["video_url"]=u;r["bytes"]=n;r["sha256"]=hashlib.sha256(target.read_bytes()).hexdigest();r["download_status"]="downloaded";break
   except Exception as e:errors.append(str(e)[:250])
  if not saved:
   r["error"]="; ".join(errors[-4:]) or "No MP4 URL could be read from page/player"
   results.append(r);continue
  probe=subprocess.run([ffmpeg,"-hide_banner","-i",str(saved),"-f","null","-"],capture_output=True,text=True,timeout=120)
  z=(probe.stderr or "")+(probe.stdout or "")
  m=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",z)
  if m:r["duration"]=int(m.group(1))*3600+int(m.group(2))*60+float(m.group(3))
  m=re.search(r"(\d{3,5})x(\d{3,5})",z)
  if m:r["resolution"]=m.group(0)
  m=re.search(r"(\d+(?:\.\d+)?)\s*fps",z)
  if m:r["fps"]=float(m.group(1))
  frame_dir=TMP/f"frames_{i}";frame_dir.mkdir()
  # Sample max 2 fps; cap 180 frames.
  vf="fps=2,scale=360:-2"
  if r["duration"] and r["duration"]>90:vf="fps=1,scale=360:-2"
  ex=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-i",str(saved),"-vf",vf,"-frames:v","180","-q:v","3",str(frame_dir/"f_%03d.jpg")],capture_output=True,text=True,timeout=180)
  frames=sorted(frame_dir.glob("f_*.jpg"));r["sampled_frames"]=len(frames)
  if ex.returncode==0 and frames:
   tw,th,cols=300,190,4;rows=(len(frames)+cols-1)//cols
   sheet=Image.new("RGB",(cols*tw,rows*th),(245,245,245));draw=ImageDraw.Draw(sheet)
   fps_sample=1 if (r["duration"] and r["duration"]>90) else 2
   for k,fp in enumerate(frames):
    im=Image.open(fp).convert("RGB");im.thumbnail((tw-8,th-32))
    x=k%cols*tw+4;y=k//cols*th+4;sheet.paste(im,(x,y));draw.text((x,y+th-26),f"{k/fps_sample:.1f}s",fill=(20,20,20))
   name=OUT/f"pixabay_candidate_{i}_contact_sheet.jpg";sheet.save(name,quality=87);r["contact_sheet"]=name.name
  else:r["error"]="FFmpeg frame extraction error: "+ex.stderr[-400:]
  results.append(r)
 except Exception as e:
  r["error"]=repr(e);results.append(r)
shutil.rmtree(TMP,ignore_errors=True)
report={"candidates":len(candidates),"videos_downloaded":sum(x["download_status"]=="downloaded" for x in results),"frames_sampled":sum(x["sampled_frames"] for x in results),"temp_mp4_and_raw_frames_deleted":True,"results":results}
(OUT/"pixabay_round_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Pixabay bedroom scan","",f"- Candidate pages: {len(candidates)}",f"- MP4 downloaded: {report['videos_downloaded']}",f"- Frames sampled: {report['frames_sampled']}","- Temporary MP4 and individual raw frames deleted; only contact sheets and reports retained.",""]
for r in results:
 md.extend([f"## {r['title']}",f"- Source: {r['page']}",f"- License page check: {r['license_page_check_passed']}",f"- Download: {r['download_status']}",f"- Video URL candidates: {r['media_url_candidates']}",f"- Resolution: {r['resolution']}; duration: {r['duration']}; FPS: {r['fps']}",f"- Samples: {r['sampled_frames']}; contact sheet: {r['contact_sheet']}",f"- Error: {r['error']}",""])
(OUT/"pixabay_round_report.md").write_text("\n".join(md),encoding="utf-8")
print("TASK_FINISHED")
print(json.dumps({"candidate_pages":len(candidates),"videos_downloaded":report["videos_downloaded"],"frames_sampled":report["frames_sampled"],"temp_deleted":True},ensure_ascii=False))
