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
PAGE_URL = BASE_URL + "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-metallicheskogo-shtaketnika/"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "5c66e61f2f0fec2757554af73137cc785deee63010ce82b293853330e46bbc9f"
SLUG = "demontazh-metallicheskogo-shtaketnika"
EXPECTED_PATH = "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-metallicheskogo-shtaketnika/"
ASSETS = [
    ("metal-picket-fence-overview.webp", "assets/metal-picket-fence-overview.webp",
     "Забор из металлического штакетника с вертикальными планками и опорными столбами перед демонтажом"),
    ("metal-picket-slat-removal.webp", "assets/metal-picket-slat-removal.webp",
     "Снятие металлических планок штакетника с горизонтальной лаги"),
    ("metal-picket-rails-posts.webp", "assets/metal-picket-rails-posts.webp",
     "Разборка горизонтальных лаг и опорного столба металлического забора"),
    ("metal-picket-sorted-materials.webp", "assets/metal-picket-sorted-materials.webp",
     "Снятые металлические планки, лаги, крепёж и элементы основания, отсортированные на площадке"),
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
    (OUT / "metal-picket-deployment-report.json").write_text(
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
        ("demontazh-kirpichnogo-zabora", "Демонтаж кирпичного забора"),
        ("demontazh-derevyannogo-zabora", "Демонтаж деревянного забора"),
        ("demontazh-zabora-iz-proflista", "Демонтаж забора из профлиста"),
        ("demontazh-zhelezobetonnogo-zabora", "Демонтаж железобетонного забора"),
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

    branch = r"""    if (($service['slug'] ?? '') === 'demontazh-metallicheskogo-shtaketnika') {
        $pageTitle = "Демонтаж металлического штакетника — разборка ограждения | Строй Гарант";
        $pageDescription = "Демонтаж забора из металлического штакетника: снятие планок и крепежа, разборка лаг, опор и основания по согласованному объёму. Способ работ зависит от конструкции секций и состояния металла.";
        $pageHeroTitle = "Демонтаж металлического штакетника";
        $pageHeroEyebrow = "СНОС И ДЕМОНТАЖ · МЕТАЛЛИЧЕСКИЕ ОГРАЖДЕНИЯ";
        $pageHeroIntro = "Разборку забора из металлического штакетника планируют с учётом способа крепления планок, устройства горизонтальных лаг, состояния опор и необходимости сохранить отдельные элементы.";
        $pageHeroImage = "/assets/metal-picket-fence-overview.webp";
        $pageSocialImage = $pageHeroImage;
        $pageRobots = 'noindex,follow';
        $pageCanonicalUrl = 'https://' . $host . $service['url'];
        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "Демонтаж металлического штакетника", 'serviceType' => "Демонтаж металлического штакетного ограждения", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];
        $main = <<<'SGMETALPICKET'
<main>
<p>Забор из металлического штакетника обычно состоит из отдельных вертикальных планок, горизонтальных лаг и опорных столбов. Планки могут крепиться саморезами, болтами, заклёпками или сварными соединениями. В зависимости от конструкции заполнение располагается в один ряд или с двух сторон лаг. Перед началом работ определяют тип крепежа, состояние металла, способ установки столбов и то, какие элементы требуется сохранить.</p>
<div class="service-gallery">
<figure><img src="/assets/metal-picket-fence-overview.webp" alt="Забор из металлического штакетника с вертикальными планками и опорными столбами перед демонтажом" width="512" height="512" loading="eager" decoding="async"><figcaption>Общий вид ограждения из металлического штакетника</figcaption></figure>
<figure><img src="/assets/metal-picket-slat-removal.webp" alt="Снятие металлических планок штакетника с горизонтальной лаги" width="512" height="512" loading="lazy" decoding="async"><figcaption>Освобождение планок от крепежа и снятие заполнения</figcaption></figure>
<figure><img src="/assets/metal-picket-rails-posts.webp" alt="Разборка горизонтальных лаг и опорного столба металлического забора" width="512" height="512" loading="lazy" decoding="async"><figcaption>Демонтаж каркаса и опор после снятия планок</figcaption></figure>
<figure><img src="/assets/metal-picket-sorted-materials.webp" alt="Снятые металлические планки, лаги, крепёж и элементы основания, отсортированные на площадке" width="512" height="512" loading="lazy" decoding="async"><figcaption>Сортировка металлических элементов после разборки</figcaption></figure>
</div>
<h2>Когда демонтируют забор из металлического штакетника</h2>
<p>Разборка может потребоваться, если планки деформировались или повреждено защитное покрытие, крепёж ослаб, лаги или столбы потеряли устойчивость либо меняется конфигурация участка. Иногда нужно снять только отдельные пролёты для проезда или доступа к коммуникациям. Полный демонтаж выбирают, когда требуется освободить всю линию ограждения, включая опоры и основания в согласованном объёме.</p>
<h2>Из чего состоит металлический штакетный забор</h2>
<p>Основные элементы такой конструкции — вертикальные металлические планки, горизонтальные лаги, опорные столбы и крепёж. В зависимости от типа ограждения планки могут быть расположены с одной стороны каркаса или с обеих сторон. Соединения бывают разъёмными или сварными, а столбы могут быть заглублены в грунт, установлены на отдельные бетонные основания или связаны общей лентой.</p>
<p>До начала разборки осматривают покрытие, места крепления, стыки лаг со столбами и участки возле грунта. Это помогает определить, получится ли снять планки отдельно, потребуется ли разбирать каркас и нужно ли удалять бетонные основания.</p>
<h2>Что может входить в демонтаж</h2>
<ul>
<li>Осмотр планок, лаг, опорных столбов, соединений и видимых частей основания.</li>
<li>Определение границ участка и элементов, которые необходимо сохранить.</li>
<li>Снятие металлических планок и освобождение крепежа.</li>
<li>Разборка горизонтальных лаг, соединителей и каркасных элементов.</li>
<li>Извлечение или демонтаж опорных столбов, если это включено в задание.</li>
<li>Удаление бетонных оснований, сортировка металла, погрузка и вывоз — если эти операции предусмотрены сметой.</li>
</ul>
<h2>Снятие планок и крепёжных элементов</h2>
<p>Последовательность снятия зависит от вида креплений. Саморезы, болты и заклёпки освобождают подходящим инструментом, а сварные соединения требуют отдельной оценки и контролируемого отделения. При двухрядном расположении планок учитывают крепления с обеих сторон лаг. Если часть заполнения нужно сохранить, это отмечают до начала работ и определяют место для временного складирования.</p>
<p>Состояние планок оценивают по коррозии, деформации, повреждениям кромок и отверстий от крепежа. Даже при аккуратном снятии пригодность металла для повторного использования зависит от его фактического состояния и не может быть гарантирована заранее.</p>
<h2>Разборка горизонтальных лаг и каркаса</h2>
<p>После снятия заполнения становятся доступны горизонтальные лаги и узлы их крепления к столбам. Разборные соединения освобождают, а сварные узлы отделяют контролируемым способом, если это требуется по согласованному объёму. При частичном демонтаже оставшиеся пролёты и опоры проверяют на устойчивость, чтобы снятие одного участка не ослабило соседние секции.</p>
<h2>Извлечение опорных столбов</h2>
<p>Столбы металлического ограждения могут быть забетонированы, заглублены непосредственно в грунт или установлены на основаниях другого типа. Способ извлечения зависит от глубины установки, состояния металла, размеров основания, грунта и доступного пространства. Если столбы требуется оставить, границы демонтажа фиксируют так, чтобы сохранить каркас в предусмотренном объёме.</p>
<p>До разработки грунта обозначают известные кабели, трубы, дренаж и другие подземные коммуникации. Также учитывают дорожки, подпорные конструкции, деревья и соседние постройки рядом с линией забора.</p>
<h2>Демонтаж бетонного основания</h2>
<p>Отдельные бетонные основания столбов и общая фундаментная лента отличаются по объёму и способу удаления. Иногда задача ограничивается извлечением металлической опоры, в других случаях необходимо демонтировать бетон полностью или убрать только выступающую часть. Удаление фундамента следует выделять в задании отдельно от снятия планок и разборки каркаса.</p>
<h2>Полный или частичный демонтаж</h2>
<p>Частичная разборка может включать снятие отдельных планок, одного пролёта или секции, если оставшаяся конструкция сохраняет устойчивость. Полный демонтаж предполагает удаление всей согласованной линии ограждения. До начала работ определяют, нужно ли снимать только заполнение, разбирать лаги, извлекать столбы и удалять бетонные основания.</p>
<h2>Сортировка металла и вывоз материалов</h2>
<p>После разборки планки, лаги, стойки, крепёж и бетонные фрагменты можно разделить по видам. Элементы, которые владелец хочет оставить, складывают отдельно от материалов, предназначенных для вывоза. Погрузка, контейнеры, транспортировка и приём отходов включаются в расчёт только тогда, когда это указано в согласованном составе работ.</p>
<h2>От чего зависит стоимость демонтажа металлического штакетника</h2>
<p>На расчёт влияют длина и высота забора, число планок и пролётов, одинарное или двустороннее заполнение, способ крепления, состояние металла, конструкция лаг, число и способ установки столбов, наличие бетонного основания, сложность доступа, необходимость сохранить отдельные элементы, а также погрузка и вывоз. Сварные соединения и ограниченное пространство вдоль ограждения также могут повлиять на способ работ.</p>
<h2>Что подготовить для предварительной оценки</h2>
<p>Полезно сообщить примерную длину и высоту забора, указать, расположены ли планки с одной или двух сторон, и приложить общий снимок линии ограждения. Дополнительно пригодятся фотографии креплений, лаг, опорных столбов, ворот и основания, а также сведения о ширине подъезда. Отдельно укажите, какие элементы требуется сохранить и нужно ли удалять фундамент.</p>
<h2>Связанные услуги</h2>
<ul id="metal-picket-related">
__RELATED_HTML__
</ul>
<h2>Частые вопросы</h2>
<details><summary>Можно ли снять только металлические планки и оставить каркас?</summary><p>Это зависит от состояния лаг и столбов, а также от крепежа. До начала работ определяют, какие элементы остаются и можно ли безопасно отделить заполнение.</p></details>
<details><summary>Отличается ли демонтаж одностороннего и двустороннего штакетника?</summary><p>Да. При двустороннем заполнении крепления и планки расположены с обеих сторон лаг, поэтому объём снятия и доступ к соединениям отличаются.</p></details>
<details><summary>Можно ли сохранить планки для повторного использования?</summary><p>Возможность сохранить металл зависит от коррозии, деформаций и состояния отверстий. Нужные элементы обозначают заранее, а пригодность оценивают после осмотра.</p></details>
<details><summary>Нужно ли разбирать горизонтальные лаги?</summary><p>Не всегда. Если задача ограничена заполнением и каркас пригоден для дальнейшего использования, лаги могут остаться. Их демонтаж включают отдельно.</p></details>
<details><summary>Обязательно ли извлекать опорные столбы?</summary><p>Нет, это зависит от дальнейшего использования участка и требуемого результата. Извлечение опор и удаление бетона являются отдельными операциями.</p></details>
<details><summary>Можно ли разобрать только один пролёт?</summary><p>Частичный демонтаж возможен, если соседние секции можно сохранить устойчивыми. Границы работ и способ отделения пролёта определяют заранее.</p></details>
<details><summary>Входит ли вывоз металла и бетонных оснований в стоимость?</summary><p>Это определяется согласованным составом. Сортировку, погрузку, контейнеры, транспортировку и приём отходов указывают отдельно.</p></details>
<details><summary>Какие фотографии нужны для оценки объёма?</summary><p>Подойдут общий вид забора, фото крепления планок к лагам, обратной стороны при двустороннем заполнении, оснований нескольких стоек и подъезда к участку.</p></details>
<h2>Запросить расчёт</h2>
<p>Чтобы обсудить демонтаж металлического штакетника, подготовьте фотографии ограждения и сообщите его примерную длину, высоту, тип заполнения, состояние крепежа и опор. Отдельно укажите, какие элементы нужно сохранить и требуется ли удаление бетонного основания.</p>
<p><a href="/kontakty/">Связаться и обсудить объект</a></p>
</main>
SGMETALPICKET;
    }
"""
    branch = branch.replace("__RELATED_HTML__", related_html)
    source_text = source_text.replace(anchor, branch + "\n" + anchor, 1)
    candidate_bytes = source_text.encode("utf-8")
    candidate_sha = sha(candidate_bytes)
    candidate_path = OUT / "site-page-router-metal-picket-candidate.php"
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
All four photographs show a realistic metal picket fence dismantling project at an ordinary private residential property. Natural daylight, believable galvanized and coated steel parts, neutral unbranded clothing and PPE. No unsafe cutting, sparks, fire, flying debris or uncontrolled collapse.
TOP LEFT QUADRANT: wide contextual view of a modern vertical metal picket fence with evenly spaced narrow steel slats mounted to horizontal rails and steel posts, on a private residential plot before dismantling.
TOP RIGHT QUADRANT: close realistic view of careful removal of separate vertical metal picket slats from a horizontal rail using a hand tool to release visible screw fasteners; adjacent slats remain installed and stable.
BOTTOM LEFT QUADRANT: dismantling of the exposed horizontal metal rails and an upright fence post after slats have been removed; show bolted connections, tidy work area, no uncontrolled cutting.
BOTTOM RIGHT QUADRANT: sorted removed metal picket slats stacked neatly, separate horizontal rails and steel posts, small concrete footing fragments set apart for collection; no labels or text.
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
    sheet_path = OUT / "metal-picket-contact-sheet.png"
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
            related_links:Array.from(document.querySelectorAll('#metal-picket-related a[href]')).map(a=>a.getAttribute('href')),
            viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "metal-picket-desktop.png"), full_page=True)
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
        page.screenshot(path=str(OUT / "metal-picket-mobile.png"), full_page=True)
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
    print("METAL_PICKET_DEPLOYMENT=SUCCESS")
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
    print("METAL_PICKET_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
