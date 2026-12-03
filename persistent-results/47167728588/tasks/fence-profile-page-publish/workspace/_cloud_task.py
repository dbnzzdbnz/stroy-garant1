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
PAGE_URL = BASE_URL + "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-proflista/"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "cc8aa01744e2415a387624eb0689a12469cf4b6e2d0f8fc26d25ab0cb4d22978"
SLUG = "demontazh-zabora-iz-proflista"
EXPECTED_PATH = "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-proflista/"
ASSETS = [
    ("fence-profile-overview.webp", "assets/fence-profile-overview.webp",
     "Забор из профилированного металлического листа на участке перед демонтажом"),
    ("fence-profile-sheet-removal.webp", "assets/fence-profile-sheet-removal.webp",
     "Аккуратное снятие профилированных листов с горизонтальных лаг ограждения"),
    ("fence-profile-posts-foundation.webp", "assets/fence-profile-posts-foundation.webp",
     "Демонтаж опорного столба и бетонного основания ограждения"),
    ("fence-profile-sorted-materials.webp", "assets/fence-profile-sorted-materials.webp",
     "Разобранные листы профнастила, металлические лаги и элементы ограждения, отсортированные на площадке"),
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
    (OUT / "fence-profile-deployment-report.json").write_text(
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
    if SLUG in source_text:
        raise RuntimeError("The target slug already has a router branch; refusing to add a duplicate.")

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
        ("demontazh-derevyannogo-zabora", "Демонтаж деревянного забора"),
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

    branch = r"""    if (($service['slug'] ?? '') === 'demontazh-zabora-iz-proflista') {
        $pageTitle = "Демонтаж забора из профлиста — разборка ограждения | Строй Гарант";
        $pageDescription = "Демонтаж забора из профлиста: снятие листов и крепежа, разборка лаг, извлечение опор и удаление основания по необходимости. Состав работ определяют после осмотра участка.";
        $pageHeroTitle = "Демонтаж забора из профлиста";
        $pageHeroEyebrow = "СНОС И ДЕМОНТАЖ · ОГРАЖДЕНИЯ";
        $pageHeroIntro = "Разборку ограждения планируют с учётом состояния профилированных листов, способа крепления, конструкции лаг и опор, а также того, какие элементы нужно сохранить.";
        $pageHeroImage = "/assets/fence-profile-overview.webp";
        $pageSocialImage = $pageHeroImage;
        $pageRobots = 'noindex,follow';
        $pageCanonicalUrl = 'https://' . $host . $service['url'];
        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "Демонтаж забора из профлиста", 'serviceType' => "Демонтаж металлического ограждения из профилированного листа", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];
        $main = <<<'SGFENCEPROFILE'
<main>
<p>Забор из профлиста состоит не только из наружных листов. Обычно ограждение включает крепёж, горизонтальные лаги, вертикальные стойки и опоры в грунте или бетонном основании. Поэтому до начала разборки важно определить, какие части снимаются, требуется ли извлекать столбы и нужно ли удалять бетонные элементы. От этого зависит последовательность работ и способ обращения с материалами.</p>
<div class="service-gallery">
<figure><img src="/assets/fence-profile-overview.webp" alt="Забор из профилированного металлического листа на участке перед демонтажом" width="512" height="512" loading="eager" decoding="async"><figcaption>Конструкция ограждения и линия демонтажа до начала работ</figcaption></figure>
<figure><img src="/assets/fence-profile-sheet-removal.webp" alt="Аккуратное снятие профилированных листов с горизонтальных лаг ограждения" width="512" height="512" loading="lazy" decoding="async"><figcaption>Снятие листов и доступ к крепёжным элементам</figcaption></figure>
<figure><img src="/assets/fence-profile-posts-foundation.webp" alt="Демонтаж опорного столба и бетонного основания ограждения" width="512" height="512" loading="lazy" decoding="async"><figcaption>Работа с опорами и основанием по согласованному объёму</figcaption></figure>
<figure><img src="/assets/fence-profile-sorted-materials.webp" alt="Разобранные листы профнастила, металлические лаги и элементы ограждения, отсортированные на площадке" width="512" height="512" loading="lazy" decoding="async"><figcaption>Разделение снятых элементов перед дальнейшим использованием или вывозом</figcaption></figure>
</div>
<h2>Когда демонтируют забор из профлиста</h2>
<p>Разборка может потребоваться, если ограждение деформировано, листы повреждены коррозией или ветром, опоры расшатались, меняется планировка участка либо на месте забора планируется новое ограждение, въезд или строительные работы. Иногда требуется снять только отдельный пролёт, например для расширения проезда или доступа к коммуникациям. Полный демонтаж не всегда необходим: объём выбирают по состоянию конструкции и задаче владельца участка.</p>
<h2>Из чего состоит конструкция ограждения</h2>
<p>Перед разборкой осматривают профилированные листы, саморезы или заклёпки, горизонтальные металлические лаги, стойки, крепления и основание опор. Столбы могут быть закреплены непосредственно в грунте, в отдельных бетонных основаниях или в общей ленте. Ворота, калитки, освещение, автоматика и кабели учитываются отдельно, если они присутствуют на линии ограждения.</p>
<p>Способ крепления и состояние металла влияют на то, получится ли снять элементы целыми. Закисший крепёж, коррозия, деформация листов и скрытые усиления могут потребовать другого инструмента или поэтапной разборки.</p>
<h2>Что может входить в демонтаж</h2>
<ul>
<li>Обследование линии забора и определение границ участка, сохраняемых конструкций и безопасной рабочей зоны.</li>
<li>Снятие профилированных листов и крепежа с пролётов.</li>
<li>Разборка горизонтальных лаг, соединителей и металлических кронштейнов.</li>
<li>Демонтаж ворот, калитки и отдельных секций, если это включено в согласованный объём.</li>
<li>Извлечение стоек и опор из грунта либо разборка бетонных оснований.</li>
<li>Сортировка материалов, погрузка и вывоз — если эти операции предусмотрены сметой.</li>
</ul>
<h2>Как проходит снятие листов и лаг</h2>
<p>Сначала определяют последовательность работы по пролётам и проверяют, нет ли на ограждении кабелей, светильников или оборудования. Затем освобождают крепёж и снимают листы, не допуская их неконтролируемого падения или повреждения соседних секций. После снятия наружного заполнения становятся доступны лаги, соединения и опорные узлы. Их разбирают с учётом устойчивости оставшейся части забора.</p>
<p>Если часть листов планируется использовать повторно, это следует обозначить до начала работ. Возможность сохранить их зависит от коррозии, состояния кромок, формы профиля и способа крепления. Демонтаж с сохранением материала требует более аккуратной разборки и отдельного места для складирования.</p>
<h2>Извлечение опор и демонтаж основания</h2>
<p>После снятия секций определяют способ удаления стоек. В зависимости от конструкции их могут извлекать после локальной разработки грунта, освобождать от отдельных бетонных оснований или демонтировать вместе с фрагментами общей ленты. Способ выбирают по глубине и размеру основания, типу грунта, доступу техники и близости сохраняемых дорожек, построек и коммуникаций.</p>
<p>Удаление бетона не следует автоматически включать в снятие листов: это отдельная операция, которая влияет на объём, инструмент и обращение с отходами. Если требуется оставить основания на месте или убрать только выступающие части, это фиксируют до начала работ.</p>
<h2>Полный или частичный демонтаж</h2>
<p>При частичной разборке снимают выбранные пролёты, секции или отдельные элементы, сохраняя остальную конструкцию. Такой вариант может быть нужен для прохода техники, ремонта коммуникаций или изменения въезда. Полный демонтаж предполагает разборку всей согласованной линии, включая опоры и основание в том объёме, который указан в задании.</p>
<p>До начала работ отмечают границы участка, места примыкания к соседнему ограждению и элементы, которые нельзя задеть. Это особенно важно у ворот, подпорных конструкций, дорожек и инженерных сетей.</p>
<h2>Сортировка материалов и вывоз</h2>
<p>Снятые листы, металлические лаги, стойки, крепёж и бетонные фрагменты целесообразно разделить по видам. Это упрощает дальнейшую транспортировку и позволяет отдельно определить, какие элементы сохраняются для владельца. Погрузка, контейнеры, транспортировка и приём отходов должны быть перечислены в согласованном составе работ: наличие этих операций не следует подразумевать автоматически.</p>
<h2>От чего зависит стоимость демонтажа</h2>
<p>На расчёт влияют длина и высота забора, число пролётов, состояние листов и крепежа, материал и шаг стоек, способ устройства опор, наличие общей бетонной ленты, доступ к линии, необходимость ручной разборки, сохранение отдельных элементов, работа с воротами и калитками, а также погрузка и вывоз. Если на участке есть уклон, плотные насаждения, узкий проезд или близкие коммуникации, эти условия также учитываются при оценке.</p>
<p>Чтобы сравнить предложения, важно сопоставлять одинаковый состав: только снятие заполнения или полный демонтаж с опорами, основаниями, погрузкой и вывозом.</p>
<h2>Что подготовить для предварительной оценки</h2>
<p>Полезно предоставить примерную длину и высоту ограждения, фотографии всей линии и нескольких типовых пролётов, снимки стоек и их основания, сведения о воротах и калитке, а также ширину подъезда. Отдельно укажите, какие элементы нужно оставить целыми, требуется ли извлечь бетонные основания и что должно остаться после завершения работ.</p>
<h2>Связанные услуги</h2>
<ul id="fence-demolition-related">
__RELATED_HTML__
</ul>
<h2>Частые вопросы</h2>
<details><summary>Можно ли снять профлист, не демонтируя столбы?</summary><p>Да, если задача ограничена заполнением пролётов и стойки с лагами должны остаться. Границы работ и состояние сохраняемых частей определяют до разборки.</p></details>
<details><summary>Можно ли сохранить листы для повторного использования?</summary><p>Это зависит от коррозии, деформаций и способа крепления. Возможность сохранить материал оценивают при осмотре; аккуратное снятие лучше предусмотреть заранее.</p></details>
<details><summary>Обязательно ли удалять бетонные основания?</summary><p>Нет, это зависит от дальнейшего использования участка и согласованного результата. Снятие листов, извлечение стоек и удаление бетона являются разными по объёму операциями.</p></details>
<details><summary>Что делать с воротами и калиткой?</summary><p>Их включают в перечень отдельно. До начала работ уточняют, требуется ли снять створки, стойки, замки, автоматику и кабельные линии.</p></details>
<details><summary>Можно ли разобрать только один пролёт?</summary><p>Частичный демонтаж возможен, если соседние секции и опоры можно безопасно сохранить. Место разборки и временное закрепление оставшихся элементов определяют на площадке.</p></details>
<details><summary>Входит ли вывоз металла и бетонных фрагментов в стоимость?</summary><p>Это зависит от согласованного состава. Погрузку, транспортировку, контейнеры и приём отходов указывают отдельно, чтобы было понятно, какие операции включены.</p></details>
<details><summary>Нужно ли заранее сообщить о подземных коммуникациях?</summary><p>Да. Известные кабели, трубы, дренаж и другие сети следует обозначить до начала работ. При необходимости их расположение уточняют до разработки грунта возле опор.</p></details>
<details><summary>Какие фотографии помогут оценить объём?</summary><p>Подойдут общий вид забора, несколько снимков крепления листов к лагам, основания стоек, ворот и подъезда. По фотографиям можно подготовить предварительные вопросы, а окончательный состав уточняют после осмотра.</p></details>
<h2>Запросить расчёт</h2>
<p>Чтобы обсудить демонтаж забора из профлиста, подготовьте фотографии ограждения и сообщите его примерную длину, высоту, состояние опор и желаемый результат. После оценки можно определить, какие элементы снимаются, требуется ли удаление оснований и какие операции с материалами нужно включить в смету.</p>
<p><a href="/kontakty/">Связаться и обсудить объект</a></p>
</main>
SGFENCEPROFILE;
    }
"""
    branch = branch.replace("__RELATED_HTML__", related_html)
    source_text = source_text.replace(anchor, branch + "\n" + anchor, 1)
    candidate_bytes = source_text.encode("utf-8")
    candidate_sha = sha(candidate_bytes)
    candidate_path = OUT / "site-page-router-fence-profile-candidate.php"
    candidate_path.write_bytes(candidate_bytes)
    php = shutil.which("php")
    if not php:
        raise RuntimeError("PHP CLI is not available; refusing the production write.")
    lint = subprocess.run([php, "-l", str(candidate_path)], capture_output=True, text=True, timeout=90)
    report["php_lint"] = {"exit_code": lint.returncode, "stdout": lint.stdout.strip(), "stderr": lint.stderr.strip()}
    if lint.returncode != 0:
        raise RuntimeError("Candidate PHP failed php -l.")
    if source_text.count(SLUG) != 1 or "Землечист" in branch or "70 000" in branch or "2 880" in branch:
        raise RuntimeError("Candidate branch uniqueness or legacy-content validation failed.")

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
    sheet_path = OUT / "fence-profile-contact-sheet.png"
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
            related_links:Array.from(document.querySelectorAll('#fence-demolition-related a[href]')).map(a=>a.getAttribute('href')),
            viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "fence-profile-desktop.png"), full_page=True)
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
        page.screenshot(path=str(OUT / "fence-profile-mobile.png"), full_page=True)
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
    print("FENCE_PROFILE_DEPLOYMENT=SUCCESS")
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
    print("FENCE_PROFILE_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
