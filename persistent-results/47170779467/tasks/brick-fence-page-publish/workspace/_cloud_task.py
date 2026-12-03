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
PAGE_URL = BASE_URL + "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-kirpichnogo-zabora/"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "af39e4fb536aab0a18c24249b46930c57bb62caa5a6e28b017a33f1a5b6b74ea"
SLUG = "demontazh-kirpichnogo-zabora"
EXPECTED_PATH = "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-kirpichnogo-zabora/"
ASSETS = [
    ("brick-fence-overview.webp", "assets/brick-fence-overview.webp",
     "Кирпичный забор с кладочными пролётами и опорными столбами перед демонтажом"),
    ("brick-fence-masonry-removal.webp", "assets/brick-fence-masonry-removal.webp",
     "Контролируемая разборка кирпичной кладки ограждения сверху вниз"),
    ("brick-fence-columns-foundation.webp", "assets/brick-fence-columns-foundation.webp",
     "Кирпичный столб ограждения и бетонное основание после снятия части кладки"),
    ("brick-fence-rubble-sorting.webp", "assets/brick-fence-rubble-sorting.webp",
     "Кирпичный бой и бетонные фрагменты, собранные отдельно на площадке после демонтажа"),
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
    (OUT / "brick-fence-deployment-report.json").write_text(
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
        ("demontazh-derevyannogo-zabora", "Демонтаж деревянного забора"),
        ("demontazh-zabora-iz-proflista", "Демонтаж забора из профлиста"),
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

    branch = r"""    if (($service['slug'] ?? '') === 'demontazh-kirpichnogo-zabora') {
        $pageTitle = "Демонтаж кирпичного забора — разборка кладки и основания | Строй Гарант";
        $pageDescription = "Демонтаж кирпичного забора: разборка кладки и столбов, оценка фундамента, ручной или механизированный способ и подготовка площадки. Объём определяют после осмотра конструкции.";
        $pageHeroTitle = "Демонтаж кирпичного забора";
        $pageHeroEyebrow = "СНОС И ДЕМОНТАЖ · КИРПИЧНЫЕ ОГРАЖДЕНИЯ";
        $pageHeroIntro = "Разборку кирпичного ограждения планируют с учётом высоты и толщины кладки, устройства столбов и основания, близости построек и возможности безопасного доступа к рабочей зоне.";
        $pageHeroImage = "/assets/brick-fence-overview.webp";
        $pageSocialImage = $pageHeroImage;
        $pageRobots = 'noindex,follow';
        $pageCanonicalUrl = 'https://' . $host . $service['url'];
        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "Демонтаж кирпичного забора", 'serviceType' => "Демонтаж кирпичной кладки ограждения и опор", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];
        $main = <<<'SGBRICKFENCE'
<main>
<p>Кирпичное ограждение может состоять из сплошных кладочных пролётов, отдельных столбов с заполнением между ними или комбинированных секций. Под видимой кладкой часто находится бетонное основание, а внутри столбов могут быть металлические элементы. Поэтому перед демонтажом важно определить состав конструкции, толщину и состояние кладки, тип фундамента и то, какие соседние элементы необходимо сохранить.</p>
<div class="service-gallery">
<figure><img src="/assets/brick-fence-overview.webp" alt="Кирпичный забор с кладочными пролётами и опорными столбами перед демонтажом" width="512" height="512" loading="eager" decoding="async"><figcaption>Общий вид кирпичного ограждения до начала разборки</figcaption></figure>
<figure><img src="/assets/brick-fence-masonry-removal.webp" alt="Контролируемая разборка кирпичной кладки ограждения сверху вниз" width="512" height="512" loading="lazy" decoding="async"><figcaption>Разборка кладочных пролётов с контролем устойчивости</figcaption></figure>
<figure><img src="/assets/brick-fence-columns-foundation.webp" alt="Кирпичный столб ограждения и бетонное основание после снятия части кладки" width="512" height="512" loading="lazy" decoding="async"><figcaption>Столбы и основание рассматривают как отдельные элементы</figcaption></figure>
<figure><img src="/assets/brick-fence-rubble-sorting.webp" alt="Кирпичный бой и бетонные фрагменты, собранные отдельно на площадке после демонтажа" width="512" height="512" loading="lazy" decoding="async"><figcaption>Сбор и разделение материалов после разборки</figcaption></figure>
</div>
<h2>Когда демонтируют кирпичное ограждение</h2>
<p>Демонтаж может потребоваться, если в кладке появились трещины, кирпич разрушается от влаги и мороза, пролёты наклонились, столбы утратили устойчивость или меняется планировка участка. Работы также могут быть связаны с расширением въезда, строительством нового ограждения либо освобождением территории под другие задачи. Причину и требуемый результат фиксируют до выбора способа разборки.</p>
<h2>Какие конструкции встречаются</h2>
<p>Кирпичный забор может быть сплошным, с отдельными столбами и секциями между ними, с декоративными вставками или металлическим заполнением. Столбы иногда имеют внутреннее армирование или металлическую сердцевину. Основание может быть общим ленточным либо отдельным под каждым столбом. Состав конструкции влияет на порядок разборки и на то, какие элементы требуется удалять отдельно.</p>
<h2>Что может входить в демонтаж</h2>
<ul>
<li>Осмотр кладки, столбов, швов, металлических вставок и видимых частей основания.</li>
<li>Определение границ участка, соседних строений, коммуникаций и элементов, которые необходимо сохранить.</li>
<li>Разборка кирпичных пролётов и столбов согласованным способом.</li>
<li>Удаление бетонного основания или отдельных фундаментов, если это включено в объём работ.</li>
<li>Сбор кирпичного боя, раствора, металлических и бетонных фрагментов.</li>
<li>Погрузка и вывоз отходов, а также первичная подготовка площадки, если это предусмотрено сметой.</li>
</ul>
<h2>Ручная и механизированная разборка кладки</h2>
<p>Способ демонтажа выбирают по высоте и толщине стены, состоянию кладки, расположению соседних объектов и доступности рабочей зоны. Ручная разборка позволяет работать на ограниченном участке и контролировать отделение отдельных фрагментов. Механизированный способ может рассматриваться при достаточном пространстве для техники и возможности организовать безопасную зону. Решение принимают после осмотра, а не только по длине забора.</p>
<p>При любом варианте важно не допускать неконтролируемого падения больших участков кладки и учитывать устойчивость оставшихся частей. Если забор примыкает к зданию, дорожке, подпорной стене или соседнему ограждению, эти элементы обозначают до начала работ.</p>
<h2>Разборка пролётов и кирпичных столбов</h2>
<p>Пролёты и столбы могут отличаться по толщине, раствору и внутренним элементам. Порядок их разборки определяют так, чтобы отделять конструкцию последовательно и не нагружать непредусмотренным образом оставшиеся участки. Столбы с внутренними металлическими элементами требуют отдельной оценки соединений и способа извлечения.</p>
<p>Если в одном ограждении совмещены кирпичные столбы и секции из металла, дерева или профилированного листа, каждый материал рассматривают отдельно. Снятие заполнения и демонтаж кладочных опор могут выполняться разными этапами.</p>
<h2>Демонтаж бетонного фундамента</h2>
<p>После удаления кладки определяют, какое основание находится под забором. Отдельные бетонные основания столбов и сплошная лента отличаются по объёму и способу удаления. Иногда требуется демонтировать фундамент полностью, в других случаях задача ограничивается конкретным участком или удалением выступающих частей. Эти условия необходимо зафиксировать в задании до начала работ.</p>
<p>Перед разработкой грунта обозначают известные кабели, трубы, дренаж и другие подземные коммуникации. Также учитывают дорожки, подпорные конструкции, корни деревьев и постройки рядом с линией забора.</p>
<h2>Полный или частичный демонтаж</h2>
<p>Частичная разборка может включать отдельный пролёт, столб или повреждённую секцию, если оставшаяся часть сохраняет устойчивость и её можно безопасно отделить. Полный демонтаж предполагает удаление всей согласованной линии, включая столбы и основания в оговорённом объёме. Границы работ отмечают до начала разборки.</p>
<h2>Сбор кирпичного боя и вывоз материалов</h2>
<p>После демонтажа на площадке могут остаться кирпич, раствор, бетонные фрагменты и металлические элементы. Их можно разделить по видам для отдельной погрузки и транспортировки. Контейнеры, погрузка, вывоз и приём отходов включаются в расчёт только тогда, когда это прямо указано в согласованном составе работ.</p>
<p>Если заказчику требуется оставить отдельные элементы, это необходимо оговорить заранее. Возможность сохранить целый кирпич или другие материалы зависит от состояния кладки, раствора и выбранного способа разборки; сохранность материала не следует считать гарантированной.</p>
<h2>От чего зависит стоимость демонтажа кирпичного забора</h2>
<p>На расчёт влияют длина, высота и толщина кладки, число столбов, тип и состояние раствора, наличие армирования, конструкция фундамента, возможность подъезда техники, расстояние до соседних строений, ручной или механизированный способ разборки, а также объём погрузки и вывоза. Для комбинированного забора отдельно учитывают материалы заполнения и опор.</p>
<h2>Что подготовить для предварительной оценки</h2>
<p>Полезно предоставить примерную длину и высоту забора, фотографии всей линии и отдельных пролётов, снимки столбов, трещин и видимых частей основания. Также укажите, есть ли примыкающие строения, ворота, деревья, коммуникации и достаточно ли места для подъезда. Отдельно отметьте, требуется ли удалить фундамент полностью или только конкретные участки.</p>
<h2>Связанные услуги</h2>
<ul id="brick-fence-related">
__RELATED_HTML__
</ul>
<h2>Частые вопросы</h2>
<details><summary>Чем отличается разборка пролётов от демонтажа кирпичных столбов?</summary><p>Пролёты и столбы могут иметь разную толщину, внутренние элементы и связь с фундаментом. Их объём и последовательность разборки оценивают отдельно.</p></details>
<details><summary>Можно ли демонтировать только один пролёт?</summary><p>Частичная разборка возможна, если оставшаяся конструкция сохраняет устойчивость и её можно отделить без повреждения соседних элементов. Границы работ определяют до начала демонтажа.</p></details>
<details><summary>Всегда ли нужно удалять бетонный фундамент?</summary><p>Нет. Это зависит от дальнейшего использования участка и требуемого результата. Удаление ленты и отдельных оснований указывают как отдельный объём работ.</p></details>
<details><summary>Можно ли использовать технику рядом с домом или соседним забором?</summary><p>Возможность механизированной разборки зависит от расстояния до строений, наличия места для безопасной рабочей зоны и состояния конструкции. Способ выбирают после осмотра.</p></details>
<details><summary>Можно ли сохранить целый кирпич?</summary><p>Это зависит от состояния кирпича и раствора, а также от метода разборки. Если сохранение отдельных элементов важно, об этом сообщают до начала работ; гарантировать пригодность материала без осмотра нельзя.</p></details>
<details><summary>Что делать с металлическими секциями между кирпичными столбами?</summary><p>Металлическое заполнение учитывают отдельно: сначала определяют его крепления к столбам и возможность снятия до разборки кладки. Состав работ согласуют заранее.</p></details>
<details><summary>Входит ли вывоз кирпичного боя в демонтаж?</summary><p>Погрузка, контейнеры, транспортировка и приём отходов входят только в том случае, если они перечислены в согласованном составе работ.</p></details>
<details><summary>Какие данные нужны для предварительной оценки?</summary><p>Нужны примерные размеры забора, фотографии пролётов и столбов, сведения о фундаменте, подъезде и соседних объектах. По ним можно подготовить предварительный перечень работ для уточнения при осмотре.</p></details>
<h2>Запросить расчёт</h2>
<p>Чтобы обсудить демонтаж кирпичного забора, подготовьте фотографии ограждения и сообщите его примерную длину, высоту, толщину кладки, количество столбов и сведения о фундаменте. Отдельно укажите, требуется ли вывоз материалов и какие соседние элементы важно сохранить.</p>
<p><a href="/kontakty/">Связаться и обсудить объект</a></p>
</main>
SGBRICKFENCE;
    }
"""
    branch = branch.replace("__RELATED_HTML__", related_html)
    source_text = source_text.replace(anchor, branch + "\n" + anchor, 1)
    candidate_bytes = source_text.encode("utf-8")
    candidate_sha = sha(candidate_bytes)
    candidate_path = OUT / "site-page-router-brick-fence-candidate.php"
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
All four photographs show a realistic brick boundary wall demolition project at an ordinary private residential property. Natural daylight, believable masonry and concrete, neutral unbranded clothing and PPE. No cinematic destruction, flying debris, uncontrolled collapse, sparks, fire or unsafe work practices.
TOP LEFT QUADRANT: wide contextual view of a brick fence with masonry panels and brick piers along a residential plot before dismantling; visible joints and cap details, calm daylight.
TOP RIGHT QUADRANT: controlled ground-level dismantling of a brick masonry panel from the top down, worker in plain protective equipment using appropriate hand tools, stable remaining wall, no falling large wall sections.
BOTTOM LEFT QUADRANT: exposed brick pier and concrete footing after removal of adjacent masonry, showing the distinction between column and foundation; tidy controlled work zone.
BOTTOM RIGHT QUADRANT: sorted brick rubble, mortar fragments and concrete pieces kept in separate low piles on a cleared site, ready for collection; no text or labels.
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
    sheet_path = OUT / "brick-fence-contact-sheet.png"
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
            related_links:Array.from(document.querySelectorAll('#brick-fence-related a[href]')).map(a=>a.getAttribute('href')),
            viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "brick-fence-desktop.png"), full_page=True)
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
        page.screenshot(path=str(OUT / "brick-fence-mobile.png"), full_page=True)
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
    print("BRICK_FENCE_DEPLOYMENT=SUCCESS")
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
    print("BRICK_FENCE_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
