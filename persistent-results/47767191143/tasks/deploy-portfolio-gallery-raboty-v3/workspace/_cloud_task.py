from __future__ import annotations
import hashlib, io, json, os, re, shutil, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED_PHP_SHA="a314b66fd1ff19c3739f3e965d4cdbdb4961191ce118dad1a14f59464feb6279"
EXPECTED_CSS_SHA="66d46228e4ba3dab3648c7877e8a9f58351241693d70dba1ccccbf7705331212"
EXPECTED_PHOTO_COUNT=27
MAGICK=Path(r"C:\Program Files\ImageMagick-7.1.2-Q16-HDRI\magick.exe")

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
site_ping=api.ping()
capabilities=api.capabilities(refresh=True)
features=capabilities.get("features",{}) if isinstance(capabilities,dict) else {}
database={"configured":features.get("database") is True,"checked":False,"connected":None,"driver":None}
if database["configured"]:
    db_ping=api.db_ping()
    database.update({"checked":True,"connected":db_ping.get("connected") is True,"driver":db_ping.get("driver")})
if not isinstance(site_ping,dict) or (database["configured"] and not database["connected"]):
    raise RuntimeError("Read-only Site Handler preflight failed.")
if not MAGICK.is_file():
    raise RuntimeError("ImageMagick executable is not available on the Cloud Sandbox runner.")

def sha(raw:bytes)->str:
    return hashlib.sha256(raw).hexdigest()

def remote_sha(path:str)->str:
    result=api.hash(path)
    value=result.get("sha256")
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{64}",value):
        raise RuntimeError("Invalid remote SHA-256 for "+path)
    return value

def run_magick(args:list[str],timeout:int=90)->str:
    result=subprocess.run([str(MAGICK),*args],capture_output=True,text=True,timeout=timeout)
    if result.returncode!=0:
        raise RuntimeError("ImageMagick failed: "+result.stderr[-1200:])
    return result.stdout.strip()

inventory=api.walk_all("2",limit=500,max_depth=8,max_entries=20000,include_hidden=False)
source_paths=sorted(
    item["path"] for item in inventory
    if isinstance(item,dict) and isinstance(item.get("path"),str)
    and Path(item["path"]).suffix.lower() in {".jpg",".jpeg"}
)
if len(source_paths)!=EXPECTED_PHOTO_COUNT:
    raise RuntimeError(f"Expected {EXPECTED_PHOTO_COUNT} photos in /2, found {len(source_paths)}.")
if not all(path.startswith("2/") for path in source_paths):
    raise RuntimeError("Source inventory returned a path outside /2.")

php_before=api.read_bytes("site-page-router.php")
css_before=api.read_bytes("css/internal-pages.css")
php_sha=sha(php_before); css_sha=sha(css_before)
if php_sha!=EXPECTED_PHP_SHA:
    raise RuntimeError("site-page-router.php changed since inspection: "+php_sha)
if css_sha!=EXPECTED_CSS_SHA:
    raise RuntimeError("css/internal-pages.css changed since inspection: "+css_sha)
php=php_before.decode("utf-8-sig")
css=css_before.decode("utf-8-sig")

catalog_fragment = " . '<div class=\"sg-catalog-full\"><h2>Подробный каталог услуг</h2><p>Ниже собраны категории, подразделы и отдельные услуги с переходом на подробные страницы.</p>' . sgp_service_catalog($registry) . '</div>'"
if php.count(catalog_fragment)!=1:
    raise RuntimeError("Could not uniquely locate .sg-catalog-full block; found "+str(php.count(catalog_fragment)))
php=php.replace(catalog_fragment,"",1)

content_map_marker="    $contentMap=["
if php.count(content_map_marker)!=1:
    raise RuntimeError("Could not uniquely locate the information page content map.")
gallery_php="""    $portfolioFiles = [
        """ + ",\n        ".join("'" + f"raboty-{i:02d}.webp" + "'" for i in range(1,EXPECTED_PHOTO_COUNT+1)) + """,
    ];
    $portfolioGallery = '<section class="sg-portfolio" aria-labelledby="sg-portfolio-title"><div class="sg-portfolio__intro"><span class="sg-eyebrow sg-eyebrow--dark">ФОТОГАЛЕРЕЯ</span><h2 id="sg-portfolio-title">Фотографии выполненных работ</h2><p>Фотографии объектов и направлений работ Строй Гарант. Нажмите на изображение, чтобы открыть его крупно и просматривать галерею.</p></div><div class="sg-portfolio__grid" data-portfolio-grid>';
    foreach ($portfolioFiles as $index => $file) {
        $number = str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT);
        $alt = 'Фотография выполненной работы ' . $number;
        $portfolioGallery .= '<button class="sg-portfolio__item" type="button" data-portfolio-item aria-label="Открыть фотографию ' . $number . '"><img src="/assets/portfolio/' . sgp_escape($file) . '" alt="' . sgp_escape($alt) . '" width="800" height="600" loading="lazy" decoding="async" draggable="false"><span class="sg-portfolio__number" aria-hidden="true">' . $number . '</span><span class="sg-portfolio__zoom" aria-hidden="true"><svg viewBox="0 0 24 24"><circle cx="10.8" cy="10.8" r="6.8"></circle><path d="m16 16 5 5M10.8 7.5v6.6M7.5 10.8h6.6"></path></svg></span></button>';
    }
    $portfolioGallery .= '</div><dialog class="sg-portfolio__dialog" data-portfolio-dialog aria-label="Просмотр фотографий выполненных работ"><div class="sg-portfolio__viewer"><button class="sg-portfolio__close" type="button" data-portfolio-close aria-label="Закрыть просмотр">×</button><button class="sg-portfolio__arrow sg-portfolio__arrow--prev" type="button" data-portfolio-prev aria-label="Предыдущая фотография">‹</button><figure class="sg-portfolio__stage" data-portfolio-swipe><img class="sg-portfolio__large" data-portfolio-view-image alt="" draggable="false"><figcaption class="sg-portfolio__caption"><span data-portfolio-counter aria-live="polite">1 / 27</span><span>Стрелки клавиатуры или проведите по фотографии</span></figcaption></figure><button class="sg-portfolio__arrow sg-portfolio__arrow--next" type="button" data-portfolio-next aria-label="Следующая фотография">›</button></div></dialog></section><script src="/js/portfolio-gallery.js?v=20261207-portfolio1" defer></script>';

"""
php=php.replace(content_map_marker,gallery_php+content_map_marker,1)

placeholder_branch="} elseif ($slug !== 'o-kompanii') foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');"
if php.count(placeholder_branch)!=1:
    raise RuntimeError("Could not uniquely locate the information page placeholder branch.")
raboty_branch="""} elseif ($slug === 'raboty') {
        $pageTitle = 'Примеры выполненных работ — Строй Гарант';
        $pageDescription = 'Фотографии выполненных работ Строй Гарант: благоустройство, земляные работы, озеленение и другие направления. Галерея с просмотром изображений в увеличенном размере.';
        $pageHeroTitle = 'Примеры работ';
        $pageHeroEyebrow = 'СТРОЙ ГАРАНТ · ФОТОГАЛЕРЕЯ';
        $pageHeroIntro = 'Фотографии выполненных работ и объектов. Откройте снимок, чтобы рассмотреть его крупно, листать стрелками или перетаскиванием.';
        $pageHeroImage = '';
        $pageRobots = 'index,follow,max-image-preview:large';
        $pageStylesheetUrl = '/css/internal-pages.css?v=20261207-portfolio1';
        $main = $portfolioGallery;
    } elseif ($slug !== 'o-kompanii') foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');"""
php=php.replace(placeholder_branch,raboty_branch,1)

if 'class="sg-catalog-full"' in php:
    raise RuntimeError("The .sg-catalog-full block is still present in site-page-router.php.")
if php.count("$portfolioFiles = [")!=1 or php.count("$portfolioGallery = '<section class=\"sg-portfolio\"")!=1:
    raise RuntimeError("Portfolio gallery renderer was not inserted exactly once.")
if "$main = $portfolioGallery;" not in php:
    raise RuntimeError("The /raboty/ route is not connected to the portfolio gallery.")

css_addition=r"""

/* SG_PORTFOLIO_GALLERY_20261207 */
.sg-portfolio { margin: 30px 0 42px; }
.sg-portfolio__intro { max-width: 860px; margin: 0 0 20px; }
.sg-portfolio__intro h2 {
  margin: 8px 0 10px; color: #173a28;
  font-size: clamp(24px, 3vw, 32px); line-height: 1.18; letter-spacing: -.025em;
}
.sg-portfolio__intro p { margin: 0; color: #5c6e62; }
.sg-portfolio__grid {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px;
}
.sg-portfolio__item {
  position: relative; display: block; width: 100%; min-width: 0;
  aspect-ratio: 4 / 3; padding: 0; overflow: hidden;
  border: 1px solid rgba(31, 65, 48, .12); border-radius: 15px;
  background: #e9efeb; box-shadow: 0 7px 22px rgba(20, 45, 31, .09);
  cursor: zoom-in; text-align: left;
}
.sg-portfolio__item img {
  display: block; width: 100%; height: 100%; object-fit: cover;
  transition: transform .28s ease;
}
.sg-portfolio__item:hover img { transform: scale(1.045); }
.sg-portfolio__item:focus-visible,
.sg-portfolio__close:focus-visible,
.sg-portfolio__arrow:focus-visible { outline: 3px solid #d6a53a; outline-offset: 3px; }
.sg-portfolio__number {
  position: absolute; left: 10px; top: 10px; display: grid;
  min-width: 32px; height: 28px; place-items: center; padding: 0 7px;
  border: 1px solid rgba(255,255,255,.32); border-radius: 8px;
  background: rgba(15, 30, 22, .62); color: #fff;
  font-size: 11px; font-weight: 800; backdrop-filter: blur(7px);
}
.sg-portfolio__zoom {
  position: absolute; right: 10px; bottom: 10px; display: grid;
  width: 36px; height: 36px; place-items: center;
  border: 1px solid rgba(255,255,255,.4); border-radius: 50%;
  background: rgba(15, 30, 22, .68); color: #fff; opacity: .92;
  backdrop-filter: blur(7px);
}
.sg-portfolio__zoom svg {
  width: 19px; height: 19px; fill: none; stroke: currentColor;
  stroke-width: 1.8; stroke-linecap: round;
}
.sg-portfolio__dialog {
  width: min(94vw, 1360px); height: min(92vh, 920px);
  max-width: none; max-height: none; margin: auto; padding: 0;
  overflow: hidden; border: 0; border-radius: 18px;
  background: #101713; color: #fff; box-shadow: 0 24px 90px rgba(0,0,0,.45);
}
.sg-portfolio__dialog[open] { display: grid; place-items: center; }
.sg-portfolio__dialog::backdrop { background: rgba(5, 12, 8, .86); backdrop-filter: blur(5px); }
.sg-portfolio__viewer {
  position: relative; display: grid; width: 100%; height: 100%; min-height: 0;
  grid-template-columns: 54px minmax(0, 1fr) 54px; align-items: center;
  gap: 10px; padding: 58px 18px 48px;
}
.sg-portfolio__stage {
  display: grid; width: 100%; height: 100%; min-width: 0; min-height: 0;
  grid-template-rows: minmax(0, 1fr) auto; align-items: center;
  justify-items: center; margin: 0; touch-action: pan-y;
  user-select: none; cursor: grab;
}
.sg-portfolio__stage:active { cursor: grabbing; }
.sg-portfolio__large {
  display: block; max-width: 100%; max-height: 100%;
  width: auto; height: auto; object-fit: contain;
  pointer-events: none; user-select: none;
}
.sg-portfolio__caption {
  display: flex; width: 100%; flex-wrap: wrap; justify-content: center;
  gap: 8px 18px; padding-top: 12px; color: rgba(255,255,255,.76);
  font-size: 12px; text-align: center;
}
.sg-portfolio__caption [data-portfolio-counter] { color: #fff; font-weight: 800; font-variant-numeric: tabular-nums; }
.sg-portfolio__close, .sg-portfolio__arrow {
  display: grid; place-items: center;
  border: 1px solid rgba(255,255,255,.23); border-radius: 50%;
  background: rgba(255,255,255,.12); color: #fff; cursor: pointer;
  transition: background .18s ease, transform .18s ease;
}
.sg-portfolio__close:hover, .sg-portfolio__arrow:hover { background: rgba(255,255,255,.24); }
.sg-portfolio__close {
  position: absolute; z-index: 2; top: 12px; right: 14px;
  width: 40px; height: 40px; font-size: 27px; line-height: 1;
}
.sg-portfolio__arrow { width: 50px; height: 50px; font-size: 38px; line-height: 1; }
@media (max-width: 1050px) {
  .sg-portfolio__grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 700px) {
  .sg-portfolio__grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 11px; }
  .sg-portfolio__item { border-radius: 12px; }
  .sg-portfolio__viewer {
    grid-template-columns: 38px minmax(0, 1fr) 38px; gap: 5px; padding: 56px 8px 42px;
  }
  .sg-portfolio__arrow { width: 36px; height: 42px; border-radius: 12px; font-size: 30px; }
  .sg-portfolio__dialog { width: 96vw; height: 90vh; border-radius: 13px; }
  .sg-portfolio__caption { font-size: 10px; }
}
@media (prefers-reduced-motion: reduce) {
  .sg-portfolio__item img, .sg-portfolio__close, .sg-portfolio__arrow { transition: none; }
}
"""
if "/* SG_PORTFOLIO_GALLERY_20261207 */" in css:
    raise RuntimeError("Portfolio CSS marker already exists; refusing to duplicate.")
css_after=(css.rstrip()+"\n\n"+css_addition).encode("utf-8")
php_after=php.encode("utf-8")
js_text=r"""(() => {
  "use strict";
  const root = document.querySelector("[data-portfolio-grid]");
  if (!root) return;
  const cards = Array.from(root.querySelectorAll("[data-portfolio-item]"));
  const dialog = document.querySelector("[data-portfolio-dialog]");
  const largeImage = dialog && dialog.querySelector("[data-portfolio-view-image]");
  const counter = dialog && dialog.querySelector("[data-portfolio-counter]");
  const closeButton = dialog && dialog.querySelector("[data-portfolio-close]");
  const previousButton = dialog && dialog.querySelector("[data-portfolio-prev]");
  const nextButton = dialog && dialog.querySelector("[data-portfolio-next]");
  const swipeArea = dialog && dialog.querySelector("[data-portfolio-swipe]");
  if (!cards.length || !dialog || !largeImage || !counter ||
      !closeButton || !previousButton || !nextButton || !swipeArea ||
      typeof dialog.showModal !== "function") return;

  let currentIndex = 0;
  let pointerStart = null;

  function setCurrent(index) {
    currentIndex = (index + cards.length) % cards.length;
    const thumbnail = cards[currentIndex].querySelector("img");
    if (!thumbnail) return;
    largeImage.src = thumbnail.currentSrc || thumbnail.src;
    largeImage.alt = thumbnail.alt || ("Фотография выполненной работы " + (currentIndex + 1));
    counter.textContent = String(currentIndex + 1) + " / " + String(cards.length);
  }

  function openAt(index) {
    setCurrent(index);
    if (!dialog.open) dialog.showModal();
    closeButton.focus({ preventScroll: true });
  }
  function close() { if (dialog.open) dialog.close(); }
  function previous() { setCurrent(currentIndex - 1); }
  function next() { setCurrent(currentIndex + 1); }

  cards.forEach((card, index) => card.addEventListener("click", () => openAt(index)));
  closeButton.addEventListener("click", close);
  previousButton.addEventListener("click", previous);
  nextButton.addEventListener("click", next);
  dialog.addEventListener("click", (event) => { if (event.target === dialog) close(); });
  dialog.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") { event.preventDefault(); previous(); }
    else if (event.key === "ArrowRight") { event.preventDefault(); next(); }
  });
  swipeArea.addEventListener("dragstart", (event) => event.preventDefault());
  swipeArea.addEventListener("pointerdown", (event) => {
    if (!event.isPrimary || event.button !== 0) return;
    pointerStart = { x: event.clientX, y: event.clientY, id: event.pointerId };
    try { swipeArea.setPointerCapture(event.pointerId); } catch (_) {}
  });
  swipeArea.addEventListener("pointerup", (event) => {
    if (!pointerStart || event.pointerId !== pointerStart.id) return;
    const deltaX = event.clientX - pointerStart.x;
    const deltaY = event.clientY - pointerStart.y;
    pointerStart = null;
    if (Math.abs(deltaX) >= 55 && Math.abs(deltaX) > Math.abs(deltaY) * 1.2) {
      if (deltaX < 0) next(); else previous();
    }
  });
  swipeArea.addEventListener("pointercancel", () => { pointerStart = null; });
  swipeArea.addEventListener("lostpointercapture", () => { pointerStart = null; });
})();
"""
js_bytes=js_text.encode("utf-8")

artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
(artifacts/"site-page-router.php.original").write_bytes(php_before)
(artifacts/"site-page-router.php.new").write_bytes(php_after)
(artifacts/"internal-pages.css.original").write_bytes(css_before)
(artifacts/"internal-pages.css.new").write_bytes(css_after)
(artifacts/"portfolio-gallery.js").write_bytes(js_bytes)

js_items=api.list_dir("js",limit=500).get("items",[])
if any(item.get("name")=="portfolio-gallery.js" for item in js_items):
    raise RuntimeError("js/portfolio-gallery.js already exists; refusing to overwrite.")

created_paths=[]
php_uploaded=False
css_uploaded=False
js_uploaded=False
backup_php=None
backup_css=None
browser_results={}
page_errors=[]
request_failures=[]
screenshots={}
rollback={"attempted":False,"succeeded":False,"deleted_assets":0,"errors":[]}
source_report=[]
webp_report=[]
try:
    with tempfile.TemporaryDirectory(prefix="stroy-garant-portfolio-") as temp_name:
        temp=Path(temp_name)
        webp_files=[]
        for index,source_path in enumerate(source_paths,1):
            original=api.read_bytes(source_path)
            if not original: raise RuntimeError("Source photo is empty: "+source_path)
            source_hash=sha(original)
            input_path=temp/("source-"+str(index).zfill(2)+Path(source_path).suffix.lower())
            output_path=temp/("raboty-"+str(index).zfill(2)+".webp")
            input_path.write_bytes(original)
            best_bytes=None
            chosen_quality=None
            for quality in (76,72,68,64,60,56):
                candidate_path=temp/("candidate-"+str(index).zfill(2)+"-"+str(quality)+".webp")
                run_magick([str(input_path),"-auto-orient","-resize","1600x1600>","-strip","-quality",str(quality),"-define","webp:method=6",str(candidate_path)])
                candidate_bytes=candidate_path.read_bytes()
                if best_bytes is None or len(candidate_bytes)<len(best_bytes):
                    best_bytes=candidate_bytes
                    chosen_quality=quality
                if len(candidate_bytes)<=int(len(original)*0.90):
                    break
            if not best_bytes:
                raise RuntimeError("WebP conversion produced no output for "+source_path)
            output_path.write_bytes(best_bytes)
            if not output_path.is_file() or output_path.stat().st_size==0:
                raise RuntimeError("WebP conversion produced no output for "+source_path)
            identify=run_magick(["identify","-format","%m|%w|%h|%b",str(output_path)])
            fields=identify.split("|")
            if len(fields)!=4 or fields[0].upper()!="WEBP":
                raise RuntimeError("Output is not a valid WebP: "+source_path+" : "+identify)
            output_bytes=output_path.read_bytes()
            source_report.append({"source":source_path,"bytes":len(original),"sha256":source_hash})
            webp_report.append({
                "destination":"assets/portfolio/raboty-"+str(index).zfill(2)+".webp",
                "bytes":len(output_bytes),"sha256":sha(output_bytes),
                "format":fields[0],"width":int(fields[1]),"height":int(fields[2]),
                "source_bytes":len(original)
            })
            webp_report[-1]["quality"] = chosen_quality
            webp_files.append(output_path)

        stamp=datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_php="private-backups/site-page-router.php."+stamp+"."+php_sha[:10]+".bak"
        backup_css="private-backups/css_internal-pages.css."+stamp+"."+css_sha[:10]+".bak"
        api.copy("site-page-router.php",backup_php,create_parents=True)
        api.copy("css/internal-pages.css",backup_css,create_parents=True)
        if remote_sha(backup_php)!=php_sha or remote_sha(backup_css)!=css_sha:
            raise RuntimeError("Original site-file backup SHA-256 verification failed.")

        assets_items=api.list_dir("assets",limit=1000).get("items",[])
        portfolio_dir_exists=any(item.get("name")=="portfolio" and item.get("type")=="directory" for item in assets_items)
        if not portfolio_dir_exists:
            api.mkdir("assets/portfolio",parents=True)
        existing_portfolio=api.list_dir("assets/portfolio",limit=500).get("items",[])
        if existing_portfolio:
            raise RuntimeError("assets/portfolio is not empty; refusing to overwrite existing files.")
        for index,output_path in enumerate(webp_files,1):
            target="assets/portfolio/raboty-"+str(index).zfill(2)+".webp"
            api.upload_file(target,output_path,overwrite=False,create_parents=True)
            actual=remote_sha(target)
            expected=webp_report[index-1]["sha256"]
            if actual!=expected: raise RuntimeError("Uploaded WebP hash mismatch for "+target)
            created_paths.append(target)

        api.upload_file("js/portfolio-gallery.js",artifacts/"portfolio-gallery.js",overwrite=False,create_parents=True)
        js_uploaded=True
        if remote_sha("js/portfolio-gallery.js")!=sha(js_bytes):
            raise RuntimeError("Gallery JavaScript SHA-256 verification failed.")
        created_paths.append("js/portfolio-gallery.js")

        api.upload_file("css/internal-pages.css",artifacts/"internal-pages.css.new",overwrite=True,expected_target_sha256=css_sha)
        css_uploaded=True
        if remote_sha("css/internal-pages.css")!=sha(css_after):
            raise RuntimeError("Portfolio CSS SHA-256 verification failed.")

        api.upload_file("site-page-router.php",artifacts/"site-page-router.php.new",overwrite=True,expected_target_sha256=php_sha)
        php_uploaded=True
        if remote_sha("site-page-router.php")!=sha(php_after):
            raise RuntimeError("Site page router SHA-256 verification failed.")

        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,channel="chrome")
            for mode,viewport in [("desktop",{"width":1440,"height":1200}),("mobile",{"width":390,"height":844})]:
                for route in ["/raboty/","/uslugi/","/otzyvy/"]:
                    page=browser.new_page(viewport=viewport,device_scale_factor=1)
                    page.on("pageerror",lambda exc: page_errors.append(str(exc)))
                    page.on("requestfailed",lambda req: request_failures.append({"url":req.url,"failure":req.failure}) if req.url.startswith("https://stroy-garant1.ru/") else None)
                    response=page.goto("https://stroy-garant1.ru"+route,wait_until="domcontentloaded",timeout=60000)
                    page.wait_for_timeout(900)
                    data={
                        "http":response.status if response else None,
                        "title":page.title(),
                        "h1":page.locator("h1").all_text_contents(),
                        "catalog_full_count":page.locator(".sg-catalog-full").count(),
                        "service_card_count":page.locator(".service-grid .service-card").count(),
                        "portfolio_card_count":page.locator(".sg-portfolio__item").count(),
                        "portfolio_image_count":page.locator(".sg-portfolio__item img").count(),
                        "review_card_count":page.locator(".sg-demo-review").count(),
                        "horizontal_overflow":page.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth")
                    }
                    if route=="/raboty/":
                        page.locator(".sg-portfolio__item img").evaluate_all("(imgs)=>imgs.forEach(img=>img.loading='eager')")
                        page.wait_for_function("() => Array.from(document.querySelectorAll('.sg-portfolio__item img')).every(img=>img.complete)",timeout=60000)
                        data["portfolio_image_failures"]=page.locator(".sg-portfolio__item img").evaluate_all("(imgs)=>imgs.filter(img=>!img.complete||img.naturalWidth===0).map(img=>img.src)")
                        data["grid_columns"]=page.locator(".sg-portfolio__grid").evaluate("(el)=>getComputedStyle(el).gridTemplateColumns.split(' ').length")
                        data["gallery_script_loaded"]=page.evaluate("Array.from(document.scripts).some(s=>s.src.includes('/js/portfolio-gallery.js'))")
                        data["gallery_script_response"]=page.evaluate("async()=>{const r=await fetch('/js/portfolio-gallery.js?v=20261207-portfolio1',{cache:'no-store'});return {status:r.status,bytes:(await r.text()).length}}")
                        page.locator(".sg-portfolio__item").first.click()
                        data["dialog_open_after_click"]=page.locator("[data-portfolio-dialog]").evaluate("(el)=>el.open")
                        data["counter_after_open"]=page.locator("[data-portfolio-counter]").inner_text()
                        page.locator("[data-portfolio-next]").click()
                        data["counter_after_arrow"]=page.locator("[data-portfolio-counter]").inner_text()
                        page.keyboard.press("ArrowRight")
                        data["counter_after_keyboard"]=page.locator("[data-portfolio-counter]").inner_text()
                        stage=page.locator("[data-portfolio-swipe]")
                        box=stage.bounding_box()
                        start_x=box["x"]+box["width"]*0.68
                        start_y=box["y"]+box["height"]*0.45
                        page.mouse.move(start_x,start_y)
                        page.mouse.down()
                        page.mouse.move(start_x-110,start_y,steps=5)
                        page.mouse.up()
                        data["counter_after_drag"]=page.locator("[data-portfolio-counter]").inner_text()
                        data["lightbox_image_loaded"]=page.locator("[data-portfolio-view-image]").evaluate("(img)=>img.complete&&img.naturalWidth>0")
                        page.locator("[data-portfolio-close]").click()
                        data["dialog_closed"]=not page.locator("[data-portfolio-dialog]").evaluate("(el)=>el.open")
                        screenshot=artifacts/("raboty-"+mode+".png")
                        page.screenshot(path=str(screenshot),full_page=True)
                        screenshots[mode]=screenshot.name
                    if route=="/uslugi/": data["service_grid_present"]=data["service_card_count"]==8
                    if route=="/otzyvy/": data["demo_disclosure_present"]=page.locator(".sg-demo-reviews__notice").count()==1
                    browser_results[mode+":"+route]=data
                    page.close()
            browser.close()

    errors=[]
    for key,item in browser_results.items():
        if item["http"]!=200: errors.append(key+": expected HTTP 200")
        if item["horizontal_overflow"]: errors.append(key+": horizontal overflow")
    for mode in ["desktop","mobile"]:
        works=browser_results[mode+":/raboty/"]
        services=browser_results[mode+":/uslugi/"]
        reviews=browser_results[mode+":/otzyvy/"]
        if works["portfolio_card_count"]!=EXPECTED_PHOTO_COUNT or works["portfolio_image_count"]!=EXPECTED_PHOTO_COUNT:
            errors.append(mode+": /raboty/ does not show all 27 photos")
        if works.get("portfolio_image_failures"): errors.append(mode+": broken gallery images")
        if not works.get("gallery_script_loaded") or works.get("gallery_script_response",{}).get("status")!=200 or works.get("gallery_script_response",{}).get("bytes",0)<500:
            errors.append(mode+": gallery JavaScript did not load correctly")
        if services["catalog_full_count"]!=0: errors.append(mode+": .sg-catalog-full still exists on /uslugi/")
        if services["service_card_count"]!=8: errors.append(mode+": featured service grid was unexpectedly removed")
        if reviews["review_card_count"]!=20 or not reviews.get("demo_disclosure_present"):
            errors.append(mode+": existing /otzyvy/ demonstration reviews changed")
    desktop=browser_results["desktop:/raboty/"]
    if desktop["grid_columns"]!=4: errors.append("desktop: expected four gallery columns, got "+str(desktop.get("grid_columns")))
    for key,expected in [("counter_after_open","1 / 27"),("counter_after_arrow","2 / 27"),("counter_after_keyboard","3 / 27"),("counter_after_drag","4 / 27")]:
        if desktop.get(key)!=expected: errors.append("desktop: "+key+" expected "+expected+", got "+str(desktop.get(key)))
    if desktop.get("dialog_open_after_click") is not True or desktop.get("lightbox_image_loaded") is not True or desktop.get("dialog_closed") is not True:
        errors.append("desktop: lightbox open/image/close interaction failed")
    if page_errors: errors.append("browser page errors: "+"; ".join(page_errors[:5]))
    if request_failures: errors.append("same-site request failures: "+"; ".join(x["url"] for x in request_failures[:5]))

    total_original=sum(x["bytes"] for x in source_report)
    total_webp=sum(x["bytes"] for x in webp_report)
    if total_webp >= total_original:
        raise RuntimeError("Optimized WebP total is not smaller than the original JPEG batch; refusing to publish larger files.")
    report={
        "status":"success" if not errors else "failed",
        "preflight":{"handler_version":(handler.get("capabilities",{}).get("handler",{}) or {}).get("version"),"site_files_api_reachable":True,"database":database,"credentials_emitted":False,"database_modified":False},
        "source_photos":{"folder":"2/","count":len(source_report),"files":source_report,"total_bytes":total_original},
        "webp_gallery":{"folder":"assets/portfolio/","count":len(webp_report),"files":webp_report,"total_bytes":total_webp,"reduction_percent":round((1-total_webp/total_original)*100,1) if total_original else None},
        "site_changes":{
            "removed_from_uslugi":[".sg-catalog-full"],
            "site-page-router.php":{"sha256_before":php_sha,"sha256_after":sha(php_after),"backup":backup_php},
            "css/internal-pages.css":{"sha256_before":css_sha,"sha256_after":sha(css_after),"backup":backup_css},
            "js/portfolio-gallery.js":{"sha256":sha(js_bytes),"new_file":True}
        },
        "gallery_interactions":{"lightbox":True,"previous_next_arrows":True,"keyboard_arrows":True,"mouse_drag":True,"touch_pointer_swipe":True},
        "browser":browser_results,"screenshots":screenshots,
        "browser_page_errors":page_errors,"browser_request_failures":request_failures,
        "database_modified":False,"errors":errors
    }
    (artifacts/"portfolio-gallery-deployment-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("PORTFOLIO_GALLERY_STATUS="+report["status"].upper())
    print(json.dumps({"source_photos":{"count":len(source_report),"bytes":total_original},"webp_gallery":{"count":len(webp_report),"bytes":total_webp,"reduction_percent":report["webp_gallery"]["reduction_percent"]},"browser":browser_results,"errors":errors},ensure_ascii=False,indent=2))
    if errors: raise RuntimeError("Post-deployment browser QA failed: "+"; ".join(errors))
except Exception as exc:
    rollback["attempted"]=True
    try:
        if php_uploaded:
            current=remote_sha("site-page-router.php")
            original=api.read_bytes(backup_php)
            if sha(original)!=php_sha: raise RuntimeError("PHP backup checksum mismatch during rollback.")
            api.upload_file("site-page-router.php",io.BytesIO(original),overwrite=True,expected_target_sha256=current)
        if css_uploaded:
            current=remote_sha("css/internal-pages.css")
            original=api.read_bytes(backup_css)
            if sha(original)!=css_sha: raise RuntimeError("CSS backup checksum mismatch during rollback.")
            api.upload_file("css/internal-pages.css",io.BytesIO(original),overwrite=True,expected_target_sha256=current)
        if js_uploaded:
            api.delete("js/portfolio-gallery.js")
        for path in reversed(created_paths):
            if path!="js/portfolio-gallery.js":
                api.delete(path)
                rollback["deleted_assets"]+=1
        rollback["succeeded"]=True
    except Exception as rollback_exc:
        rollback["errors"].append(str(rollback_exc))
    failure={
        "status":"failed","error":str(exc),"php_uploaded":php_uploaded,"css_uploaded":css_uploaded,
        "js_uploaded":js_uploaded,"backup_php":backup_php,"backup_css":backup_css,
        "rollback":rollback,"browser":browser_results,"database_modified":False,
    }
    (artifacts/"portfolio-gallery-failure.json").write_text(json.dumps(failure,ensure_ascii=False,indent=2),encoding="utf-8")
    print("PORTFOLIO_GALLERY_STATUS=FAILED")
    print(json.dumps(failure,ensure_ascii=False,indent=2))
    raise
