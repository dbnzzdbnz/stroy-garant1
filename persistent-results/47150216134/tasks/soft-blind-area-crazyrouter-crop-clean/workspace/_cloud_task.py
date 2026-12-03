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
source_sha=hashlib.sha256(raw).hexdigest()
source=Image.open(BytesIO(raw));source.load(); source_format=source.format
if source.size!=(1024,1024): raise RuntimeError("Contact sheet dimensions are not 1024x1024.")
rgb=source.convert("RGB")
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
rgb.save(out/"soft-blind-area-contact-sheet.png",format="PNG",optimize=True)
cells=[
 ("soft-blind-area-gravel-finish",(0,0,512,512),"Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома"),
 ("soft-blind-area-membrane-installation",(512,0,1024,512),"Монтаж водоотводящей мембраны на подготовленное основание вокруг дома"),
 ("soft-blind-area-layer-cutaway",(0,512,512,1024),"Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой"),
 ("soft-blind-area-lawn-finish",(512,512,1024,1024),"Скрытая мягкая отмостка с газонным покрытием вокруг дома")
]
files=[]
for name,box,alt in cells:
 im=rgb.crop(box)
 png=out/(name+".png");webp=out/(name+".webp")
 im.save(png,format="PNG",optimize=True);im.save(webp,format="WEBP",quality=88,method=6)
 with Image.open(png) as v: v.verify()
 with Image.open(webp) as v:
  if v.format!="WEBP" or v.size!=(512,512): raise RuntimeError("WEBP verification failed: "+name)
 files.append({"name":name,"alt":alt,"dimensions":[512,512],"png_bytes":png.stat().st_size,"webp_bytes":webp.stat().st_size,
  "png_sha256":hashlib.sha256(png.read_bytes()).hexdigest(),"webp_sha256":hashlib.sha256(webp.read_bytes()).hexdigest()})
report={"status":"success","provider":"Crazyrouter","model":"gpt-image-2.5-flare","source_run_id":47148551245,
 "source_format":source_format,"source_dimensions":[1024,1024],"source_sha256":source_sha,
 "normalised_contact_sheet":"PNG 1024x1024","cell_dimensions":[512,512],"files":files,"api_key_value_logged":False}
(out/"crazyrouter-image-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CRAZYROUTER_ASSET_PROCESSING=SUCCESS")
print("SOURCE_FORMAT="+str(source_format)+"; SIZE=1024x1024; CROPS=4")
for x in files: print(x["name"]+"=512x512 WEBP_BYTES="+str(x["webp_bytes"]))
