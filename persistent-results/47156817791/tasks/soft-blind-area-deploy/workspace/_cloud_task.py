from __future__ import annotations
import os, sys, json, hashlib, base64, io, shutil, subprocess, time
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

ROOT = Path(".")
OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
TARGET = "site-page-router.php"
PAGE_URL = "https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/myagkaya-otmostka-vokrug-doma/"
LIVE_SHA = "dc1fdba7b0f8298a1c9ef0457225d93df58c4bd054594800c39a6a292f9bfceb"
CANDIDATE_SHA = "ca4c0b97d83044f5e78e1da65c76210baf8f0d5771a2722dd41ca2008b6169fc"
ASSETS = [
    ("soft-blind-area-gravel-finish.webp", "assets/soft-blind-area-gravel-finish.webp", "14c30795fd394bc46fbc4572030c12d5d40228fa7974e6dd7e8d815b68885dcf"),
    ("soft-blind-area-membrane-installation.webp", "assets/soft-blind-area-membrane-installation.webp", "ecd332e889c2816c540f53c5cfe777b93c10f1790a76a894a7e59930923acf6d"),
    ("soft-blind-area-layer-cutaway.webp", "assets/soft-blind-area-layer-cutaway.webp", "49f43fd08f302df5c3ccf90d841ffa26c5025d50a0f4640195c173f599fb6d19"),
    ("soft-blind-area-lawn-finish.webp", "assets/soft-blind-area-lawn-finish.webp", "cd5036530d82912975fe34db46011c273c0c8310ab0fc71990894a0804d0376b"),
]
report = {
    "status": "running", "site": "https://stroy-garant1.ru/",
    "repository": "dbnzzdbnz/stroy-garant1", "mode": "targeted_page_publish",
    "database_modified": False, "credentials_emitted": False,
    "target_file": TARGET, "page_url": PAGE_URL, "assets": [],
    "router_backup": None, "router_before_sha256": None, "router_after_sha256": None,
    "browser_qa": {}, "rollback": None
}
api = None
created_assets = []
router_written = False
backup_id = None

def save_report():
    (OUT / "soft-blind-area-deployment-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

try:
    candidate_path = ROOT / "input" / "site-page-router-candidate.php"
    candidate_bytes = candidate_path.read_bytes()
    candidate_sha = hashlib.sha256(candidate_bytes).hexdigest()
    report["candidate_sha256"] = candidate_sha
    report["candidate_bytes"] = len(candidate_bytes)
    if candidate_sha != CANDIDATE_SHA:
        raise RuntimeError("Candidate PHP SHA-256 does not match the reviewed, linted candidate.")
    php = shutil.which("php")
    if not php:
        raise RuntimeError("PHP CLI is unavailable on the runner; refusing production write.")
    lint = subprocess.run([php, "-l", str(candidate_path)], capture_output=True, text=True, timeout=60)
    report["local_php_lint"] = {"exit_code": lint.returncode, "stdout": lint.stdout.strip(), "stderr": lint.stderr.strip()}
    if lint.returncode != 0:
        raise RuntimeError("Candidate PHP failed the runner-side PHP lint check.")

    image_bytes = {}
    for filename, remote_path, expected_sha in ASSETS:
        raw = (ROOT / "input" / filename).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != expected_sha:
            raise RuntimeError("Asset SHA-256 mismatch before upload: " + filename)
        image_bytes[remote_path] = raw

    api = SiteFilesApiClient.from_environment()
    handler_caps = api.handler_capabilities()
    site_ping = api.ping()
    caps = api.capabilities(refresh=True)
    features = caps.get("features", {}) if isinstance(caps, dict) else {}
    report["site_handler"] = {
        "reachable": isinstance(site_ping, dict),
        "handler_version": (handler_caps.get("capabilities", {}).get("handler", {}).get("version")
                            if isinstance(handler_caps, dict) else None),
        "resumable_upload": features.get("resumable_upload") is True,
        "sha256": features.get("sha256") is True
    }
    if features.get("resumable_upload") is not True or features.get("sha256") is not True:
        raise RuntimeError("Site Handler does not advertise required resumable_upload and sha256 capabilities.")

    target_meta = api.hash(TARGET)
    before_sha = target_meta.get("sha256")
    report["router_before_sha256"] = before_sha
    if before_sha not in (LIVE_SHA, CANDIDATE_SHA):
        raise RuntimeError("Live router changed since review; neither the audited original nor the approved candidate is present.")

    # Preflight every destination before the first write.
    asset_states = []
    for filename, remote_path, expected_sha in ASSETS:
        if api.exists(remote_path):
            current = api.hash(remote_path)
            if current.get("sha256") != expected_sha:
                raise RuntimeError("An asset path already exists with different content; no asset or router write was started: " + remote_path)
            asset_states.append({"filename": filename, "path": remote_path, "state": "already_correct", "sha256": expected_sha})
        else:
            asset_states.append({"filename": filename, "path": remote_path, "state": "missing", "sha256": expected_sha})
    report["asset_preflight"] = asset_states

    # Install only the four missing, page-specific images; existing files must match exactly.
    for state in asset_states:
        remote_path = state["path"]
        if state["state"] == "missing":
            result = api.write_bytes(remote_path, image_bytes[remote_path], create_parents=True)
            created_assets.append(remote_path)
            actual = api.hash(remote_path)
            if actual.get("sha256") != state["sha256"] or actual.get("size") != len(image_bytes[remote_path]):
                raise RuntimeError("Remote asset hash/size verification failed: " + remote_path)
            state["write_result"] = {
                "written": True, "bytes": actual.get("size"), "sha256": actual.get("sha256"),
                "handler_status": result.get("status")
            }
        else:
            actual = api.hash(remote_path)
            state["write_result"] = {"written": False, "bytes": actual.get("size"), "sha256": actual.get("sha256")}
        report["assets"].append(state)

    if before_sha == LIVE_SHA:
        upload = api.upload_file(
            TARGET, io.BytesIO(candidate_bytes), overwrite=True,
            expected_target_sha256=LIVE_SHA, create_parents=False, chunk_bytes=1024 * 1024
        )
        backup_id = upload.get("backup")
        report["router_upload"] = {
            "committed": upload.get("committed") is True,
            "bytes": upload.get("bytes"),
            "sha256": upload.get("sha256"),
            "backup_created": bool(backup_id)
        }
        if upload.get("committed") is not True or upload.get("sha256") != CANDIDATE_SHA or not backup_id:
            # Do not retry an uncertain commit; inspect the server's actual state.
            now = api.hash(TARGET)
            if now.get("sha256") == CANDIDATE_SHA:
                router_written = True
                report["router_after_sha256"] = CANDIDATE_SHA
                raise RuntimeError("Router appears installed, but upload/backup confirmation is incomplete; manual verification required.")
            raise RuntimeError("Site Handler did not confirm the PHP replacement and private backup.")
        router_written = True
        report["router_backup"] = backup_id
    else:
        report["router_upload"] = {"committed": False, "already_deployed": True}
    after = api.hash(TARGET)
    report["router_after_sha256"] = after.get("sha256")
    if after.get("sha256") != CANDIDATE_SHA:
        raise RuntimeError("Installed router SHA-256 does not match the reviewed candidate.")

    # Verify the page and all four images in a real browser at desktop and mobile sizes.
    from playwright.sync_api import sync_playwright
    browser_result = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        response = page.goto(PAGE_URL, wait_until="domcontentloaded", timeout=60000)
        browser_result["http_status"] = response.status if response else None
        if not response or response.status != 200:
            browser.close()
            raise RuntimeError("Published service page did not return HTTP 200.")
        page.wait_for_load_state("networkidle", timeout=30000)
        page.locator("main .service-gallery img").first.wait_for(state="attached", timeout=15000)
        imgs = page.locator("main .service-gallery img")
        for idx in range(imgs.count()):
            imgs.nth(idx).scroll_into_view_if_needed()
        page.wait_for_function(
            "Array.from(document.querySelectorAll('main .service-gallery img')).every(i => i.complete && i.naturalWidth > 0)",
            timeout=30000
        )
        desktop = page.evaluate("""() => {
          const meta = n => document.querySelector('meta[name="'+n+'"]')?.content || null;
          return {
            title: document.title,
            description: meta('description'),
            robots: meta('robots'),
            canonical: document.querySelector('link[rel="canonical"]')?.href || null,
            h1: Array.from(document.querySelectorAll('h1')).map(x=>x.innerText.trim()),
            h2: Array.from(document.querySelectorAll('main h2')).map(x=>x.innerText.trim()),
            faq_count: document.querySelectorAll('main details').length,
            gallery: Array.from(document.querySelectorAll('main .service-gallery img')).map(i=>({
              src:i.getAttribute('src'),width:i.naturalWidth,height:i.naturalHeight,
              linked:!!i.closest('a'),alt:i.alt
            })),
            placeholder: document.body.innerText.includes('Страница создана и подготовлена для последующего наполнения'),
            has_cta: document.body.innerText.includes('Запросить расчёт'),
            related_links: Array.from(document.querySelectorAll('main a[href^="/"]')).map(a=>a.getAttribute('href')).filter(Boolean),
            viewport_width: window.innerWidth, document_width: document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "soft-blind-area-desktop.png"), full_page=True)
        canonical_ok = bool(desktop["canonical"]) and desktop["canonical"].rstrip("/") == PAGE_URL.rstrip("/")
        structural_ok = (
            len(desktop["h1"]) == 1 and len(desktop["h2"]) >= 9 and
            desktop["faq_count"] >= 8 and len(desktop["gallery"]) == 4 and
            all(x["width"] == 512 and x["height"] == 512 and not x["linked"] for x in desktop["gallery"]) and
            not desktop["placeholder"] and desktop["has_cta"] and canonical_ok and
            "index" in (desktop["robots"] or "") and "noindex" not in (desktop["robots"] or "").lower()
        )
        if not structural_ok:
            browser.close()
            raise RuntimeError("Published HTML did not pass the page structure, canonical, robots, gallery or CTA checks.")

        asset_http = []
        for state in asset_states:
            url = urljoin(PAGE_URL, "/" + state["path"])
            check = page.request.get(url, timeout=30000)
            asset_http.append({"url": url, "status": check.status, "content_type": check.headers.get("content-type")})
        browser_result["asset_http"] = asset_http
        if any(x["status"] != 200 for x in asset_http):
            browser.close()
            raise RuntimeError("One or more published image assets did not return HTTP 200.")

        link_checks = []
        for href in desktop["related_links"]:
            link_response = page.request.get(urljoin(PAGE_URL, href), timeout=20000)
            link_checks.append({"href": href, "status": link_response.status})
        browser_result["related_link_checks"] = link_checks

        page.set_viewport_size({"width": 390, "height": 844})
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_load_state("networkidle", timeout=30000)
        page.wait_for_timeout(500)
        mobile = page.evaluate("""() => ({
          viewport_width: window.innerWidth,
          document_width: document.documentElement.scrollWidth,
          horizontal_overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
          h1_count: document.querySelectorAll('h1').length,
          gallery_count: document.querySelectorAll('main .service-gallery img').length
        })""")
        browser_result["mobile"] = mobile
        page.screenshot(path=str(OUT / "soft-blind-area-mobile.png"), full_page=True)
        browser.close()
        if mobile["horizontal_overflow"]:
            browser_result["mobile_layout_warning"] = "Horizontal overflow detected; page is published but needs CSS follow-up."

    report["browser_qa"] = browser_result
    report["status"] = "success"
    report["site_files_modified"] = created_assets + ([TARGET] if router_written else [])
    report["router_backup_created"] = bool(backup_id)
    report["database_modified"] = False
    save_report()
    print("SOFT_BLIND_AREA_DEPLOYMENT=SUCCESS")
    print(json.dumps({
        "page_url": PAGE_URL, "router_sha256": report["router_after_sha256"],
        "router_backup_created": bool(backup_id),
        "assets": [{"path":x["path"],"sha256":x["sha256"],"written":x.get("write_result",{}).get("written")} for x in report["assets"]],
        "http_status": browser_result.get("http_status"),
        "h1_count": len(browser_result.get("desktop",{}).get("h1",[])),
        "h2_count": len(browser_result.get("desktop",{}).get("h2",[])),
        "faq_count": browser_result.get("desktop",{}).get("faq_count"),
        "mobile_horizontal_overflow": browser_result.get("mobile",{}).get("horizontal_overflow"),
        "database_modified": False
    }, ensure_ascii=False, indent=2))
except Exception as exc:
    report["status"] = "failed"
    report["error"] = type(exc).__name__ + ": " + str(exc)
    # Only attempt rollback when this task definitely received a backup ID and the router is at our exact candidate hash.
    if router_written and backup_id and api is not None:
        try:
            current = api.hash(TARGET)
            if current.get("sha256") == CANDIDATE_SHA:
                restored = api.backup_restore(backup_id, TARGET, expected_target_sha256=CANDIDATE_SHA)
                restored_hash = api.hash(TARGET)
                report["rollback"] = {
                    "attempted": True, "handler_result": restored,
                    "restored_sha256": restored_hash.get("sha256"),
                    "success": restored_hash.get("sha256") == LIVE_SHA
                }
                if report["rollback"]["success"]:
                    for asset in created_assets:
                        try:
                            api.delete(asset)
                        except Exception:
                            pass
        except Exception as rollback_exc:
            report["rollback"] = {"attempted": True, "success": False, "error": type(rollback_exc).__name__}
    report["site_files_modified"] = created_assets + ([TARGET] if router_written else [])
    report["database_modified"] = False
    save_report()
    print("SOFT_BLIND_AREA_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
