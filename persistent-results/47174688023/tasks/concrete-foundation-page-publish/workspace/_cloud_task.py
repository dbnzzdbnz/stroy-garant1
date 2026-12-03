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
PAGE_URL = BASE_URL + "/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-betonnogo-fundamenta/"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "ad56caa498f1e59e9f04bcae911006995fb07d02ad9e91761064bf2192d8cbc6"
SLUG = "demontazh-betonnogo-fundamenta"
EXPECTED_PATH = "/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-betonnogo-fundamenta/"
ASSETS = [
    ("concrete-foundation-overview.webp", "assets/concrete-foundation-overview.webp",
     "Общий вид старого бетонного фундамента перед демонтажом на частном участке"),
    ("concrete-foundation-breaker.webp", "assets/concrete-foundation-breaker.webp",
     "Экскаватор с гидромолотом выполняет контролируемую разборку бетонного фундамента"),
    ("concrete-foundation-rebar.webp", "assets/concrete-foundation-rebar.webp",
     "Открытая арматура в разрушенном железобетонном основании после отделения бетонных фрагментов"),
    ("concrete-foundation-cleared-site.webp", "assets/concrete-foundation-cleared-site.webp",
     "Очищенная и выровненная площадка после демонтажа бетонного основания"),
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
    (OUT / "concrete-foundation-deployment-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

try:
    # Validate the bound site, the exact router revision, and the registry before creating any candidate.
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
        raise RuntimeError("The live router changed after the audit; refusing to overwrite an unreviewed version.")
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

    related_candidates = [
        ("demontazh-fundamenta", "Демонтаж фундамента"),
        ("sposoby-demontazha-fundamenta", "Способы демонтажа фундамента"),
        ("demontazh-lentochnogo-fundamenta", "Демонтаж ленточного фундамента"),
        ("demontazh-kirpichnogo-fundamenta", "Демонтаж кирпичного фундамента"),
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
        raise RuntimeError("The live registry did not provide enough verified related foundation pages.")
    report["related_pages_from_registry"] = [{"url": u, "label": t} for u, t in related]
    related_html = "\n".join(
        '<li><a href="' + html.escape(u, quote=True) + '">' + html.escape(t) + '</a></li>'
        for u, t in related
    )

    anchor = "    if (($service['slug'] ?? '') === 'demontazhnye-raboty-zimoy') {"
    if source_text.count(anchor) != 1:
        raise RuntimeError("Could not uniquely locate the reviewed demolition route insertion point.")

    branch = r"""    if (($service['slug'] ?? '') === 'demontazh-betonnogo-fundamenta') {
        $pageTitle = "Демонтаж бетонного фундамента — разборка основания | Строй Гарант";
        $pageDescription = "Демонтаж бетонного фундамента и железобетонного основания: обследование, выбор способа разборки, работа с арматурой, погрузка и подготовка площадки. Состав работ определяют после осмотра.";
        $pageHeroTitle = "Демонтаж бетонного фундамента";
        $pageHeroEyebrow = "СНОС И ДЕМОНТАЖ · БЕТОННЫЕ ОСНОВАНИЯ";
        $pageHeroIntro = "Разборку бетонного или железобетонного основания планируют по его размерам, глубине, армированию, доступу техники и условиям рядом с сохраняемыми конструкциями.";
        $pageHeroImage = "/assets/concrete-foundation-overview.webp";
        $pageSocialImage = $pageHeroImage;
        $pageRobots = 'noindex,follow';
        $pageCanonicalUrl = 'https://' . $host . $service['url'];
        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "Демонтаж бетонного фундамента", 'serviceType' => "Демонтаж бетонных и железобетонных оснований", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];
        $main = <<<'SGCONCRETEFOUNDATION'
<main>
<p>Бетонный фундамент может быть выполнен в виде монолитной ленты, плиты, отдельных блоков, столбчатых опор или железобетонного ростверка. На способ разборки влияют размеры и глубина основания, наличие арматуры, состояние бетона, близость других строений и возможность подъезда оборудования. Поэтому сначала определяют фактическую конструкцию и границы удаления, а затем подбирают последовательность работ.</p>
<div class="service-gallery">
<figure><img src="/assets/concrete-foundation-overview.webp" alt="Общий вид старого бетонного фундамента перед демонтажом на частном участке" width="512" height="512" loading="eager" decoding="async"><figcaption>Осмотр бетонного основания до начала разборки</figcaption></figure>
<figure><img src="/assets/concrete-foundation-breaker.webp" alt="Экскаватор с гидромолотом выполняет контролируемую разборку бетонного фундамента" width="512" height="512" loading="lazy" decoding="async"><figcaption>Механизированное разрушение бетона там, где это допускают условия объекта</figcaption></figure>
<figure><img src="/assets/concrete-foundation-rebar.webp" alt="Открытая арматура в разрушенном железобетонном основании после отделения бетонных фрагментов" width="512" height="512" loading="lazy" decoding="async"><figcaption>Разделение бетонных фрагментов и металлической арматуры</figcaption></figure>
<figure><img src="/assets/concrete-foundation-cleared-site.webp" alt="Очищенная и выровненная площадка после демонтажа бетонного основания" width="512" height="512" loading="lazy" decoding="async"><figcaption>Площадка после удаления основания и уборки материалов</figcaption></figure>
</div>
<h2>Когда требуется демонтаж бетонного фундамента</h2>
<p>Удаление основания может потребоваться после сноса старого дома или хозяйственной постройки, при расчистке участка под новое строительство, замене повреждённой конструкции или изменении планировки территории. Объём работ бывает разным: от удаления отдельных бетонных блоков до разборки заглублённого монолитного основания с арматурой.</p>
<p>До начала работ согласуют, что именно нужно убрать: только надземную часть, основание на определённую глубину или всю конструкцию до проектной отметки. Также уточняют, требуется ли оставить отдельные опоры, подземные коммуникации, примыкающие элементы или часть фундамента для последующего использования.</p>
<h2>Что выясняют при осмотре основания</h2>
<ul>
<li><strong>Тип конструкции.</strong> Монолитная лента, плита, отдельные блоки, столбы и ростверк требуют разного подхода.</li>
<li><strong>Габариты и глубина.</strong> Важны ширина, высота, длина, отметка подошвы и наличие уширений.</li>
<li><strong>Армирование.</strong> Плотность и расположение арматуры влияют на размер фрагментов и порядок их отделения.</li>
<li><strong>Соседние объекты.</strong> Учитывают близость стен, заборов, дорожек, подпорных конструкций и фундаментов, которые должны остаться.</li>
<li><strong>Коммуникации.</strong> Уточняют расположение водопровода, канализации, электрических кабелей и других сетей в зоне работ.</li>
<li><strong>Подъезд и площадка.</strong> Оценивают ширину проезда, место для техники, погрузки и временного складирования фрагментов.</li>
</ul>
<h2>Какие бетонные основания можно демонтировать</h2>
<p>К этой группе относятся ленточные и плитные основания, бетонные блоки, монолитные участки, столбчатые элементы и железобетонные конструкции с арматурой. Отдельно оценивают подземную часть: наличие подвала, заглублённой ленты, ростверка или связанных между собой участков может изменить объём земляных и демонтажных работ.</p>
<p>Если бетонное основание является частью общей конструкции, например связано с колоннами, подпорными стенами или соседней постройкой, границы отделения определяют до начала разборки. Нельзя считать безопасным удаление элемента только потому, что он выглядит отдельным снаружи.</p>
<h2>Способы разборки бетонного фундамента</h2>
<p>Для массивного бетона при достаточном пространстве может применяться экскаватор с гидравлическим молотом. Он разрушает конструкцию на фрагменты, которые затем отделяют, перемещают и подают на погрузку. Такой способ подходит не для каждого участка: учитывают допустимые вибрации, расстояние до сохраняемых сооружений, несущую способность проезда и рабочую зону техники.</p>
<p>Сборные бетонные блоки иногда удобнее освобождать от грунта и извлекать ковшом или подходящим грузоподъёмным оборудованием. Для небольших элементов и стеснённых мест могут использовать ручные отбойные молотки. Если требуется ограничить ударное воздействие или отделить часть монолита по заданной линии, после оценки могут рассматриваться алмазное сверление, резка или контролируемое раскалывание. Конкретный способ определяется по месту, а не назначается заранее по названию услуги.</p>
<h2>Как проходит демонтаж бетонного основания</h2>
<ol>
<li><strong>Осмотр и разметка.</strong> Уточняют границы демонтажа, размеры конструкции, глубину, армирование и элементы, которые необходимо сохранить.</li>
<li><strong>Подготовка площадки.</strong> Ограждают рабочую зону, освобождают подъезд, согласуют размещение техники и место для материалов.</li>
<li><strong>Проверка коммуникаций.</strong> Уточняют расположение инженерных сетей и организуют предусмотренное отключение или защиту до начала работ.</li>
<li><strong>Разборка бетона.</strong> Основание отделяют выбранным способом, соблюдая последовательность, при которой не нарушается устойчивость сохраняемых конструкций.</li>
<li><strong>Отделение арматуры.</strong> По мере освобождения металлические стержни разделяют с бетонными фрагментами и подготавливают к сортировке.</li>
<li><strong>Погрузка и вывоз.</strong> Бетонный бой, металл и другие материалы собирают раздельно, если это возможно на объекте и предусмотрено заданием.</li>
<li><strong>Завершение участка.</strong> Проверяют отметку удаления, убирают остатки и при согласовании выполняют обратную засыпку или планировку.</li>
</ol>
<h2>Работа с арматурой и бетонным боем</h2>
<p>Железобетон отличается от неармированного бетона тем, что после разрушения фрагменты могут оставаться связанными стальными стержнями. Арматуру освобождают и отделяют подходящим инструментом, чтобы подготовить материалы к безопасному перемещению и погрузке. Размер фрагментов подбирают с учётом оборудования, проезда и способа вывоза.</p>
<p>Бетон и металл по возможности сортируют отдельно. Возможность передачи материалов на переработку зависит от их состояния, загрязнения и доступных пунктов приёма. Состав вывоза и дальнейшее обращение с отходами фиксируют в смете или отдельном соглашении.</p>
<h2>Подъезд техники и защита участка</h2>
<p>Для механизированного демонтажа важно проверить не только ширину ворот, но и повороты, уклон, состояние покрытия и место для манёвра. Тяжёлая техника может повредить дорожки, газон, подземные коммуникации или элементы благоустройства, если путь и рабочая зона не подготовлены. При ограниченном доступе рассматривают меньшую технику или более трудоёмкую локальную разборку.</p>
<p>Перед началом работ определяют опасную зону, ограничивают доступ посторонних и выбирают порядок перемещения фрагментов. Если рядом находятся строения или конструкции, которые нужно сохранить, способ разрушения и последовательность отделения подбирают с учётом этих условий.</p>
<h2>Уборка, вывоз и состояние участка после работ</h2>
<p>После удаления бетона остаётся выемка, размер которой зависит от формы и глубины основания. В одном случае достаточно убрать крупные остатки и выполнить зачистку, в другом требуется завезти грунт, заполнить пустоты и выровнять пятно застройки. Глубину удаления, необходимость обратной засыпки и итоговую отметку согласуют до начала демонтажа.</p>
<p>Погрузка, контейнеры или самосвалы, транспортировка и планировка могут входить в общий состав услуги либо рассчитываться отдельными позициями. Чтобы сравнить предложения, важно сопоставлять не только разборку бетона, но и конечное состояние площадки после вывоза материалов.</p>
<h2>От чего зависит стоимость демонтажа бетонного фундамента</h2>
<p>Расчёт зависит от длины, ширины и глубины основания, типа бетона, наличия и плотности армирования, количества отдельных элементов, подъезда техники, расстояния до сохраняемых конструкций, доли ручной работы и объёма вывоза. На стоимость также влияют необходимость резки или контролируемого отделения участков, выемка грунта, обратная засыпка и финишная планировка.</p>
<p>Предварительную оценку можно сделать по размерам и фотографиям, но окончательный состав и смету подтверждают после осмотра фактической конструкции и условий площадки. Неизвестная глубина заложения или скрытые уширения могут изменить объём после вскрытия, поэтому такие условия обсуждают отдельно.</p>
<h2>Что подготовить для предварительной оценки</h2>
<p>Для первого расчёта полезны общий снимок основания и фотографии его отдельных сторон, примерные длина, ширина и высота, сведения о глубине заложения, если она известна, а также информация о материале и арматуре. Укажите, что находится рядом, есть ли подземные сети, насколько свободен подъезд и что должно остаться после завершения работ.</p>
<p>Если проектной документации нет, сообщите, что известно о старом строении и времени его возведения. Не нужно вскрывать фундамент самостоятельно ради замера: скрытые элементы и коммуникации безопаснее оценивать в рамках подготовки работ.</p>
<h2>Связанные услуги</h2>
<ul id="concrete-foundation-related">
__RELATED_HTML__
</ul>
<h2>Частые вопросы</h2>
<details><summary>Можно ли демонтировать только часть бетонного фундамента?</summary><p>Это зависит от конструкции и того, как удаляемый участок связан с остающимися элементами. Границу отделения и последовательность определяют после осмотра; при необходимости рассматривают резку или контролируемое раскалывание.</p></details>
<details><summary>Чем отличается демонтаж монолитного и сборного бетонного основания?</summary><p>Монолит обычно приходится разрушать или разделять на части. Сборные блоки могут освобождаться от грунта и извлекаться целиком, если позволяют масса, доступ и состояние соединений.</p></details>
<details><summary>Как демонтируют железобетонный фундамент с арматурой?</summary><p>Бетон отделяют выбранным способом, а арматуру освобождают и разрезают по мере необходимости. Плотность армирования влияет на размеры фрагментов и трудоёмкость погрузки.</p></details>
<details><summary>Можно ли работать без крупной спецтехники?</summary><p>Для небольших оснований или труднодоступных участков могут применяться ручные отбойные молотки и компактное оборудование. При больших объёмах такой способ обычно требует больше времени и ручного труда.</p></details>
<details><summary>Нужно ли заранее отключать коммуникации?</summary><p>До начала демонтажа уточняют расположение сетей и порядок их отключения или защиты. Работы в зоне действующих коммуникаций без согласованного решения не начинают.</p></details>
<details><summary>Что происходит с арматурой и бетонными фрагментами?</summary><p>Материалы собирают и по возможности сортируют отдельно. Погрузка, вывоз и дальнейшее обращение с отходами определяются согласованным составом работ.</p></details>
<details><summary>Нужно ли выравнивать участок после удаления основания?</summary><p>Это зависит от дальнейшего использования площадки. Можно согласовать только удаление конструкции либо дополнительно включить засыпку выемки, завоз грунта и планировку.</p></details>
<details><summary>Можно ли назвать стоимость по фотографиям?</summary><p>По фотографиям и примерным размерам можно подготовить предварительную оценку. Для уточнения объёма обычно нужны данные о глубине, армировании, подъезде и фактической конструкции основания.</p></details>
<h2>Запросить расчёт</h2>
<p>Чтобы обсудить демонтаж бетонного фундамента, подготовьте фотографии основания, примерные размеры и сведения о подъезде. Укажите, нужно ли удалить всю конструкцию или только её часть, требуется ли вывоз материалов и в каком состоянии должна остаться площадка.</p>
<p><a href="/kontakty/">Связаться и обсудить объект</a></p>
</main>
SGCONCRETEFOUNDATION;
    }

"""
    branch = branch.replace("__RELATED_HTML__", related_html)
    source_text = source_text.replace(anchor, branch + anchor, 1)
    candidate_bytes = source_text.encode("utf-8")
    candidate_sha = sha(candidate_bytes)
    candidate_path = OUT / "site-page-router-concrete-foundation-candidate.php"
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
All four photographs show a realistic concrete foundation removal project at a private residential plot. Natural daylight, believable concrete and rebar, ordinary construction equipment, neutral unbranded clothing and PPE. No unsafe cutting, sparks, fire, flying debris, uncontrolled collapse or workers inside an operating machine's exclusion zone.
TOP LEFT QUADRANT: wide contextual view of an old reinforced concrete strip or slab foundation on a private residential plot, with the demolished building removed, foundation clearly visible, soil and ordinary fence in the background. No text or signs.
TOP RIGHT QUADRANT: a medium excavator fitted with a hydraulic breaker carefully breaking a section of a thick concrete foundation, machine on stable ground, no people near the breaker, realistic controlled work scene.
BOTTOM LEFT QUADRANT: close realistic view of an exposed rebar cage inside broken reinforced concrete, separated concrete chunks and steel rods visible, tidy safe work area, no hands or tools near pinch points.
BOTTOM RIGHT QUADRANT: cleared and levelled residential site after concrete foundation removal, clean soil surface, a neat small pile of removed concrete fragments staged for collection at the edge, no equipment obscuring the cleared area.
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
    sheet_path = OUT / "concrete-foundation-contact-sheet.png"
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
            raise RuntimeError("The published concrete-foundation page did not return HTTP 200.")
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
          const main=document.querySelector('main') || document.body;
          const text=(main.innerText||'').trim();
          return {
            title:document.title, description:meta('description'), robots:meta('robots'),
            canonical:document.querySelector('link[rel="canonical"]')?.href || null,
            h1:Array.from(document.querySelectorAll('h1')).map(x=>x.innerText.trim()),
            h2:Array.from(main.querySelectorAll('h2')).map(x=>x.innerText.trim()),
            faq_count:main.querySelectorAll('details').length,
            main_words:text.split(/\\s+/).filter(Boolean).length,
            gallery:Array.from(main.querySelectorAll('.service-gallery img')).map(i=>({
              src:i.getAttribute('src'),width:i.naturalWidth,height:i.naturalHeight,linked:!!i.closest('a'),alt:i.alt
            })),
            placeholder:text.includes('Страница создана и подготовлена для последующего наполнения'),
            has_cta:text.includes('Запросить расчёт') || text.includes('Связаться и обсудить объект'),
            has_old_brand:document.body.innerText.includes('Землечист'),
            related_links:Array.from(document.querySelectorAll('#concrete-foundation-related a[href]')).map(a=>a.getAttribute('href')),
            viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "concrete-foundation-desktop.png"), full_page=True)
        canonical_ok = bool(desktop["canonical"]) and desktop["canonical"].rstrip("/") == PAGE_URL.rstrip("/")
        robots = (desktop["robots"] or "").lower()
        structure_ok = (
            len(desktop["h1"]) == 1 and len(desktop["h2"]) >= 10 and desktop["faq_count"] >= 8 and
            desktop["main_words"] >= 650 and len(desktop["gallery"]) == 4 and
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
            raise RuntimeError("One or more related foundation links failed HTTP verification.")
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
        page.screenshot(path=str(OUT / "concrete-foundation-mobile.png"), full_page=True)
        browser.close()
        if mobile["horizontal_overflow"]:
            raise RuntimeError("The mobile layout has horizontal overflow.")

    report["browser_qa"] = browser_result
    report["status"] = "success"
    report["site_files_modified"] = created_assets + [TARGET]
    report["database_modified"] = False
    report["robots_preserved"] = "noindex,follow"
    report["sitemap_modified"] = False
    save_report()
    print("CONCRETE_FOUNDATION_DEPLOYMENT=SUCCESS")
    print(json.dumps({
        "page_url": PAGE_URL, "router_sha256": report["router_after_sha256"],
        "backup_created": bool(backup_id), "images": len(report["images"]),
        "http_status": browser_result.get("http_status"),
        "h1_count": len(browser_result["desktop"]["h1"]),
        "h2_count": len(browser_result["desktop"]["h2"]),
        "faq_count": browser_result["desktop"]["faq_count"],
        "main_words": browser_result["desktop"]["main_words"],
        "asset_http": [x["status"] for x in browser_result["asset_http"]],
        "related_links": len(browser_result["related_link_checks"]),
        "mobile_horizontal_overflow": browser_result["mobile"]["horizontal_overflow"],
        "robots_preserved": report["robots_preserved"],
        "database_modified": False
    }, ensure_ascii=False, indent=2))
except Exception as exc:
    report["status"] = "failed"
    report["error"] = type(exc).__name__ + ": " + str(exc)
    if api is not None and router_written and backup_id:
        try:
            current = retry("check router before rollback", lambda: api.hash(TARGET), attempts=3)
            if current.get("sha256") == candidate_sha:
                restored = api.backup_restore(backup_id, TARGET, expected_target_sha256=candidate_sha)
                restored_hash = retry("verify router rollback", lambda: api.hash(TARGET), attempts=3)
                report["rollback"] = {
                    "attempted": True, "handler_result": restored,
                    "restored_sha256": restored_hash.get("sha256"),
                    "success": restored_hash.get("sha256") == BASE_ROUTER_SHA
                }
        except Exception as rollback_exc:
            report["rollback"] = {"attempted": True, "success": False, "error_type": type(rollback_exc).__name__}
    if api is not None and (not router_written or report.get("rollback", {}).get("success")):
        for path in created_assets:
            try:
                api.delete(path)
            except Exception:
                pass
    report["site_files_modified"] = created_assets + ([TARGET] if router_written else [])
    report["database_modified"] = False
    save_report()
    print("CONCRETE_FOUNDATION_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise