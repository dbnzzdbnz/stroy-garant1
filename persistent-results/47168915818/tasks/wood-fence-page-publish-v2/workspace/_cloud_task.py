from __future__ import annotations
import os, sys, json, hashlib, base64, io, shutil, subprocess, urllib.request, urllib.error, html, time
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteUploadInterruptedError
from playwright.sync_api import sync_playwright

try:
    from PIL import Image
except ModuleNotFoundError:
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "Pillow"],
        check=True, timeout=240, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    from PIL import Image

OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
BASE_URL = "https://stroy-garant1.ru"
PAGE_URL = BASE_URL + "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-derevyannogo-zabora/"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "0d9bfcf45556f78293f4cbb0f4f64264140a93bb1f008d2d892b3672a38aac35"
SLUG = "demontazh-derevyannogo-zabora"
EXPECTED_PATH = "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-derevyannogo-zabora/"
ASSETS = [
    ("wood-fence-overview.webp", "assets/wood-fence-overview.webp",
     "Деревянный забор на участке перед демонтажом"),
    ("wood-fence-board-removal.webp", "assets/wood-fence-board-removal.webp",
     "Аккуратное снятие деревянных досок и штакетника с горизонтальных лаг"),
    ("wood-fence-posts.webp", "assets/wood-fence-posts.webp",
     "Извлечение деревянной опоры забора и работа с бетонным основанием"),
    ("wood-fence-sorted-materials.webp", "assets/wood-fence-sorted-materials.webp",
     "Разобранные доски, лаги, стойки и крепёж, отсортированные на площадке"),
]
report = {
    "status": "running", "site": BASE_URL, "repository": "dbnzzdbnz/stroy-garant1",
    "mode": "targeted_page_publish", "page_url": PAGE_URL,
    "database_modified": False, "credentials_emitted": False,
    "robots_policy": "preserved_noindex_follow", "sitemap_modified": False,
    "image_provider": "Crazyrouter", "image_model": "gpt-image-2.5-flare",
    "image_generation": {}, "images": [], "router_backup": None,
    "router_before_sha256": None, "router_after_sha256": None,
    "browser_qa": {}, "rollback": None
}
api = None
created_assets = []
router_written = False
backup_id = None
candidate_sha = None

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def retry(label, fn, attempts=4, base_pause=2):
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
                time.sleep(min(base_pause * attempt, 8))
    raise RuntimeError(label + " failed after bounded retries: " + type(last).__name__) from last

def save_report():
    (OUT / "wood-fence-deployment-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

try:
    # Live source is read from the bound site, and must match the reviewed router exactly.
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

    live_router = retry("read live router", lambda: api.read_bytes(TARGET))
    live_sha = sha(live_router)
    report["router_before_sha256"] = live_sha
    if live_sha != BASE_ROUTER_SHA:
        raise RuntimeError("The live router changed after review; refusing to overwrite an unreviewed version.")
    source_text = live_router.decode("utf-8-sig")
    route_marker = "if (($service['slug'] ?? '') === '" + SLUG + "')"
    if route_marker in source_text:
        raise RuntimeError("The target route already has a dedicated router branch; refusing to add a duplicate.")

    registry_raw = retry("read service registry", lambda: api.read_bytes("service-pages.json"))
    registry = json.loads(registry_raw.decode("utf-8-sig"))
    categories, groups, services = {}, {}, {}
    for category in registry.get("categories", []):
        categories[category.get("slug")] = category
        for group in category.get("groups", []):
            groups[group.get("slug")] = group
            for service in group.get("services", []):
                services[service.get("slug")] = service
    service = services.get(SLUG)
    if not isinstance(service, dict) or service.get("url") != EXPECTED_PATH:
        raise RuntimeError("The live service registry does not confirm the audited target URL.")
    report["service_registry_title"] = service.get("title")

    # The source material was checked on the legacy site; only general construction facts are used.
    related_candidates = [
        ("demontazh-zaborov", "Демонтаж заборов"),
        ("demontazh-zhelezobetonnogo-zabora", "Демонтаж железобетонного забора"),
        ("demontazh-zabora-iz-setki-rabitsy", "Демонтаж забора из сетки рабицы"),
        ("demontazh-kirpichnogo-zabora", "Демонтаж кирпичного забора"),
        ("demontazh-metallicheskogo-shtaketnika", "Демонтаж металлического штакетника"),
        ("snos-i-demontazh", "Все услуги по сносу и демонтажу"),
    ]
    related = []
    for related_slug, label in related_candidates:
        item = groups.get(related_slug) or categories.get(related_slug) or services.get(related_slug)
        if isinstance(item, dict):
            url = item.get("url")
            if isinstance(url, str) and url.startswith("/") and url != EXPECTED_PATH:
                related.append((url, label))
    seen = set()
    related = [(u, t) for u, t in related if not (u in seen or seen.add(u))]
    if len(related) < 3:
        raise RuntimeError("The live registry did not provide enough verified related fence/demolition pages.")
    report["related_pages_from_registry"] = [{"url": u, "label": t} for u, t in related]
    related_html = "\n".join(
        '<li><a href="' + html.escape(u, quote=True) + '">' + html.escape(t) + '</a></li>'
        for u, t in related
    )

    anchor = "    if (($service['slug'] ?? '') === 'demontazhnye-raboty-zimoy') {"
    if source_text.count(anchor) != 1:
        raise RuntimeError("Could not uniquely locate the reviewed demolition route insertion point.")

    branch = r"""    if (($service['slug'] ?? '') === 'demontazh-derevyannogo-zabora') {
        $pageTitle = "Демонтаж деревянного забора — разборка ограждения | Строй Гарант";
        $pageDescription = "Демонтаж деревянного забора: снятие досок и штакетника, разборка лаг, извлечение столбов и удаление оснований по согласованному объёму. Способ работ зависит от конструкции и состояния древесины.";
        $pageHeroTitle = "Демонтаж деревянного забора";
        $pageHeroEyebrow = "СНОС И ДЕМОНТАЖ · ДЕРЕВЯННЫЕ ОГРАЖДЕНИЯ";
        $pageHeroIntro = "Разборку деревянного ограждения планируют с учётом конструкции секций, состояния досок и крепежа, способа установки столбов и того, какие элементы требуется сохранить.";
        $pageHeroImage = "/assets/wood-fence-overview.webp";
        $pageSocialImage = $pageHeroImage;
        $pageRobots = 'noindex,follow';
        $pageCanonicalUrl = 'https://' . $host . $service['url'];
        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "Демонтаж деревянного забора", 'serviceType' => "Демонтаж деревянного ограждения", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];
        $main = <<<'SGWOODFENCE'
<main>
<p>Деревянное ограждение может состоять из отдельных досок или штакетника, горизонтальных лаг, вертикальных стоек и опор в грунте. Перед разборкой определяют, нужно ли снять только заполнение, убрать весь каркас или удалить также столбы и их бетонные основания. Если часть древесины планируется использовать повторно, это важно обозначить заранее: последовательность и аккуратность разборки будут отличаться от демонтажа на утилизацию.</p>
<div class="service-gallery">
<figure><img src="/assets/wood-fence-overview.webp" alt="Деревянный забор на участке перед демонтажом" width="512" height="512" loading="eager" decoding="async"><figcaption>Общий вид деревянного ограждения до начала разборки</figcaption></figure>
<figure><img src="/assets/wood-fence-board-removal.webp" alt="Аккуратное снятие деревянных досок и штакетника с горизонтальных лаг" width="512" height="512" loading="lazy" decoding="async"><figcaption>Снятие досок и элементов заполнения секций</figcaption></figure>
<figure><img src="/assets/wood-fence-posts.webp" alt="Извлечение деревянной опоры забора и работа с бетонным основанием" width="512" height="512" loading="lazy" decoding="async"><figcaption>Разборка стоек и оснований по согласованному объёму</figcaption></figure>
<figure><img src="/assets/wood-fence-sorted-materials.webp" alt="Разобранные доски, лаги, стойки и крепёж, отсортированные на площадке" width="512" height="512" loading="lazy" decoding="async"><figcaption>Сортировка древесины и других материалов после разборки</figcaption></figure>
</div>
<h2>Когда демонтируют деревянное ограждение</h2>
<p>Разборка может потребоваться, если доски сгнили или деформировались, опоры расшатались, секции потеряли устойчивость, изменились границы или планировка участка либо на месте старого забора планируется новое ограждение. Иногда достаточно убрать отдельный пролёт для проезда или доступа к коммуникациям. Полный демонтаж выбирают, когда требуется освободить всю линию ограждения, включая опоры и основания в оговорённом объёме.</p>
<h2>Из чего состоит деревянный забор</h2>
<p>В зависимости от типа ограждение может включать штакетины или сплошную обшивку из досок, одну или несколько горизонтальных лаг, деревянные либо металлические стойки, крепёж и опорные основания. Столбы могут быть заглублены непосредственно в грунт, установлены на металлические башмаки или закреплены в бетонных блоках и ленте. Сначала определяют фактическую конструкцию, а затем подбирают последовательность разборки.</p>
<h2>Что может входить в демонтаж</h2>
<ul>
<li>Осмотр линии ограждения, определение границ участка и элементов, которые необходимо сохранить.</li>
<li>Снятие штакетника, досок или щитов заполнения.</li>
<li>Разборка горизонтальных лаг, раскосов, соединителей и крепёжных элементов.</li>
<li>Демонтаж ворот, калитки и отдельных секций, если они включены в согласованный объём.</li>
<li>Извлечение деревянных или металлических опор, а при необходимости — разборка бетонных оснований.</li>
<li>Сортировка материалов, погрузка и вывоз, если эти операции предусмотрены сметой.</li>
</ul>
<h2>Как снимают доски и штакетник</h2>
<p>Способ снятия зависит от крепежа и состояния древесины. Доски на саморезах можно освобождать поэлементно, а старые гвоздевые соединения требуют аккуратного отделения, чтобы не расколоть соседние элементы, если их планируют сохранить. При демонтаже на утилизацию заполнение обычно снимают по секциям, не оставляя неустойчивых частей конструкции.</p>
<p>Если требуется повторное использование досок или секций, до начала работ определяют, какие элементы сохраняются, где их складировать и допустимы ли следы от крепежа. Старая древесина может иметь скрытые трещины, гниль и повреждения в местах соединений, поэтому пригодность материала оценивают отдельно.</p>
<h2>Разборка лаг и опорных стоек</h2>
<p>После снятия заполнения освобождают горизонтальные лаги и соединения, затем переходят к стойкам. Сохраняемые пролёты временно поддерживают, если этого требует их конструкция. При частичной разборке важно не ослабить соседние секции и не оставить выступающие элементы, которые могут стать препятствием на участке.</p>
<p>Деревянные стойки могут быть повреждены у уровня земли, особенно если древесина длительно контактировала с влагой. Металлические опоры и крепления разбирают с учётом их соединения с лагами и основаниями.</p>
<h2>Извлечение столбов и демонтаж бетонных оснований</h2>
<p>Если стойка заглублена в грунт, способ извлечения зависит от глубины установки, состояния почвы и доступного пространства. Забетонированные опоры требуют отдельной оценки: иногда можно освободить отдельное основание, а в других случаях требуется разбить или удалить бетонный элемент. Общая бетонная лента под забором также рассматривается как самостоятельный объём работ.</p>
<p>До разработки грунта следует обозначить известные кабели, трубы, дренаж и другие подземные коммуникации. Если рядом расположены дорожки, подпорные конструкции, деревья или соседние постройки, способ удаления опор выбирают с учётом этих ограничений.</p>
<h2>Полный или частичный демонтаж</h2>
<p>Частичная разборка может ограничиваться отдельным пролётом, участком заполнения или повреждённой секцией, если оставшаяся часть забора сохраняет устойчивость. Полный демонтаж предполагает удаление всей согласованной линии. Отдельно указывают, нужно ли извлечь опоры, удалить бетонные основания, убрать только выступающие части или оставить фундаменты на месте.</p>
<h2>Сортировка древесины и вывоз материалов</h2>
<p>После разборки доски, лаги, стойки, крепёж и бетонные фрагменты можно разделить по видам. Элементы, которые владелец хочет оставить, складывают отдельно от материалов, предназначенных для вывоза. Погрузка, контейнеры, транспортировка и приём отходов включаются в расчёт только тогда, когда это предусмотрено согласованным составом работ.</p>
<h2>От чего зависит стоимость демонтажа деревянного забора</h2>
<p>На расчёт влияют длина и высота ограждения, число пролётов, состояние древесины, конструкция лаг и стоек, способ крепления, глубина установки опор, наличие бетонных оснований или общей ленты, доступ к линии, необходимость сохранить отдельные элементы, а также погрузка и вывоз. Дополнительные ограничения могут возникнуть из-за уклона, плотных посадок, узкого проезда и близости коммуникаций.</p>
<p>Чтобы сравнивать предложения, важно сопоставлять одинаковый объём: снятие досок и штакетника, разборку каркаса, извлечение столбов, удаление бетона, погрузку и вывоз.</p>
<h2>Что подготовить для предварительной оценки</h2>
<p>Полезно предоставить примерную длину и высоту забора, фотографии всей линии и нескольких типовых пролётов, крупные снимки крепежа, стоек и их оснований, сведения о воротах и калитке, а также ширину подъезда. Отдельно укажите, какие доски, секции или столбы нужно сохранить и требуется ли удаление бетонных оснований.</p>
<h2>Связанные услуги</h2>
<ul id="wood-fence-related">
__RELATED_HTML__
</ul>
<h2>Частые вопросы</h2>
<details><summary>Можно ли разобрать деревянный забор для переноса на другое место?</summary><p>Это зависит от состояния древесины, типа крепежа и конструкции секций. Возможность сохранить доски, лаги и стойки оценивают до начала разборки, а порядок работ согласуют отдельно.</p></details>
<details><summary>Что снимают первым — доски или столбы?</summary><p>Как правило, сначала освобождают заполнение секций и лаги, а к опорам переходят после снятия нагрузки с каркаса. Конкретную последовательность определяют по конструкции и устойчивости ограждения.</p></details>
<details><summary>Можно ли удалить только сгнившие пролёты?</summary><p>Частичный демонтаж возможен, если соседние секции и опоры можно сохранить без потери устойчивости. Границы работ отмечают перед началом разборки.</p></details>
<details><summary>Нужно ли извлекать забетонированные столбы?</summary><p>Не обязательно. Это зависит от дальнейшего использования участка и требуемого результата. Извлечение столбов и удаление бетона указывают отдельными операциями.</p></details>
<details><summary>Можно ли сохранить старые доски?</summary><p>Возможность повторного использования зависит от гнили, трещин, деформаций и состояния мест крепления. Нужные для сохранения элементы следует обозначить заранее.</p></details>
<details><summary>Входит ли вывоз древесины и бетона в демонтаж?</summary><p>Это определяется согласованным составом работ. Сортировку, погрузку, контейнеры, транспортировку и приём отходов указывают отдельно.</p></details>
<details><summary>Нужно ли сообщать о кабелях и трубах рядом с забором?</summary><p>Да. Известные коммуникации, дренаж и другие подземные элементы следует обозначить до разработки грунта и извлечения опор.</p></details>
<details><summary>Какие фотографии нужны для оценки объёма?</summary><p>Подойдут общий вид забора, снимки крепления досок к лагам, основания нескольких стоек, ворот и подъезда. По ним можно подготовить предварительную оценку состава работ и список вопросов для осмотра.</p></details>
<h2>Запросить расчёт</h2>
<p>Чтобы обсудить демонтаж деревянного забора, подготовьте фотографии ограждения и сообщите его примерную длину, высоту, состояние древесины и опор, а также какие элементы требуется сохранить. После оценки можно определить состав разборки и необходимость удаления оснований.</p>
<p><a href="/kontakty/">Связаться и обсудить объект</a></p>
</main>
SGWOODFENCE;
    }
"""
    branch = branch.replace("__RELATED_HTML__", related_html)
    source_text = source_text.replace(anchor, branch + "\n" + anchor, 1)
    candidate_bytes = source_text.encode("utf-8")
    candidate_sha = sha(candidate_bytes)
    candidate_path = OUT / "site-page-router-wood-fence-candidate.php"
    candidate_path.write_bytes(candidate_bytes)
    php = shutil.which("php")
    if not php:
        raise RuntimeError("PHP CLI is not available; refusing the production write.")
    lint = subprocess.run([php, "-l", str(candidate_path)], capture_output=True, text=True, timeout=90)
    report["php_lint"] = {"exit_code": lint.returncode, "stdout": lint.stdout.strip(), "stderr": lint.stderr.strip()}
    if lint.returncode != 0:
        raise RuntimeError("Candidate PHP failed php -l.")
    if source_text.count(route_marker) != 1 or "Землечист" in branch or "70 000" in branch or "2 880" in branch:
        raise RuntimeError("Candidate route-marker uniqueness or legacy-content validation failed.")

    # Generate a single Crazyrouter 2x2 contact sheet, then create four separate optimized WEBP files.
    api_key = os.environ.get("CRAZYROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("CRAZYROUTER_API_KEY is unavailable; image generation was not attempted.")
    prompt = r"""
Create ONE photorealistic documentary construction-photography CONTACT SHEET in a perfectly square 1:1 canvas.
The sheet is an exact 2 by 2 grid of FOUR equally sized square photographs. Each photograph fills its own quadrant.
NO borders, NO gutters, NO margins, NO frames, NO central dividers, NO captions, NO typography, NO letters, NO numbers, NO logos and NO watermarks.
Keep every important object fully inside its quadrant. No object or scene crosses the central vertical or horizontal split.
All four photographs show the same ordinary residential property project involving dismantling an old corrugated steel-sheet fence. Realistic northern-European / Russian residential setting, natural daylight, believable materials and equipment, neutral unbranded clothing and PPE. No cinematic destruction, flying debris, uncontrolled collapse, sparks, fire or unsafe work practices.
TOP LEFT QUADRANT: wide contextual view of a long fence made from grey profiled galvanized steel sheets on a private residential plot before dismantling. Show fence posts, horizontal rails and ordinary neighboring garden context; calm overcast daylight, no people close to camera.
TOP RIGHT QUADRANT: careful manual removal of one profiled steel sheet from horizontal metal rails, a worker in plain protective gloves and neutral PPE loosening visible fasteners with a hand tool while the adjacent panel remains stable. No sparks, no branding.
BOTTOM LEFT QUADRANT: controlled removal of a metal fence post and a small concrete footing from exposed soil, compact appropriate tool or excavator positioned safely, no flying concrete, no damaged nearby utilities.
BOTTOM RIGHT QUADRANT: sorted dismantled materials on a tidy cleared site: corrugated steel sheets stacked flat, metal rails and posts separated, small concrete pieces placed separately for collection; no text or labels.
The four cell boundaries align at the exact canvas midlines so the sheet can be cut into four independent square photographs. Do not place any object across those boundaries.
"""
    payload = {
        "model": "gpt-image-2.5-flare", "prompt": prompt,
        "size": "1024x1024", "n": 1, "quality": "high", "output_format": "png"
    }
    request = urllib.request.Request(
        "https://api.crazyrouter.com/v1/images/generations",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=720) as response:
            api_response = response.read(64 * 1024 * 1024 + 1)
            api_status = int(response.status)
    except urllib.error.HTTPError as exc:
        report["image_generation"] = {"status": "api_error", "http_status": int(exc.code), "response_body_logged": False}
        raise RuntimeError("Crazyrouter image request failed with HTTP " + str(exc.code) + ".")
    except Exception as exc:
        report["image_generation"] = {"status": "request_error", "error_type": type(exc).__name__, "credentials_logged": False}
        raise RuntimeError("Crazyrouter image request failed: " + type(exc).__name__)
    if len(api_response) > 64 * 1024 * 1024:
        raise RuntimeError("Crazyrouter response exceeded the configured size limit.")
    result = json.loads(api_response.decode("utf-8"))
    data = result.get("data") if isinstance(result, dict) else None
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise RuntimeError("Crazyrouter response did not contain an image.")
    item = data[0]
    if isinstance(item.get("b64_json"), str) and item["b64_json"]:
        raw_image = base64.b64decode(item["b64_json"], validate=True)
    elif isinstance(item.get("url"), str) and item["url"].startswith("https://"):
        with urllib.request.urlopen(item["url"], timeout=180) as image_response:
            raw_image = image_response.read(32 * 1024 * 1024 + 1)
    else:
        raise RuntimeError("Crazyrouter returned no usable image payload.")
    if len(raw_image) > 32 * 1024 * 1024:
        raise RuntimeError("Generated image exceeded 32 MiB.")
    sheet = Image.open(io.BytesIO(raw_image))
    sheet.load()
    returned_format = sheet.format
    if sheet.size != (1024, 1024):
        raise RuntimeError("Crazyrouter image is not 1024x1024.")
    rgb = sheet.convert("RGB")
    sheet_path = OUT / "wood-fence-contact-sheet.png"
    rgb.save(sheet_path, format="PNG", optimize=True)
    report["image_generation"] = {
        "status": "success", "provider": "Crazyrouter", "model": "gpt-image-2.5-flare",
        "http_status": api_status, "requested_format": "PNG", "returned_format": returned_format,
        "dimensions": [1024, 1024], "api_key_value_logged": False,
        "sheet_sha256": sha(sheet_path.read_bytes())
    }
    crop_specs = [
        ((0, 0, 508, 508), ASSETS[0]),
        ((516, 0, 1024, 508), ASSETS[1]),
        ((0, 516, 508, 1024), ASSETS[2]),
        ((516, 516, 1024, 1024), ASSETS[3]),
    ]
    image_data = {}
    for bounds, (filename, remote, alt) in crop_specs:
        cell = rgb.crop(bounds).resize((512, 512), Image.Resampling.LANCZOS)
        local = OUT / filename
        cell.save(local, format="WEBP", quality=88, method=6)
        with Image.open(local) as check:
            check.load()
            if check.format != "WEBP" or check.size != (512, 512):
                raise RuntimeError("Generated image failed WEBP/dimensions validation: " + filename)
        raw = local.read_bytes()
        digest = sha(raw)
        image_data[remote] = raw
        report["images"].append({
            "filename": filename, "path": remote, "alt": alt, "dimensions": [512, 512],
            "bytes": len(raw), "sha256": digest
        })
    if len(report["images"]) != 4:
        raise RuntimeError("The image set does not contain exactly four verified images.")

    # Preflight all asset paths before writing anything.
    asset_states = []
    for filename, remote, alt in ASSETS:
        expected = sha(image_data[remote])
        exists = retry("asset existence " + remote, lambda remote=remote: api.exists(remote))
        if exists:
            meta = retry("asset hash " + remote, lambda remote=remote: api.hash(remote))
            if meta.get("sha256") != expected or meta.get("size") != len(image_data[remote]):
                raise RuntimeError("An existing asset path has different content: " + remote)
            state = "already_correct"
        else:
            state = "missing"
        asset_states.append({"path": remote, "state": state, "sha256": expected})
    report["asset_preflight"] = asset_states

    for state in asset_states:
        remote = state["path"]
        if state["state"] == "missing":
            try:
                write_result = api.write_bytes(remote, image_data[remote], create_parents=True)
                created_assets.append(remote)
            except Exception:
                exists_now = retry("reconcile asset write " + remote, lambda remote=remote: api.exists(remote))
                if not exists_now:
                    raise
                write_result = {"response_lost": True}
            meta = retry("verify asset " + remote, lambda remote=remote: api.hash(remote))
            if meta.get("sha256") != state["sha256"] or meta.get("size") != len(image_data[remote]):
                raise RuntimeError("Asset SHA-256/size verification failed: " + remote)
            state["write_result"] = {
                "written": True, "bytes": meta.get("size"), "sha256": meta.get("sha256"),
                "response_lost": write_result.get("response_lost", False)
            }
        else:
            meta = retry("recheck asset " + remote, lambda remote=remote: api.hash(remote))
            state["write_result"] = {"written": False, "bytes": meta.get("size"), "sha256": meta.get("sha256")}
        state["verified"] = True

    # Compare-and-swap upload creates a private backup on the hosting side.
    upload = None
    try:
        upload = api.upload_file(
            TARGET, io.BytesIO(candidate_bytes), overwrite=True,
            expected_target_sha256=BASE_ROUTER_SHA, create_parents=False, chunk_bytes=1024 * 1024
        )
    except SiteUploadInterruptedError as exc:
        report["upload_id"] = exc.upload_id
        for attempt in range(1, 5):
            try:
                upload = api.resume_upload(exc.upload_id, io.BytesIO(candidate_bytes), chunk_bytes=1024 * 1024)
                break
            except SiteUploadInterruptedError as retry_exc:
                report.setdefault("resume_attempts", []).append({
                    "attempt": attempt, "received_bytes": retry_exc.received_bytes,
                    "error_type": type(retry_exc).__name__
                })
                current = retry("check router after interrupted upload", lambda: api.hash(TARGET), attempts=3)
                if current.get("sha256") == candidate_sha:
                    router_written = True
                    report["router_upload"] = {"committed": True, "commit_response_lost": True, "sha256": candidate_sha}
                    break
                if attempt == 4:
                    raise
                time.sleep(min(attempt * 3, 8))
        if not router_written and upload is None:
            raise RuntimeError("Could not resume the interrupted router upload.")
    except Exception:
        current = retry("check router after upload error", lambda: api.hash(TARGET), attempts=3)
        if current.get("sha256") == candidate_sha:
            router_written = True
            report["router_upload"] = {"committed": True, "commit_response_lost": True, "sha256": candidate_sha}
        else:
            raise

    if upload is not None:
        backup_id = upload.get("backup")
        router_written = upload.get("committed") is True and upload.get("sha256") == candidate_sha
        report["router_upload"] = {
            "committed": router_written, "bytes": upload.get("bytes"),
            "sha256": upload.get("sha256"), "backup_created": bool(backup_id)
        }
        if not router_written or not backup_id:
            raise RuntimeError("Site Handler did not confirm both the router commit and private backup ID.")
        report["router_backup"] = backup_id

    installed = retry("verify installed router", lambda: api.hash(TARGET))
    report["router_after_sha256"] = installed.get("sha256")
    if installed.get("sha256") != candidate_sha:
        raise RuntimeError("The installed router SHA-256 differs from the reviewed candidate.")

    browser_result = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        response = page.goto(PAGE_URL, wait_until="domcontentloaded", timeout=60000)
        browser_result["http_status"] = response.status if response else None
        if not response or response.status != 200:
            browser.close()
            raise RuntimeError("The published fence-profile service page did not return HTTP 200.")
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
            related_links:Array.from(document.querySelectorAll('#wood-fence-related a[href]')).map(a=>a.getAttribute('href')),
            viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "wood-fence-desktop.png"), full_page=True)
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
            raise RuntimeError("One or more generated images failed HTTP/content-type verification.")
        related_checks = []
        for href in desktop["related_links"]:
            link_response = page.request.get(urljoin(BASE_URL, href), timeout=20000)
            related_checks.append({"href": href, "status": link_response.status})
        browser_result["related_link_checks"] = related_checks
        if len(related_checks) < 3 or any(x["status"] != 200 for x in related_checks):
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
        page.screenshot(path=str(OUT / "wood-fence-mobile.png"), full_page=True)
        browser.close()
        if mobile["horizontal_overflow"]:
            raise RuntimeError("The mobile layout has horizontal overflow.")

    report["browser_qa"] = browser_result
    report["status"] = "success"
    report["site_files_modified"] = created_assets + ["site-page-router.php"]
    report["robots_preserved"] = "noindex,follow"
    report["sitemap_modified"] = False
    report["database_modified"] = False
    save_report()
    print("WOOD_FENCE_DEPLOYMENT=SUCCESS")
    print(json.dumps({
        "page_url": PAGE_URL, "router_sha256": report["router_after_sha256"],
        "backup_created": bool(report.get("router_backup")), "images": len(report["images"]),
        "http_status": browser_result.get("http_status"),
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
    if api is not None and not router_written:
        for path in created_assets:
            try:
                api.delete(path)
            except Exception:
                pass
    report["site_files_modified"] = created_assets + (["site-page-router.php"] if router_written else [])
    report["database_modified"] = False
    save_report()
    print("WOOD_FENCE_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
