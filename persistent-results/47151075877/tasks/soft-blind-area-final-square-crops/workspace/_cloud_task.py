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
if source.size!=(1024,1024): raise RuntimeError("Contact sheet dimensions are not 1024x1024.")
rgb=source.convert("RGB")
# The generator places a narrow white gutter on the centre row and column.
# Remove an 8-pixel central strip, leaving four equal 508x508 square cells.
x1,x2,y1,y2=508,516,508,516
boxes=[
 ("soft-blind-area-gravel-finish",(0,0,x1,y1),"Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома"),
 ("soft-blind-area-membrane-installation",(x2,0,1024,y1),"Монтаж водоотводящей мембраны на подготовленное основание вокруг дома"),
 ("soft-blind-area-layer-cutaway",(0,y2,x1,1024),"Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой"),
 ("soft-blind-area-lawn-finish",(x2,y2,1024,1024),"Скрытая мягкая отмостка с газонным покрытием вокруг дома")
]
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
rgb.save(out/"soft-blind-area-contact-sheet.png",format="PNG",optimize=True)
files=[]
for name,box,alt in boxes:
    cell=rgb.crop(box)
    if cell.size!=(508,508): raise RuntimeError("Source crop is not square: "+name)
    cell=cell.resize((512,512),Image.Resampling.LANCZOS)
    png=out/(name+".png");webp=out/(name+".webp")
    cell.save(png,format="PNG",optimize=True)
    cell.save(webp,format="WEBP",quality=88,method=6)
    with Image.open(png) as v:
        v.load()
        if v.format!="PNG" or v.size!=(512,512): raise RuntimeError("PNG validation failed: "+name)
    with Image.open(webp) as v:
        v.load()
        if v.format!="WEBP" or v.size!=(512,512): raise RuntimeError("WEBP validation failed: "+name)
    files.append({
      "name":name,"alt":alt,"source_crop_box":list(box),"dimensions":[512,512],
      "png_bytes":png.stat().st_size,"webp_bytes":webp.stat().st_size,
      "png_sha256":hashlib.sha256(png.read_bytes()).hexdigest(),
      "webp_sha256":hashlib.sha256(webp.read_bytes()).hexdigest()
    })
report={
 "status":"success","provider":"Crazyrouter","model":"gpt-image-2.5-flare",
 "source_run_id":47148551245,"normalized_sheet_run_id":47150216134,
 "source_dimensions":[1024,1024],"removed_centre_strip":{"x":[x1,x2],"y":[y1,y2]},
 "original_cell_size":[508,508],"output_cell_size":[512,512],
 "files":files,"api_key_value_logged":False
}
(out/"final-image-crops-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("FINAL_IMAGE_CROPS=SUCCESS")
print("CENTRE_STRIP_REMOVED=8px vertical and horizontal")
for x in files: print(x["name"]+"=512x512 WEBP_BYTES="+str(x["webp_bytes"]))
