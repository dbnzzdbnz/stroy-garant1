from pathlib import Path
import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image

api_key = os.environ.get("CRAZYROUTER_API_KEY", "").strip()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
report = {
    "status": "blocked" if not api_key else "running",
    "provider": "Crazyrouter",
    "model": "gpt-image-2.5-flare",
    "endpoint": "https://api.crazyrouter.com/v1/images/generations",
    "size_requested": "1024x1024",
    "image_count": 1,
    "api_key_value_logged": False,
    "files": [],
}
if not api_key:
    report["status"] = "missing_secret"
    report["message"] = "CRAZYROUTER_API_KEY is not available in the task environment. No API request was sent."
    (artifacts / "crazyrouter-image-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CRAZYROUTER_GENERATION=BLOCKED_MISSING_SECRET")
    raise SystemExit(0)

prompt = r"""
Create ONE photorealistic construction-photography CONTACT SHEET in a perfectly square 1:1 canvas.
The sheet is an exact 2 by 2 grid of FOUR equally sized square photographs. Each photograph must fill its own cell edge-to-edge.
There must be NO borders, NO gutters, NO margins, NO frames, NO dividers, NO captions, NO typography, NO letters, NO numbers, NO logos and NO watermarks.
Keep every important object fully inside its own quadrant. Do not let any scene or object cross the central vertical or horizontal split.
All four photographs belong to one coherent premium residential landscaping project, with realistic materials, neutral daylight, natural colours, accurate construction detail and credible architecture. Photorealistic editorial construction photography, not illustration, no exaggerated HDR.

TOP LEFT QUADRANT: finished soft blind area alongside a modern but ordinary private country house. A neat band of decorative gravel or washed crushed stone, crisp but natural edge detail, adjacent healthy lawn and restrained landscaping. Clearly show the finished ground-level result at human eye height.

TOP RIGHT QUADRANT: close realistic construction photograph of a trained worker wearing plain neutral safety clothing and gloves installing a profiled drainage membrane on a prepared compacted sloped base directly beside a house foundation. Show the membrane being carefully positioned and its relationship to the wall; no branding, no visible text.

BOTTOM LEFT QUADRANT: a technically plausible, clean construction cutaway view of a soft blind-area assembly next to a house foundation. Distinct physical layers are visible: prepared sloped soil/base, thin sand levelling layer where appropriate, geotextile separator, profiled drainage or waterproofing membrane, protective drainage aggregate and a gravel top finish. No labels or arrows; depict layers with realistic scale and construction logic, not a diagram with text.

BOTTOM RIGHT QUADRANT: finished hidden soft blind area with a healthy lawn surface running neatly beside a country house. The grass finish meets the facade in a plausible, carefully detailed way, with subtle landscaping and no visible artificial lighting.

The visual boundaries between the four photographs must align exactly at the canvas midlines so the image can be cut into four equal independent square files. Do not include decorative elements across those boundaries.
"""
payload = {
    "model": "gpt-image-2.5-flare",
    "prompt": prompt,
    "size": "1024x1024",
    "n": 1,
    "quality": "high",
    "output_format": "png",
}
body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
request = urllib.request.Request(
    "https://api.crazyrouter.com/v1/images/generations",
    data=body,
    method="POST",
    headers={
        "Authorization": "Bearer " + api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
    },
)
try:
    with urllib.request.urlopen(request, timeout=720) as response:
        response_body = response.read(64 * 1024 * 1024 + 1)
        http_status = int(response.status)
except urllib.error.HTTPError as exc:
    report.update({
        "status": "api_error",
        "http_status": int(exc.code),
        "message": "Crazyrouter rejected the image-generation request. Response body was not logged.",
    })
    (artifacts / "crazyrouter-image-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CRAZYROUTER_GENERATION=API_ERROR")
    print("HTTP_STATUS=" + str(exc.code))
    raise SystemExit(0)
except Exception as exc:
    report.update({
        "status": "request_error",
        "error_type": type(exc).__name__,
        "message": "The Crazyrouter request did not complete. Credential and request details were suppressed.",
    })
    (artifacts / "crazyrouter-image-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CRAZYROUTER_GENERATION=REQUEST_ERROR")
    print("ERROR_TYPE=" + type(exc).__name__)
    raise SystemExit(0)

if len(response_body) > 64 * 1024 * 1024:
    report.update({"status": "invalid_response", "message": "Image API response exceeded the configured safety limit."})
    raise RuntimeError(report["message"])

try:
    result = json.loads(response_body.decode("utf-8"))
except Exception:
    report.update({"status": "invalid_response", "message": "Image API returned a non-JSON response."})
    (artifacts / "crazyrouter-image-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CRAZYROUTER_GENERATION=INVALID_RESPONSE")
    raise SystemExit(0)

items = result.get("data") if isinstance(result, dict) else None
if not isinstance(items, list) or not items or not isinstance(items[0], dict):
    report.update({"status": "invalid_response", "message": "Image API response did not contain a generated image."})
    (artifacts / "crazyrouter-image-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CRAZYROUTER_GENERATION=NO_IMAGE_RETURNED")
    raise SystemExit(0)

item = items[0]
if isinstance(item.get("b64_json"), str) and item["b64_json"]:
    try:
        image_bytes = base64.b64decode(item["b64_json"], validate=True)
    except Exception:
        report.update({"status": "invalid_image", "message": "Image API returned invalid base64 image data."})
        (artifacts / "crazyrouter-image-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("CRAZYROUTER_GENERATION=INVALID_BASE64")
        raise SystemExit(0)
elif isinstance(item.get("url"), str) and item["url"].startswith("https://"):
    try:
        with urllib.request.urlopen(item["url"], timeout=180) as image_response:
            image_bytes = image_response.read(32 * 1024 * 1024 + 1)
    except Exception as exc:
        report.update({
            "status": "download_error",
            "error_type": type(exc).__name__,
            "message": "Generated image URL could not be downloaded; the signed URL was not logged.",
        })
        (artifacts / "crazyrouter-image-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("CRAZYROUTER_GENERATION=DOWNLOAD_ERROR")
        raise SystemExit(0)
else:
    report.update({"status": "invalid_response", "message": "Image result contained neither b64_json nor a valid HTTPS URL."})
    (artifacts / "crazyrouter-image-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CRAZYROUTER_GENERATION=NO_IMAGE_PAYLOAD")
    raise SystemExit(0)

if len(image_bytes) > 32 * 1024 * 1024:
    report.update({"status": "invalid_image", "message": "Downloaded image exceeded 32 MiB."})
    raise RuntimeError(report["message"])

sheet_path = artifacts / "soft-blind-area-contact-sheet.png"
sheet_path.write_bytes(image_bytes)
try:
    with Image.open(sheet_path) as source:
        source.load()
        width, height = source.size
        image_format = source.format
        if image_format != "PNG" or width != 1024 or height != 1024:
            report.update({
                "status": "invalid_dimensions_or_format",
                "actual_format": image_format,
                "actual_dimensions": [width, height],
                "message": "Expected a 1024x1024 PNG contact sheet; crops were not published.",
            })
            (artifacts / "crazyrouter-image-report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print("CRAZYROUTER_GENERATION=INVALID_OUTPUT")
            print("ACTUAL_DIMENSIONS=" + str(width) + "x" + str(height))
            raise SystemExit(0)
        rgb = source.convert("RGB")
        cells = [
            ("soft-blind-area-gravel-finish", (0, 0, 512, 512),
             "Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома"),
            ("soft-blind-area-membrane-installation", (512, 0, 1024, 512),
             "Монтаж водоотводящей мембраны на подготовленное основание вокруг дома"),
            ("soft-blind-area-layer-cutaway", (0, 512, 512, 1024),
             "Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой"),
            ("soft-blind-area-lawn-finish", (512, 512, 1024, 1024),
             "Скрытая мягкая отмостка с газонным покрытием вокруг дома"),
        ]
        for name, bounds, alt in cells:
            crop = rgb.crop(bounds)
            png_path = artifacts / (name + ".png")
            webp_path = artifacts / (name + ".webp")
            crop.save(png_path, format="PNG", optimize=True)
            crop.save(webp_path, format="WEBP", quality=88, method=6)
            report["files"].append({
                "name": name,
                "alt": alt,
                "dimensions": list(crop.size),
                "png_bytes": png_path.stat().st_size,
                "webp_bytes": webp_path.stat().st_size,
                "png_sha256": hashlib.sha256(png_path.read_bytes()).hexdigest(),
                "webp_sha256": hashlib.sha256(webp_path.read_bytes()).hexdigest(),
            })
except SystemExit:
    raise
except Exception as exc:
    report.update({
        "status": "image_processing_error",
        "error_type": type(exc).__name__,
        "message": "The image was returned, but validation or cropping failed.",
    })
    (artifacts / "crazyrouter-image-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CRAZYROUTER_GENERATION=PROCESSING_ERROR")
    print("ERROR_TYPE=" + type(exc).__name__)
    raise SystemExit(0)

report.update({
    "status": "success",
    "actual_dimensions": [1024, 1024],
    "actual_format": "PNG",
    "cell_dimensions": [512, 512],
    "image_count_created": len(report["files"]),
    "sheet_sha256": hashlib.sha256(image_bytes).hexdigest(),
    "sheet_bytes": len(image_bytes),
})
(artifacts / "crazyrouter-image-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("CRAZYROUTER_GENERATION=SUCCESS")
print("SHEET=1024x1024 PNG")
print("CROPS=4")
for item in report["files"]:
    print(item["name"] + "=" + str(item["dimensions"][0]) + "x" + str(item["dimensions"][1]) +
          " WEBP_BYTES=" + str(item["webp_bytes"]))
