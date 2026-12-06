from __future__ import annotations
import base64, hashlib, json, os, subprocess, sys, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
caps=api.capabilities(refresh=True)
if not isinstance(ping,dict) or not isinstance(caps,dict):
    raise RuntimeError("Site Handler preflight failed.")
key=os.environ.get("CRAZYROUTER_API_KEY","").strip()
if not key:
    raise RuntimeError("CRAZYROUTER_API_KEY secret is not available in the workflow environment.")
features=caps.get("features",{}) if isinstance(caps,dict) else {}
if not isinstance(features,dict) or features.get("resumable_upload") is not True:
    raise RuntimeError("Site Handler resumable_upload feature is unavailable.")

# Ensure Pillow is available for exact 4x5 slicing.
try:
    from PIL import Image
except ImportError:
    subprocess.run([sys.executable,"-m","pip","install","--disable-pip-version-check","Pillow"],check=True,capture_output=True,text=True)
    from PIL import Image

prompt = """Create ONE photorealistic contact sheet containing exactly 20 distinct, independent photographic images arranged edge-to-edge in a perfectly aligned grid of 4 columns by 5 rows.
Every one of the 20 cells must be an individually framed realistic editorial photograph of a different landscaping, earthworks, engineering or site-improvement object in the Moscow-region / temperate Eastern European climate.
Cell subjects in row-major order:
1) elegant private garden with a fresh green lawn and planting beds;
2) compact excavator grading soil on a suburban plot;
3) clean drainage trench with perforated drainage pipe and gravel;
4) automatic lawn irrigation with subtle sprinkler spray;
5) newly laid rolled turf lawn beside a house;
6) precise paving-stone garden path with border edging;
7) mature tree and shrub planting in a prepared garden bed;
8) neat gravel parking area with edging;
9) retaining wall made of natural stone on a sloped plot;
10) garden steps and terraced landscaping;
11) cleanly cleared plot with removed vegetation;
12) mini-tractor cultivating and levelling soil;
13) modern surface stormwater channel and drainage grates;
14) geodetic survey tripod on a landscaped site;
15) wooden garden fence along a tidy plot;
16) stone patio and outdoor sitting area;
17) lawn edging and planting border detail;
18) foundation-area excavation and careful earthworks;
19) green garden with conifer planting and decorative mulch;
20) completed small suburban plot combining lawn, paving, beds and drainage.
Each cell must show a different wide or medium view of the object, strong natural daylight, plausible materials and realistic workmanship, clean professional photography, neutral premium color grading. No people, no faces, no signs, no logos, no text, no watermarks, no labels, no collage inside individual cells.
The 4x5 grid must have equal-sized cells, straight shared boundaries, no outer margin, no gutters, no captions and no border lines. The contact sheet will be programmatically cut into 20 separate equal-sized images, so keep every subject fully inside its own cell with no content crossing cell boundaries. Square overall contact sheet, 1024x1024 composition."""

payload={
 "model":"gpt-image-2.5-flare",
 "prompt":prompt,
 "size":"1024x1024",
 "n":1
}
body=json.dumps(payload,ensure_ascii=False).encode("utf-8")
req=urllib.request.Request(
 "https://api.crazyrouter.com/v1/images/generations",
 data=body,
 method="POST",
 headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","Accept":"application/json"}
)
try:
    with urllib.request.urlopen(req,timeout=240) as resp:
        response_bytes=resp.read(40*1024*1024)
        response_status=resp.status
except urllib.error.HTTPError as e:
    safe=e.read(2000).decode("utf-8","replace").replace(key,"[REDACTED]")
    raise RuntimeError(f"Crazyrouter image generation HTTP {e.code}: {safe}") from None
except Exception as e:
    raise RuntimeError(f"Crazyrouter image generation request failed: {type(e).__name__}: {str(e).replace(key,'[REDACTED]')[:300]}") from None

try:
    result=json.loads(response_bytes.decode("utf-8-sig"))
except Exception:
    raise RuntimeError("Crazyrouter returned a non-JSON response.") from None
data=result.get("data") if isinstance(result,dict) else None
if not isinstance(data,list) or not data or not isinstance(data[0],dict):
    raise RuntimeError("Crazyrouter response does not contain data[0].")
item=data[0]
if isinstance(item.get("b64_json"),str):
    image_bytes=base64.b64decode(item["b64_json"],validate=True)
elif isinstance(item.get("url"),str):
    image_req=urllib.request.Request(item["url"],headers={"User-Agent":"CloudSandboxImageClient/1.0"})
    with urllib.request.urlopen(image_req,timeout=120) as img_resp:
        image_bytes=img_resp.read(40*1024*1024)
else:
    raise RuntimeError("Crazyrouter data[0] contains neither b64_json nor url.")

art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
sheet_path=art/"illustrative-objects-contact-sheet.png"
sheet_path.write_bytes(image_bytes)
with Image.open(sheet_path) as im:
    im.load()
    width,height=im.size
    if width<800 or height<800:
        raise RuntimeError(f"Generated contact sheet dimensions are too small: {width}x{height}")
    if im.format not in ("PNG","JPEG","WEBP"):
        raise RuntimeError(f"Unexpected image format: {im.format}")
    rgb=im.convert("RGB")
    names=[
      "landscape-garden","earthworks-excavator","drainage-trench","automatic-irrigation","rolled-turf",
      "paving-path","tree-planting","gravel-parking","stone-retaining-wall","garden-terrace",
      "site-clearing","mini-tractor","stormwater-channel","geodetic-survey","garden-fence",
      "stone-patio","lawn-edging","foundation-excavation","conifer-planting","complete-garden"
    ]
    outputs=[]
    for idx,name in enumerate(names):
        row,col=divmod(idx,4)
        left=round(col*width/4); right=round((col+1)*width/4)
        top=round(row*height/5); bottom=round((row+1)*height/5)
        crop=rgb.crop((left,top,right,bottom))
        if min(crop.size)<160:
            raise RuntimeError(f"Crop {idx+1} is too small: {crop.size}")
        local=art/f"uslugi-illustration-{idx+1:02d}-{name}.png"
        crop.save(local,format="PNG",optimize=True)
        outputs.append({"index":idx+1,"name":name,"dimensions":list(crop.size),"local_path":str(local),"bytes":local.stat().st_size,"sha256":hashlib.sha256(local.read_bytes()).hexdigest()})

# Only new filenames are uploaded; no existing site asset is overwritten.
dir_path="assets/illustrative-objects"
try:
    api.mkdir(dir_path,parents=True)
except Exception as e:
    # Continue only when the directory already exists.
    try:
        if api.stat(dir_path).get("type")!="directory": raise
    except Exception:
        raise RuntimeError("Could not create assets/illustrative-objects: "+type(e).__name__) from None

for item in outputs:
    local=Path(item["local_path"])
    site_path=dir_path+"/"+local.name
    if api.exists(site_path):
        raise RuntimeError("Refusing to overwrite an existing illustrative image: "+site_path)
    write=api.upload_file(site_path,local,overwrite=False,create_parents=True)
    check=api.hash(site_path)
    if check.get("sha256")!=item["sha256"]:
        raise RuntimeError("Uploaded image hash verification failed: "+site_path)
    item["site_path"]=site_path
    item["upload_bytes"]=write.get("bytes")
    item["site_sha256"]=check.get("sha256")

report={
 "status":"success",
 "provider":"Crazyrouter",
 "model":"gpt-image-2.5-flare",
 "size":"1024x1024",
 "format":"PNG",
 "contact_sheet":str(sheet_path),
 "contact_sheet_dimensions":[width,height],
 "grid":{"columns":4,"rows":5,"images":20},
 "usage_notice":"AI-generated illustrative visuals, not photographs of actual customer projects and not customer-review evidence.",
 "site_directory":dir_path,
 "images":outputs,
 "site_files_modified":True,
 "database_modified":False,
 "credentials_emitted":False
}
(art/"illustrative-object-image-generation-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CRAZYROUTER_IMAGE_GENERATION=SUCCESS")
print(json.dumps({k:v for k,v in report.items() if k!="images"},ensure_ascii=False,indent=2))
print("UPLOADED_IMAGES",json.dumps([{"site_path":x["site_path"],"bytes":x["bytes"],"sha256":x["site_sha256"]} for x in outputs],ensure_ascii=False))
