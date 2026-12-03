from __future__ import annotations
import os, sys, json, hashlib, io, shutil, subprocess, time
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteUploadInterruptedError
from playwright.sync_api import sync_playwright
try:
    from PIL import Image
except ModuleNotFoundError:
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "Pillow"],
                   check=True, timeout=240, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    from PIL import Image

OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
ROOT = Path(".")
BASE_URL = "https://stroy-garant1.ru"
PAGE_URL = BASE_URL + "/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazhnye-raboty-zimoy/"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "ca4c0b97d83044f5e78e1da65c76210baf8f0d5771a2722dd41ca2008b6169fc"
PENDING_UPLOAD_ID = "759c6d4e053b5d41fda663e08b26aae9"
ASSETS = [
    ("winter-demolition-site-overview.webp", "assets/winter-demolition-site-overview.webp"),
    ("winter-demolition-cleared-access.webp", "assets/winter-demolition-cleared-access.webp"),
    ("winter-demolition-disassembly.webp", "assets/winter-demolition-disassembly.webp"),
    ("winter-demolition-debris-removal.webp", "assets/winter-demolition-debris-removal.webp"),
]
report = {
    "status": "running", "site": BASE_URL, "repository": "dbnzzdbnz/stroy-garant1",
    "mode": "targeted_page_publish", "page_url": PAGE_URL,
    "database_modified": False, "credentials_emitted": False,
    "robots_policy": "preserved_noindex_follow", "sitemap_modified": False,
    "previous_upload_id": PENDING_UPLOAD_ID, "images": [],
    "router_backup": None, "rollback": None, "browser_qa": {}
}
api = None
router_written = False
backup_id = None
candidate_sha = None
created_assets = []

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save():
    (OUT / "winter-demolition-deployment-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

def retry(label, fn, attempts=4, pause=2):
    last = None
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:
            last = exc
            report.setdefault("retries", []).append({
                "operation": label, "attempt": attempt, "error_type": type(exc).__name__
            })
            if attempt < attempts:
                time.sleep(min(pause * attempt, 8))
    raise RuntimeError(label + " failed after bounded retries: " + type(last).__name__) from last

try:
    candidate = (ROOT / "input/site-page-router-candidate.php").read_bytes()
    candidate_sha = sha(candidate)
    report["candidate_sha256"] = candidate_sha
    report["candidate_bytes"] = len(candidate)
    candidate_text = candidate.decode("utf-8-sig")
    required = [
        "demontazhnye-raboty-zimoy", "Демонтажные работы зимой",
        "$main = <<<'SGWINTER'", "winter-demolition-site-overview.webp",
        "noindex,follow", "Связанные услуги", "Запросить расчёт"
    ]
    missing = [marker for marker in required if marker not in candidate_text]
    if missing:
        raise RuntimeError("The reviewed candidate is missing required content markers.")
    if candidate_text.count("demontazhnye-raboty-zimoy") != 1:
        raise RuntimeError("The target winter-demolition route is not unique in the candidate.")
    if "Землечист" in candidate_text:
        raise RuntimeError("Old company branding is present in the candidate.")
    candidate_path = OUT / "site-page-router-winter-demolition-candidate.php"
    candidate_path.write_bytes(candidate)
    php = shutil.which("php")
    if not php:
        raise RuntimeError("PHP CLI is not available; refusing the production write.")
    lint = subprocess.run([php, "-l", str(candidate_path)], capture_output=True, text=True, timeout=90)
    report["php_lint"] = {
        "exit_code": lint.returncode, "stdout": lint.stdout.strip(), "stderr": lint.stderr.strip()
    }
    if lint.returncode != 0:
        raise RuntimeError("Candidate PHP failed the runner-side syntax check.")

    image_bytes = {}
    for filename, remote in ASSETS:
        raw = (ROOT / "input" / filename).read_bytes()
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            if im.format != "WEBP" or im.size != (512, 512):
                raise RuntimeError("Invalid image format or dimensions: " + filename)
        image_bytes[remote] = raw
        report["images"].append({
            "filename": filename, "path": remote, "bytes": len(raw),
            "sha256": sha(raw), "dimensions": [512, 512]
        })

    api = SiteFilesApiClient.from_environment()
    ping = retry("Site Handler ping", api.ping)
    caps = retry("Site Handler capabilities", lambda: api.capabilities(refresh=True))
    features = caps.get("features", {}) if isinstance(caps, dict) else {}
    if features.get("resumable_upload") is not True or features.get("sha256") is not True:
        raise RuntimeError("Site Handler does not advertise resumable upload and SHA-256.")
    report["site_handler"] = {
        "reachable": isinstance(ping, dict), "resumable_upload": True, "sha256": True,
        "handler_version": caps.get("handler_version")
    }

    live = retry("live router hash", lambda: api.hash(TARGET))
    live_sha = live.get("sha256")
    report["router_before_sha256"] = live_sha
    if live_sha not in (BASE_ROUTER_SHA, candidate_sha):
        raise RuntimeError("Live PHP router differs from both the audited base and reviewed candidate; refusing overwrite.")

    registry_raw = retry("service registry read", lambda: api.read_bytes("service-pages.json"))
    registry = json.loads(registry_raw.decode("utf-8-sig"))
    found = None
    for category in registry.get("categories", []):
        for group in category.get("groups", []):
            for service in group.get("services", []):
                if service.get("slug") == "demontazhnye-raboty-zimoy":
                    found = service
                    break
    if not isinstance(found, dict) or found.get("url") != "/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazhnye-raboty-zimoy/":
        raise RuntimeError("Live service registry does not confirm the expected page URL.")
    report["service_registry_title"] = found.get("title")

    asset_states = []
    for filename, remote in ASSETS:
        expected = sha(image_bytes[remote])
        exists = retry("asset existence " + remote, lambda remote=remote: api.exists(remote))
        if exists:
            meta = retry("asset hash " + remote, lambda remote=remote: api.hash(remote))
            if meta.get("sha256") != expected or meta.get("size") != len(image_bytes[remote]):
                raise RuntimeError("An existing image path contains different content: " + remote)
            state = "already_correct"
        else:
            state = "missing"
        asset_states.append({"filename": filename, "path": remote, "state": state, "sha256": expected})
    report["asset_preflight"] = asset_states

    for state in asset_states:
        remote = state["path"]
        if state["state"] == "missing":
            try:
                written = api.write_bytes(remote, image_bytes[remote], create_parents=True)
                created_assets.append(remote)
            except Exception:
                # A lost response is reconciled by reading the actual destination before retrying.
                exists_now = retry("reconcile asset write " + remote, lambda: api.exists(remote))
                if not exists_now:
                    raise
                written = {"response_lost": True}
            meta = retry("verify asset " + remote, lambda: api.hash(remote))
            if meta.get("sha256") != state["sha256"] or meta.get("size") != len(image_bytes[remote]):
                raise RuntimeError("Image write did not produce the expected SHA-256: " + remote)
            state["write_result"] = {
                "written": True, "bytes": meta.get("size"), "sha256": meta.get("sha256"),
                "response_lost": written.get("response_lost", False)
            }
        else:
            meta = retry("reverify existing asset " + remote, lambda: api.hash(remote))
            state["write_result"] = {"written": False, "bytes": meta.get("size"), "sha256": meta.get("sha256")}
        state["verified"] = True

    if live_sha == candidate_sha:
        router_written = True
        report["router_upload"] = {"committed": True, "already_installed": True, "sha256": candidate_sha}
    else:
        status = None
        try:
            status = retry("inspect interrupted upload", lambda: api.upload_status(PENDING_UPLOAD_ID), attempts=3)
            report["previous_upload_status"] = {
                "received_bytes": status.get("received_bytes"),
                "total_bytes": status.get("total_bytes"),
                "sha256": status.get("sha256"),
                "complete": status.get("complete")
            }
        except Exception as exc:
            message = str(exc).lower()
            if "404" in message or "not found" in message or "not_found" in message:
                report["previous_upload_status"] = {"not_found": True}
            else:
                raise RuntimeError("Could not safely inspect the interrupted upload session.") from exc

        upload = None
        matching = bool(status and status.get("sha256") == candidate_sha and status.get("total_bytes") == len(candidate))
        if status and not matching:
            retry("abort mismatched prior upload", lambda: api.abort_upload(PENDING_UPLOAD_ID), attempts=3)
            report["previous_upload_aborted"] = True

        if matching:
            for attempt in range(1, 5):
                try:
                    upload = api.resume_upload(PENDING_UPLOAD_ID, io.BytesIO(candidate), chunk_bytes=1024 * 1024)
                    report["resumed_upload_id"] = PENDING_UPLOAD_ID
                    break
                except SiteUploadInterruptedError as exc:
                    report["resume_attempt_errors"] = report.get("resume_attempt_errors", []) + [
                        {"attempt": attempt, "received_bytes": exc.received_bytes, "error_type": type(exc).__name__}
                    ]
                    current = retry("check router after interrupted resume", lambda: api.hash(TARGET), attempts=3)
                    if current.get("sha256") == candidate_sha:
                        router_written = True
                        report["router_upload"] = {
                            "committed": True, "commit_response_lost": True, "sha256": candidate_sha
                        }
                        break
                    if attempt < 4:
                        time.sleep(min(attempt * 3, 8))
                except Exception:
                    current = retry("check router after resume error", lambda: api.hash(TARGET), attempts=3)
                    if current.get("sha256") == candidate_sha:
                        router_written = True
                        report["router_upload"] = {
                            "committed": True, "commit_response_lost": True, "sha256": candidate_sha
                        }
                        break
                    raise
            if not router_written and upload is None:
                raise RuntimeError("The existing interrupted PHP upload could not be resumed; no parallel upload was started.")

        if not matching:
            for attempt in range(1, 3):
                try:
                    upload = api.upload_file(
                        TARGET, io.BytesIO(candidate), overwrite=True,
                        expected_target_sha256=BASE_ROUTER_SHA, create_parents=False,
                        chunk_bytes=1024 * 1024
                    )
                    break
                except SiteUploadInterruptedError as exc:
                    report["fresh_upload_id"] = exc.upload_id
                    try:
                        upload = api.resume_upload(exc.upload_id, io.BytesIO(candidate), chunk_bytes=1024 * 1024)
                        break
                    except SiteUploadInterruptedError:
                        current = retry("check router after fresh upload interruption", lambda: api.hash(TARGET), attempts=3)
                        if current.get("sha256") == candidate_sha:
                            router_written = True
                            report["router_upload"] = {
                                "committed": True, "commit_response_lost": True, "sha256": candidate_sha
                            }
                            break
                        if attempt == 2:
                            raise
                except Exception:
                    current = retry("check router after fresh upload error", lambda: api.hash(TARGET), attempts=3)
                    if current.get("sha256") == candidate_sha:
                        router_written = True
                        report["router_upload"] = {
                            "committed": True, "commit_response_lost": True, "sha256": candidate_sha
                        }
                        break
                    raise

        if upload is not None:
            backup_id = upload.get("backup")
            router_written = upload.get("committed") is True and upload.get("sha256") == candidate_sha
            report["router_upload"] = {
                "committed": router_written, "bytes": upload.get("bytes"),
                "sha256": upload.get("sha256"), "backup_created": bool(backup_id)
            }
            if not router_written:
                current = retry("verify router after ambiguous upload result", lambda: api.hash(TARGET), attempts=3)
                if current.get("sha256") == candidate_sha:
                    router_written = True
                else:
                    raise RuntimeError("Site Handler did not confirm the router commit.")
            if not backup_id:
                raise RuntimeError("Router content appears committed, but automatic backup ID was not returned.")
            report["router_backup"] = backup_id

    installed = retry("verify installed router SHA", lambda: api.hash(TARGET))
    report["router_after_sha256"] = installed.get("sha256")
    if installed.get("sha256") != candidate_sha:
        raise RuntimeError("Installed router SHA-256 differs from the reviewed candidate.")

    browser_result = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        response = page.goto(PAGE_URL, wait_until="domcontentloaded", timeout=60000)
        browser_result["http_status"] = response.status if response else None
        if not response or response.status != 200:
            browser.close()
            raise RuntimeError("The winter-demolition page did not return HTTP 200.")
        page.wait_for_load_state("networkidle", timeout=30000)
        imgs = page.locator("main .service-gallery img")
        imgs.first.wait_for(state="attached", timeout=15000)
        for idx in range(imgs.count()):
            imgs.nth(idx).scroll_into_view_if_needed()
        page.wait_for_function(
            "Array.from(document.querySelectorAll('main .service-gallery img')).every(i => i.complete && i.naturalWidth > 0)",
            timeout=30000
        )
        desktop = page.evaluate("""() => {
          const meta = n => document.querySelector('meta[name="'+n+'"]')?.content || null;
          return {
            title:document.title, description:meta('description'), robots:meta('robots'),
            canonical:document.querySelector('link[rel="canonical"]')?.href || null,
            h1:Array.from(document.querySelectorAll('h1')).map(x=>x.innerText.trim()),
            h2:Array.from(document.querySelectorAll('main h2')).map(x=>x.innerText.trim()),
            faq_count:document.querySelectorAll('main details').length,
            gallery:Array.from(document.querySelectorAll('main .service-gallery img')).map(i=>({
              src:i.getAttribute('src'),width:i.naturalWidth,height:i.naturalHeight,linked:!!i.closest('a'),alt:i.alt
            })),
            placeholder:document.body.innerText.includes('Страница создана и подготовлена для последующего наполнения'),
            has_cta:document.body.innerText.includes('Запросить расчёт') || document.body.innerText.includes('Связаться и обсудить объект'),
            has_old_brand:document.body.innerText.includes('Землечист'),
            related_links:Array.from(document.querySelectorAll('#winter-demolition-related a[href]')).map(a=>a.getAttribute('href')),
            viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "winter-demolition-desktop.png"), full_page=True)
        canonical_ok = bool(desktop["canonical"]) and desktop["canonical"].rstrip("/") == PAGE_URL.rstrip("/")
        robots = (desktop["robots"] or "").lower()
        structure_ok = (
            len(desktop["h1"]) == 1 and len(desktop["h2"]) >= 10 and desktop["faq_count"] >= 8 and
            len(desktop["gallery"]) == 4 and
            all(x["width"] == 512 and x["height"] == 512 and not x["linked"] and x["alt"] for x in desktop["gallery"]) and
            not desktop["placeholder"] and not desktop["has_old_brand"] and desktop["has_cta"] and canonical_ok and
            "noindex" in robots and "follow" in robots
        )
        if not structure_ok:
            browser.close()
            raise RuntimeError("Published page failed content, metadata, robots, CTA or image-gallery QA.")

        asset_http = []
        for state in asset_states:
            url = urljoin(BASE_URL, "/" + state["path"])
            check = page.request.get(url, timeout=30000)
            asset_http.append({"url": url, "status": check.status, "content_type": check.headers.get("content-type")})
        browser_result["asset_http"] = asset_http
        if any(x["status"] != 200 or "image/webp" not in (x["content_type"] or "") for x in asset_http):
            browser.close()
            raise RuntimeError("One or more published image assets failed HTTP/content-type checks.")

        related_checks = []
        for href in desktop["related_links"]:
            link_response = page.request.get(urljoin(BASE_URL, href), timeout=20000)
            related_checks.append({"href": href, "status": link_response.status})
        browser_result["related_link_checks"] = related_checks
        if len(related_checks) < 2 or any(x["status"] != 200 for x in related_checks):
            browser.close()
            raise RuntimeError("One or more related demolition links failed HTTP verification.")

        page.set_viewport_size({"width": 390, "height": 844})
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_load_state("networkidle", timeout=30000)
        mobile = page.evaluate("""() => ({
          viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth,
          horizontal_overflow:document.documentElement.scrollWidth > window.innerWidth + 1,
          h1_count:document.querySelectorAll('h1').length,
          gallery_count:document.querySelectorAll('main .service-gallery img').length
        })""")
        browser_result["mobile"] = mobile
        page.screenshot(path=str(OUT / "winter-demolition-mobile.png"), full_page=True)
        browser.close()
        if mobile["horizontal_overflow"]:
            raise RuntimeError("The mobile layout has horizontal overflow.")

    report["browser_qa"] = browser_result
    report["status"] = "success"
    report["site_files_modified"] = created_assets + ([TARGET] if router_written and live_sha != candidate_sha else [])
    report["robots_preserved"] = "noindex,follow"
    report["sitemap_modified"] = False
    report["database_modified"] = False
    save()
    print("WINTER_DEMOLITION_DEPLOYMENT=SUCCESS")
    print(json.dumps({
        "page_url": PAGE_URL, "router_sha256": report["router_after_sha256"],
        "backup_created": bool(report.get("router_backup")),
        "images": len(report["images"]), "http_status": browser_result.get("http_status"),
        "h1_count": len(browser_result["desktop"]["h1"]),
        "h2_count": len(browser_result["desktop"]["h2"]),
        "faq_count": browser_result["desktop"]["faq_count"],
        "asset_http": [x["status"] for x in browser_result["asset_http"]],
        "related_links": len(browser_result["related_link_checks"]),
        "mobile_horizontal_overflow": browser_result["mobile"]["horizontal_overflow"],
        "robots_preserved": report["robots_preserved"], "database_modified": False
    }, ensure_ascii=False, indent=2))
except Exception as exc:
    report["status"] = "failed"
    report["error"] = type(exc).__name__ + ": " + str(exc)
    if api is not None and router_written and backup_id:
        try:
            current = retry("router hash before rollback", lambda: api.hash(TARGET), attempts=2)
            if current.get("sha256") == candidate_sha:
                restored = api.backup_restore(backup_id, TARGET, expected_target_sha256=candidate_sha)
                restored_hash = retry("router hash after rollback", lambda: api.hash(TARGET))
                report["rollback"] = {
                    "attempted": True, "handler_result": restored,
                    "restored_sha256": restored_hash.get("sha256"),
                    "success": restored_hash.get("sha256") == BASE_ROUTER_SHA
                }
        except Exception as rollback_exc:
            report["rollback"] = {"attempted": True, "success": False, "error_type": type(rollback_exc).__name__}
    report["site_files_modified"] = created_assets + ([TARGET] if router_written else [])
    report["database_modified"] = False
    save()
    print("WINTER_DEMOLITION_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
