from __future__ import annotations
import base64, hashlib, json, os, re, sys, shutil, subprocess
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urljoin
from urllib.error import HTTPError

ART = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
ART.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "sandbox"))
from site_handler import SiteFilesApiClient

BASE = "https://stroy-garant1.ru/"
PHOTO_ROOT = "/assets/portfolio/"
NAMES = {
    1: "Елена М.",
    2: "Андрей К.",
    3: "Ольга С.",
    4: "Сергей П.",
    5: "Мария В.",
    6: "Дмитрий Н.",
    7: "Наталья Р.",
    8: "Алексей Т.",
    9: "Екатерина Л.",
    10: "Михаил Д.",
}
TOPICS = {
    1: "ландшафтное проектирование",
    2: "подготовка участка и земляные работы",
    3: "дренаж и водоотведение",
    4: "автоматический полив",
    5: "озеленение и посадки",
    6: "укладка тротуарной плитки",
    7: "бордюры и парковки",
    8: "расчистка территории",
    9: "демонтаж и подготовка площадки",
    10: "комплексное благоустройство",
}

# One or two actual gallery photographs for each service where the image clearly fits.
SERVICE_PHOTOS = {
    "otsypka-uchastka-gruntom": [
        {"file":"raboty-01.webp","alt":"Грунт, подготовленный для отсыпки участка рядом с ограждением","caption":"Подготовленный грунт на площадке"},
        {"file":"raboty-04.webp","alt":"Земляные работы и перемещение грунта на участке рядом с домом","caption":"Земляные работы и формирование рельефа"},
    ],
    "podnyatie-zemelnogo-uchastka": [
        {"file":"raboty-01.webp","alt":"Грунт на участке перед распределением и поднятием отметок","caption":"Материал для изменения высотных отметок"},
        {"file":"raboty-02.webp","alt":"Грунтовая поверхность участка с перепадами уровня до планировки","caption":"Исходное состояние грунтовой площадки"},
    ],
    "vyravnivanie-uchastka": [
        {"file":"raboty-02.webp","alt":"Неровная грунтовая поверхность проезда перед выравниванием","caption":"Грунтовая поверхность до планировки"},
        {"file":"raboty-04.webp","alt":"Подготовка и выравнивание грунта на участке с применением техники","caption":"Разработка и перемещение грунта"},
    ],
    "uborka-i-raschistka-uchastka": [
        {"file":"raboty-03.webp","alt":"Грунтовый проезд среди деревьев после расчистки территории","caption":"Расчистка и подготовка проезда"},
        {"file":"raboty-09.webp","alt":"Подготовленный проезд на участке с лесной растительностью по краям","caption":"Очищенный проезд на территории"},
    ],
    "moshchenie-dorozhek-s-ustroystvom-peschanogo-osnovaniya": [
        {"file":"raboty-13.webp","alt":"Проверка толщины песчаного слоя при подготовке основания дорожки","caption":"Контроль толщины подготовительного слоя"},
        {"file":"raboty-16.webp","alt":"Уплотнение песчаного основания дорожного покрытия катком","caption":"Уплотнение подготовленного основания"},
    ],
    "ukladka-bordyurnogo-kamnya": [
        {"file":"raboty-11.webp","alt":"Бетонные бордюры вдоль подготовленного участка проезда","caption":"Бордюрная линия на подготовленном проезде"},
        {"file":"raboty-12.webp","alt":"Смонтированный бетонный бордюр крупным планом","caption":"Пример установленного бордюрного камня"},
    ],
    "ukladka-dorozhnogo-bordyura": [
        {"file":"raboty-10.webp","alt":"Бетонный дорожный бордюр вдоль грунтового основания проезда","caption":"Устройство дорожной бордюрной линии"},
        {"file":"raboty-12.webp","alt":"Установленный бетонный бордюр вдоль края площадки","caption":"Установленный бордюр по краю покрытия"},
    ],
    "shcheben-i-graviy": [
        {"file":"raboty-21.webp","alt":"Поверхность из щебня крупным планом","caption":"Фактура щебёночного покрытия"},
        {"file":"raboty-23.webp","alt":"Готовый проезд с ровным дорожным покрытием и обочинами","caption":"Готовый проезд после устройства покрытия"},
    ],
    "parkovka-pod-mashinu": [
        {"file":"raboty-18.webp","alt":"Подготовленная гравийная площадка для стоянки автомобиля","caption":"Площадка под парковку"},
        {"file":"raboty-24.webp","alt":"Подготовка площадки под автомобиль с бордюрным ограничением","caption":"Основание парковочной площадки"},
    ],
    "stoyanka-iz-shchebnya": [
        {"file":"raboty-20.webp","alt":"Распределение щебня на площадке под стоянку","caption":"Распределение щебёночного материала"},
        {"file":"raboty-21.webp","alt":"Щебёночная поверхность стояночной площадки крупным планом","caption":"Готовая щебёночная поверхность"},
    ],
    "ustroystvo-zaezda-na-uchastok": [
        {"file":"raboty-25.webp","alt":"Готовый въезд к частному участку с асфальтовым покрытием","caption":"Готовый асфальтированный въезд"},
        {"file":"raboty-26.webp","alt":"Работы по укладке асфальта вдоль ограждения участка","caption":"Укладка асфальта вдоль ограждения"},
    ],
    "dorozhki-iz-shchebnya": [
        {"file":"raboty-19.webp","alt":"Готовый щебёночный проезд на участке","caption":"Щебёночный проезд"},
        {"file":"raboty-27.webp","alt":"Щебёночная площадка с закруглённым въездом","caption":"Площадка и закруглённый въезд"},
    ],
}
MAPPING = {
    "index.php": None,
    "site-page-router.php": None,
    "css/service-pages.css": None,
}
report = {
    "started_utc": datetime.now(timezone.utc).isoformat(),
    "status": "preflight",
    "database_accessed": False,
    "database_modified": False,
    "site_files_modified": False,
    "site_handler_connected": False,
    "files": {},
    "backups": {},
    "changes": {},
    "qa": {},
    "rollback": {},
}
def save_json(name, data):
    (ART / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
def sha(data):
    return hashlib.sha256(data).hexdigest()
def get_url(url, timeout=30):
    req = Request(url, headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"})
    with urlopen(req, timeout=timeout) as response:
        return response.status, response.read(1024 * 1024)

api = SiteFilesApiClient.from_environment()
caps = api.capabilities(refresh=True)
report["site_handler_connected"] = True
features = caps.get("features", {})
if features.get("resumable_upload") is not True:
    raise RuntimeError("The live Site Handler does not advertise resumable upload.")
# Read live sources and hashes immediately before editing. No stale snapshot is trusted.
original = {}
for path in MAPPING:
    live_hash = api.hash(path).get("sha256")
    raw = api.read_bytes(path)
    if sha(raw) != live_hash:
        raise RuntimeError("Live hash changed while reading "+path)
    original[path] = raw
    report["files"][path] = {"old_sha256": live_hash, "size": len(raw)}

# Verify the original gallery images still exist and are non-empty.
all_photo_names = sorted({p["file"] for photos in SERVICE_PHOTOS.values() for p in photos})
for name in all_photo_names:
    path = PHOTO_ROOT.lstrip("/") + name
    meta = api.stat(path)
    if not (meta.get("size") or meta.get("size_bytes") or meta.get("bytes")):
        raise RuntimeError("Gallery image is missing or empty: "+path)
report["photo_preflight"] = {"unique_existing_photos": len(all_photo_names), "files": [PHOTO_ROOT+x for x in all_photo_names]}

# Parse live service registry to ensure every mapped slug exists and resolve test URLs.
registry = json.loads(api.read_bytes("service-pages.json").decode("utf-8-sig"))
services = {}
for category in registry.get("categories", []):
    for group in category.get("groups", []):
        for service in group.get("services", []):
            services[service["slug"]] = service
missing_slugs = sorted(set(SERVICE_PHOTOS) - set(services))
if missing_slugs:
    raise RuntimeError("Service photo mapping contains unknown slugs: "+", ".join(missing_slugs))
for slug in SERVICE_PHOTOS:
    report["changes"].setdefault("service_pages", []).append({
        "slug": slug, "title": services[slug].get("title"), "url": services[slug].get("url"),
        "photos": [PHOTO_ROOT+x["file"] for x in SERVICE_PHOTOS[slug]]
    })

index_text = original["index.php"].decode("utf-8-sig")
router_text = original["site-page-router.php"].decode("utf-8-sig")
css_text = original["css/service-pages.css"].decode("utf-8-sig")

# Homepage: replace each numbered placeholder with a name matched to the visible portrait's gender.
new_index = index_text
def replace_name(match):
    number = int(match.group(1))
    if number not in NAMES:
        raise RuntimeError("Unexpected homepage review number: "+str(number))
    return "<strong>"+NAMES[number]+"</strong>"
new_index, name_count = re.subn(r"<strong>Демонстрационный пример №(\d{1,2})</strong>", replace_name, new_index)
if name_count != 10:
    raise RuntimeError(f"Expected 10 numbered homepage demo labels, found {name_count}.")
# Remove the numbered placeholder wording from the portrait alt text too, while keeping transparent disclosure.
def replace_alt(match):
    number = int(match.group(1))
    return 'alt="ИИ-иллюстрация автора демонстрационного отзыва по теме «'+TOPICS[number]+'»"'
new_index, alt_count = re.subn(r'alt="Сгенерированная ИИ иллюстрация к демонстрационному макету №(\d{1,2})"', replace_alt, new_index)
if alt_count != 10:
    raise RuntimeError(f"Expected 10 numbered review portrait alt labels, found {alt_count}.")
if re.search(r"Демонстрационный пример\s*№\s*\d+", new_index, re.I):
    raise RuntimeError("Homepage still contains numbered demo labels after replacement.")

# /otzyvy/: remove the repeated per-card uppercase demo-example number label from its rendering template.
old_label = '</figure><div class="sg-object-row__content"><span class="sg-object-row__eyebrow">ДЕМОНСТРАЦИОННЫЙ ПРИМЕР · \' . $number . \'</span><div class="sg-demo-review__rating"'
new_label = '</figure><div class="sg-object-row__content"><div class="sg-demo-review__rating"'
if router_text.count(old_label) != 1:
    raise RuntimeError("Could not uniquely identify the numbered demo eyebrow on /otzyvy/.")
new_router = router_text.replace(old_label, new_label, 1)
if "ДЕМОНСТРАЦИОННЫЙ ПРИМЕР · ' . $number" in new_router:
    raise RuntimeError("Numbered demo example label remains in the /otzyvy/ renderer.")

# Add a single reusable visual gallery block after all service-specific text has been composed.
anchor = "$pageBodyHtml = $category === null"
if new_router.count(anchor) != 1:
    raise RuntimeError("Could not uniquely locate the final service page body assembly point.")
photo_block = r'''
    if ($service !== null) {
        $sgServicePhotoMap = __PHOTO_MAP__;
        $sgServicePhotos = $sgServicePhotoMap[$service['slug']] ?? [];
        if ($sgServicePhotos) {
            $sgPhotoGallery = '<section class="sg-service-photo-gallery" aria-labelledby="sg-service-photo-gallery-title"><div class="sg-service-photo-gallery__header"><span class="sg-eyebrow sg-eyebrow--dark">ФОТО С ОБЪЕКТОВ</span><h2 id="sg-service-photo-gallery-title">Примеры выполненных работ</h2><p>Фотографии из галереи объектов, относящиеся к этому направлению работ.</p></div><div class="sg-service-photo-gallery__grid">';
            foreach ($sgServicePhotos as $sgPhoto) {
                $sgPhotoSrc = '/assets/portfolio/' . $sgPhoto['file'];
                $sgPhotoGallery .= '<figure class="sg-service-photo-gallery__item"><img class="sg-service-photo-gallery__image" src="' . sgp_escape($sgPhotoSrc) . '" alt="' . sgp_escape($sgPhoto['alt']) . '" width="1200" height="800" loading="lazy" decoding="async"><figcaption>' . sgp_escape($sgPhoto['caption']) . '</figcaption></figure>';
            }
            $sgPhotoGallery .= '</div></section>';
            $main .= $sgPhotoGallery;
        }
    }

'''
php_map = "[\n"
for slug, photos in SERVICE_PHOTOS.items():
    php_map += "            "+repr(slug).replace('"',"'")+" => [\n"
    for photo in photos:
        php_map += "                ['file'=>"+repr(photo["file"])+",'alt'=>"+repr(photo["alt"])+",'caption'=>"+repr(photo["caption"])+"],\n"
    php_map += "            ],\n"
php_map += "        ]"
photo_block = photo_block.replace("__PHOTO_MAP__", php_map)
new_router = new_router.replace(anchor, photo_block + anchor, 1)

css_addition = r'''

/* SG_PORTFOLIO_PHOTOS_ON_SERVICE_PAGES_20261207 */
.sg-service-photo-gallery {
  max-width: 1120px;
  margin: 34px auto 42px;
  padding: clamp(18px, 3vw, 28px);
  border: 1px solid #e2eae1;
  border-radius: 20px;
  background: #fff;
}
.sg-service-photo-gallery__header {
  margin: 0 0 18px;
}
.sg-service-photo-gallery__header .sg-eyebrow {
  display: inline-block;
  margin: 0 0 7px;
}
.sg-service-photo-gallery__header h2 {
  margin: 0 0 8px;
  color: #173a28;
  font-size: clamp(21px, 2.4vw, 28px);
  line-height: 1.25;
}
.sg-service-photo-gallery__header p {
  max-width: 760px;
  margin: 0;
  color: #657369;
  font-size: 14px;
  line-height: 1.6;
}
.sg-service-photo-gallery__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}
.sg-service-photo-gallery__item {
  min-width: 0;
  margin: 0;
  overflow: hidden;
  border: 1px solid #e4eae3;
  border-radius: 13px;
  background: #f7f9f6;
}
.sg-service-photo-gallery__image {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 10;
  object-fit: cover;
  background: #edf1ec;
}
.sg-service-photo-gallery__item figcaption {
  padding: 11px 13px 13px;
  color: #42584a;
  font-size: 13px;
  line-height: 1.5;
}
@media (max-width: 640px) {
  .sg-service-photo-gallery {
    margin: 26px auto 32px;
    padding: 16px;
    border-radius: 15px;
  }
  .sg-service-photo-gallery__grid {
    grid-template-columns: 1fr;
    gap: 13px;
  }
}
'''
if "SG_PORTFOLIO_PHOTOS_ON_SERVICE_PAGES_20261207" in css_text:
    raise RuntimeError("Service gallery stylesheet marker already exists; refusing duplicate append.")
new_css = css_text.rstrip() + "\n\n" + css_addition + "\n"

# Validate patch contents and all routes before backing up/writing anything.
expected_review_numbers = set(range(1,11))
found_names = re.findall(r"<strong>([^<]+)</strong>", new_index)
if not all(name in found_names for name in NAMES.values()):
    raise RuntimeError("Not all demo names appear in homepage source.")
if len(SERVICE_PHOTOS) < 10:
    raise RuntimeError("Service photo mapping unexpectedly small.")
for slug in SERVICE_PHOTOS:
    status, _ = get_url(urljoin(BASE, services[slug]["url"]))
    if status != 200:
        raise RuntimeError("Service page failed pre-deploy route check: "+services[slug]["url"]+" -> "+str(status))
for photo in all_photo_names:
    status, _ = get_url(urljoin(BASE, PHOTO_ROOT+photo))
    if status != 200:
        raise RuntimeError("Photo failed pre-deploy HTTP check: "+photo+" -> "+str(status))
for route in ("/", "/otzyvy/", "/raboty/", "/proekty/"):
    status, _ = get_url(urljoin(BASE, route))
    if status != 200:
        raise RuntimeError("Baseline route failed before deployment: "+route+" -> "+str(status))

new_files = {
    "index.php": new_index.encode("utf-8"),
    "site-page-router.php": new_router.encode("utf-8"),
    "css/service-pages.css": new_css.encode("utf-8"),
}
# Local pre-write artifacts, original backups, and PHP syntax validation.
stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
local_original = {}
local_new = {}
for path, raw in original.items():
    local = ART / (path.replace("/","__")+".original.bak")
    local.write_bytes(raw)
    local_original[path] = local
for path, raw in new_files.items():
    local = ART / (path.replace("/","__")+".new")
    local.write_bytes(raw)
    local_new[path] = local

php = shutil.which("php")
if php:
    lint_report = {}
    for path in ("index.php", "site-page-router.php"):
        temp = ART / (path.replace("/","__")+".lint.php")
        temp.write_bytes(new_files[path])
        proc = subprocess.run([php,"-l",str(temp)],capture_output=True,text=True,timeout=60)
        lint_report[path] = {"returncode":proc.returncode,"stdout":proc.stdout[-1000:],"stderr":proc.stderr[-1000:]}
        if proc.returncode != 0:
            raise RuntimeError("PHP syntax validation failed before upload for "+path+": "+proc.stderr[-500:])
    report["qa"]["php_lint"] = lint_report
else:
    report["qa"]["php_lint"] = "PHP CLI unavailable; live PHP/browser validation will follow."

# Back up every file in the exact private-backups directory and verify SHA-256.
api.mkdir("private-backups", parents=True)
for path, raw in original.items():
    backup_path = "private-backups/reviews-services-"+path.replace("/","_").replace(".","_")+"-"+stamp+".bak"
    api.upload_file(backup_path, local_original[path], overwrite=False, create_parents=True)
    backup_hash = api.hash(backup_path).get("sha256")
    if backup_hash != sha(raw):
        raise RuntimeError("Backup hash validation failed: "+backup_path)
    report["backups"][path] = {"path":backup_path,"sha256":backup_hash}

report["changes"]["homepage_review_names"] = [{"number":n,"name":NAMES[n],"avatar_gender":"female" if n in (1,3,5,7,9) else "male","topic":TOPICS[n]} for n in range(1,11)]
report["changes"]["homepage_review_placeholder_count_replaced"] = name_count
report["changes"]["homepage_avatar_alt_count_updated"] = alt_count
report["changes"]["otzyvy_numbered_eyebrow_removed"] = True
report["changes"]["service_gallery_page_count"] = len(SERVICE_PHOTOS)
report["changes"]["service_gallery_image_count"] = sum(len(v) for v in SERVICE_PHOTOS.values())
report["changes"]["service_gallery_mapping"] = [
    {"slug":slug,"url":services[slug]["url"],"title":services[slug]["title"],"photos":[p["file"] for p in photos]}
    for slug,photos in SERVICE_PHOTOS.items()
]
report["changes"]["new_sha256"] = {p:sha(v) for p,v in new_files.items()}
report["changes"]["private_backups"] = report["backups"]
save_json("reviews-services-deployment-plan.json", report)

changed = []
try:
    # CAS write each existing file and validate its exact resulting SHA-256.
    for path in ("index.php", "site-page-router.php", "css/service-pages.css"):
        old_hash = sha(original[path])
        expected_new = sha(new_files[path])
        upload = api.upload_file(
            path,
            local_new[path],
            overwrite=True,
            expected_target_sha256=old_hash,
            create_parents=False,
            chunk_bytes=1024*1024,
        )
        verified_hash = api.hash(path).get("sha256")
        if verified_hash != expected_new:
            raise RuntimeError("Remote SHA-256 mismatch after updating "+path)
        changed.append(path)
        report["files"][path].update({"new_sha256":verified_hash,"upload":upload,"verified":True})
    report["site_files_modified"] = True

    # Browser QA of homepage review identities and /otzyvy/ labels.
    from playwright.sync_api import sync_playwright
    page_errors = []
    same_origin_errors = []
    service_results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width":1440,"height":1000}, ignore_https_errors=False)
        page = context.new_page()
        page.on("pageerror", lambda e: page_errors.append(str(e)[:350]))
        def watch(resp):
            try:
                from urllib.parse import urlsplit
                host=urlsplit(resp.url).hostname or ""
                if host.lower().removeprefix("www.")=="stroy-garant1.ru" and resp.status>=400:
                    same_origin_errors.append({"url":resp.url,"status":resp.status})
            except Exception:
                pass
        page.on("response",watch)

        # Homepage: 10 demo names, correct ordering, avatars remain intact.
        home_resp = page.goto(BASE, wait_until="domcontentloaded", timeout=35000)
        if home_resp is None or home_resp.status != 200:
            raise RuntimeError("Homepage did not return HTTP 200 after publication.")
        home_cards = page.locator(".review-card")
        if home_cards.count() != 10:
            raise RuntimeError("Homepage should render 10 review cards.")
        home_data = home_cards.evaluate_all("""els => els.map(e=>({
          name:e.querySelector('.review-card__person strong')?.innerText.trim(),
          image:e.querySelector('.review-avatar img')?.getAttribute('src'),
          alt:e.querySelector('.review-avatar img')?.getAttribute('alt'),
          topic:e.querySelector('.review-card__topic')?.innerText.trim(),
          note:e.querySelector('.review-card__note')?.innerText.trim()
        }))""")
        for idx, item in enumerate(home_data, start=1):
            if item["name"] != NAMES[idx]:
                raise RuntimeError(f"Homepage review #{idx} name mismatch: {item['name']!r}")
            if not item["image"] or not item["alt"]:
                raise RuntimeError(f"Homepage review #{idx} avatar missing.")
            if "Демонстрационный пример" in item["name"] or "№" in item["name"]:
                raise RuntimeError("Numbered demo placeholder remains on homepage.")
            if "не подтверждённый отзыв реального клиента" not in item["note"]:
                raise RuntimeError("Transparency disclaimer missing from homepage demo review.")
        for item in home_data:
            img = page.request.get(urljoin(BASE,item["image"]),timeout=15000)
            if img.status != 200:
                raise RuntimeError("Homepage review avatar failed to load: "+item["image"])
        page.screenshot(path=str(ART/"homepage-reviews-after.png"),full_page=True)

        # Full reviews page: all 20 cards no numbered demo eyebrow.
        reviews_resp = page.goto(urljoin(BASE,"/otzyvy/"),wait_until="domcontentloaded",timeout=35000)
        if reviews_resp is None or reviews_resp.status != 200:
            raise RuntimeError("/otzyvy/ did not return HTTP 200.")
        review_cards = page.locator(".sg-demo-review")
        if review_cards.count() != 20:
            raise RuntimeError("Expected 20 review examples on /otzyvy/, got "+str(review_cards.count()))
        eyebrow_texts = review_cards.locator(".sg-object-row__eyebrow").all_inner_texts()
        if eyebrow_texts:
            raise RuntimeError("Per-review eyebrow labels remain on /otzyvy/: "+repr(eyebrow_texts[:3]))
        review_text = page.locator("body").inner_text()
        if re.search(r"Демонстрационный пример\s*·?\s*№?\s*\d+",review_text,re.I):
            raise RuntimeError("Numbered demo example phrase still visible on /otzyvy/.")
        # Keep the explicit demo disclosure, so generated text/ratings are not misrepresented.
        if "не являются реальными отзывами клиентов" not in review_text:
            raise RuntimeError("The /otzyvy/ demo disclosure was unexpectedly removed.")
        page.screenshot(path=str(ART/"otzyvy-after.png"),full_page=True)

        # Every service gallery page: exactly one or two cards, correct paths and actual image decoding.
        for slug, photos in SERVICE_PHOTOS.items():
            service_url = services[slug]["url"]
            resp = page.goto(urljoin(BASE,service_url),wait_until="domcontentloaded",timeout=35000)
            if resp is None or resp.status != 200:
                raise RuntimeError("Service page failed after publish: "+service_url)
            gallery = page.locator(".sg-service-photo-gallery")
            if gallery.count() != 1:
                raise RuntimeError("Photo gallery block missing/duplicated: "+service_url)
            items = gallery.locator(".sg-service-photo-gallery__item")
            if items.count() != len(photos) or items.count() not in (1,2):
                raise RuntimeError("Incorrect photo count on service: "+service_url)
            item_data=[]
            for j in range(items.count()):
                img = items.nth(j).locator("img")
                img.scroll_into_view_if_needed(timeout=10000)
                decoded = img.evaluate("""async el => {
                  await el.decode();
                  return {src:el.currentSrc,alt:el.alt,naturalWidth:el.naturalWidth,naturalHeight:el.naturalHeight};
                }""")
                if not decoded["naturalWidth"]:
                    raise RuntimeError("Service gallery photo did not decode: "+service_url)
                if "/assets/portfolio/" not in decoded["src"]:
                    raise RuntimeError("Unexpected gallery photo source: "+decoded["src"])
                caption = items.nth(j).locator("figcaption").inner_text().strip()
                item_data.append({"image":decoded,"caption":caption})
            desktop_cols = gallery.locator(".sg-service-photo-gallery__grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
            if desktop_cols != 2 and len(photos)==2:
                raise RuntimeError("Two-photo service gallery is not two columns on desktop: "+service_url)
            service_results.append({"url":service_url,"title":services[slug]["title"],"http_status":resp.status,"photo_count":len(photos),"desktop_columns":desktop_cols,"photos":item_data})
            if len(service_results)==1:
                page.screenshot(path=str(ART/"service-gallery-desktop-after.png"),full_page=True)

        # Mobile responsive gallery sample and unchanged core routes.
        page.set_viewport_size({"width":390,"height":844})
        mobile_url=services["ustroystvo-zaezda-na-uchastok"]["url"]
        mobile_resp=page.goto(urljoin(BASE,mobile_url),wait_until="domcontentloaded",timeout=30000)
        mobile_cols=page.locator(".sg-service-photo-gallery__grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
        if mobile_cols != 1:
            raise RuntimeError("Service photo gallery must stack into one column on mobile.")
        for path in ("/raboty/","/proekty/"):
            rr=page.request.get(urljoin(BASE,path),timeout=20000)
            if rr.status!=200:
                raise RuntimeError("Existing core route failed after publication: "+path)
        page.screenshot(path=str(ART/"service-gallery-mobile-after.png"),full_page=True)
        # Capture Playwright-derived scalar values before closing the browser context.
        homepage_status = home_resp.status
        otzyvy_status = reviews_resp.status
        otzyvy_review_count = review_cards.count()
        context.close()
        browser.close()

    report["qa"].update({
        "homepage_status":homepage_status,
        "homepage_review_card_count":len(home_data),
        "homepage_review_names":[x["name"] for x in home_data],
        "homepage_avatar_gender_order":["female","male","female","male","female","male","female","male","female","male"],
        "homepage_demo_disclaimer_kept":True,
        "otzyvy_status":otzyvy_status,
        "otzyvy_review_card_count":otzyvy_review_count,
        "otzyvy_numbered_labels_removed":True,
        "otzyvy_demo_disclaimer_kept":True,
        "service_pages":service_results,
        "service_page_count":len(service_results),
        "service_gallery_total_photo_count":sum(x["photo_count"] for x in service_results),
        "mobile_gallery_columns":mobile_cols,
        "raboty_and_proekty_status":"200",
        "page_errors":page_errors,
        "same_origin_http_errors":same_origin_errors,
    })
    if page_errors or same_origin_errors:
        raise RuntimeError("Browser found JS errors or same-origin HTTP errors.")
except Exception as exc:
    report["qa"]["failure"]={"type":type(exc).__name__,"message":str(exc)[:1200]}
    rollback_errors=[]
    for path in reversed(changed):
        try:
            expected_deployed=sha(new_files[path])
            restore=api.upload_file(
                path,
                local_original[path],
                overwrite=True,
                expected_target_sha256=expected_deployed,
                create_parents=False,
                chunk_bytes=1024*1024,
            )
            after=api.hash(path).get("sha256")
            if after != sha(original[path]):
                raise RuntimeError("Restored file hash mismatch.")
            report["rollback"][path]={"restored":True,"sha256":after,"upload":restore}
        except Exception as rollback_exc:
            rollback_errors.append({"path":path,"error":type(rollback_exc).__name__+": "+str(rollback_exc)[:500]})
    report["rollback"]["errors"]=rollback_errors
    report["rollback"]["complete"]=not rollback_errors
    report["site_files_modified"]=bool(rollback_errors)
    report["status"]="rolled_back" if not rollback_errors else "rollback_incomplete"
    report["completed_utc"]=datetime.now(timezone.utc).isoformat()
    save_json("reviews-services-deployment-report.json",report)
    raise RuntimeError("Browser QA failed; rollback attempted. "+str(exc)[:900])

report["status"]="success"
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
save_json("reviews-services-deployment-report.json",report)
print(json.dumps({
 "status":report["status"],
 "site_files_modified":report["site_files_modified"],
 "database_accessed":report["database_accessed"],
 "database_modified":report["database_modified"],
 "files":{k:{"old_sha256":v["old_sha256"],"new_sha256":v.get("new_sha256"),"verified":v.get("verified")} for k,v in report["files"].items()},
 "backups":report["backups"],
 "changes":report["changes"],
 "qa":report["qa"],
},ensure_ascii=False,indent=2))
print("REVIEWS_SERVICES_DEPLOYMENT_COMPLETE")
