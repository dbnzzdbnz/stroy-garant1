from pathlib import Path
from io import BytesIO
import json, hashlib, subprocess, sys, os
try:
    from PIL import Image
except ModuleNotFoundError:
    subprocess.run([sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,timeout=240,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    from PIL import Image

raw=Path("input/contact-sheet.bin").read_bytes()
source=Image.open(BytesIO(raw));source.load()
if source.size!=(1024,1024): raise RuntimeError("Contact sheet must be 1024x1024.")
rgb=source.convert("RGB")
w,h=rgb.size
def white_col(x):
    count=0
    for y in range(h):
        r,g,b=rgb.getpixel((x,y))
        if min(r,g,b)>=245: count+=1
    return count/h
def white_row(y):
    count=0
    for x in range(w):
        r,g,b=rgb.getpixel((x,y))
        if min(r,g,b)>=245: count+=1
    return count/w
cols=[x for x in range(496,529) if white_col(x)>=0.97]
rows=[y for y in range(496,529) if white_row(y)>=0.97]
def central_run(values):
    if not values: return None
    groups=[]
    cur=[values[0]]
    for v in values[1:]:
        if v==cur[-1]+1: cur.append(v)
        else: groups.append(cur);cur=[v]
    groups.append(cur)
    groups.sort(key=lambda g:(abs(sum(g)/len(g)-511.5),-len(g)))
    return groups[0]
cx=central_run(cols); ry=central_run(rows)
if cx and (min(cx)<500 or max(cx)>524): cx=None
if ry and (min(ry)<500 or max(ry)>524): ry=None
if cx:
    x1=min(cx); x2=max(cx)+1
else: x1=x2=512
if ry:
    y1=min(ry); y2=max(ry)+1
else: y1=y2=512
if x1>=x2 or y1>=y2 or min(x1,y1)<500 or max(x2,y2)>525:
    raise RuntimeError("Detected divider coordinates are implausible.")
boxes=[
 ("soft-blind-area-gravel-finish",(0,0,x1,y1),"Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома"),
 ("soft-blind-area-membrane-installation",(x2,0,w,y1),"Монтаж водоотводящей мембраны на подготовленное основание вокруг дома"),
 ("soft-blind-area-layer-cutaway",(0,y2,x1,h),"Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой"),
 ("soft-blind-area-lawn-finish",(x2,y2,w,h),"Скрытая мягкая отмостка с газонным покрытием вокруг дома")
]
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
files=[]
for name,box,alt in boxes:
    crop=rgb.crop(box)
    # Remove the white divider, then resize the clean cell to the agreed square dimensions.
    crop=crop.resize((512,512),Image.Resampling.LANCZOS)
    png=out/(name+".png"); webp=out/(name+".webp")
    crop.save(png,format="PNG",optimize=True)
    crop.save(webp,format="WEBP",quality=88,method=6)
    with Image.open(webp) as check:
        check.load()
        if check.format!="WEBP" or check.size!=(512,512): raise RuntimeError("Final WEBP validation failed: "+name)
    files.append({
      "name":name,"alt":alt,"source_crop_box":list(box),"dimensions":[512,512],
      "png_bytes":png.stat().st_size,"webp_bytes":webp.stat().st_size,
      "png_sha256":hashlib.sha256(png.read_bytes()).hexdigest(),
      "webp_sha256":hashlib.sha256(webp.read_bytes()).hexdigest()
    })
report={
 "status":"success","provider":"Crazyrouter","model":"gpt-image-2.5-flare",
 "source_run_id":47148551245,"source_sheet_run":47150216134,
 "source_dimensions":[1024,1024],"detected_vertical_divider":[x1,x2],
 "detected_horizontal_divider":[y1,y2],"divider_removed":bool(cx or ry),
 "files":files,"api_key_value_logged":False
}
(out/"final-image-crops-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("FINAL_IMAGE_CROPS=SUCCESS")
print("VERTICAL_DIVIDER="+str([x1,x2])+" HORIZONTAL_DIVIDER="+str([y1,y2]))
for x in files: print(x["name"]+"=512x512 WEBP_BYTES="+str(x["webp_bytes"]))
