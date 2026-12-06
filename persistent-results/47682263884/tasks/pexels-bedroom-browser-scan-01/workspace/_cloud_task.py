import os,re,json,shutil,subprocess,tempfile,hashlib,time,html
from pathlib import Path
from urllib.parse import unquote
OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); OUT.mkdir(parents=True,exist_ok=True)
TMP=Path(tempfile.mkdtemp(prefix="pexels-bedroom-browser-"))
candidates=[
 {"id":"34955007","title":"Modern Blue Bedroom Interior Design Aesthetic","page":"https://www.pexels.com/video/modern-blue-bedroom-interior-design-aesthetic-34955007/"},
 {"id":"36778208","title":"Elegant Minimalist Bedroom Interior Design","page":"https://www.pexels.com/video/elegant-minimalist-bedroom-interior-design-36778208/"},
 {"id":"35364127","title":"Cozy Modern Bedroom Interior with Soft Lighting","page":"https://www.pexels.com/video/cozy-modern-bedroom-interior-with-soft-lighting-35364127/"},
 {"id":"40807492","title":"Modern Minimalist Luxury Bedroom Interior Design","page":"https://www.pexels.com/video/modern-minimalist-luxury-bedroom-interior-design-40807492/"},
 {"id":"36030656","title":"Modern Stylish Bedroom Interior Design","page":"https://www.pexels.com/video/modern-stylish-bedroom-interior-design-36030656/"}
]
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
from playwright.sync_api import sync_playwright
results=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel="chrome",headless=True)
 for i,c in enumerate(candidates,1):
  r={**c,"page_http_status":None,"license_visible":False,"download_status":"failed","video_url":None,"bytes":0,"sha256":None,"duration":None,"resolution":None,"fps":None,"frames_sampled":0,"contact_sheet":None,"error":None}
  path=TMP/f"pexels_{i}.mp4"
  try:
   context=browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",locale="en-US",viewport={"width":1440,"height":1000},accept_downloads=True)
   page=context.new_page()
   seen=[]
   page.on("request",lambda req: seen.append(req.url) if re.search(r"\.mp4(?:\?|$)|videos\.pexels\.com/video-files",req.url,re.I) else None)
   resp=page.goto(c["page"],wait_until="domcontentloaded",timeout=60000)
   r["page_http_status"]=resp.status if resp else None
   page.wait_for_timeout(3500)
   title=page.title()
   body=page.locator("body").inner_text(timeout=12000)
   r["page_title"]=title
   r["license_visible"]=bool(re.search(r"License\s+Free|Free\s+download",body,re.I))
   # Parse actual player URLs from DOM, sources, preload tags, and loaded performance entries.
   urls=page.evaluate("""() => {
     const out=[];
     for (const v of document.querySelectorAll('video')) {
       out.push(v.currentSrc,v.src);
       for (const s of v.querySelectorAll('source')) out.push(s.src);
     }
     for (const e of document.querySelectorAll('source[src],video[src],link[rel=preload][as=video]')) out.push(e.src || e.href);
     for (const e of performance.getEntriesByType('resource')) if (/videos\\.pexels\\.com|\\.mp4(\\?|$)/i.test(e.name)) out.push(e.name);
     const h=document.documentElement.innerHTML;
     for (const m of h.matchAll(/https?:\\\\?\\/\\\\?\\/videos\\.pexels\\.com[^\\\"'\\s<>]+/g)) out.push(m[0].replaceAll('\\\\/','/').replaceAll('\\\\u0026','&'));
     return [...new Set(out.filter(Boolean))];
   }""")
   for u in seen:
    if u not in urls:urls.append(u)
   # Attempt to activate the video player, which may lazy-load actual content.
   try:
    if page.locator("video").count():
     page.evaluate("""() => {let v=document.querySelector('video'); if(v){v.muted=true;let p=v.play();if(p&&p.catch)p.catch(()=>{});}}""")
     page.wait_for_timeout(2500)
     extra=page.evaluate("""() => performance.getEntriesByType('resource').map(e=>e.name).filter(x=>/videos\\.pexels\\.com|\\.mp4(\\?|$)/i.test(x))""")
     for u in extra:
      if u not in urls:urls.append(u)
   except Exception as e:r["player_error"]=str(e)[:250]
   # Pexels' standard download endpoint may return a chosen MP4 even if player source is hidden.
   urls.append("https://www.pexels.com/download/video/"+c["id"]+"/")
   # Try downloads with browser context credentials/cookies.
   errors=[]
   for u in dict.fromkeys(urls):
    try:
     br=context.request.get(u,headers={"Referer":c["page"],"Origin":"https://www.pexels.com"},timeout=120000)
     if br.status!=200:
      errors.append(str(br.status)+" "+u[:150]);continue
     hdr=br.headers
     content=br.body()
     ct=(hdr.get("content-type") or "").lower()
     if not ("video/" in ct or "octet-stream" in ct or b"ftyp" in content[:80]):
      errors.append("not a video "+ct+" "+u[:100]);continue
     if len(content)<40000 or len(content)>180*1024*1024:
      errors.append("size out of range "+str(len(content)));continue
     path.write_bytes(content)
     r["video_url"]=u;r["bytes"]=len(content);r["sha256"]=hashlib.sha256(content).hexdigest();r["download_status"]="downloaded"
     break
    except Exception as e:errors.append(str(e)[:200])
   r["video_url_candidates"]=len(urls)
   if not path.exists():
    r["error"]="; ".join(errors[-5:]) or "No video file URL exposed by page/player"
    context.close();results.append(r);continue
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
   ex=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-i",str(path),"-vf",vf,"-frames:v","180","-q:v","3",str(fd/"f_%03d.jpg")],capture_output=True,text=True,timeout=180)
   frames=sorted(fd.glob("f_*.jpg"));r["frames_sampled"]=len(frames)
   if ex.returncode==0 and frames:
    tw,th,cols=300,190,4;rows=(len(frames)+cols-1)//cols
    sheet=Image.new("RGB",(tw*cols,th*rows),(245,245,245));draw=ImageDraw.Draw(sheet)
    step=1 if (r["duration"] and r["duration"]>90) else 0.5
    for k,fp in enumerate(frames):
     im=Image.open(fp).convert("RGB");im.thumbnail((tw-8,th-32));x=k%cols*tw+4;y=k//cols*th+4
     sheet.paste(im,(x,y));draw.text((x,y+th-26),f"{k*step:.1f}s",fill=(20,20,20))
    name=OUT/f"pexels_candidate_{i}_contact_sheet.jpg";sheet.save(name,quality=87);r["contact_sheet"]=name.name
   context.close()
  except Exception as e:r["error"]=repr(e)
  results.append(r)
 browser.close()
shutil.rmtree(TMP,ignore_errors=True)
report={"candidate_pages":len(candidates),"videos_downloaded":sum(x["download_status"]=="downloaded" for x in results),"frames_sampled":sum(x["frames_sampled"] for x in results),"temporary_mp4_and_raw_frames_deleted":True,"results":results}
(OUT/"pexels_browser_scan.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
md=["# Pexels browser-mode scan","",f"- Candidate pages: {len(candidates)}",f"- Videos downloaded: {report['videos_downloaded']}",f"- Frames sampled: {report['frames_sampled']}","- Source MP4 and raw sample frames deleted after the scan; only contact sheets and report remain.",""]
for r in results:
 md.extend([f"## {r['title']}",f"- Page: {r['page']}",f"- Status: {r['page_http_status']}; license visible: {r['license_visible']}",f"- Download: {r['download_status']}",f"- URL candidates: {r.get('video_url_candidates',0)}",f"- Properties: {r['duration']} sec; {r['resolution']}; {r['fps']} fps",f"- Frames: {r['frames_sampled']}; contact sheet: {r['contact_sheet']}",f"- Error: {r['error']}",""])
(OUT/"pexels_browser_scan.md").write_text("\n".join(md),encoding="utf-8")
print("TASK_FINISHED")
print(json.dumps({"candidate_pages":len(candidates),"videos_downloaded":report["videos_downloaded"],"frames_sampled":report["frames_sampled"],"temporary_deleted":True},ensure_ascii=False))
