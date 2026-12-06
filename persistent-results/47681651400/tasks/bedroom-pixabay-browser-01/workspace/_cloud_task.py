import os,re,json,shutil,subprocess,tempfile,hashlib,time
from pathlib import Path
from urllib.parse import unquote
from urllib.request import Request,urlopen

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="pixabay-browser-scan-"))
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
# Local tools.
try:
 import imageio_ffmpeg; ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","imageio-ffmpeg"],check=True,timeout=300)
 import imageio_ffmpeg; ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
try:
 from PIL import Image,ImageDraw
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,timeout=240)
 from PIL import Image,ImageDraw
try:
 from playwright.sync_api import sync_playwright
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","playwright"],check=True,timeout=240)
 from playwright.sync_api import sync_playwright
# Try yt-dlp as a second extraction path for Pixbay's protected video pages.
try:
 import yt_dlp
except Exception:
 subprocess.run([os.sys.executable,"-m","pip","install","--disable-pip-version-check","yt-dlp"],check=True,timeout=240)
 import yt_dlp

results=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel="chrome",headless=True)
 for i,c in enumerate(candidates,1):
  r={**c,"license_status":"page_metadata_pending","browser_status":None,"download_status":"failed","video_url":None,"bytes":0,"sha256":None,"duration":None,"resolution":None,"fps":None,"sampled_frames":0,"contact_sheet":None,"error":None}
  path=TMP/f"pixabay_{i}.mp4"
  try:
   context=browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",locale="en-US",viewport={"width":1440,"height":1000})
   page=context.new_page()
   requests=[]
   page.on("request",lambda req: requests.append(req.url) if re.search(r"\.(?:mp4|m3u8|webm)(?:\?|$)",req.url,re.I) else None)
   resp=page.goto(c["page"],wait_until="domcontentloaded",timeout=60000)
   r["browser_status"]=resp.status if resp else None
   page.wait_for_timeout(2500)
   title=page.title()
   body=page.locator("body").inner_text(timeout=12000)
   r["page_title"]=title
   r["page_excerpt"]=body[:500]
   r["license_status"]="Pixabay Content License" if re.search(r"Pixabay\s+Content\s+License|Free for use",body,re.I) else "not visibly confirmed"
   urls=page.evaluate("""() => {
     const out=[];
     for (const v of document.querySelectorAll('video')) {
       out.push(v.currentSrc,v.src);
       for (const s of v.querySelectorAll('source')) out.push(s.src);
     }
     for (const a of document.querySelectorAll('a[href]')) if (/\\.(mp4|mov|webm)(\\?|$)/i.test(a.href)) out.push(a.href);
     for (const m of document.querySelectorAll('meta[property="og:video"],meta[name="twitter:player:stream"]')) out.push(m.content);
     for (const e of performance.getEntriesByType('resource')) if (/\\.(mp4|m3u8|webm)(\\?|$)/i.test(e.name)) out.push(e.name);
     return [...new Set(out.filter(Boolean))];
   }""")
   urls.extend([u for u in requests if u not in urls])
   # Trigger the actual player where present; capture video stream requests.
   try:
    vids=page.locator("video")
    if vids.count():
     page.evaluate("""() => { const v=document.querySelector('video'); if(v){v.muted=true; const p=v.play(); if(p&&p.catch)p.catch(()=>{});} }""")
     page.wait_for_timeout(2500)
     extra=page.evaluate("""() => performance.getEntriesByType('resource').map(e=>e.name).filter(x=>/\\.(mp4|m3u8|webm)(\\?|$)/i.test(x))""")
     urls.extend([u for u in extra if u not in urls])
   except Exception as e:r["player_error"]=str(e)[:250]
   r["media_url_candidates"]=len(urls)
   # Attempt download via browser request context first.
   for u in urls[:25]:
    try:
     br=context.request.get(u,headers={"Referer":c["page"]},timeout=90000)
     if br.status!=200: r["last_http_status"]=br.status;continue
     hdr=br.headers
     content=br.body()
     ct=(hdr.get("content-type") or "").lower()
     if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in content[:80]): continue
     if len(content)<40000 or len(content)>180*1024*1024: continue
     path.write_bytes(content);r["video_url"]=u;r["bytes"]=len(content);r["sha256"]=hashlib.sha256(content).hexdigest();r["download_status"]="downloaded";break
    except Exception as e:r["last_browser_download_error"]=str(e)[:300]
   # If direct source is unavailable, try yt-dlp in a short standalone process.
   if not path.exists():
    ytdlp_dir=TMP/f"ytdlp_{i}";ytdlp_dir.mkdir()
    cmd=[os.sys.executable,"-m","yt_dlp","--no-warnings","--no-progress","-f","best[ext=mp4]/best","-o",str(ytdlp_dir/"%(id)s.%(ext)s"),c["page"]]
    try:
     q=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
     outs=list(ytdlp_dir.glob("*"))
     if q.returncode==0 and outs and outs[0].is_file() and 40000<outs[0].stat().st_size<180*1024*1024:
      shutil.copy2(outs[0],path);r["download_status"]="downloaded_via_ytdlp";r["video_url"]=c["page"];r["bytes"]=path.stat().st_size;r["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
     elif q.stderr:r["ytdlp_error"]=q.stderr[-500:]
    except Exception as e:r["ytdlp_error"]=str(e)[:500]
   context.close()
   if not path.exists():
    r["error"]="Browser and yt-dlp could not obtain the MP4; "+str(r.get("last_http_status","no video URL"))
    results.append(r);continue
   probe=subprocess.run([ffmpeg,"-hide_banner","-i",str(path),"-f","null","-"],capture_output=True,text=True,timeout=120)
   z=(probe.stderr or "")+(probe.stdout or "")
   m=re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)",z)
   if m:r["duration"]=int(m.group(1))*3600+int(m.group(2))*60+float(m.group(3))
   m=re.search(r"(\d{3,5})x(\d{3,5})",z)
   if m:r["resolution"]=m.group(0)
   m=re.search(r"(\d+(?:\.\d+)?)\s*fps",z)
   if m:r["fps"]=float(m.group(1))
   fd=TMP/f"frames_{i}";fd.mkdir()
   vf="fps=2,scale=360:-2"
   if r["duration"] and r["duration"]>90:vf="fps=1,scale=360:-2"
   ex=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-i",str(path),"-vf",vf,"-frames:v","180","-q:v","3",str(fd/"f_%03d.jpg")],capture_output=True,text=True,timeout=150)
   frames=sorted(fd.glob("f_*.jpg"));r["sampled_frames"]=len(frames)
   if ex.returncode==0 and frames:
    tw,th,cols=300,190,4;rows=(len(frames)+cols-1)//cols
    sheet=Image.new("RGB",(tw*cols,th*rows),(245,245,245));draw=ImageDraw.Draw(sheet)
    sample_fps=1 if (r["duration"] and r["duration"]>90) else 2
    for k,fp in enumerate(frames):
     im=Image.open(fp).convert("RGB");im.thumbnail((tw-8,th-32));x=k%cols*tw+4;y=k//cols*th+4
     sheet.paste(im,(x,y));draw.text((x,y+th-26),f"{k/sample_fps:.1f}s",fill=(20,20,20))
    name=OUT/f"pixabay_browser_candidate_{i}.jpg";sheet.save(name,quality=87);r["contact_sheet"]=name.name
  except Exception as e:r["error"]=repr(e)
  results.append(r)
 browser.close()
shutil.rmtree(TMP,ignore_errors=True)
report={"candidate_pages":len(candidates),"videos_downloaded":sum(x["download_status"].startswith("downloaded") for x in results),"frames_sampled":sum(x["sampled_frames"] for x in results),"temp_mp4_and_raw_frames_deleted":True,"results":results}
(OUT/"pixabay_browser_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Pixabay browser-based video scan","",f"- Candidate pages: {len(candidates)}",f"- MP4 downloaded: {report['videos_downloaded']}",f"- Frames sampled: {report['frames_sampled']}","- Temporary MP4 and raw frames deleted; only contact sheets and reports kept.",""]
for r in results:
 md.extend([f"## {r['title']}",f"- Page: {r['page']}",f"- Browser status: {r['browser_status']}",f"- License: {r['license_status']}",f"- Download: {r['download_status']}",f"- Media URLs: {r.get('media_url_candidates',0)}",f"- Duration: {r['duration']}; resolution: {r['resolution']}; FPS: {r['fps']}",f"- Frames: {r['sampled_frames']}; contact sheet: {r['contact_sheet']}",f"- Error: {r['error']}",""])
(OUT/"pixabay_browser_report.md").write_text("\n".join(md),encoding="utf-8")
print("TASK_FINISHED")
print(json.dumps({"candidate_pages":len(candidates),"videos_downloaded":report["videos_downloaded"],"frames_sampled":report["frames_sampled"],"temp_deleted":True},ensure_ascii=False))
