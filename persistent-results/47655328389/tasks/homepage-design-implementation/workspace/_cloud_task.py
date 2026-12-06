from __future__ import annotations
import hashlib, html, json, os, re, sys, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
HEADER_PATH = "site-header.php"
HOME_PATH = "index.php"
EXPECTED_HEADER_SHA = "dc2b3fe80d14694d0c87954e32ba651824214f072c9d2a1609a77ebbcc6536ed"
EXPECTED_HOME_SHA = "c53c0065c350975d543eb260884fca463a399defe512aae63221ac8aeff41d43"

SHORT_LABELS = {
    "Проектирование ландшафта": "Проект ландшафта",
    "Вспашка земли на дачном участке": "Вспашка участка",
    "Земляные работы и планировка": "Планировка участка",
    "Инженерные коммуникации": "Инженерные сети",
    "Ливневая канализация и водоотведение": "Ливневая канализация",
    "Обрезка деревьев и кустарников": "Обрезка деревьев",
    "Корчёвка и удаление пней": "Корчёвка пней",
    "Демонтаж домов и сооружений": "Демонтаж домов",
    "Другие демонтажные работы": "Другой демонтаж",
    "Вертикальное проектирование": "Вертикальная планировка",
    "Проектирование автополива": "Проект автополива",
    "Проектирование лесных участков": "Проект лесного участка",
    "Проектирование подпорных стенок": "Проект подпорных стен",
    "Проектирование ливневой канализации": "Проект ливневки",
    "Проектирование малых архитектурных форм": "Проект МАФ",
    "Проектирование дренажных систем": "Проект дренажа",
    "Технический проект благоустройства участка": "Техпроект благоустройства",
    "Цены на ландшафтный дизайн": "Цены на дизайн",
    "Ландшафтное освещение участка": "Освещение участка",
    "Вспашка земли мини-трактором": "Вспашка мини-трактором",
    "Вспашка участка под газон": "Вспашка под газон",
    "Вспашка с выравниванием земли": "Вспашка и выравнивание",
    "Устройство посевного газона": "Посевной газон",
    "Поднятие земельного участка": "Поднятие участка",
    "Выравнивание земли мотоблоком": "Выравнивание мотоблоком",
    "Выравнивание участка трактором": "Выравнивание трактором",
    "Цены на выравнивание участка": "Цена выравнивания",
    "Подготовка почвы под газон": "Подготовка почвы",
    "Кольцевой дренаж вокруг дома": "Кольцевой дренаж",
    "Монтаж системы автополива": "Монтаж автополива",
    "Монтаж ливневой канализации": "Монтаж ливневки",
    "Монтаж водоотводных лотков": "Водоотводные лотки",
    "Новогоднее освещение загородного дома": "Новогоднее освещение",
    "Мощение тротуарной плитки": "Мощение плитки",
    "Укладка тротуарной плитки на готовое основание": "Плитка на готовом основании",
    "Мощение дорожек с устройством песчаного основания": "Дорожки на песчаном основании",
    "Укладка плитки с нежёстким основанием": "Плитка на мягком основании",
    "Укладка тротуарной плитки на бетонное основание": "Плитка на бетоне",
    "Мощение парковки с подготовкой капитального основания": "Парковка на прочном основании",
    "Укладка дорожного бордюра": "Укладка бордюра",
    "Цена укладки тротуарной плитки за м²": "Цена укладки плитки",
    "Устройство утеплённой отмостки": "Утеплённая отмостка",
    "Отмостка из тротуарной плитки": "Отмостка из плитки",
    "Отмостка вокруг ленточного фундамента": "Отмостка у ленты",
    "Отмостка вокруг плиты фундамента": "Отмостка у плиты",
    "Отмостка вокруг свайно-винтового фундамента": "Отмостка у свайного фундамента",
    "Отмостка вокруг цокольного этажа": "Отмостка у цоколя",
    "Мягкая отмостка вокруг дома": "Мягкая отмостка",
    "Парковка из б/у дорожных плит": "Парковка из дорожных плит",
    "Площадка под автомобиль из тротуарной плитки": "Площадка из плитки",
    "Экопарковка из газонной решётки": "Экопарковка",
    "Устройство заезда на участок": "Заезд на участок",
    "Садовые дорожки из брусчатки": "Дорожки из брусчатки",
    "Укладка дорожек из плитки": "Дорожки из плитки",
    "Установка заборов под ключ": "Забор под ключ",
    "Заборы из металлического штакетника": "Металлический штакетник",
    "Укладка тротуарной брусчатки": "Тротуарная брусчатка",
    "Укладка гранитной брусчатки": "Гранитная брусчатка",
    "Устройство подпорных стенок": "Подпорные стенки",
    "Фундаментная плита под гараж": "Плита под гараж",
    "Утепление фундамента дома": "Утепление фундамента",
    "Обрезка плодовых деревьев": "Обрезка плодовых",
    "Обрезка ягодных кустарников": "Обрезка ягодных",
    "Корчёвка пней экскаватором": "Корчёвка экскаватором",
    "Уборка и расчистка участка": "Расчистка участка",
    "Цены на расчистку участка": "Цена расчистки",
    "Вывоз мусора с дачного участка": "Вывоз мусора с участка",
    "Способы демонтажа фундамента": "Демонтаж фундамента",
    "Демонтаж бетонного фундамента": "Демонтаж бетона",
    "Демонтаж ленточного фундамента": "Демонтаж ленты",
    "Демонтаж кирпичного фундамента": "Кирпичный фундамент",
    "Демонтаж забора из сетки рабицы": "Демонтаж сетки рабицы",
    "Демонтаж металлического штакетника": "Демонтаж штакетника",
    "Демонтаж железобетонного забора": "Демонтаж ж/б забора",
    "Демонтаж кирпичного забора": "Кирпичный забор",
    "Демонтаж забора из профлиста": "Демонтаж профлиста",
    "Демонтаж деревянного забора": "Деревянный забор",
    "Вывоз бетонных плит с участка": "Вывоз бетонных плит",
    "Демонтаж тротуарной плитки": "Демонтаж плитки",
}

ROUTES = {
    "Ландшафтный дизайн": "/uslugi/landshaftnyy-dizayn/",
    "Ландшафтные работы": "/uslugi/landshaftnye-raboty/",
    "Инженерные коммуникации": "/uslugi/inzhenernye-kommunikatsii/",
    "Озеленение": "/uslugi/ozelenenie/",
    "Благоустройство": "/uslugi/blagoustroystvo/",
    "Уборка и расчистка": "/uslugi/uborka-i-raschistka/",
    "Снос и демонтаж": "/uslugi/snos-i-demontazh/",
    "Инженерный замер": "/uslugi/inzhenernyy-zamer/",
}

HEADER_CSS = r"""
/* 2026-12-06: modern, readable mega-menu and site-palette scrollbar */
.mega-menu {
  z-index: 60;
  width: min(1400px, calc(100vw - 40px));
  max-height: min(78vh, 720px);
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: #5b9e16 #edf4e8;
  scrollbar-gutter: stable;
  padding: 0 24px 20px;
}
.mega-menu::-webkit-scrollbar { width: 9px; }
.mega-menu::-webkit-scrollbar-track {
  margin-block: 10px;
  border-radius: 20px;
  background: #edf4e8;
}
.mega-menu::-webkit-scrollbar-thumb {
  border: 2px solid #edf4e8;
  border-radius: 20px;
  background: linear-gradient(180deg, #78b51b, #082719);
}
.mega-menu::-webkit-scrollbar-thumb:hover {
  background: #5b9e16;
}
.mega-menu__top {
  position: sticky;
  top: 0;
  z-index: 8;
  margin: 0 -24px 18px;
  padding: 20px 26px;
  border-radius: 0 0 18px 18px;
  box-shadow: 0 10px 24px rgba(8, 39, 25, .14);
}
.mega-menu__grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  align-items: stretch;
  gap: 14px;
}
.mega-menu__column { gap: 14px; }
.mega-category {
  min-width: 0;
  padding: 14px;
  border: 1px solid #e6eee2;
  border-bottom: 1px solid #e6eee2;
  border-radius: 16px;
  background: linear-gradient(180deg, #fff 0%, #fbfdf8 100%);
  box-shadow: 0 8px 22px rgba(8, 39, 25, .045);
  transition: border-color .2s ease, box-shadow .2s ease, transform .2s ease;
}
.mega-category:hover {
  border-color: #d3e6c3;
  box-shadow: 0 12px 26px rgba(8, 39, 25, .08);
  transform: translateY(-1px);
}
.mega-category:last-child { border-bottom: 1px solid #e6eee2; }
.mega-category h3 {
  align-items: center;
  gap: 9px;
  margin: 0 0 11px;
  font-size: 13px;
  line-height: 1.35;
  letter-spacing: -.01em;
}
.mega-category h3::before {
  width: 8px;
  height: 8px;
  margin-top: 0;
  box-shadow: 0 0 0 4px #eff6e9;
}
.mega-category h3 a {
  min-width: 0;
  overflow-wrap: anywhere;
}
.mega-subgroup {
  min-width: 0;
  margin-top: 11px;
  padding-top: 10px;
  border-top: 1px solid #edf2e8;
}
.mega-subgroup h4 {
  margin: 0 0 7px;
  color: #5b8f2a;
  font-size: 10px;
  line-height: 1.35;
  font-weight: 850;
  letter-spacing: .035em;
  text-transform: none;
  overflow-wrap: anywhere;
}
.mega-subgroup h4 a { color: inherit; }
.mega-subgroup ul {
  gap: 3px;
  margin: 0;
  padding: 0;
}
.mega-subgroup li { min-width: 0; }
.mega-subgroup li a {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
  padding: 6px 8px;
  border-radius: 9px;
  color: #506257;
  font-size: 11px;
  line-height: 1.42;
  font-weight: 600;
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: normal;
  hyphens: auto;
  transition: color .16s ease, background .16s ease, transform .16s ease;
}
.mega-subgroup li a::before {
  content: "";
  flex: 0 0 5px;
  width: 5px;
  height: 5px;
  margin-top: 6px;
  border-radius: 50%;
  background: #c9ddb9;
}
.mega-subgroup li a::after { content: none; }
.mega-subgroup li a svg.sg-menu-link-icon {
  flex: 0 0 12px;
  width: 12px;
  height: 12px;
  margin: 2px 0 0 auto;
  opacity: .48;
  color: #5b9e16;
}
.mega-subgroup li a:hover {
  color: #174b2a;
  background: #f0f7e9;
  transform: translateX(2px);
}
.mega-subgroup li a:hover::before { background: #5b9e16; }
.mega-menu__bottom {
  position: relative;
  margin-top: 16px;
  padding: 13px 15px;
  border: 1px solid #e3eddc;
  border-radius: 14px;
  background: linear-gradient(100deg, #f3f8ec, #fff);
  font-size: 11px;
}
@media (max-width: 1180px) {
  .mega-menu { width: min(1120px, calc(100vw - 28px)); }
  .mega-menu__grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
}
@media (max-width: 760px) {
  .mega-menu {
    width: calc(100vw - 28px);
    max-height: 72vh;
    padding: 0 14px 14px;
  }
  .mega-menu__top {
    margin: 0 -14px 14px;
    padding: 16px 17px;
  }
  .mega-menu__grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .mega-menu__column { gap: 12px; }
  .mega-category { padding: 12px; }
  .mega-category h3 { font-size: 12px; }
  .mega-subgroup li a { font-size: 10.5px; }
}
@media (max-width: 520px) {
  .mega-menu {
    width: calc(100vw - 16px);
    max-height: 68vh;
    padding: 0 10px 12px;
  }
  .mega-menu__top { margin: 0 -10px 12px; padding: 15px 13px; }
  .mega-menu__grid { grid-template-columns: 1fr; gap: 10px; }
  .mega-menu__column { gap: 10px; }
  .mega-category { padding: 12px 13px; }
}
"""
HOME_CSS = r"""
/* 2026-12-06: clear service-card CTA buttons linked to the matching sections */
.service-card__body {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}
.service-card__body p {
  flex: 1 0 auto;
  margin-bottom: 15px;
}
.service-card__more {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 42px;
  max-width: 100%;
  margin-top: auto;
  padding: 0 15px;
  border: 1px solid rgba(8, 39, 25, .08);
  border-radius: 999px;
  background: #082719;
  color: #fff;
  font-size: 11px;
  line-height: 1;
  font-weight: 850;
  white-space: nowrap;
  box-shadow: 0 8px 18px rgba(8, 39, 25, .15);
  transition: background .2s ease, color .2s ease, transform .2s ease, box-shadow .2s ease;
}
.service-card__more:hover {
  background: #5b9e16;
  color: #fff;
  transform: translateY(-2px);
  box-shadow: 0 12px 22px rgba(8, 39, 25, .2);
}
.service-card__more:focus-visible {
  outline: 3px solid #d9f53c;
  outline-offset: 3px;
}
.service-card__more-icon {
  display: grid;
  place-items: center;
  flex: 0 0 24px;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #d9f53c;
  color: #082719;
}
.service-card__more-icon svg {
  display: block;
  width: 14px;
  height: 14px;
}
@media (max-width: 760px) {
  .service-card__body { min-height: 178px; }
  .service-card__more { min-height: 39px; gap: 7px; padding: 0 11px; font-size: 10px; }
  .service-card__more-icon { flex-basis: 22px; width: 22px; height: 22px; }
}
@media (max-width: 390px) {
  .service-card__body { min-height: 158px; }
  .service-card__more { min-height: 40px; }
}
"""

def read_text(path):
    return api.read_bytes(path).decode("utf-8")

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def inject_css(source, css, marker):
    if marker in source:
        return source, False
    close = source.lower().rfind("</style>")
    if close < 0:
        raise RuntimeError("В файле не найден закрывающий тег style: CSS некуда безопасно добавить.")
    eol = "\r\n" if "\r\n" in source else "\n"
    block = eol + css.replace("\n", eol) + eol
    return source[:close] + block + source[close:], True

report = {
    "status": "started",
    "files": {},
    "label_replacements": {},
    "route_checks": {},
    "card_links": [],
    "browser_visual_check": {"status": "not_run"},
}
header_bytes = api.read_bytes(HEADER_PATH)
home_bytes = api.read_bytes(HOME_PATH)
header = header_bytes.decode("utf-8")
home = home_bytes.decode("utf-8")
old_header_sha = sha256(header_bytes)
old_home_sha = sha256(home_bytes)

# Refuse to overwrite files that changed after the read-only review.
if old_header_sha != EXPECTED_HEADER_SHA:
    raise RuntimeError("site-header.php изменился после проверки; запись остановлена для защиты от перезаписи чужих изменений.")
if old_home_sha != EXPECTED_HOME_SHA:
    raise RuntimeError("index.php изменился после проверки; запись остановлена для защиты от перезаписи чужих изменений.")

# Verify every destination page before putting it into a live service card.
for title, route in ROUTES.items():
    url = "https://stroy-garant1.ru" + route
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=25) as response:
        status = int(response.status)
        report["route_checks"][title] = {"url": url, "status": status, "final_url": response.geturl()}
        if status >= 400:
            raise RuntimeError("Страница раздела не прошла проверку HTTP: " + url)

# Shorten only visible labels inside service links in the shared header.
# Full original text remains available to keyboard/screen-reader users and as a hover tooltip.
replacement_counts = {full: 0 for full in SHORT_LABELS}
anchor_pattern = re.compile(r"<a\b[^>]*>.*?</a\s*>", re.I | re.S)

def shorten_anchor(match):
    block = match.group(0)
    open_end = block.find(">")
    if open_end < 0:
        return block
    opening = block[:open_end + 1]
    body = block[open_end + 1:]
    href_match = re.search(r"\bhref\s*=\s*(['\"])(.*?)\1", opening, re.I | re.S)
    if not href_match or not html.unescape(href_match.group(2)).startswith("/uslugi/"):
        return block
    changed = False
    for full, short in SHORT_LABELS.items():
        if full in body:
            body = body.replace(full, short)
            replacement_counts[full] += 1
            changed = True
            if not re.search(r"\btitle\s*=", opening, re.I):
                opening = opening[:-1] + ' title="' + html.escape(full, quote=True) + '">'
            if not re.search(r"\baria-label\s*=", opening, re.I):
                opening = opening[:-1] + ' aria-label="' + html.escape(full, quote=True) + '">'
    return opening + body if changed else block

header_new = anchor_pattern.sub(shorten_anchor, header)
replacement_total = sum(replacement_counts.values())
report["label_replacements"] = {
    "mapped_labels": len(SHORT_LABELS),
    "updated_link_instances": replacement_total,
    "updated_distinct_labels": sum(1 for n in replacement_counts.values() if n),
    "counts_by_original_label": {k: v for k, v in replacement_counts.items() if v},
}
if replacement_total < 40:
    raise RuntimeError("Найдено слишком мало пунктов меню для сокращения; изменения остановлены.")

def get_anchor_hrefs(source):
    return re.findall(r"<a\b[^>]*\bhref\s*=\s*['\"]([^'\"]+)['\"][^>]*>", source, re.I | re.S)

if get_anchor_hrefs(header) != get_anchor_hrefs(header_new):
    raise RuntimeError("При сокращении подписей изменился состав или порядок href в шапке; запись остановлена.")

header_new, header_css_added = inject_css(header_new, HEADER_CSS, "2026-12-06: modern, readable mega-menu and site-palette scrollbar")

# Replace circular arrow links on the 8 service cards with full-width text actions to their exact sections.
article_pattern = re.compile(r"<article\b[^>]*class=['\"][^'\"]*\bservice-card\b[^'\"]*['\"][^>]*>.*?</article\s*>", re.I | re.S)
round_link_pattern = re.compile(r"<a\b(?=[^>]*\bclass=['\"]round-link['\"])[^>]*>.*?</a\s*>", re.I | re.S)
updated_cards = []

def update_card(match):
    card = match.group(0)
    title_match = re.search(r"<h[2-5]\b[^>]*>(.*?)</h[2-5]\s*>", card, re.I | re.S)
    if not title_match:
        raise RuntimeError("У карточки услуги не найден заголовок.")
    title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", title_match.group(1)))).strip()
    if title not in ROUTES:
        raise RuntimeError("Для карточки не найден проверенный URL раздела: " + title)
    new_link = (
        '<a class="service-card__more" href="' + ROUTES[title] + '" '
        'aria-label="Подробнее: ' + html.escape(title, quote=True) + '" '
        'title="Открыть раздел: ' + html.escape(title, quote=True) + '">'
        '<span>Подробнее</span>'
        '<span class="service-card__more-icon" aria-hidden="true">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg>'
        '</span></a>'
    )
    new_card, count = round_link_pattern.subn(lambda _: new_link, card, count=1)
    if count != 1:
        raise RuntimeError("У карточки " + title + " не найден один круглый CTA для замены.")
    updated_cards.append({"title": title, "href": ROUTES[title], "button_text": "Подробнее"})
    return new_card

home_new = article_pattern.sub(update_card, home)
if len(updated_cards) != len(ROUTES):
    raise RuntimeError("Количество карточек не совпало с числом проверенных разделов: " + str(len(updated_cards)))

home_new, home_css_added = inject_css(home_new, HOME_CSS, "2026-12-06: clear service-card CTA buttons linked to the matching sections")

# Final pre-write sanity checks.
if sum(1 for _ in re.finditer(r'class="service-card__more"', home_new)) != 8:
    raise RuntimeError("Перед записью не удалось подтвердить наличие восьми новых кнопок.")
if "href=\"#contacts\"" in home_new[home_new.find('class="service-grid'):home_new.find("</section>", home_new.find('class="service-grid'))]:
    raise RuntimeError("В сетке услуг осталась старая ссылка на якорь контактов.")

# Site Files API creates a private rollback backup before replacing every existing file.
header_new_bytes = header_new.encode("utf-8")
home_new_bytes = home_new.encode("utf-8")
header_write_result = None
home_write_result = None
try:
    header_write_result = api.write_bytes(HEADER_PATH, header_new_bytes, create_parents=False)
    home_write_result = api.write_bytes(HOME_PATH, home_new_bytes, create_parents=False)
    actual_header_sha = api.hash(HEADER_PATH).get("sha256")
    actual_home_sha = api.hash(HOME_PATH).get("sha256")
    if actual_header_sha != sha256(header_new_bytes) or actual_home_sha != sha256(home_new_bytes):
        raise RuntimeError("Контроль SHA-256 после записи не совпал с подготовленными файлами.")
except Exception as write_error:
    rollback = {"attempted": False, "header_restored": None, "index_restored": None, "errors": []}
    try:
        if header_write_result is not None:
            rollback["attempted"] = True
            api.write_bytes(HEADER_PATH, header_bytes, create_parents=False)
            rollback["header_restored"] = api.hash(HEADER_PATH).get("sha256") == old_header_sha
    except Exception as rollback_error:
        rollback["errors"].append("site-header.php: " + str(rollback_error)[:500])
    try:
        if home_write_result is not None:
            rollback["attempted"] = True
            api.write_bytes(HOME_PATH, home_bytes, create_parents=False)
            rollback["index_restored"] = api.hash(HOME_PATH).get("sha256") == old_home_sha
    except Exception as rollback_error:
        rollback["errors"].append("index.php: " + str(rollback_error)[:500])
    raise RuntimeError("Запись файлов не завершена: " + str(write_error)[:500] + "; rollback=" + json.dumps(rollback, ensure_ascii=False))

report["files"] = {
    HEADER_PATH: {
        "old_sha256": old_header_sha,
        "new_sha256": api.hash(HEADER_PATH).get("sha256"),
        "bytes_before": len(header_bytes),
        "bytes_after": len(header_new_bytes),
        "css_added": header_css_added,
        "write_result": header_write_result,
    },
    HOME_PATH: {
        "old_sha256": old_home_sha,
        "new_sha256": api.hash(HOME_PATH).get("sha256"),
        "bytes_before": len(home_bytes),
        "bytes_after": len(home_new_bytes),
        "css_added": home_css_added,
        "write_result": home_write_result,
    },
}
report["card_links"] = updated_cards

# Verify what the public homepage actually serves after deployment.
try:
    request = urllib.request.Request(
        "https://stroy-garant1.ru/?design-check=20261206",
        headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        live_html = response.read(900000).decode("utf-8", errors="replace")
        found_hrefs = [href for href in ROUTES.values() if href in live_html]
        cta_count = live_html.count('class="service-card__more"')
        report["live_homepage"] = {
            "status": int(response.status),
            "final_url": response.geturl(),
            "contains_mega_menu_style_marker": "2026-12-06: modern, readable mega-menu" in live_html,
            "contains_service_cta_style_marker": "2026-12-06: clear service-card CTA buttons" in live_html,
            "service_more_button_count": cta_count,
            "service_section_hrefs_found": len(found_hrefs),
            "service_section_hrefs_expected": len(ROUTES),
            "old_round_link_count": live_html.count('class="round-link"'),
            "verified": (
                int(response.status) == 200
                and cta_count == 8
                and len(found_hrefs) == len(ROUTES)
                and "2026-12-06: modern, readable mega-menu" in live_html
                and "2026-12-06: clear service-card CTA buttons" in live_html
            ),
        }
except Exception as e:
    report["live_homepage"] = {"status": "verification_error", "error": str(e)[:800], "verified": False}

# Best-effort Chromium check using the installed Google Chrome channel; HTTP + hash checks remain authoritative.
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.goto("https://stroy-garant1.ru/?design-check=20261206", wait_until="domcontentloaded", timeout=60000)
        page.evaluate("() => { const d=document.querySelector('.nav-services'); if(d && 'open' in d) d.open=true; }")
        page.wait_for_timeout(350)
        report["browser_visual_check"] = page.evaluate("""() => {
          const menu=document.querySelector('.mega-menu');
          const grid=menu?.querySelector('.mega-menu__grid');
          const overflowLinks=menu?[...menu.querySelectorAll('a')].filter(a=>a.scrollWidth>a.clientWidth+2).map(a=>a.textContent.trim()):[];
          const buttons=[...document.querySelectorAll('.service-card__more')].map(a=>({text:a.textContent.trim(),href:a.getAttribute('href'),width:a.getBoundingClientRect().width,height:a.getBoundingClientRect().height}));
          return {status:'completed',menuFound:!!menu,menuWidth:menu?.getBoundingClientRect().width,menuHeight:menu?.getBoundingClientRect().height,scrollHeight:menu?.scrollHeight,clientHeight:menu?.clientHeight,gridColumns:grid?getComputedStyle(grid).gridTemplateColumns:null,linkOverflowCount:overflowLinks.length,overflowLabels:overflowLinks,buttons};
        }""")
        page.set_viewport_size({"width":390,"height":844})
        page.wait_for_timeout(200)
        report["browser_visual_check"]["mobile"] = page.evaluate("""() => {
          const menu=document.querySelector('.mega-menu'); const grid=menu?.querySelector('.mega-menu__grid');
          return {width:menu?.getBoundingClientRect().width,height:menu?.getBoundingClientRect().height,gridColumns:grid?getComputedStyle(grid).gridTemplateColumns:null,scrollHeight:menu?.scrollHeight,clientHeight:menu?.clientHeight};
        }""")
        browser.close()
except Exception as e:
    report["browser_visual_check"] = {"status": "unavailable", "reason": str(e)[:700]}

report["status"] = "success" if (
    report.get("files", {}).get(HEADER_PATH, {}).get("new_sha256")
    and report.get("files", {}).get(HOME_PATH, {}).get("new_sha256")
    and report.get("live_homepage", {}).get("verified")
) else "written_but_live_verification_incomplete"

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "homepage-design-implementation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print("HOMEPAGE_DESIGN_IMPLEMENTATION", report["status"], "labels:", replacement_total, "cards:", len(updated_cards))
if report["status"] != "success":
    raise RuntimeError("Файлы записаны, но публичная главная не подтвердила все изменения; проверьте артефакт.")
