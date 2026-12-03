from __future__ import annotations
import os, sys, json, hashlib, base64, io, shutil, subprocess, urllib.request, urllib.error, html, re
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

try:
    from PIL import Image
except ModuleNotFoundError:
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "Pillow"],
                   check=True, timeout=240, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    from PIL import Image

from playwright.sync_api import sync_playwright

OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
ROOT = Path(".")
BASE_URL = "https://stroy-garant1.ru"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "ca4c0b97d83044f5e78e1da65c76210baf8f0d5771a2722dd41ca2008b6169fc"
SLUG = "demontazhnye-raboty-zimoy"
EXPECTED_PATH = "/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazhnye-raboty-zimoy/"
IMAGE_SPECS = [
    ("winter-demolition-site-overview.webp", "assets/winter-demolition-site-overview.webp",
     "Зимний демонтаж старого частного строения на подготовленной площадке"),
    ("winter-demolition-cleared-access.webp", "assets/winter-demolition-cleared-access.webp",
     "Расчищенный зимой подъезд и рабочая зона для демонтажной техники"),
    ("winter-demolition-disassembly.webp", "assets/winter-demolition-disassembly.webp",
     "Поэтапная разборка деревянных конструкций здания в зимний период"),
    ("winter-demolition-debris-removal.webp", "assets/winter-demolition-debris-removal.webp",
     "Сортировка строительных материалов после зимнего демонтажа"),
]
report = {
    "status": "running", "repository": "dbnzzdbnz/stroy-garant1",
    "page_slug": SLUG, "page_url": None, "database_modified": False,
    "robots_policy": "preserved_noindex_follow", "sitemap_modified": False,
    "credentials_emitted": False, "image_provider": "Crazyrouter",
    "image_model": "gpt-image-2.5-flare", "images": [],
    "router_backup": None, "rollback": None, "browser_qa": {}
}
api = None
created_assets = []
router_written = False
backup_id = None
candidate_sha = None
base_sha = None

def save_report():
    (OUT / "winter-demolition-deployment-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

def sha256(raw):
    return hashlib.sha256(raw).hexdigest()

def service_index(registry):
    services = {}
    groups = {}
    categories = {}
    for category in registry.get("categories", []):
        categories[category.get("slug")] = category
        for group in category.get("groups", []):
            groups[group.get("slug")] = group
            for service in group.get("services", []):
                services[service.get("slug")] = service
    return categories, groups, services

try:
    # Validate that the source router in this task is exactly the version currently on the site.
    source_bytes = (ROOT / "input" / "current-site-page-router.php").read_bytes()
    base_sha = sha256(source_bytes)
    report["source_router_sha256"] = base_sha
    if base_sha != BASE_ROUTER_SHA:
        raise RuntimeError("The reviewed source router is not the expected live version.")
    api = SiteFilesApiClient.from_environment()
    ping = api.ping()
    handler_caps = api.handler_capabilities()
    caps = api.capabilities(refresh=True)
    features = caps.get("features", {}) if isinstance(caps, dict) else {}
    report["site_handler"] = {
        "reachable": isinstance(ping, dict),
        "handler_version": (handler_caps.get("capabilities", {}).get("handler", {}).get("version")
                            if isinstance(handler_caps, dict) else None),
        "resumable_upload": features.get("resumable_upload") is True,
        "sha256": features.get("sha256") is True,
    }
    if features.get("resumable_upload") is not True or features.get("sha256") is not True:
        raise RuntimeError("Site Handler lacks the required file upload or SHA-256 capability.")
    live_meta = api.hash(TARGET)
    live_sha = live_meta.get("sha256")
    report["router_before_sha256"] = live_sha
    if live_sha != BASE_ROUTER_SHA:
        raise RuntimeError("The live PHP router changed after the previous publication; refusing to overwrite.")

    registry_bytes = api.read_bytes("service-pages.json")
    registry = json.loads(registry_bytes.decode("utf-8-sig"))
    categories, groups, services = service_index(registry)
    service = services.get(SLUG)
    if not isinstance(service, dict):
        raise RuntimeError("The winter-demolition service is missing from the live service registry.")
    page_path = service.get("url")
    if page_path != EXPECTED_PATH:
        raise RuntimeError("The service registry URL differs from the previously audited page URL.")
    page_url = urljoin(BASE_URL, page_path.lstrip("/"))
    report["page_url"] = page_url
    report["service_registry_title"] = service.get("title")

    # The route does not yet have a dedicated content branch.
    source_text = source_bytes.decode("utf-8")
    route_marker = "demontazhnye-raboty-zimoy"
    if route_marker in source_text:
        raise RuntimeError("The source router already contains the target slug; a targeted edit is no longer safe.")
    anchor = "    if (($service['slug'] ?? '') === 'snos-starykh-domov') {"
    if source_text.count(anchor) != 1:
        raise RuntimeError("Could not uniquely locate the neighbouring demolition route for a safe insertion.")

    related_candidates = [
        ("snos-starykh-domov", "Снос старых домов"),
        ("demontazh-fundamenta", "Демонтаж фундамента"),
        ("demontazh-zaborov", "Демонтаж заборов"),
    ]
    related = []
    for related_slug, label in related_candidates:
        item = services.get(related_slug)
        if isinstance(item, dict) and isinstance(item.get("url"), str) and item["url"].startswith("/"):
            related.append((item["url"], label))
    group = groups.get("demontazh-domov-i-sooruzheniy")
    if isinstance(group, dict) and isinstance(group.get("url"), str) and group["url"].startswith("/"):
        related.insert(0, (group["url"], "Демонтаж домов и сооружений"))
    category = categories.get("snos-i-demontazh")
    if isinstance(category, dict) and isinstance(category.get("url"), str) and category["url"].startswith("/"):
        related.append((category["url"], "Все услуги по сносу и демонтажу"))
    # Deduplicate while preserving the order returned by the live registry.
    seen = set()
    related = [(u, t) for u, t in related if not (u in seen or seen.add(u))]
    if len(related) < 2:
        raise RuntimeError("The live registry did not provide enough verified related demolition pages.")
    report["related_pages_from_registry"] = [{"url":u,"label":t} for u,t in related]
    related_html = "\n".join(
        '<li><a href="' + html.escape(u, quote=True) + '">' + html.escape(t) + '</a></li>'
        for u, t in related
    )

    # Build a route-specific body only; the site's shared header, footer and route wrapper remain untouched.
    branch = r"""    if (($service['slug'] ?? '') === 'demontazhnye-raboty-zimoy') {
        $pageTitle = "Демонтажные работы зимой — подготовка и снос зданий | Строй Гарант";
        $pageDescription = "Демонтаж зданий зимой: оценка конструкции и грунта, подготовка подъезда, расчистка снега, освещение, поэтапная разборка и вывоз материалов. Состав работ определяют после осмотра.";
        $pageHeroTitle = "Демонтажные работы зимой";
        $pageHeroEyebrow = "СНОС И ДЕМОНТАЖ · ЗИМНИЕ РАБОТЫ";
        $pageHeroIntro = "Работы в холодный сезон требуют оценки конструкции, снежного покрова, доступа техники, состояния грунта и безопасной последовательности демонтажа.";
        $pageHeroImage = "/assets/winter-demolition-site-overview.webp";
        $pageSocialImage = $pageHeroImage;
        $pageRobots = 'noindex,follow';
        $pageCanonicalUrl = 'https://' . $host . $service['url'];
        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "Демонтажные работы зимой", 'serviceType' => "Демонтажные работы зимой", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];
        $main = <<<'SGWINTER'
<main>
<p>Зимний демонтаж возможен, если состояние строения, доступ к площадке, погода и устойчивость основания позволяют организовать безопасное выполнение работ. Сам по себе мороз не делает снос проще или дешевле: он меняет условия проезда, свойства грунта, работу оборудования и требования к подготовке территории. Способ разборки выбирают после осмотра здания и участка.</p>
<div class="service-gallery">
<figure><img src="/assets/winter-demolition-site-overview.webp" alt="Зимний демонтаж старого частного строения на подготовленной площадке" width="512" height="512" loading="eager" decoding="async"><figcaption>Общий вид площадки и строения до начала демонтажа</figcaption></figure>
<figure><img src="/assets/winter-demolition-cleared-access.webp" alt="Расчищенный зимой подъезд и рабочая зона для демонтажной техники" width="512" height="512" loading="lazy" decoding="async"><figcaption>Расчистка подъезда и организация безопасной рабочей зоны</figcaption></figure>
<figure><img src="/assets/winter-demolition-disassembly.webp" alt="Поэтапная разборка деревянных конструкций здания в зимний период" width="512" height="512" loading="lazy" decoding="async"><figcaption>Контролируемая разборка конструкций в установленной последовательности</figcaption></figure>
<figure><img src="/assets/winter-demolition-debris-removal.webp" alt="Сортировка строительных материалов после зимнего демонтажа" width="512" height="512" loading="lazy" decoding="async"><figcaption>Сортировка материалов и подготовка к вывозу</figcaption></figure>
</div>
<h2>Когда планируют демонтаж зимой</h2>
<p>Зимний период не является автоматическим запретом на демонтаж. Решение принимают с учётом типа строения, материалов стен и перекрытий, состояния несущих элементов, соседних объектов, расположения инженерных сетей и возможности безопасного подъезда. Для деревянных, кирпичных, металлических и смешанных конструкций применяются разные способы разборки.</p>
<p>До начала работ важно определить, какие части строения демонтируются, требуется ли разбирать фундамент, что должно остаться на участке и где можно разместить технику, контейнеры и временно складируемые материалы.</p>
<h2>Что меняется при работе в холодный сезон</h2>
<ul>
<li><strong>Снег и наледь.</strong> Снежный покров скрывает неровности и препятствия, а скользкие участки усложняют передвижение людей и техники. Рабочую зону и подъезд оценивают до завоза оборудования.</li>
<li><strong>Температура.</strong> На морозе меняются условия эксплуатации механизмов и поведение отдельных материалов. Допустимые режимы определяют по характеристикам оборудования и принятой технологии.</li>
<li><strong>Грунт.</strong> Промерзание влияет на разработку основания и проходимость транспорта. Замёрзший грунт не означает, что площадка выдержит любую нагрузку: оцениваются рельеф, влажность, глубина промерзания и состояние подъездов.</li>
<li><strong>Освещённость.</strong> Короткий световой день требует заранее продумать освещение рабочих зон, проходов и мест погрузки.</li>
</ul>
<h2>Подготовка площадки и коммуникаций</h2>
<p>Перед демонтажом осматривают строение, прилегающую территорию и подъезды. Уточняют границы рабочей зоны, расстояние до соседних зданий, ограждений, деревьев и линий коммуникаций. Отдельно согласуют отключение электричества, газа, воды и других сетей с уполномоченными организациями. Нельзя начинать разборку, исходя только из предположения, что коммуникации не используются.</p>
<p>В зимних условиях дополнительно планируют расчистку снега, устранение скользких участков, защиту сохраняемых элементов, освещение и место для безопасного складирования материалов. Объём подготовительных работ фиксируется в смете отдельно, если он влияет на стоимость.</p>
<h2>Последовательность разборки строения</h2>
<p>Технологию выбирают по материалу, этажности, состоянию и расположению здания. При поэлементной разборке определяют последовательность снятия кровли, перекрытий и стен, не допуская неконтролируемого падения конструкций. Неустойчивые элементы предварительно закрепляют либо удаляют предусмотренным способом. Разборка нескольких ярусов по одной вертикали одновременно не допускается.</p>
<p>При работе на высоте предусматривают безопасный доступ и защиту работников от падения. Во время гололёда, плохой видимости и других погодных условий, при которых нельзя обеспечить безопасность, отдельные операции приостанавливают до устранения риска. Способ механизированного демонтажа и положение техники выбирают с учётом зоны возможного падения элементов.</p>
<h2>Демонтаж фундамента и работа с грунтом</h2>
<p>Разборка надземной части и удаление фундамента — разные по составу и трудоёмкости задачи. До вскрытия основания оценивают его тип, глубину, материал, наличие подземных коммуникаций и влияние работ на соседние строения. Если рядом остаётся здание, необходимо предусмотреть меры, исключающие потерю устойчивости его основания.</p>
<p>Промёрзший грунт может потребовать отдельного способа разработки и дополнительной подготовки. Метод выбирают по фактической глубине промерзания, типу грунта, площади работ и применяемой технике. Обратную засыпку, планировку и вывоз грунта указывают в составе работ отдельно.</p>
<h2>Сортировка и вывоз материалов</h2>
<p>После разборки материалы разделяют по типу и состоянию: пригодные для повторного использования элементы, древесину, металл, кирпич, бетон и смешанные отходы. Порядок погрузки и вывоза согласуют заранее, чтобы контейнеры и транспорт не перекрывали подъезд и не мешали работе на площадке.</p>
<p>В смете отдельно фиксируют, входят ли в неё погрузка, контейнеры, транспортировка и приём отходов. Наличие снега и наледи может влиять на размещение контейнера и доступ транспорта.</p>
<h2>Как организуют зимний демонтаж</h2>
<ol>
<li>Получают исходные сведения о строении, участке, коммуникациях и желаемом результате.</li>
<li>Проводят осмотр и определяют объём разборки, состояние конструкций и ограничения площадки.</li>
<li>Подбирают способ демонтажа, технику, меры защиты и последовательность операций.</li>
<li>Согласуют расчистку, освещение, отключение сетей и порядок обращения с материалами.</li>
<li>Выполняют демонтаж по утверждённой схеме с контролем рабочей зоны и погодных условий.</li>
<li>После завершения проверяют площадку и фиксируют отдельно согласованные работы по вывозу, фундаменту и планировке.</li>
</ol>
<h2>От чего зависит стоимость</h2>
<p>Стоимость определяют после оценки конкретного объекта. На неё влияют материал и размеры строения, этажность, состояние конструкций, близость соседних объектов, доступ для техники, необходимость ручной разборки, объём работ с фундаментом, расчистка снега, освещение, погрузка и вывоз отходов. Зимние условия могут как облегчить отдельные операции, так и добавить подготовительные расходы.</p>
<p>Корректно сравнивать предложения можно только при одинаковом составе работ: важно понимать, включены ли демонтаж основания, погрузка, контейнеры, вывоз и окончательная очистка участка.</p>
<h2>Что подготовить для предварительной оценки</h2>
<p>Для первичного расчёта полезны адрес или расположение объекта, фотографии здания со всех сторон, примерные размеры и этажность, материал стен и кровли, сведения о фундаменте, информация об отключении коммуникаций, ширина въезда и фотографии подъездных путей. Зимой дополнительно указывают состояние площадки, снежный покров и возможные ограничения для транспорта.</p>
<p>Если часть ограждений, дорожек, деревьев или соседних построек нужно сохранить, это следует отметить до осмотра. Чем точнее исходные сведения, тем проще определить состав работ и перечень вопросов, которые необходимо проверить на месте.</p>
<h2>Связанные услуги</h2>
<ul id="winter-demolition-related">
__RELATED_LINKS__
</ul>
<h2>Частые вопросы</h2>
<details><summary>Можно ли демонтировать старый дом зимой?</summary><p>Возможность зависит от конструкции, состояния здания, площадки, доступа техники и погодных условий. Решение принимают после осмотра, а не только по календарному сезону.</p></details>
<details><summary>Нужно ли очищать участок от снега до начала работ?</summary><p>Подъезды, рабочие зоны и места перемещения людей и техники должны быть доступны и безопасны. Объём расчистки определяют после оценки участка.</p></details>
<details><summary>Всегда ли зимой проще подъехать тяжёлой технике?</summary><p>Нет. Промерзание может изменить проходимость, но несущая способность грунта зависит также от его состава, влажности, рельефа и состояния покрытия. Возможность проезда проверяют отдельно.</p></details>
<details><summary>Можно ли демонтировать фундамент одновременно с домом?</summary><p>Это зависит от конструкции основания, соседних строений и требований к дальнейшему использованию участка. Демонтаж фундамента следует выделить и оценить как отдельную часть работ.</p></details>
<details><summary>Что происходит, если начался снегопад или образовалась наледь?</summary><p>Работы продолжают только при возможности обеспечить безопасную видимость, проходы и устойчивое положение оборудования. При опасных погодных условиях операции приостанавливают.</p></details>
<details><summary>Входит ли вывоз строительных отходов в демонтаж?</summary><p>Это определяется согласованным составом работ. В смете следует отдельно указать погрузку, контейнеры, транспортировку и приём отходов.</p></details>
<details><summary>Почему зимний демонтаж не всегда дешевле?</summary><p>На итог влияют расчистка снега, подготовка подъездов, освещение, особенности грунта и режим эксплуатации техники. Одни условия могут упростить доступ, другие — увеличить подготовительные расходы.</p></details>
<details><summary>Какие данные нужны, чтобы оценить объект?</summary><p>Пришлите фотографии, размеры и этажность строения, материал стен и кровли, сведения о фундаменте, коммуникациях, въезде и состоянии участка. Окончательный состав работ уточняется после осмотра.</p></details>
<h2>Запросить расчёт</h2>
<p>Чтобы обсудить демонтаж в зимний период, подготовьте фотографии строения и подъездных путей, а также известные сведения о материале, размерах и коммуникациях. После оценки объекта можно определить состав работ, подготовку площадки и условия обращения с материалами.</p>
<p><a href="/kontakty/">Связаться и обсудить объект</a></p>
</main>
SGWINTER;
    }

"""
    branch = branch.replace("__RELATED_LINKS__", related_html)
    source_newline = "\r\n" if b"\r\n" in source_bytes else "\n"
    branch = branch.replace("\n", source_newline)
    candidate_text = source_text.replace(anchor, branch + anchor, 1)
    candidate_bytes = candidate_text.encode("utf-8")
    candidate_sha = sha256(candidate_bytes)
    report["candidate_router_sha256"] = candidate_sha
    report["candidate_router_bytes"] = len(candidate_bytes)
    report["candidate_route_insertions"] = 1
    report["robots_before"] = "noindex,follow"
    report["robots_after"] = "noindex,follow"
    if candidate_text.count("demontazhnye-raboty-zimoy") != 1:
        raise RuntimeError("The generated router must contain exactly one target page route branch.")
    candidate_path = OUT / "site-page-router-winter-demolition-candidate.php"
    candidate_path.write_bytes(candidate_bytes)
    php = shutil.which("php")
    if not php:
        raise RuntimeError("PHP CLI is unavailable; refusing production write.")
    lint = subprocess.run([php, "-l", str(candidate_path)], capture_output=True, text=True, timeout=90)
    report["local_php_lint"] = {"exit_code": lint.returncode, "stdout": lint.stdout.strip(), "stderr": lint.stderr.strip()}
    if lint.returncode != 0:
        raise RuntimeError("Generated PHP candidate failed php -l.")

    # Verify the original page is not being reused or populated with old-company details.
    if "Землечист" in branch or "2 880" in branch or "70 000" in branch:
        raise RuntimeError("Old-company branding or price data was detected in the new page content.")

    # Generate one genuine 2x2 image sheet with Crazyrouter. Do not log the key or API response body.
    api_key = os.environ.get("CRAZYROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("CRAZYROUTER_API_KEY is unavailable; image generation was not attempted.")
    prompt = r"""
Create ONE photorealistic construction-photography CONTACT SHEET in a perfectly square 1:1 canvas.
The sheet is an exact 2 by 2 grid of FOUR equally sized square photographs. Each photograph fills its own quadrant.
NO borders, NO gutters, NO margins, NO frames, NO central dividers, NO captions, NO typography, NO letters, NO numbers, NO logos and NO watermarks.
Keep every important object fully inside its quadrant. No object or scene crosses the central vertical or horizontal split.
All four photographs show one coherent, ordinary private residential demolition project in winter. Realistic northern-European / Russian winter conditions, overcast natural daylight, believable equipment and materials, accurate scale, documentary construction photography. Avoid cinematic destruction, flying debris, uncontrolled collapse, dramatic explosions, fire, or unsafe work practices. Workers, if present, wear plain unbranded PPE and are shown from a distance or from behind.
TOP LEFT QUADRANT: wide view of a small old private wooden house on a snowy plot prepared for controlled demolition. The site is organized and fenced, a compact excavator is positioned at a safe distance, and the building is partially dismantled in a controlled state without any falling wall or flying debris.
TOP RIGHT QUADRANT: a cleared, non-slippery access route and work zone in winter leading to a residential demolition site. Show snow cleared from a practical driveway and stable access for a truck or compact excavator; realistic tire tracks, snowbanks placed aside, no visible branding or text.
BOTTOM LEFT QUADRANT: careful, controlled manual disassembly of timber roof and wall elements of a small outbuilding in winter. Workers wear neutral PPE, work from a stable platform, with the structure supported and no hazardous simultaneous dismantling at multiple levels.
BOTTOM RIGHT QUADRANT: sorted construction materials after a controlled winter demolition: timber, masonry and metal separated in orderly piles beside an open waste container; snow-cleared ground and a clean, organized work area.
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
        raise RuntimeError("Crazyrouter rejected the winter-demolition image request with HTTP " + str(exc.code) + ".")
    except Exception as exc:
        report["image_generation"] = {"status": "request_error", "error_type": type(exc).__name__, "credentials_logged": False}
        raise RuntimeError("Crazyrouter image request failed: " + type(exc).__name__)

    if len(api_response) > 64 * 1024 * 1024:
        raise RuntimeError("Crazyrouter response exceeded the configured safety limit.")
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
        raise RuntimeError("The generated contact sheet exceeded 32 MiB.")
    from io import BytesIO
    sheet = Image.open(BytesIO(raw_image))
    sheet.load()
    actual_format = sheet.format
    if sheet.size != (1024, 1024):
        raise RuntimeError("Crazyrouter image dimensions are not 1024x1024.")
    rgb = sheet.convert("RGB")
    sheet_path = OUT / "winter-demolition-contact-sheet.png"
    rgb.save(sheet_path, format="PNG", optimize=True)
    report["image_generation"] = {
        "status": "success", "provider": "Crazyrouter", "model": "gpt-image-2.5-flare",
        "http_status": api_status, "requested_format": "PNG", "returned_format": actual_format,
        "dimensions": [1024, 1024], "api_key_value_logged": False,
        "sheet_sha256": sha256(sheet_path.read_bytes())
    }

    crop_boxes = [
        ("winter-demolition-site-overview", (0, 0, 508, 508)),
        ("winter-demolition-cleared-access", (516, 0, 1024, 508)),
        ("winter-demolition-disassembly", (0, 516, 508, 1024)),
        ("winter-demolition-debris-removal", (516, 516, 1024, 1024)),
    ]
    image_data = {}
    for i, (filename, remote_path, alt) in enumerate(IMAGE_SPECS):
        name, bounds = crop_boxes[i]
        cell = rgb.crop(bounds).resize((512, 512), Image.Resampling.LANCZOS)
        webp_path = OUT / (filename)
        cell.save(webp_path, format="WEBP", quality=88, method=6)
        with Image.open(webp_path) as check:
            check.load()
            if check.format != "WEBP" or check.size != (512, 512):
                raise RuntimeError("Generated WEBP did not pass format/dimensions validation: " + filename)
        raw = webp_path.read_bytes()
        digest = sha256(raw)
        image_data[remote_path] = raw
        report["images"].append({
            "filename": filename, "remote_path": remote_path, "alt": alt,
            "dimensions": [512, 512], "bytes": len(raw), "sha256": digest
        })
    if len(report["images"]) != 4:
        raise RuntimeError("The image set does not contain exactly four assets.")

    # Preflight all four asset destinations before the first site write.
    asset_states = []
    for filename, remote_path, alt in IMAGE_SPECS:
        expected = sha256(image_data[remote_path])
        if api.exists(remote_path):
            current = api.hash(remote_path)
            if current.get("sha256") != expected:
                raise RuntimeError("An existing image path contains different content; no site file was changed: " + remote_path)
            asset_states.append({"path": remote_path, "state": "already_correct", "sha256": expected})
        else:
            asset_states.append({"path": remote_path, "state": "missing", "sha256": expected})
    report["asset_preflight"] = asset_states

    # Write only the four new page-specific image assets.
    for state in asset_states:
        remote_path = state["path"]
        if state["state"] == "missing":
            api.write_bytes(remote_path, image_data[remote_path], create_parents=True)
            created_assets.append(remote_path)
        actual = api.hash(remote_path)
        if actual.get("sha256") != state["sha256"] or actual.get("size") != len(image_data[remote_path]):
            raise RuntimeError("Remote asset SHA-256/size verification failed: " + remote_path)

    # Replace only the site router, using the exact preflight SHA and automatic private backup.
    upload = api.upload_file(
        TARGET, io.BytesIO(candidate_bytes), overwrite=True,
        expected_target_sha256=BASE_ROUTER_SHA, create_parents=False, chunk_bytes=1024 * 1024
    )
    backup_id = upload.get("backup")
    router_written = upload.get("committed") is True and upload.get("sha256") == candidate_sha
    report["router_upload"] = {
        "committed": upload.get("committed") is True, "bytes": upload.get("bytes"),
        "sha256": upload.get("sha256"), "backup_created": bool(backup_id)
    }
    if not router_written or not backup_id:
        now = api.hash(TARGET)
        if now.get("sha256") == candidate_sha:
            router_written = True
        raise RuntimeError("Site Handler did not fully confirm the PHP commit and automatic private backup.")
    report["router_backup"] = backup_id
    installed = api.hash(TARGET)
    report["router_after_sha256"] = installed.get("sha256")
    if installed.get("sha256") != candidate_sha:
        raise RuntimeError("The live router SHA-256 does not match the candidate.")

    # Browser QA: system Chrome is already installed by the Cloud Sandbox workflow.
    browser_result = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        response = page.goto(page_url, wait_until="domcontentloaded", timeout=60000)
        browser_result["http_status"] = response.status if response else None
        if not response or response.status != 200:
            browser.close()
            raise RuntimeError("The winter-demolition page did not return HTTP 200.")
        page.wait_for_load_state("networkidle", timeout=30000)
        gallery = page.locator("main .service-gallery img")
        gallery.first.wait_for(state="attached", timeout=15000)
        for idx in range(gallery.count()):
            gallery.nth(idx).scroll_into_view_if_needed()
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
        canonical_ok = bool(desktop["canonical"]) and desktop["canonical"].rstrip("/") == page_url.rstrip("/")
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
            raise RuntimeError("Winter-demolition page failed structural, metadata, robots or gallery QA.")
        asset_http = []
        for state in asset_states:
            url = urljoin(BASE_URL, "/" + state["path"])
            check = page.request.get(url, timeout=30000)
            asset_http.append({"url":url,"status":check.status,"content_type":check.headers.get("content-type")})
        browser_result["asset_http"] = asset_http
        if any(x["status"] != 200 for x in asset_http):
            browser.close()
            raise RuntimeError("One or more winter-demolition images did not return HTTP 200.")
        related_checks = []
        for href in desktop["related_links"]:
            link_response = page.request.get(urljoin(BASE_URL, href), timeout=20000)
            related_checks.append({"href":href,"status":link_response.status})
        browser_result["related_link_checks"] = related_checks
        if len(related_checks) < 2 or any(x["status"] != 200 for x in related_checks):
            browser.close()
            raise RuntimeError("One or more related demolition links failed HTTP verification.")
        page.set_viewport_size({"width":390,"height":844})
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
    report["site_files_modified"] = created_assets + [TARGET]
    report["robots_preserved"] = "noindex,follow"
    report["sitemap_modified"] = False
    report["database_modified"] = False
    save_report()
    print("WINTER_DEMOLITION_DEPLOYMENT=SUCCESS")
    print(json.dumps({
        "page_url":page_url, "router_sha256":report["router_after_sha256"],
        "backup_created":bool(backup_id), "images":len(report["images"]),
        "http_status":browser_result.get("http_status"),
        "h1_count":len(browser_result["desktop"]["h1"]),
        "h2_count":len(browser_result["desktop"]["h2"]),
        "faq_count":browser_result["desktop"]["faq_count"],
        "asset_http":[x["status"] for x in browser_result["asset_http"]],
        "related_links":len(browser_result["related_link_checks"]),
        "mobile_horizontal_overflow":browser_result["mobile"]["horizontal_overflow"],
        "robots_preserved":report["robots_preserved"],
        "database_modified":False
    }, ensure_ascii=False, indent=2))
except Exception as exc:
    report["status"] = "failed"
    report["error"] = type(exc).__name__ + ": " + str(exc)
    if api is not None:
        if router_written and backup_id:
            try:
                current = api.hash(TARGET)
                if candidate_sha and current.get("sha256") == candidate_sha:
                    restored = api.backup_restore(backup_id, TARGET, expected_target_sha256=candidate_sha)
                    restored_hash = api.hash(TARGET)
                    report["rollback"] = {
                        "attempted":True, "handler_result":restored,
                        "restored_sha256":restored_hash.get("sha256"),
                        "success":restored_hash.get("sha256") == BASE_ROUTER_SHA
                    }
            except Exception as rollback_exc:
                report["rollback"] = {"attempted":True,"success":False,"error":type(rollback_exc).__name__}
        if report.get("rollback", {}).get("success") or not router_written:
            for path in created_assets:
                try:
                    api.delete(path)
                except Exception:
                    pass
    report["site_files_modified"] = created_assets + ([TARGET] if router_written else [])
    report["database_modified"] = False
    save_report()
    print("WINTER_DEMOLITION_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
