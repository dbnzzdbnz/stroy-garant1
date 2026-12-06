import os, re, json, shutil, subprocess, tempfile, hashlib
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="bedroom-mixkit-round2-"))
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
candidates=[
 {"id":4029,"title":"Interior of a room with terrace","page":"https://mixkit.co/free-stock-video/interior-of-a-room-with-terrace-4029/"},
 {"id":4198,"title":"Pan shot of the interior of a hotel room","page":"https://mixkit.co/free-stock-video/pan-shot-of-the-interior-of-a-hotel-room-4198/"},
 {"id":4196,"title":"Luxury hotel room panning shot","page":"https://mixkit.co/free-stock-video/luxury-hotel-room-panning-shot-4196/"},
 {"id":4046,"title":"White luxury boutique hotel room","page":"https://mixkit.co/free-stock-video/white-luxury-boutique-hotel-room-4046/"},
 {"id":4047,"title":"Boutique hotel room and terrace","page":"https://mixkit.co/free-stock-video/boutique-hotel-room-and-terrace-4047/"}
]
def get(u,ref=None):
 h=dict(H)
 if ref: h["Referer"]=ref
 return urlopen(Request(u,headers=h),timeout=60)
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
results=[]
for i,c in enumerate(candidates,1):
 r={**c,"license_page_check_passed":False,"download_status":"failed","video_url":None,"bytes":0,"sha256":None,"duration":None,"resolution":None,"fps":None,"sampled_frames":0,"contact_sheet":None,"error":None}
 try:
  with get(c["page"]) as p:
   page=p.read().decode("utf-8","replace")
  low=page.lower()
  r["license_page_check_passed"]="mixkit stock video free license" in low and "commercial or personal use" in low
  video=None; errors=[]
  for qual in ["1080","720"]:
   u=f"https://assets.mixkit.co/videos/{c['id']}/{c['id']}-{qual}.mp4"
   try:
    with get(u,c["page"]) as resp:
     ct=(resp.headers.get("Content-Type") or "").lower()
     first=resp.read(256*1024)
     if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in first[:80]):
      raise RuntimeError("Not video response: "+ct)
     target=TMP/f"clip_{i}.mp4"; total=0
     with open(target,"wb") as f:
      f.write(first);total+=len(first)
      while True:
       ch=resp.read(1024*1024)
       if not ch:break
       f.write(ch);total+=len(ch)
       if total>180*1024*1024: raise RuntimeError("Over 180 MiB cap")
    if total<40000: raise RuntimeError("MP4 too small")
    video=target;r["video_url"]=u;r["bytes"]=total;r["sha256"]=hashlib.sha256(target.read_bytes()).hexdigest();r["download_status"]="downloaded"
    break
   except Exception as e: errors.append(qual+": "+str(e))
  if not video:
   r["error"]="; ".join(errors);results.append(r);continue
  probe=subprocess.run([ffmpeg,"-hide_banner","-i",str(video),"-f","null","-"],capture_output=True,text=True,timeout=90)
  z=(probe.stderr or "")+(probe.stdout or "")
  m=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",z)
  if m:r["duration"]=int(m.group(1))*3600+int(m.group(2))*60+float(m.group(3))
  m=re.search(r"(\d{3,5})x(\d{3,5})",z)
  if m:r["resolution"]=m.group(0)
  m=re.search(r"(\d+(?:\.\d+)?)\s*fps",z)
  if m:r["fps"]=float(m.group(1))
  frame_dir=TMP/f"frames_{i}";frame_dir.mkdir()
  ex=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-i",str(video),"-vf","fps=2,scale=360:-2","-q:v","3",str(frame_dir/"f_%03d.jpg")],capture_output=True,text=True,timeout=120)
  frames=sorted(frame_dir.glob("f_*.jpg"))
  r["sampled_frames"]=len(frames)
  if ex.returncode==0 and frames:
   tw,th,cols=300,190,4; rows=(len(frames)+cols-1)//cols
   sheet=Image.new("RGB",(cols*tw,rows*th),(245,245,245));draw=ImageDraw.Draw(sheet)
   for k,fp in enumerate(frames):
    im=Image.open(fp).convert("RGB");im.thumbnail((tw-8,th-32))
    x=k%cols*tw+4;y=k//cols*th+4;sheet.paste(im,(x,y));draw.text((x,y+th-26),f"{k*0.5:.1f}s",fill=(20,20,20))
   cpath=OUT/f"candidate_{i}_contact_sheet.jpg";sheet.save(cpath,quality=87);r["contact_sheet"]=cpath.name
  else:r["error"]="ffmpeg error: "+ex.stderr[-500:]
 except Exception as e:r["error"]=repr(e)
 results.append(r)
shutil.rmtree(TMP,ignore_errors=True)
report={"candidates":len(candidates),"downloaded":sum(x["download_status"]=="downloaded" for x in results),"sampled_frames":sum(x["sampled_frames"] for x in results),"temp_mp4_and_raw_frames_deleted":True,"results":results}
(OUT/"round2_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Round 2 — bedroom room candidate videos","",f"- Candidates: {len(candidates)}",f"- MP4 downloaded: {report['downloaded']}",f"- Frames sampled: {report['sampled_frames']}","- Source MP4 and raw frames deleted; only contact sheets and report kept.",""]
for r in results:
 md.extend([f"## {r['title']}",f"- Page: {r['page']}",f"- Download: {r['download_status']}",f"- Free license page confirmed: {r['license_page_check_passed']}",f"- Duration: {r['duration']}",f"- Resolution: {r['resolution']}",f"- FPS: {r['fps']}",f"- Frames: {r['sampled_frames']}",f"- Contact sheet: {r['contact_sheet']}",f"- Error: {r['error']}",""])
(OUT/"round2_report.md").write_text("\n".join(md),encoding="utf-8")
print("TASK_FINISHED")
print(json.dumps({"candidates":len(candidates),"downloaded":report["downloaded"],"sampled_frames":report["sampled_frames"],"temp_deleted":True},ensure_ascii=False))
