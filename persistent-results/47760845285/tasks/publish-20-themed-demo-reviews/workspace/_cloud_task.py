from __future__ import annotations
import hashlib, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED = {
    "site-page-router.php": "1cefc74f4c90e66ab6fe2d0b69a750dee51e838d977bdb481f102fa147d80898",
    "css/internal-pages.css": "93704153f71f76967c5ebd4856713ee4773e1f5266a4f821fdc3791e344f6a7e",
}
api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
if not isinstance(ping, dict) or not isinstance(caps, dict):
    raise RuntimeError("Site Handler preflight failed.")
hm = handler.get("capabilities", {}).get("handler", {}) if isinstance(handler, dict) else {}
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if not isinstance(features, dict) or features.get("resumable_upload") is not True:
    raise RuntimeError("Required resumable_upload capability is missing.")
db = {"configured": features.get("database") is True, "checked": False, "connected": None}
if db["configured"]:
    dp = api.db_ping()
    db.update({"checked": True, "connected": dp.get("connected") is True})

# Read exact source versions and reject unexpected concurrent changes.
originals = {}
hashes = {}
for path, expected in EXPECTED.items():
    raw = api.read_bytes(path)
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected:
        raise RuntimeError("Compare-and-swap refused unexpected file version: " + path)
    originals[path] = raw
    hashes[path] = digest

router = originals["site-page-router.php"].decode("utf-8-sig")
css = originals["css/internal-pages.css"].decode("utf-8-sig")

start_token = '        $visualGallery = \'<section class="sg-object-gallery"'
end_token = '\n\n        $main = \'<div class="sg-service-page-intro"'
start = router.find(start_token)
end = router.find(end_token, start + 1)
if start < 0 or end < 0:
    raise RuntimeError("Could not locate current object gallery/review note block.")
old_block = router[start:end]
if old_block.count("$reviewNote =") != 1 or old_block.count("foreach ($objectVisuals as $index => $object)") != 1:
    raise RuntimeError("Unexpected current review gallery structure; refusing replacement.")
if "$demoReviewTexts" in router or "sg-demo-review" in router:
    raise RuntimeError("Demonstration reviews already appear in the router; refusing duplicate insertion.")

new_block = r'''        $demoReviewTexts = [
            'Хотелось, чтобы сад выглядел цельно и при этом оставался удобным для повседневного использования. В таком решении нравится сочетание открытого газона, деревьев и аккуратных посадочных зон.',
            'На участке требовалось подготовить поверхность под дальнейшее благоустройство. Важно было заранее продумать уровни и не оставлять случайных перепадов. Такой пример хорошо показывает, почему подготовка грунта влияет на весь последующий результат.',
            'При устройстве дренажа главное — продумать маршрут отвода воды и правильно собрать слои системы. Здесь особенно важно внимание к деталям, потому что большая часть работы после завершения будет скрыта под грунтом.',
            'Автоматический полив удобно планировать вместе с газоном и посадками. Тогда можно заранее учесть зоны орошения, расположение оборудования и доступ для обслуживания.',
            'Рулонный газон даёт быстрый визуальный результат, но основание под ним должно быть подготовлено заранее. В этом примере нравится ровная поверхность и чёткое примыкание газона к соседним зонам.',
            'Для дорожек важен не только рисунок мощения, но и основание, уклоны и аккуратные края. Продуманная последовательность работ помогает получить удобный маршрут по участку.',
            'Посадка деревьев начинается с выбора места и подготовки посадочной ямы. Важно учитывать будущий размер кроны, расстояния до строений и то, как растение будет вписано в общий план сада.',
            'Парковочную площадку нужно рассматривать как рабочую зону с конкретной нагрузкой. Основание, покрытие и отвод воды здесь не менее важны, чем внешний вид.',
            'На участке с перепадом высот подпорная стенка может стать частью общей композиции. При этом нужно учитывать устойчивость конструкции, водоотведение и подготовку основания.',
            'Террасирование помогает сделать склон более удобным и организовать пространство по уровням. Особенно важно заранее продумать ступени, проходы и отвод дождевой воды.',
            'Перед благоустройством иногда нужно освободить площадку от лишней растительности и старых элементов. После расчистки становится проще оценить рельеф и спланировать дальнейшие этапы.',
            'Компактная техника полезна там, где важно подготовить грунт и при этом сохранить возможность аккуратно работать на ограниченном пространстве. До начала работ стоит проверить доступ и состояние территории.',
            'Ливневое водоотведение лучше продумывать до устройства финишных покрытий. Тогда дождевые потоки можно направить в предусмотренные точки, не нарушая дорожки и площадки.',
            'Инженерный замер помогает точнее представить существующий рельеф и расположение объектов. Эти данные полезны при планировании земляных работ, дорожек и инженерных систем.',
            'Ограждение должно сочетаться с планировкой участка и не мешать проходам, въезду и обслуживанию территории. Важны точная разметка и подготовка мест установки.',
            'Площадка для отдыха становится удобной, когда заранее учтены её размеры, подходы и сопряжение с газоном или посадками. Покрытие должно соответствовать предполагаемой нагрузке и условиям эксплуатации.',
            'Чёткая граница между газоном и посадочной зоной упрощает уход и помогает сохранить аккуратный вид участка. Такой небольшой элемент заметно влияет на общее впечатление.',
            'Земляные работы возле здания требуют аккуратности и понимания, где проходят существующие коммуникации. До начала работ важно определить границы зоны и согласовать способ разработки грунта.',
            'Хвойные растения помогают сохранить выразительность сада в течение всего года. При подборе посадок важно учитывать освещённость, размеры взрослых растений и расстояния между ними.',
            'Комплексное благоустройство удобнее рассматривать как связанную последовательность: подготовка территории, инженерные решения, покрытия, газон и посадки. Тогда отдельные элементы не конфликтуют друг с другом.',
        ];

        $visualGallery = '<section class="sg-demo-reviews" aria-labelledby="sg-demo-reviews-title"><div class="sg-demo-reviews__header"><span class="sg-eyebrow sg-eyebrow--dark">ДЕМОНСТРАЦИОННЫЙ РАЗДЕЛ</span><h2 id="sg-demo-reviews-title">Примеры отзывов по направлениям работ</h2><p>Ниже показано, как могут выглядеть отзывы о разных задачах: с тематическим изображением, текстом и оценкой.</p></div><p class="sg-demo-reviews__notice"><strong>Демонстрационные отзывы.</strong> Тексты и оценки ниже придуманы для показа оформления раздела. Они не являются реальными отзывами клиентов, подтверждёнными заказами или фактическим рейтингом компании.</p><div class="sg-demo-reviews__list">';
        foreach ($objectVisuals as $index => $object) {
            $number = str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT);
            $review = $demoReviewTexts[$index] ?? '';
            $alt = 'Демонстрационная ИИ-визуализация: ' . $object['title'];
            $visualGallery .= '<article class="sg-object-row sg-demo-review"><figure class="sg-object-row__image"><img src="' . sgp_escape($object['image']) . '" alt="' . sgp_escape($alt) . '" width="256" height="205" loading="lazy" decoding="async"><figcaption>Демонстрационная иллюстрация</figcaption></figure><div class="sg-object-row__content"><span class="sg-object-row__eyebrow">ДЕМОНСТРАЦИОННЫЙ ПРИМЕР · ' . $number . '</span><div class="sg-demo-review__rating" aria-label="Пять из пяти, условная демонстрационная оценка"><span class="sg-demo-review__stars" aria-hidden="true">★★★★★</span><span class="sg-demo-review__score">5/5 · условная оценка</span></div><h3>' . sgp_escape($object['title']) . '</h3><blockquote class="sg-demo-review__quote">«' . sgp_escape($review) . '»</blockquote></div></article>';
        }
        $visualGallery .= '</div></section>';'''
router = router[:start] + new_block + router[end:]

old_concat = ". $visualGallery . $reviewNote;"
if router.count(old_concat) != 1:
    raise RuntimeError("Could not uniquely remove the previous review disclaimer from the page composition.")
router = router.replace(old_concat, ". $visualGallery;", 1)

# Bump the stylesheet cache key on both target pages.
old_cache = "css/internal-pages.css?v=20261207-service-company-visuals1"
if router.count(old_cache) != 2:
    raise RuntimeError("Expected two cache keys for the target pages.")
router = router.replace(old_cache, "css/internal-pages.css?v=20261207-demo-reviews1")

if router.count("$demoReviewTexts = [") != 1 or router.count("sg-demo-reviews") < 2:
    raise RuntimeError("Demo review section did not insert cleanly.")
if "$reviewNote" in router[router.find("$objectVisuals = ["):router.find("$main = '<div class=\"sg-service-page-intro\"", router.find("$objectVisuals = ["))]:
    raise RuntimeError("Obsolete review note variable remains in the target section.")

css_marker = "SG_DEMO_REVIEWS_20261207"
if css_marker in css:
    raise RuntimeError("Demo review CSS marker already exists.")
css_append = r"""

/* SG_DEMO_REVIEWS_20261207 */
.sg-demo-reviews {
  margin: 44px 0 34px;
}
.sg-demo-reviews__header {
  max-width: 860px;
  margin: 0 0 18px;
}
.sg-demo-reviews__header h2 {
  margin: 8px 0 10px;
  color: #173a28;
  font-size: clamp(24px, 3vw, 32px);
  line-height: 1.18;
  letter-spacing: -.025em;
}
.sg-demo-reviews__header p {
  margin: 0;
  color: #5c6e62;
}
.sg-demo-reviews__notice {
  margin: 18px 0;
  padding: 14px 17px;
  border: 1px solid #dbe8d9;
  border-radius: 13px;
  background: #f3f8f1;
  color: #50644f;
  font-size: 13px;
  line-height: 1.55;
}
.sg-demo-reviews__list {
  display: grid;
  gap: 14px;
}
.sg-demo-review {
  grid-template-columns: minmax(220px, 280px) minmax(0, 1fr);
}
.sg-demo-review__rating {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 9px;
  margin: 0 0 9px;
}
.sg-demo-review__stars {
  color: #e4a927;
  font-size: 20px;
  font-weight: 900;
  letter-spacing: 2px;
  line-height: 1;
  white-space: nowrap;
}
.sg-demo-review__score {
  color: #647367;
  font-size: 11px;
  font-weight: 750;
}
.sg-demo-review__quote {
  margin: 0;
  padding: 0;
  border: 0;
  color: #5d6e63;
  font-size: 14px;
  line-height: 1.65;
}
.sg-demo-review__quote::before,
.sg-demo-review__quote::after {
  content: none;
}
@media (max-width: 820px) {
  .sg-demo-review {
    grid-template-columns: minmax(180px, 240px) minmax(0, 1fr);
  }
}
@media (max-width: 640px) {
  .sg-demo-review {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  .sg-demo-review .sg-object-row__image {
    aspect-ratio: 16 / 9;
  }
  .sg-demo-review .sg-object-row__content {
    padding: 2px 6px 8px;
  }
  .sg-demo-review__stars {
    font-size: 18px;
  }
}
"""
css += "\n\n" + css_append

def encode_like_original(text: str, original: bytes) -> bytes:
    payload = text.encode("utf-8")
    return b"\xef\xbb\xbf" + payload if original.startswith(b"\xef\xbb\xbf") else payload

new_files = {
    "site-page-router.php": encode_like_original(router, originals["site-page-router.php"]),
    "css/internal-pages.css": encode_like_original(css, originals["css/internal-pages.css"]),
}
for path, raw in new_files.items():
    if raw == originals[path]:
        raise RuntimeError("No edit generated for " + path)

# Back up and verify both source files before modification.
stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
backups = {}
for path in EXPECTED:
    backup = "private-backups/" + path.replace("/", "_") + "." + stamp + "." + hashes[path][:10] + ".bak"
    api.copy(path, backup)
    backup_hash = api.hash(backup).get("sha256")
    if backup_hash != hashes[path]:
        raise RuntimeError("Backup checksum mismatch: " + backup)
    backups[path] = {"path": backup, "sha256": backup_hash}

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
local_sources = {}
for path, raw in originals.items():
    lp = out / (path.replace("/", "_") + ".original")
    lp.write_bytes(raw)
    local_sources[path] = lp
write_results = {}
written = []
try:
    for path in ("site-page-router.php", "css/internal-pages.css"):
        lp = out / (path.replace("/", "_") + ".new")
        lp.write_bytes(new_files[path])
        result = api.upload_file(
            path,
            lp,
            overwrite=True,
            expected_target_sha256=hashes[path],
            create_parents=False,
        )
        actual = api.hash(path).get("sha256")
        expected_new = hashlib.sha256(new_files[path]).hexdigest()
        if actual != expected_new:
            raise RuntimeError("Read-back hash mismatch for " + path)
        write_results[path] = {
            "bytes_before": len(originals[path]),
            "bytes_after": len(new_files[path]),
            "sha256_before": hashes[path],
            "sha256_after": actual,
            "upload": result,
        }
        written.append(path)
except Exception as exc:
    rollback = []
    for path in reversed(written):
        try:
            current = api.hash(path).get("sha256")
            result = api.upload_file(
                path,
                local_sources[path],
                overwrite=True,
                expected_target_sha256=current,
                create_parents=False,
            )
            rollback.append({"path": path, "restored": True, "result": result})
        except Exception as rollback_exc:
            rollback.append({"path": path, "restored": False, "error": type(rollback_exc).__name__})
    raise RuntimeError("Review update failed. Rollback: " + json.dumps(rollback)) from exc

# Verify the published version on desktop and mobile.
browser_results = {}
image_http = []
page_errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    for mode, viewport in (("desktop", {"width": 1440, "height": 1100}), ("mobile", {"width": 390, "height": 844})):
        context = browser.new_context(viewport=viewport, device_scale_factor=1)
        page = context.new_page()
        page.on("pageerror", lambda e: page_errors.append(str(e)[:250]))
        result = {"url": "https://stroy-garant1.ru/uslugi/", "http": None}
        response = page.goto(result["url"], wait_until="domcontentloaded", timeout=25000)
        result["http"] = response.status if response else None
        page.wait_for_timeout(450)
        result["review_count"] = page.locator(".sg-demo-review").count()
        result["rating_count"] = page.locator(".sg-demo-review__rating").count()
        result["stars_count"] = page.locator(".sg-demo-review__stars").count()
        result["stars_text_valid"] = page.locator(".sg-demo-review__stars").evaluate_all(
            "els => els.length === 20 && els.every(e => e.textContent.trim() === '★★★★★')"
        )
        result["clear_demo_disclosure"] = page.locator(".sg-demo-reviews__notice").inner_text() if page.locator(".sg-demo-reviews__notice").count() else None
        result["image_count"] = page.locator(".sg-demo-review img").count()
        result["placeholder_count"] = page.locator(".sg-fillable-slot").count()
        result["old_review_note_count"] = page.locator(".sg-client-review-note").count()
        result["stylesheet"] = page.locator('link[rel="stylesheet"]').evaluate_all(
            "els => els.map(x => x.href).find(x => x.includes('internal-pages.css')) || null"
        )
        recs = page.locator(".sg-demo-review img").evaluate_all(
            "els => els.map(i => ({src:i.getAttribute('src'),url:i.src}))"
        )
        for item in recs:
            asset = context.request.get(item["url"], timeout=15000)
            image_http.append({"mode": mode, "url": item["url"], "status": asset.status})
        result["image_http_passed"] = all(x["status"] == 200 for x in image_http if x["mode"] == mode)
        result["grid_columns"] = page.locator(".sg-demo-review").first.evaluate(
            "e => getComputedStyle(e).gridTemplateColumns"
        ) if result["review_count"] else None
        result["horizontal_overflow"] = page.evaluate(
            "document.documentElement.scrollWidth > document.documentElement.clientWidth"
        )
        result["issues"] = []
        if result["http"] != 200: result["issues"].append("http_not_200")
        if result["review_count"] != 20: result["issues"].append("review_count_not_20")
        if result["rating_count"] != 20 or result["stars_count"] != 20 or not result["stars_text_valid"]:
            result["issues"].append("stars_missing")
        if not result["clear_demo_disclosure"] or "не являются реальными отзывами" not in result["clear_demo_disclosure"]:
            result["issues"].append("demo_disclosure_missing")
        if result["image_count"] != 20 or not result["image_http_passed"]:
            result["issues"].append("review_images_not_loaded")
        if result["old_review_note_count"] != 0:
            result["issues"].append("obsolete_review_note_remains")
        if result["placeholder_count"] != 0:
            result["issues"].append("placeholder_remains")
        if result["horizontal_overflow"]:
            result["issues"].append("horizontal_overflow")
        if mode == "desktop":
            page.screenshot(path=str(out / "demo-reviews-desktop.png"), full_page=False)
        else:
            page.screenshot(path=str(out / "demo-reviews-mobile.png"), full_page=False)
        browser_results[mode] = result
        context.close()
    browser.close()

failures = []
for mode, result in browser_results.items():
    if result["issues"]:
        failures.append({"mode": mode, "issues": result["issues"]})
bad_images = [x for x in image_http if x["status"] != 200]
if bad_images:
    failures.append({"image_http_failures": bad_images})
report = {
    "status": "success" if not failures and len(image_http) == 40 else "validation_failed",
    "preflight": {
        "handler_version": hm.get("version") if isinstance(hm, dict) else None,
        "site_files_api_reachable": True,
        "credentials_emitted": False,
        "database": db,
        "database_modified": False,
    },
    "changes": write_results,
    "backups": backups,
    "demo_reviews": {
        "count": 20,
        "themed_images": 20,
        "stars_per_review": 5,
        "scores_are_explicitly_demonstrational": True,
        "prominent_disclosure": True,
        "customer_names_fabricated": False,
    },
    "browser": browser_results,
    "image_http_checks": len(image_http),
    "image_http_failures": bad_images,
    "page_errors": page_errors,
    "failures": failures,
    "database_modified": False,
}
(out / "demo-reviews-update-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DEMO_REVIEWS_UPDATE=" + report["status"].upper())
print(json.dumps(report, ensure_ascii=False, indent=2)[:25000])
if report["status"] != "success":
    raise RuntimeError("Demo reviews browser QA failed: " + json.dumps(failures, ensure_ascii=False)[:5000])
