from pathlib import Path
from io import BytesIO
import base64, hashlib, json, os, sys, subprocess, urllib.request, urllib.parse

try:
    from PIL import Image
except ModuleNotFoundError:
    subprocess.run([sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],
                   check=True,timeout=240,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    from PIL import Image

token=os.environ.get("GITHUB_TOKEN","").strip()
if not token:
    raise RuntimeError("The workflow GitHub token is not available; source contact sheet was not downloaded.")
repo="dbnzzdbnz/stroy-garant1"
branch="sandbox-results/run-47148551245-attempt-1"
path="persistent-results/47148551245/tasks/soft-blind-area-crazyrouter-images-retry/artifacts/soft-blind-area-contact-sheet.png"
url="https://api.github.com/repos/"+repo+"/contents/"+urllib.parse.quote(path,safe="/")+"?ref="+urllib.parse.quote(branch,safe="")
req=urllib.request.Request(url,headers={
 "Authorization":"Bearer "+token,
 "Accept":"application/vnd.github+json",
 "X-GitHub-Api-Version":"2022-11-28",
 "User-Agent":"CloudSandbox-AssetProcessor"
})
with urllib.request.urlopen(req,timeout=60) as response:
    obj=json.loads(response.read(4*1024*1024).decode("utf-8"))
if not isinstance(obj,dict) or obj.get("encoding")!="base64" or not isinstance(obj.get("content"),str):
    raise RuntimeError("GitHub did not return a base64 file payload for the prior generated contact sheet.")
raw=base64.b64decode(obj["content"].replace("\n",""),validate=True)
source_sha=hashlib.sha256(raw).hexdigest()
source=Image.open(BytesIO(raw))
source.load()
actual_format=source.format
if source.size!=(1024,1024):
    raise RuntimeError("Generated Crazyrouter contact sheet has unexpected dimensions: "+str(source.size))
rgb=source.convert("RGB")
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
sheet=artifacts/"soft-blind-area-contact-sheet.png"
rgb.save(sheet,format="PNG",optimize=True)

cells=[
 ("soft-blind-area-gravel-finish",(0,0,512,512),"Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома"),
 ("soft-blind-area-membrane-installation",(512,0,1024,512),"Монтаж водоотводящей мембраны на подготовленное основание вокруг дома"),
 ("soft-blind-area-layer-cutaway",(0,512,512,1024),"Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой"),
 ("soft-blind-area-lawn-finish",(512,512,1024,1024),"Скрытая мягкая отмостка с газонным покрытием вокруг дома")
]
files=[]
for name,box,alt in cells:
    im=rgb.crop(box)
    png=artifacts/(name+".png")
    webp=artifacts/(name+".webp")
    im.save(png,format="PNG",optimize=True)
    im.save(webp,format="WEBP",quality=88,method=6)
    # Re-open both outputs to ensure file signatures and exact dimensions are valid.
    with Image.open(png) as v:
        v.verify()
    with Image.open(webp) as v:
        if v.size!=(512,512) or v.format!="WEBP":
            raise RuntimeError("WEBP output verification failed for "+name)
    files.append({
      "name":name,"alt":alt,"dimensions":[512,512],
      "png_bytes":png.stat().st_size,"webp_bytes":webp.stat().st_size,
      "png_sha256":hashlib.sha256(png.read_bytes()).hexdigest(),
      "webp_sha256":hashlib.sha256(webp.read_bytes()).hexdigest()
    })

report={
 "status":"success","provider":"Crazyrouter","model":"gpt-image-2.5-flare",
 "source_run_id":47148551245,"source_image_sha256":source_sha,
 "source_format":actual_format,"source_dimensions":[1024,1024],
 "normalised_contact_sheet_format":"PNG","normalised_contact_sheet_dimensions":[1024,1024],
 "cells":[[512,512],[512,512],[512,512],[512,512]],
 "files":files,"api_key_value_logged":False,
 "note":"Crazyrouter returned a JPEG payload despite output_format=png; the generated image was decoded and losslessly normalised to PNG before cropping."
}
(artifacts/"crazyrouter-image-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CRAZYROUTER_ASSET_PROCESSING=SUCCESS")
print("SOURCE_FORMAT="+str(actual_format)+"; SIZE=1024x1024")
print("NORMALISED=PNG")
print("CROPS=4")
for x in files: print(x["name"]+"=512x512 WEBP_BYTES="+str(x["webp_bytes"]))
