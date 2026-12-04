from __future__ import annotations
import os, sys, json, hashlib, io, subprocess, time, re, html
from pathlib import Path
from urllib.parse import urlsplit, urljoin

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteUploadInterruptedError
from playwright.sync_api import sync_playwright

OUT = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True, exist_ok=True)
BASE_URL = "https://stroy-garant1.ru"
PAGE = json.loads(Path("page.json").read_text(encoding="utf-8"))
SLUG = PAGE["slug"]
PAGE_URL = PAGE["url"].rstrip("/") + "/"
EXPECTED_PATH = urlsplit(PAGE_URL).path
TARGET = "site-page-router.php"

report = {
    "status": "running",
    "site": BASE_URL,
    "page_url": PAGE_URL,
    "slug": SLUG,
    "mode": "text_and_inline_svg_only",
    "images_generated": 0,
    "images_uploaded": 0,
    "crazyrouter_requests": 0,
    "external_image_assets": 0,
    "database_modified": False,
    "sitemap_modified": False,
    "robots_policy": "preserve_noindex_follow",
    "site_files_modified": [],
    "router_before_sha256": None,
    "router_after_sha256": None,
    "router_backup": None,
    "browser_qa": {},
    "rollback": None,
}
api = None
router_written = False
backup_id = None
candidate_sha = None
router_before = None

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
                "operation": label,
                "attempt": attempt,
                "error_type": type(exc).__name__,
            })
            if attempt < attempts:
                time.sleep(min(base_pause * attempt, 8))
    raise RuntimeError(label + " failed after bounded retries: " + type(last).__name__) from last

def save():
    (OUT / (SLUG + "-deployment-report.json")).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

def esc(value) -> str:
    return html.escape(str(value), quote=True)

def phpq(value) -> str:
    text = str(value).replace("\\", "\\\\").replace("'", "\\'").replace("\r", "").replace("\n", "\\n")
    return "'" + text + "'"

ICONS = {
    "plan": '<svg class="sg-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H20v13H5.5A1.5 1.5 0 0 0 4 18.5z"/><path d="M4 18.5A1.5 1.5 0 0 1 5.5 17H20M8 8h8M8 11h5"/></svg>',
    "layers": '<svg class="sg-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 16l9 5 9-5"/></svg>',
    "check": '<svg class="sg-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20 7 10 17l-5-5"/><path d="M21 12a9 9 0 1 1-5.7-8.4"/></svg>',
    "route": '<svg class="sg-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="6" cy="5" r="2"/><circle cx="18" cy="19" r="2"/><path d="M6 7v3a3 3 0 0 0 3 3h6a3 3 0 0 1 3 3v1"/></svg>',
    "drop": '<svg class="sg-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11Z"/><path d="M9 15a3 3 0 0 0 3 3"/></svg>',
    "shield": '<svg class="sg-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 3 20 6v5c0 5-3.4 8.3-8 10-4.6-1.7-8-5-8-10V6z"/><path d="m8.5 12 2.2 2.2 4.8-4.8"/></svg>',
}
def icon(name: str) -> str:
    return ICONS.get(name, ICONS["check"])

def build_main() -> str:
    style = r"""
<style>
.sg-text-service{--sg-ink:#172b3a;--sg-muted:#526474;--sg-line:#dce6eb;--sg-accent:#147b72;--sg-soft:#f2f7f6;max-width:1120px;margin:0 auto;color:var(--sg-ink);font-size:16px;line-height:1.72}
.sg-text-service *{box-sizing:border-box}
.sg-text-service h2{margin:0 0 14px;color:var(--sg-ink);font-size:clamp(22px,3vw,30px);line-height:1.22;letter-spacing:-.02em}
.sg-text-service h3{margin:0 0 8px;font-size:18px;line-height:1.35;color:var(--sg-ink)}
.sg-text-service p{margin:0 0 12px;color:var(--sg-muted)}
.sg-text-service .sg-kicker{display:inline-flex;align-items:center;gap:8px;color:var(--sg-accent);font-size:12px;font-weight:800;letter-spacing:.09em;text-transform:uppercase}
.sg-text-service .sg-svg{width:26px;height:26px;flex:0 0 26px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.sg-text-service .sg-lead{padding:clamp(22px,4vw,40px);margin:0 0 22px;border:1px solid var(--sg-line);border-radius:22px;background:linear-gradient(135deg,#f3f8f7 0%,#fff 72%);box-shadow:0 10px 28px rgba(27,56,66,.05)}
.sg-text-service .sg-lead h2{margin:12px 0}
.sg-text-service .sg-lead p{max-width:900px;font-size:17px}
.sg-text-service .sg-feature-grid,.sg-text-service .sg-process-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:18px 0 30px}
.sg-text-service .sg-feature,.sg-text-service .sg-process-card{padding:20px;border:1px solid var(--sg-line);border-radius:16px;background:#fff;box-shadow:0 5px 18px rgba(27,56,66,.035)}
.sg-text-service .sg-icon-wrap{display:flex;width:44px;height:44px;align-items:center;justify-content:center;margin-bottom:12px;border-radius:13px;background:var(--sg-soft);color:var(--sg-accent)}
.sg-text-service .sg-feature p,.sg-text-service .sg-process-card p{margin:0;font-size:14px}
.sg-text-service .sg-topics{display:grid;gap:12px;margin:28px 0}
.sg-text-service .sg-topic{display:grid;grid-template-columns:54px minmax(0,1fr);gap:16px;padding:22px;border:1px solid var(--sg-line);border-radius:16px;background:#fff}
.sg-text-service .sg-topic-number{display:flex;width:42px;height:42px;align-items:center;justify-content:center;border-radius:12px;background:var(--sg-soft);color:var(--sg-accent);font-weight:800;font-variant-numeric:tabular-nums}
.sg-text-service .sg-topic p{margin:0}
.sg-text-service .sg-process{margin:30px 0;padding:clamp(22px,4vw,34px);border-radius:20px;background:#f5f8fa}
.sg-text-service .sg-process-grid{grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:0}
.sg-text-service .sg-process-card{padding:17px}
.sg-text-service .sg-process-card .sg-step{display:block;margin-bottom:8px;color:var(--sg-accent);font-size:12px;font-weight:800;letter-spacing:.08em}
.sg-text-service .sg-note{display:grid;grid-template-columns:38px minmax(0,1fr);gap:12px;align-items:start;margin:28px 0;padding:22px;border-left:4px solid var(--sg-accent);border-radius:0 14px 14px 0;background:var(--sg-soft)}
.sg-text-service .sg-note p{margin:0}
.sg-text-service .sg-related-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:18px 0 30px}
.sg-text-service .sg-related-link{display:flex;align-items:center;gap:10px;padding:14px 16px;border:1px solid var(--sg-line);border-radius:13px;color:var(--sg-ink);text-decoration:none;background:#fff;transition:border-color .15s,transform .15s}
.sg-text-service .sg-related-link:hover{border-color:var(--sg-accent);transform:translateY(-1px)}
.sg-text-service .sg-related-link .sg-svg{width:20px;height:20px;flex-basis:20px;color:var(--sg-accent)}
.sg-text-service .sg-faq{margin:30px 0}
.sg-text-service .sg-faq details{margin:9px 0;border:1px solid var(--sg-line);border-radius:13px;background:#fff;overflow:hidden}
.sg-text-service .sg-faq summary{position:relative;padding:16px 48px 16px 18px;cursor:pointer;font-weight:700;color:var(--sg-ink);list-style:none}
.sg-text-service .sg-faq summary::-webkit-details-marker{display:none}
.sg-text-service .sg-faq summary:after{content:"+";position:absolute;right:18px;top:11px;color:var(--sg-accent);font-size:24px;font-weight:500}
.sg-text-service .sg-faq details[open] summary:after{content:"−"}
.sg-text-service .sg-faq details p{padding:0 18px 17px;margin:0}
.sg-text-service .sg-cta{margin:32px 0 8px;padding:clamp(24px,4vw,38px);border-radius:20px;background:#173c46;color:#fff}
.sg-text-service .sg-cta h2,.sg-text-service .sg-cta p{color:#fff}
.sg-text-service .sg-cta p{max-width:850px;opacity:.9}
.sg-text-service .sg-cta-link{display:inline-flex;align-items:center;gap:9px;margin-top:8px;padding:12px 18px;border-radius:11px;background:#fff;color:#173c46;font-weight:800;text-decoration:none}
.sg-text-service .sg-cta-link .sg-svg{width:20px;height:20px;flex-basis:20px}
@media(max-width:760px){.sg-text-service .sg-feature-grid{grid-template-columns:1fr}.sg-text-service .sg-process-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.sg-text-service .sg-topic{grid-template-columns:42px minmax(0,1fr);gap:11px;padding:17px}.sg-text-service .sg-related-grid{grid-template-columns:1fr}}
@media(max-width:420px){.sg-text-service{font-size:15px}.sg-text-service .sg-process-grid{grid-template-columns:1fr}.sg-text-service .sg-topic{padding:15px}.sg-text-service .sg-topic-number{width:36px;height:36px}}
</style>
"""
    intro = esc(PAGE["intro"])
    title = esc(PAGE["title"])
    kicker = esc(PAGE.get("eyebrow", "УСЛУГИ ПО БЛАГОУСТРОЙСТВУ"))
    parts = [style, '<div class="sg-text-service">']
    parts.append(
        '<section class="sg-lead"><span class="sg-kicker">' + icon("route") + kicker +
        '</span><h2>Решение для участка с учётом реальных условий</h2><p>' + intro +
        '</p><p>Перед началом работ согласуем назначение площадки или маршрута, оцениваем рельеф и существующее основание, уточняем предполагаемую нагрузку и требования к эксплуатации. Конструкция подбирается под объект, а не по универсальному шаблону.</p></section>'
    )
    features = [
        ("Планирование по месту", "Учитываем размеры, рельеф, тип грунта, направления движения, примыкания и условия подъезда к рабочей зоне.", "plan"),
        ("Подготовка основания", "Соблюдаем последовательность слоёв, контролируем уплотнение и не допускаем смешивания материалов с неподходящим грунтом.", "layers"),
        ("Контроль деталей", "Проверяем геометрию, устойчивость краёв, сопряжения и отвод воды — именно эти детали влияют на удобство эксплуатации.", "check"),
    ]
    parts.append('<section class="sg-feature-grid" aria-label="Принципы выполнения работ">')
    for heading, body, symbol in features:
        parts.append(
            '<article class="sg-feature"><span class="sg-icon-wrap">' + icon(symbol) +
            '</span><h3>' + esc(heading) + '</h3><p>' + esc(body) + '</p></article>'
        )
    parts.append('</section><section class="sg-topics" aria-label="Подробности услуги">')
    for index, pair in enumerate(PAGE["sections"], 1):
        heading, body = pair[0], pair[1]
        parts.append(
            '<article class="sg-topic"><span class="sg-topic-number">' + f'{index:02d}' +
            '</span><div><h2>' + esc(heading) + '</h2><p>' + esc(body) + '</p></div></article>'
        )
    parts.append('</section>')
    stages = [
        ("01", "Осмотр и разметка", "Уточняем границы работ, высотные отметки, ширину, доступ техники, расположение существующих покрытий и коммуникаций."),
        ("02", "Подготовка площадки", "Организуем рабочую зону, снимаем неподходящий верхний слой там, где это предусмотрено, формируем проектный профиль и основание."),
        ("03", "Устройство конструкции", "Последовательно выполняем предусмотренные слои, устанавливаем ограничители и укладываем выбранное покрытие с учётом назначения объекта."),
        ("04", "Проверка результата", "Контролируем ровность, примыкания, устойчивость краёв и направление стока, после чего даём рекомендации по началу эксплуатации."),
    ]
    parts.append('<section class="sg-process"><h2>Как организуем работы</h2><p>Последовательность уточняется после осмотра участка. Основные этапы помогают заранее понять объём работ и точки контроля качества.</p><div class="sg-process-grid">')
    for number, heading, body in stages:
        parts.append(
            '<article class="sg-process-card"><span class="sg-step">ЭТАП ' + number +
            '</span><h3>' + esc(heading) + '</h3><p>' + esc(body) + '</p></article>'
        )
    parts.append('</div></section>')
    parts.append(
        '<section class="sg-note">' + icon("shield") +
        '<div><h2>Что важно для надёжного результата</h2><p>Нельзя выбирать конструкцию покрытия только по внешнему виду или цене материала. Значение имеют несущая способность грунта, нагрузка, толщина и уплотнение основания, фиксация краёв, уклоны и условия водоотведения. Эти параметры оцениваются вместе, чтобы покрытие работало как единая система.</p></div></section>'
    )
    parts.append('<section aria-label="Связанные услуги"><h2>Смежные работы и решения</h2><p>При комплексном благоустройстве удобно заранее связать покрытие с соседними маршрутами, парковкой, въездом и водоотведением. Посмотрите смежные услуги:</p><div class="sg-related-grid" id="service-related">')
    related = []
    seen = set()
    for slug, label in PAGE.get("related_services", []):
        if PAGE_KIND == "category" and slug == SLUG and isinstance(services.get(slug), dict):
            item = services.get(slug)
        else:
            item = groups.get(slug) or categories.get(slug) or services.get(slug)
        if isinstance(item, dict):
            url = item.get("url")
            if isinstance(url, str) and url.startswith("/") and url != EXPECTED_PATH and url not in seen:
                related.append((url, label))
                seen.add(url)
    minimum_related = 3 if PAGE_KIND == "service" else 1
    if len(related) < minimum_related:
        raise RuntimeError("Too few related pages are confirmed in the live registry for this page kind.")
    for url, label in related:
        parts.append('<a class="sg-related-link" href="' + esc(url) + '">' + icon("route") + '<span>' + esc(label) + '</span></a>')
    parts.append('</div></section>')
    parts.append('<section class="sg-faq"><h2>Частые вопросы</h2><p>Ответы помогают понять общие принципы. Точное решение определяется после оценки конкретного участка и условий эксплуатации.</p>')
    for question, answer in PAGE["faqs"]:
        parts.append('<details><summary>' + esc(question) + '</summary><p>' + esc(answer) + '</p></details>')
    parts.append('</section>')
    parts.append(
        '<section class="sg-cta"><span class="sg-kicker" style="color:#b8e3dc">ОБСУДИМ ВАШ ОБЪЕКТ</span>' +
        '<h2>Нужен расчёт работ?</h2><p>' + esc(PAGE["cta_text"]) +
        ' Для предварительной оценки подготовьте адрес или населённый пункт, примерные размеры, назначение площадки, сведения о грунте и фотографии объекта при наличии. Фотографии можно приложить к обращению, но на этой странице они не используются.</p>' +
        '<a class="sg-cta-link" href="/kontakty/">' + icon("check") + '<span>Связаться и обсудить объект</span></a></section>'
    )
    parts.append('</div>')
    result = "\n".join(parts)
    if re.search(r"<\s*(img|picture|source|video)\b", result, re.IGNORECASE):
        raise RuntimeError("The generated page contains a raster/media element.")
    if "url(" in result.lower():
        raise RuntimeError("The generated page contains an external or CSS image URL.")
    if result.count("<svg") < 6:
        raise RuntimeError("The generated page does not contain enough inline SVG icons.")
    return result

try:
    if not SLUG or not PAGE.get("url") or not PAGE.get("title"):
        raise RuntimeError("The page draft is missing its registry identity.")
    if urlsplit(PAGE_URL).hostname not in {"stroy-garant1.ru", "www.stroy-garant1.ru"}:
        raise RuntimeError("The draft URL does not belong to the approved site domain.")
    if len(PAGE.get("sections", [])) < 10 or len(PAGE.get("faqs", [])) < 8:
        raise RuntimeError("The reviewed text draft failed its content structure gate.")
    if EXPECTED_PATH != PAGE.get("url", "").split("stroy-garant1.ru", 1)[-1].rstrip("/") + "/":
        raise RuntimeError("The draft URL path could not be normalized safely.")

    api = SiteFilesApiClient.from_environment()
    ping = retry("Site Handler ping", api.ping)
    caps = retry("Site Handler capabilities", lambda: api.capabilities(refresh=True))
    features = caps.get("features", {}) if isinstance(caps, dict) else {}
    if features.get("resumable_upload") is not True or features.get("sha256") is not True:
        raise RuntimeError("Site Handler lacks required resumable upload/SHA-256 features.")
    report["site_handler"] = {
        "reachable": isinstance(ping, dict),
        "resumable_upload": True,
        "sha256": True,
        "handler_version": caps.get("handler_version"),
    }

    live = retry("read current PHP router", lambda: api.read_bytes(TARGET))
    router_before = sha(live)
    report["router_before_sha256"] = router_before
    source = live.decode("utf-8-sig")

    registry_raw = retry("read service registry", lambda: api.read_bytes("service-pages.json"))
    registry = json.loads(registry_raw.decode("utf-8-sig"))
    categories, groups, services = {}, {}, {}
    category_entries = registry.get("categories", [])
    group_entries = []
    service_entries = []
    for category in category_entries:
        if isinstance(category, dict):
            categories[category.get("slug")] = category
            for group in category.get("groups", []):
                if not isinstance(group, dict):
                    continue
                group_entries.append(group)
                groups[group.get("slug")] = group
                for service in group.get("services", []):
                    if isinstance(service, dict):
                        service_entries.append(service)
                        services[service.get("slug")] = service
    path_parts = [part for part in EXPECTED_PATH.strip("/").split("/") if part]
    if len(path_parts) == 2 and path_parts[0] == "uslugi":
        PAGE_KIND = "category"
        registry_candidates = category_entries
    elif len(path_parts) == 3 and path_parts[0] == "uslugi":
        PAGE_KIND = "group"
        registry_candidates = group_entries
    elif len(path_parts) == 4 and path_parts[0] == "uslugi":
        PAGE_KIND = "service"
        registry_candidates = service_entries
    else:
        raise RuntimeError("The page URL is not a supported category, group, or service path.")
    if path_parts[-1] != SLUG:
        raise RuntimeError("The page slug does not match the final URL segment.")
    registered = next(
        (item for item in registry_candidates
         if isinstance(item, dict) and item.get("slug") == SLUG and item.get("url") == EXPECTED_PATH),
        None
    )
    if not isinstance(registered, dict):
        raise RuntimeError("The live registry does not confirm the exact page kind, slug, and URL.")
    report["page_kind"] = PAGE_KIND
    report["registry_title"] = registered.get("title")
    main_html = build_main()
    page_title = PAGE.get("meta_title") or PAGE["title"]
    page_desc = PAGE["description"]
    hero_intro = PAGE["intro"][:360].rsplit(" ", 1)[0].rstrip(" ,;:") + "."
    php_branch = ""
    if PAGE_KIND == "service":
        route_pattern = re.compile(
            r"(?m)^[ \t]*if\s*\(\(\$service\['slug'\]\s*\?\?\s*''\)\s*===\s*'" + re.escape(SLUG) + r"'\)\s*\{"
        )
        route_matches = list(route_pattern.finditer(source))
        report["route_match_count_before"] = len(route_matches)
        if len(route_matches) > 1:
            raise RuntimeError("The target service slug has multiple dedicated routes; refusing ambiguous replacement.")
        if len(route_matches) == 1:
            route_match = route_matches[0]
            branch_start = route_match.start()
            close_match = re.search(r"\n[ \t]*\}\s*\n", source[route_match.end():])
            if not close_match:
                raise RuntimeError("Could not locate the end of the existing service route block.")
            branch_end = route_match.end() + close_match.end()
            next_pattern = re.compile(
                r"(?m)^[ \t]*if\s*\(\(\$service\['slug'\]\s*\?\?\s*''\)\s*===\s*'[^']+'\)\s*\{"
            )
            next_route = next_pattern.search(source, route_match.end())
            if next_route and next_route.start() < branch_end:
                raise RuntimeError("Nested service route marker found; refusing branch replacement.")
            route_mode = "replace_existing_service"
        else:
            anchor = "    if (($service['slug'] ?? '') === 'demontazhnye-raboty-zimoy') {"
            if source.count(anchor) != 1:
                raise RuntimeError("Could not uniquely locate the reviewed service route insertion anchor.")
            route_mode = "insert_new_service"
        php_branch = (
            "    if (($service['slug'] ?? '') === " + phpq(SLUG) + ") {\n"
            "        $pageTitle = " + phpq(page_title) + ";\n"
            "        $pageDescription = " + phpq(page_desc) + ";\n"
            "        $pageHeroTitle = " + phpq(PAGE["title"]) + ";\n"
            "        $pageHeroEyebrow = " + phpq(PAGE.get("eyebrow", "УСЛУГИ")) + ";\n"
            "        $pageHeroIntro = " + phpq(hero_intro) + ";\n"
            "        $pageHeroImage = '';\n"
            "        $pageSocialImage = '';\n"
            "        $pageRobots = 'noindex,follow';\n"
            "        $pageCanonicalUrl = 'https://' . $host . $service['url'];\n"
            "        $pageSchemaData = ['@context' => 'https://schema.org', '@type' => 'Service', '@id' => $pageCanonicalUrl . '#service', 'name' => "
            + phpq(PAGE["title"]) + ", 'serviceType' => " + phpq(PAGE["title"]) +
            ", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];\n"
            "        $main = <<<'SGTEXTONLYPAGE'\n" + main_html + "\nSGTEXTONLYPAGE;\n"
            "    }\n\n"
        )
        if route_mode == "replace_existing_service":
            candidate_text = source[:branch_start] + php_branch + source[branch_end:]
        else:
            candidate_text = source.replace(anchor, php_branch + anchor, 1)
        route_count_after = len(list(route_pattern.finditer(candidate_text)))
        report["route_match_count_before"] = len(route_matches)
        report["route_match_count_after"] = route_count_after
        report["route_update_mode"] = route_mode
    else:
        parent_var = "$category" if PAGE_KIND == "category" else "$group"
        overlay_schema_type = "CollectionPage"
        overlay = (
            "            $pageTitle = " + phpq(page_title) + ";\n"
            "            $pageDescription = " + phpq(page_desc) + ";\n"
            "            $pageHeroTitle = " + phpq(PAGE["title"]) + ";\n"
            "            $pageHeroEyebrow = " + phpq(PAGE.get("eyebrow", "УСЛУГИ")) + ";\n"
            "            $pageHeroIntro = " + phpq(hero_intro) + ";\n"
            "            $pageHeroImage = '';\n"
            "            $pageSocialImage = '';\n"
            "            $pageRobots = 'noindex,follow';\n"
            "            $pageCanonicalUrl = 'https://' . $host . " + parent_var + "['url'];\n"
            "            $pageSchemaData = ['@context' => 'https://schema.org', '@type' => " + phpq(overlay_schema_type) +
            ", '@id' => $pageCanonicalUrl . '#webpage', 'name' => " + phpq(PAGE["title"]) +
            ", 'description' => $pageDescription, 'url' => $pageCanonicalUrl];\n"
            "            $main = <<<'SGTEXTONLYPAGE'\n" + main_html + "\nSGTEXTONLYPAGE;\n"
        )
        php_branch = overlay
        if PAGE_KIND == "category":
            category_marker = re.compile(r"\}[ \t]*elseif[ \t]*\(\$group[ \t]*===[ \t]*null\)[ \t]*\{")
            group_marker = re.compile(r"\}[ \t]*elseif[ \t]*\(\$service[ \t]*===[ \t]*null\)[ \t]*\{")
            cat_matches = list(category_marker.finditer(source))
            next_matches = list(group_marker.finditer(source))
            if len(cat_matches) != 1 or len(next_matches) != 1 or cat_matches[0].end() >= next_matches[0].start():
                raise RuntimeError("Could not uniquely locate the category fallback branch.")
            cat_match = cat_matches[0]
            next_match = next_matches[0]
            category_body = source[cat_match.end():next_match.start()]
            condition = "($category['url'] ?? '') === " + phpq(EXPECTED_PATH)
            existing_condition = re.search(
                r"if\s*\(\s*\(\$category\['url'\]\s*\?\?\s*''\)\s*===\s*'[^']+'\s*\)\s*\{",
                category_body
            )
            if existing_condition:
                existing_else = re.search(r"\}[ \t]*else[ \t]*\{", category_body[existing_condition.end():])
                if not existing_else:
                    raise RuntimeError("Could not extend the existing category URL route chain.")
                insert_at = cat_match.end() + existing_condition.end() + existing_else.start()
                candidate_text = (
                    source[:insert_at] + "} elseif (" + condition + ") {\n" + overlay +
                    source[insert_at:]
                )
                report["route_update_mode"] = "extend_category_exact_url_chain"
                report["route_match_count_before"] = 1
                report["route_match_count_after"] = 2
            else:
                wrapped = (
                    "\n        if (" + condition + ") {\n" + overlay +
                    "        } else {" + category_body + "\n        }\n"
                )
                candidate_text = source[:cat_match.end()] + wrapped + source[next_match.start():]
                report["route_update_mode"] = "wrap_category_fallback_by_exact_url"
                report["route_match_count_before"] = 0
                report["route_match_count_after"] = 1
        else:
            group_marker = re.compile(r"\}[ \t]*elseif[ \t]*\(\$service[ \t]*===[ \t]*null\)[ \t]*\{")
            group_matches = list(group_marker.finditer(source))
            if len(group_matches) != 1:
                raise RuntimeError("Could not uniquely locate the group fallback branch.")
            gmatch = group_matches[0]
            group_body = source[gmatch.end():]
            condition = "($group['url'] ?? '') === " + phpq(EXPECTED_PATH)
            existing_condition = re.search(
                r"if\s*\(\s*\(\$group\['url'\]\s*\?\?\s*''\)\s*===\s*'[^']+'\s*\)\s*\{",
                group_body
            )
            if existing_condition:
                existing_else = re.search(r"\}[ \t]*else[ \t]*\{", group_body[existing_condition.end():])
                if not existing_else:
                    raise RuntimeError("Could not extend the existing group URL route chain.")
                insert_at = gmatch.end() + existing_condition.end() + existing_else.start()
                candidate_text = (
                    source[:insert_at] + "} elseif (" + condition + ") {\n" + overlay +
                    source[insert_at:]
                )
                report["route_update_mode"] = "extend_group_exact_url_chain"
                report["route_match_count_before"] = 1
                report["route_match_count_after"] = 2
            else:
                closing_else = re.search(r"\}[ \t]*else[ \t]*\{", group_body)
                if not closing_else:
                    raise RuntimeError("Could not locate the end of the group fallback branch.")
                group_end = gmatch.end() + closing_else.start()
                original_body = source[gmatch.end():group_end]
                wrapped = (
                    "\n        if (" + condition + ") {\n" + overlay +
                    "        } else {" + original_body + "\n        }\n"
                )
                candidate_text = source[:gmatch.end()] + wrapped + source[group_end:]
                report["route_update_mode"] = "wrap_group_fallback_by_exact_url"
                report["route_match_count_before"] = 0
                report["route_match_count_after"] = 1
    if "$pageCanonicalUrl" not in php_branch:
        raise RuntimeError("Candidate PHP route does not set a canonical URL.");
    if re.search(r"<\s*(img|picture|source|video)\b", php_branch, re.IGNORECASE) or "url(" in php_branch.lower():
        raise RuntimeError("The PHP route contains an unexpected image element or image URL.")

    candidate_bytes = candidate_text.encode("utf-8")
    candidate_sha = sha(candidate_bytes)
    candidate_path = OUT / ("site-page-router-" + SLUG + "-candidate.php")
    candidate_path.write_bytes(candidate_bytes)
    lint = subprocess.run(
        ["php", "-l", str(candidate_path)],
        capture_output=True, text=True, timeout=90
    )
    report["php_lint"] = {
        "exit_code": lint.returncode,
        "stdout": lint.stdout.strip(),
        "stderr": lint.stderr.strip(),
    }
    if lint.returncode != 0:
        raise RuntimeError("Candidate PHP failed php -l.")

    upload = None
    try:
        upload = api.upload_file(
            TARGET,
            io.BytesIO(candidate_bytes),
            overwrite=True,
            expected_target_sha256=router_before,
            create_parents=False,
            chunk_bytes=1024 * 1024,
        )
    except SiteUploadInterruptedError as interrupted:
        report["upload_id"] = interrupted.upload_id
        for attempt in range(1, 5):
            try:
                upload = api.resume_upload(
                    interrupted.upload_id, io.BytesIO(candidate_bytes), chunk_bytes=1024 * 1024
                )
                break
            except SiteUploadInterruptedError as resume_error:
                report.setdefault("resume_attempts", []).append({
                    "attempt": attempt,
                    "received_bytes": resume_error.received_bytes,
                    "error_type": type(resume_error).__name__,
                })
                current = retry("check router after interrupted upload", lambda: api.hash(TARGET), attempts=3)
                if current.get("sha256") == candidate_sha:
                    report["upload_committed_response_lost"] = True
                    break
                if attempt == 4:
                    raise
                time.sleep(min(attempt * 3, 8))
    if upload is not None:
        backup_id = upload.get("backup")
        router_written = upload.get("committed") is True and upload.get("sha256") == candidate_sha
        report["router_upload"] = {
            "committed": router_written,
            "bytes": upload.get("bytes"),
            "sha256": upload.get("sha256"),
            "backup_created": bool(backup_id),
        }
        if not router_written or not backup_id:
            raise RuntimeError("Site Handler did not confirm both the router commit and its private backup.")
        report["router_backup"] = backup_id
    else:
        current = retry("verify router after interrupted upload", lambda: api.hash(TARGET), attempts=3)
        router_written = current.get("sha256") == candidate_sha
        if not router_written:
            raise RuntimeError("The interrupted router upload could not be confirmed.")
        report["router_upload"] = {"committed": True, "commit_response_lost": True, "sha256": candidate_sha}
        raise RuntimeError("The router appears updated but the upload backup identifier was not confirmed; stopping before browser QA.")

    installed = retry("verify installed router", lambda: api.hash(TARGET))
    report["router_after_sha256"] = installed.get("sha256")
    if installed.get("sha256") != candidate_sha:
        raise RuntimeError("Installed router SHA-256 differs from the candidate.")

    browser = {}
    with sync_playwright() as playwright:
        browser_obj = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser_obj.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        response = page.goto(PAGE_URL, wait_until="domcontentloaded", timeout=60000)
        browser["http_status"] = response.status if response else None
        page.wait_for_load_state("networkidle", timeout=30000)
        desktop = page.evaluate(r"""
() => {
  const meta = n => document.querySelector('meta[name="' + n + '"]')?.content || null;
  const root = document.querySelector('.sg-text-service') || document.querySelector('main') || document.body;
  const tx = (root.innerText || '').trim();
  const elements = Array.from(root.querySelectorAll('*'));
  return {
    title: document.title,
    description: meta('description'),
    robots: meta('robots'),
    canonical: document.querySelector('link[rel="canonical"]')?.href || null,
    h1: Array.from(document.querySelectorAll('h1')).map(x => x.innerText.trim()),
    h2: Array.from(root.querySelectorAll('h2')).map(x => x.innerText.trim()),
    faq_count: root.querySelectorAll('details').length,
    main_words: tx.split(/\s+/).filter(Boolean).length,
    main_image_count: root.querySelectorAll('img, picture, source, video, canvas').length,
    svg_count: root.querySelectorAll('svg').length,
    svg_external_images: root.querySelectorAll('svg image, svg use[href^="http"]').length,
    photo_backgrounds: elements.some(x => getComputedStyle(x).backgroundImage.includes('url(')),
    placeholder: tx.includes('Страница создана и подготовлена для последующего наполнения'),
    has_cta: tx.includes('Связаться и обсудить объект') && !!root.querySelector('a[href="/kontakty/"]'),
    related_links: Array.from(root.querySelectorAll('#service-related a[href]')).map(a => a.getAttribute('href')),
    style_count: document.querySelectorAll('style').length,
    service_wrapper: !!document.querySelector('.sg-text-service'),
    feature_grid_display: getComputedStyle(root.querySelector('.sg-feature-grid')).display,
    lead_border_radius: getComputedStyle(root.querySelector('.sg-lead')).borderRadius,
    viewport_width: window.innerWidth,
    document_width: document.documentElement.scrollWidth
  };
}
""")
        browser["desktop"] = desktop
        page.screenshot(path=str(OUT / (SLUG + "-desktop-qa.png")), full_page=True)
        canonical_ok = bool(desktop["canonical"]) and urlsplit(desktop["canonical"]).path.rstrip("/") == EXPECTED_PATH.rstrip("/")
        robots = (desktop["robots"] or "").lower()
        checks = {
            "http_200": browser["http_status"] == 200,
            "one_h1": len(desktop["h1"]) == 1,
            "enough_h2": len(desktop["h2"]) >= 13,
            "enough_faq": desktop["faq_count"] >= 8,
            "enough_words": desktop["main_words"] >= 650,
            "no_raster_media": desktop["main_image_count"] == 0,
            "inline_svg_icons": desktop["svg_count"] >= 6,
            "no_external_svg_images": desktop["svg_external_images"] == 0,
            "no_css_photo_backgrounds": not desktop["photo_backgrounds"],
            "not_placeholder": not desktop["placeholder"],
            "has_cta": desktop["has_cta"],
            "canonical_matches": canonical_ok,
            "robots_noindex_follow": "noindex" in robots and "follow" in robots,
            "style_block_present": desktop["style_count"] >= 1,
            "service_wrapper_present": desktop["service_wrapper"],
            "feature_grid_styled": desktop["feature_grid_display"] == "grid",
            "lead_card_styled": desktop["lead_border_radius"] not in ("0px", "0"),
        }
        browser["qa_checks"] = checks
        if not all(checks.values()):
            browser_obj.close()
            report["browser_qa"] = browser
            save()
            raise RuntimeError("The text-only page failed browser QA: " + json.dumps(checks, ensure_ascii=False))

        related_checks = []
        for href in desktop["related_links"]:
            result = page.request.get(urljoin(BASE_URL, href), timeout=20000)
            related_checks.append({"href": href, "status": result.status})
        browser["related_link_checks"] = related_checks
        minimum_link_checks = 3 if PAGE_KIND == "service" else 1
        if len(related_checks) < minimum_link_checks or any(item["status"] != 200 for item in related_checks):
            browser_obj.close()
            report["browser_qa"] = browser
            save()
            raise RuntimeError("Related internal links failed live HTTP verification.")

        page.set_viewport_size({"width": 390, "height": 844})
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_load_state("networkidle", timeout=30000)
        mobile = page.evaluate(r"""
() => ({
  viewport_width: window.innerWidth,
  document_width: document.documentElement.scrollWidth,
  horizontal_overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
  main_image_count: (document.querySelector('.sg-text-service') || document.querySelector('main') || document.body).querySelectorAll('img, picture, source, video, canvas').length,
  svg_count: (document.querySelector('.sg-text-service') || document.querySelector('main') || document.body).querySelectorAll('svg').length,
  h1_count: document.querySelectorAll('h1').length
})
""")
        browser["mobile"] = mobile
        page.screenshot(path=str(OUT / (SLUG + "-mobile-qa.png")), full_page=True)
        browser_obj.close()
        if mobile["horizontal_overflow"] or mobile["main_image_count"] != 0 or mobile["h1_count"] != 1:
            report["browser_qa"] = browser
            save()
            raise RuntimeError("Mobile layout failed overflow, image-free or heading checks.")

    report["browser_qa"] = browser
    report["status"] = "success"
    report["site_files_modified"] = [TARGET]
    report["database_modified"] = False
    report["sitemap_modified"] = False
    report["robots_preserved"] = "noindex,follow"
    save()
    print("TEXT_ONLY_SERVICE_PAGE_PUBLISH=SUCCESS")
    print(json.dumps({
        "url": PAGE_URL,
        "router_sha256": report["router_after_sha256"],
        "backup_created": bool(backup_id),
        "images_generated": 0,
        "images_uploaded": 0,
        "h1": len(browser["desktop"]["h1"]),
        "h2": len(browser["desktop"]["h2"]),
        "faq": browser["desktop"]["faq_count"],
        "words": browser["desktop"]["main_words"],
        "svg_icons": browser["desktop"]["svg_count"],
        "related_links": len(browser["related_link_checks"]),
        "mobile_horizontal_overflow": browser["mobile"]["horizontal_overflow"],
        "database_modified": False,
    }, ensure_ascii=False, indent=2))
except Exception as exc:
    report["status"] = "failed"
    report["error"] = type(exc).__name__ + ": " + str(exc)
    if api is not None and router_written and backup_id and candidate_sha:
        try:
            current = retry("check router before rollback", lambda: api.hash(TARGET), attempts=3)
            if current.get("sha256") == candidate_sha:
                restored = api.backup_restore(backup_id, TARGET, expected_target_sha256=candidate_sha)
                verified = retry("verify router rollback", lambda: api.hash(TARGET), attempts=3)
                report["rollback"] = {
                    "attempted": True,
                    "handler_result": restored,
                    "restored_sha256": verified.get("sha256"),
                    "success": verified.get("sha256") == router_before,
                }
        except Exception as rollback_error:
            report["rollback"] = {
                "attempted": True,
                "success": False,
                "error_type": type(rollback_error).__name__,
            }
    report["site_files_modified"] = [TARGET] if router_written else []
    report["database_modified"] = False
    report["sitemap_modified"] = False
    save()
    print("TEXT_ONLY_SERVICE_PAGE_PUBLISH=FAILED")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise
