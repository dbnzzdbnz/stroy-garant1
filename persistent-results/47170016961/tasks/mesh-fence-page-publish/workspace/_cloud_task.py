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
PAGE_URL = BASE_URL + "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-setki-rabitsy/"
TARGET = "site-page-router.php"
BASE_ROUTER_SHA = "8b2b0e8c5f74210f44b60010a8e71b1a83d8dc22dba5df1e4461dc12a7ee8c10"
SLUG = "demontazh-zabora-iz-setki-rabitsy"
EXPECTED_PATH = "/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-setki-rabitsy/"
ASSETS = [
    ("mesh-fence-overview.webp", "assets/mesh-fence-overview.webp",
     "Натяжной забор из металлической сетки-рабицы на участке перед демонтажом"),
    ("mesh-fence-tension-removal.webp", "assets/mesh-fence-tension-removal.webp",
     "Снятие креплений и протяжек натяжной сетки-рабицы с опорного столба"),
    ("mesh-fence-section-removal.webp", "assets/mesh-fence-section-removal.webp",
     "Демонтаж отдельной секции сетчатого забора в металлической раме"),
    ("mesh-fence-sorted-materials.webp", "assets/mesh-fence-sorted-materials.webp",
     "Снятая сетка-рабица, металлические стойки и крепёж, отсортированные на площадке"),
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
    (OUT / "mesh-fence-deployment-report.json").write_text(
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

    branch = r"""    if (($service['slug'] ?? '') === 'demontazh-zabora-iz-setki-rabitsy') {
        $pageTitle = "Демонтаж забора из сетки-рабицы — разборка ограждения | Строй Гарант";
        $pageDescription = "Демонтаж забора из сетки-рабицы: снятие натяжного полотна или секций, разборка креплений, извлечение опор и удаление оснований по согласованному объёму.";
        $pageHeroTitle = "Демонтаж забора из сетки-рабицы";
        $pageHeroEyebrow = "СНОС И ДЕМОНТАЖ · СЕТЧАТЫЕ ОГРАЖДЕНИЯ";
        $pageHeroIntro = "Разборку сетчатого ограждения планируют с учётом его конструкции: натяжное полотно снимают иначе, чем секции в металлической раме. Способ работы с опорами и основанием также определяют отдельно.";
        $pageHeroImage = "/assets/mesh-fence-overview.webp";
        $pageSocialImage = $pageHeroImage;
        $pageRobots = 'noindex,follow';
        $pageCanonicalUrl = 'https://' . $host . $service['url'];
        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "Демонтаж забора из сетки-рабицы", 'serviceType' => "Демонтаж сетчатого ограждения", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];
        $main = <<<'SGMESH_FENCE'
<main>
<p>Забор из сетки-рабицы может быть натяжным или секционным. В первом случае полотно крепится к стойкам и протяжкам, во втором — закреплено внутри металлических рам. До начала работ определяют, какой вариант установлен, как соединены элементы, в каком состоянии находятся стойки и требуется ли удаление их оснований. От этого зависит последовательность разборки и возможность сохранить отдельные материалы.</p>
<div class="service-gallery">
<figure><img src="/assets/mesh-fence-overview.webp" alt="Натяжной забор из металлической сетки-рабицы на участке перед демонтажом" width="512" height="512" loading="eager" decoding="async"><figcaption>Общий вид сетчатого ограждения и линии работ</figcaption></figure>
<figure><img src="/assets/mesh-fence-tension-removal.webp" alt="Снятие креплений и протяжек натяжной сетки-рабицы с опорного столба" width="512" height="512" loading="lazy" decoding="async"><figcaption>Освобождение натяжного полотна от креплений</figcaption></figure>
<figure><img src="/assets/mesh-fence-section-removal.webp" alt="Демонтаж отдельной секции сетчатого забора в металлической раме" width="512" height="512" loading="lazy" decoding="async"><figcaption>Разборка рамных секций и соединений</figcaption></figure>
<figure><img src="/assets/mesh-fence-sorted-materials.webp" alt="Снятая сетка-рабица, металлические стойки и крепёж, отсортированные на площадке" width="512" height="512" loading="lazy" decoding="async"><figcaption>Сортировка полотна, стоек и крепёжных элементов</figcaption></figure>
</div>
<h2>Когда демонтируют забор из сетки-рабицы</h2>
<p>Разборка может потребоваться, если ограждение утратило натяжение, сетка порвалась или деформировалась, стойки расшатались, меняется планировка участка либо вместо временного ограждения устанавливается другая конструкция. Иногда требуется снять несколько секций для проезда или доступа к коммуникациям. Полный демонтаж выбирают, когда нужно освободить всю линию забора, включая опоры и основания в согласованном объёме.</p>
<h2>Натяжное и секционное ограждение: в чём разница</h2>
<p>Натяжная конструкция состоит из сетчатого полотна, закреплённого к стойкам. Для устойчивости могут использоваться горизонтальные протяжки, натяжная проволока, крюки, скобы и дополнительные растяжки. При разборке важно контролировать натяжение: после освобождения отдельных креплений полотно может резко ослабнуть или сместиться.</p>
<p>Секционный забор собран из отдельных рам, внутри которых закреплена сетка. Рамы соединяются со стойками болтами, хомутами, скобами или сварными узлами. В таком случае разборку обычно начинают с креплений секций, а опоры рассматривают отдельно.</p>
<h2>Что может входить в демонтаж</h2>
<ul>
<li>Осмотр полотна, рам, протяжек, стоек и способа крепления ограждения.</li>
<li>Снятие натяжных элементов и освобождение сетчатого полотна от крепежа.</li>
<li>Разборка секций в металлической раме и соединений со стойками.</li>
<li>Демонтаж ворот, калитки и отдельных пролётов, если они включены в согласованный объём.</li>
<li>Извлечение опор либо разборка их бетонных оснований по необходимости.</li>
<li>Сортировка сетки и металла, погрузка и вывоз, если эти операции предусмотрены сметой.</li>
</ul>
<h2>Как снимают натяжное полотно</h2>
<p>Перед освобождением сетки определяют, какие протяжки и крепления удерживают полотно и в какой последовательности их можно снять без неконтролируемого смещения. Затем освобождают полотно от скоб, проволоки или других фиксирующих элементов и постепенно снимают его с линии ограждения. Если сетку планируют оставить для повторного применения, способ снятия и место временного складирования определяют заранее.</p>
<p>Сетка может иметь разрывы, растянутые ячейки, коррозию и деформации у креплений. Поэтому возможность повторного использования оценивают по фактическому состоянию полотна, а не только по тому, удалось ли снять его целиком.</p>
<h2>Как разбирают секции в металлической раме</h2>
<p>У секционного забора сначала устанавливают тип соединения рамы со стойками. Болтовые и зажимные соединения освобождают подходящим инструментом. Сварные узлы требуют отдельной оценки и контролируемого отделения, если это необходимо и безопасно для соседних элементов. Снятые панели размещают так, чтобы исключить их падение и повреждение покрытия.</p>
<p>При частичном демонтаже оставшиеся секции и стойки проверяют на устойчивость. Нельзя удалять опорный элемент, если он продолжает удерживать соседнюю часть ограждения, без предварительной подготовки и согласованной последовательности.</p>
<h2>Извлечение стоек и демонтаж оснований</h2>
<p>Опоры сетчатого забора могут быть забивными, заглублёнными в грунт или забетонированными. Способ извлечения зависит от глубины установки, состояния металла, типа грунта и доступа к линии. При наличии отдельных бетонных оснований или общей ленты их удаление рассматривают как самостоятельную операцию.</p>
<p>До разработки грунта обозначают известные кабели, трубы, дренаж и другие подземные коммуникации. Также учитывают расположенные рядом кустарники, деревья, дорожки и соседние конструкции: они могут ограничивать подход инструмента или техники.</p>
<h2>Полный или частичный демонтаж</h2>
<p>Частичная разборка может включать снятие отдельных секций, замену повреждённого полотна или освобождение участка для проезда. Полный демонтаж предполагает удаление всей согласованной линии ограждения. В задании отдельно указывают, требуется ли убрать только сетку, снять рамы и протяжки, извлечь стойки либо демонтировать бетонные основания.</p>
<h2>Сортировка сетки и вывоз материалов</h2>
<p>После снятия полотно, металлические рамы, стойки, протяжки, проволоку и крепёж можно разделить по видам. Сетку, предназначенную для владельца, складывают отдельно от материалов, которые предполагается вывезти. Погрузка, контейнеры, транспортировка и приём отходов входят в объём работ только тогда, когда это указано в согласованном составе.</p>
<h2>От чего зависит стоимость демонтажа сетчатого забора</h2>
<p>На расчёт влияют длина и высота ограждения, натяжная или секционная конструкция, состояние сетки и креплений, число стоек, способ их установки, наличие бетонирования, сложность доступа, необходимость сохранить полотно или рамы, а также объём работ с основаниями, погрузкой и вывозом. Плотная растительность вдоль ограждения и узкий проезд также могут повлиять на организацию работ.</p>
<p>Чтобы сравнивать предложения, следует сопоставлять одинаковый состав: снятие полотна или панелей, разборку креплений, извлечение опор, удаление бетона, сортировку и вывоз.</p>
<h2>Что подготовить для предварительной оценки</h2>
<p>Полезно сообщить примерную длину и высоту забора, указать, натяжной он или секционный, и приложить общий снимок линии ограждения. Дополнительно пригодятся фотографии креплений к стойкам, протяжек, рам, ворот и оснований опор, а также сведения о ширине подъезда. Отдельно укажите, нужно ли сохранить сетку, панели или стойки.</p>
<h2>Связанные услуги</h2>
<ul id="mesh-fence-related">
__RELATED_HTML__
</ul>
<h2>Частые вопросы</h2>
<details><summary>Чем отличается демонтаж натяжной сетки от секционного забора?</summary><p>У натяжной конструкции сначала освобождают полотно и протяжки, контролируя натяжение. У секционного забора снимают отдельные панели и их соединения с опорами.</p></details>
<details><summary>Можно ли свернуть снятую сетку в рулон?</summary><p>Это зависит от состояния полотна, коррозии, разрывов и способа крепления. Возможность сохранить сетку оценивают до начала разборки и предусматривают место для её складирования.</p></details>
<details><summary>Можно ли демонтировать только одну секцию?</summary><p>Частичная разборка возможна, если оставшиеся панели и стойки можно сохранить устойчивыми. Границы работ и порядок снятия определяют по конструкции ограждения.</p></details>
<details><summary>Нужно ли удалять забетонированные столбы?</summary><p>Не обязательно. Стойки могут быть извлечены вместе с основанием, срезаны на согласованной отметке или оставлены, если это соответствует задаче. Удаление бетона оценивают отдельно.</p></details>
<details><summary>Можно ли сохранить металлические стойки и рамы?</summary><p>Возможность повторного использования зависит от коррозии, деформаций и состояния соединений. Элементы, которые требуется сохранить, следует обозначить до начала работ.</p></details>
<details><summary>Что делать с кустарниками вдоль сетки?</summary><p>Растительность может затруднять доступ к креплениям и полотну. До разборки отмечают посадки, которые нужно сохранить, и оценивают возможность подхода с обеих сторон ограждения.</p></details>
<details><summary>Входит ли вывоз сетки и металлических стоек в стоимость?</summary><p>Это определяется согласованным составом. Сортировку, погрузку, контейнеры, транспортировку и приём отходов указывают отдельно.</p></details>
<details><summary>Какие фотографии нужны для оценки объёма?</summary><p>Подойдут общий вид забора, фото креплений сетки к стойкам, натяжных проволок или металлических рам, оснований нескольких опор и подъездных путей.</p></details>
<h2>Запросить расчёт</h2>
<p>Чтобы обсудить демонтаж забора из сетки-рабицы, подготовьте фотографии ограждения и сообщите его примерную длину, тип конструкции, состояние полотна и опор. Отдельно укажите, какие элементы требуется сохранить и нужно ли удалять бетонные основания.</p>
<p><a href="/kontakty/">Связаться и обсудить объект</a></p>
</main>
SGMESH_FENCE;
    }
"""
    branch = branch.replace("__RELATED_HTML__", related_html)
    source_text = source_text.replace(anchor, branch + "\n" + anchor, 1)
    candidate_bytes = source_text.encode("utf-8")
    candidate_sha = sha(candidate_bytes)
    candidate_path = OUT / "site-page-router-mesh-fence-candidate.php"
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
    sheet_path = OUT / "mesh-fence-contact-sheet.png"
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
            related_links:Array.from(document.querySelectorAll('#mesh-fence-related a[href]')).map(a=>a.getAttribute('href')),
            viewport_width:window.innerWidth, document_width:document.documentElement.scrollWidth
          };
        }""")
        browser_result["desktop"] = desktop
        page.screenshot(path=str(OUT / "mesh-fence-desktop.png"), full_page=True)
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
        page.screenshot(path=str(OUT / "mesh-fence-mobile.png"), full_page=True)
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
    print("MESH_FENCE_DEPLOYMENT=SUCCESS")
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
    print("MESH_FENCE_DEPLOYMENT=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
