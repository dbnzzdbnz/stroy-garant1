from __future__ import annotations
import hashlib, html, json, os, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
HEADER_PATH = "site-header.php"
HOME_PATH = "index.php"
CSS_PATH = "css/homepage-system.css"
EXPECTED = {
    HEADER_PATH: "dc2b3fe80d14694d0c87954e32ba651824214f072c9d2a1609a77ebbcc6536ed",
    HOME_PATH: "c53c0065c350975d543eb260884fca463a399defe512aae63221ac8aeff41d43",
    CSS_PATH: "d2ed0add7da2d5964aecf3b8abe9268da61b17d86f09a5b1f6251a8f0be2edd1",
}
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
HEADER_MARKER = "2026-12-06: modern, readable mega-menu and site-palette scrollbar"
CTA_MARKER = "2026-12-06: clear service-card CTA buttons linked to the matching sections"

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
.mega-menu::-webkit-scrollbar-thumb:hover { background: #5b9e16; }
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
.mega-subgroup ul { gap: 3px; margin: 0; padding: 0; }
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
  .mega-menu__top { margin: 0 -14px 14px; padding: 16px 17px; }
  .mega-menu__grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .mega-menu__column { gap: 12px; }
  .mega-category { padding: 12px; }
  .mega-category h3 { font-size: 12px; }
  .mega-subgroup li a { font-size: 10.5px; }
}
@media (max-width: 520px) {
  .mega-menu { width: calc(100vw - 16px); max-height: 68vh; padding: 0 10px 12px; }
  .mega-menu__top { margin: 0 -10px 12px; padding: 15px 13px; }
  .mega-menu__grid { grid-template-columns: 1fr; gap: 10px; }
  .mega-menu__column { gap: 10px; }
  .mega-category { padding: 12px 13px; }
}
"""
CTA_CSS = r"""
/* 2026-12-06: clear service-card CTA buttons linked to the matching sections */
.service-card__body {
  display: flex !important;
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
.service-card__more:focus-visible { outline: 3px solid #d9f53c; outline-offset: 3px; }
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
.service-card__more-icon svg { display: block; width: 14px; height: 14px; }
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

def read_bytes(path):
    return api.read_bytes(path)
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def get_hrefs(source):
    return re.findall(r"<a\b[^>]*\bhref\s*=\s*['\"]([^'\"]+)['\"][^>]*>", source, re.I | re.S)
def add_css_to_last_style(source, css, marker):
    if marker in source:
        return source, False
    close = source.lower().rfind("</style>")
    if close < 0:
        raise RuntimeError("В site-header.php не найден закрывающий тег style.")
    newline = "\r\n" if "\r\n" in source else "\n"
    block = newline + css.replace("\n", newline) + newline
    return source[:close] + block + source[close:], True

report = {
    "status": "started",
    "files": {},
    "menu_labels": {},
    "card_links": [],
    "route_checks": {},
    "public_verification": {},
    "database_operations": 0,
    "browser_visual_check": "not_run: Cloud Sandbox Windows Runner has no installed Playwright Chromium binary",
}
original = {p: read_bytes(p) for p in (HEADER_PATH, HOME_PATH, CSS_PATH)}
for path, raw in original.items():
    current = digest(raw)
    if current != EXPECTED[path]:
        raise RuntimeError(f"{path} изменился после проверки (SHA-256 {current}); запись остановлена.")
header = original[HEADER_PATH].decode("utf-8")
home = original[HOME_PATH].decode("utf-8")
stylesheet = original[CSS_PATH].decode("utf-8")

# Check that the stylesheet being edited is the live homepage stylesheet.
if "homepage-system.css" not in header and "homepage-system.css" not in home:
    raise RuntimeError("Не найдено подключение css/homepage-system.css из активной шапки или главной страницы.")
if CTA_MARKER not in stylesheet:
    stylesheet_new = stylesheet.rstrip() + "\n\n" + CTA_CSS + "\n"
    cta_css_added = True
else:
    stylesheet_new = stylesheet
    cta_css_added = False

# Verify all category landing pages before wiring the cards to them.
for title, route in ROUTES.items():
    url = "https://stroy-garant1.ru" + route
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=30) as response:
        if int(response.status) >= 400:
            raise RuntimeError(f"Страница раздела не прошла HTTP-проверку: {url} ({response.status})")
        report["route_checks"][title] = {"url": url, "status": int(response.status), "final_url": response.geturl()}

# Shorten long visible menu captions without changing navigation destinations.
replacement_counts = {label: 0 for label in SHORT_LABELS}
anchor_pattern = re.compile(r"<a\b[^>]*>.*?</a\s*>", re.I | re.S)
def shorten_anchor(match):
    block = match.group(0)
    open_end = block.find(">")
    if open_end < 0:
        return block
    opening = block[:open_end + 1]
    body = block[open_end + 1:]
    href_match = re.search(r"\bhref\s*=\s*(['\"])(.*?)\1", opening, re.I | re.S)
    if not href_match:
        return block
    href = html.unescape(href_match.group(2))
    if not href.startswith("/uslugi/"):
        return block
    original_label = None
    shortened = None
    for full, short in SHORT_LABELS.items():
        if full in body:
            original_label, shortened = full, short
            body = body.replace(full, short)
            replacement_counts[full] += 1
            break
    if original_label is None:
        return block
    if not re.search(r"\btitle\s*=", opening, re.I):
        opening = opening[:-1] + ' title="' + html.escape(original_label, quote=True) + '">'
    if not re.search(r"\baria-label\s*=", opening, re.I):
        opening = opening[:-1] + ' aria-label="' + html.escape(original_label, quote=True) + '">'
    return opening + body

header_new = anchor_pattern.sub(shorten_anchor, header)
replacement_total = sum(replacement_counts.values())
report["menu_labels"] = {
    "mapped_distinct_labels": len(SHORT_LABELS),
    "updated_link_instances": replacement_total,
    "updated_distinct_labels": sum(1 for n in replacement_counts.values() if n),
    "full_labels_preserved_in_title_and_aria": True,
    "counts_by_original_label": {k: v for k, v in replacement_counts.items() if v},
}
if replacement_total < 40:
    raise RuntimeError(f"Сокращено неожиданно мало подписей меню: {replacement_total}.")
if get_hrefs(header) != get_hrefs(header_new):
    raise RuntimeError("При обновлении видимых подписей изменился состав или порядок href в шапке.")
header_new, header_css_added = add_css_to_last_style(header_new, HEADER_CSS, HEADER_MARKER)

# Change the linked stylesheet version to avoid stale cached CSS.
css_link_pattern = re.compile(
    r"(<link\b[^>]*?href\s*=\s*['\"][^'\"]*/css/homepage-system\.css\?v=)[^'\"]*(['\"][^>]*>)",
    re.I,
)
header_new, cache_bust_count = css_link_pattern.subn(r"\g<1>20261206-1\2", header_new)
if cache_bust_count == 0:
    # Version marker may already be bumped in another deployment; ensure our stylesheet is live.
    if "homepage-system.css?v=20261206-1" not in header_new and "homepage-system.css?v=20261206-1" not in home:
        raise RuntimeError("Не удалось найти подключение homepage-system.css для обновления версии кеша.")

# Replace round arrow anchor with an accessible text CTA for each service card.
article_pattern = re.compile(r"<article\b[^>]*class=['\"][^'\"]*\bservice-card\b[^'\"]*['\"][^>]*>.*?</article\s*>", re.I | re.S)
round_link_pattern = re.compile(r"<a\b(?=[^>]*\bclass=['\"]round-link['\"])[^>]*>.*?</a\s*>", re.I | re.S)
updated_cards = []
def update_card(match):
    card = match.group(0)
    heading = re.search(r"<h[2-5]\b[^>]*>(.*?)</h[2-5]\s*>", card, re.I | re.S)
    if not heading:
        raise RuntimeError("У карточки service-card не найден заголовок.")
    title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", heading.group(1)))).strip()
    if title not in ROUTES:
        raise RuntimeError("Не найден точный URL для карточки: " + title)
    href = ROUTES[title]
    new_link = (
        '<a class="service-card__more" href="' + href + '" '
        'aria-label="Подробнее: ' + html.escape(title, quote=True) + '" '
        'title="Открыть раздел: ' + html.escape(title, quote=True) + '">'
        '<span>Подробнее</span>'
        '<span class="service-card__more-icon" aria-hidden="true">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg>'
        '</span></a>'
    )
    transformed, count = round_link_pattern.subn(lambda _: new_link, card, count=1)
    if count != 1:
        raise RuntimeError("У карточки " + title + " не найден ровно один круглый CTA.")
    updated_cards.append({"title": title, "href": href, "button_text": "Подробнее"})
    return transformed

home_new, article_count = article_pattern.subn(update_card, home)
if article_count != 8 or len(updated_cards) != 8:
    raise RuntimeError(f"Ожидалось 8 карточек, найдено {article_count}.")
if CTA_MARKER not in stylesheet_new:
    raise RuntimeError("Не добавлен CSS-маркер новых кнопок.")
grid_start = home_new.find('class="service-grid')
if grid_start < 0:
    raise RuntimeError("Сетка .service-grid не найдена в index.php.")
grid_fragment = home_new[grid_start:grid_start + 25000]
if 'class="round-link"' in grid_fragment or grid_fragment.count('class="service-card__more"') != 8:
    raise RuntimeError("Проверка CTA в исходной разметке не пройдена.")
if any(href not in grid_fragment for href in ROUTES.values()):
    raise RuntimeError("Не все восемь URL назначения присутствуют в сетке услуг.")

# Confirm the exact live homepage stylesheet link before writing.
if "homepage-system.css?v=20261206-1" not in header_new:
    raise RuntimeError("Не удалось подтвердить новую версию ссылки на homepage-system.css.")

new_bytes = {
    HEADER_PATH: header_new.encode("utf-8"),
    HOME_PATH: home_new.encode("utf-8"),
    CSS_PATH: stylesheet_new.encode("utf-8"),
}
written = []
try:
    # Every Site Files API write takes a private backup before atomically replacing an existing file.
    for path in (HEADER_PATH, HOME_PATH, CSS_PATH):
        result = api.write_bytes(path, new_bytes[path], create_parents=False)
        written.append(path)
        report["files"][path] = {
            "old_sha256": digest(original[path]),
            "new_sha256": api.hash(path).get("sha256"),
            "bytes_before": len(original[path]),
            "bytes_after": len(new_bytes[path]),
            "backup_and_write_result": result,
        }
    for path in (HEADER_PATH, HOME_PATH, CSS_PATH):
        actual = api.read_bytes(path)
        if digest(actual) != digest(new_bytes[path]):
            raise RuntimeError(f"Контроль SHA-256 после записи не совпал: {path}")
except Exception as write_error:
    rollback = {"attempted": bool(written), "restored": {}, "errors": []}
    for path in reversed(written):
        try:
            api.write_bytes(path, original[path], create_parents=False)
            rollback["restored"][path] = api.hash(path).get("sha256") == digest(original[path])
        except Exception as rollback_error:
            rollback["errors"].append(f"{path}: {str(rollback_error)[:400]}")
    raise RuntimeError("Ошибка записи: " + str(write_error)[:600] + "; rollback=" + json.dumps(rollback, ensure_ascii=False))

report["card_links"] = updated_cards
report["menu_css_added"] = header_css_added
report["cta_css_added"] = cta_css_added
report["cache_bust_replacements"] = cache_bust_count
report["database_operations"] = 0

# Verify the actual public HTML and the new cache-busted CSS after deployment.
request = urllib.request.Request(
    "https://stroy-garant1.ru/?design-check=20261206",
    headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"},
)
with urllib.request.urlopen(request, timeout=35) as response:
    live_html = response.read(900000).decode("utf-8", errors="replace")
    report["public_verification"]["homepage"] = {
        "status": int(response.status),
        "final_url": response.geturl(),
        "more_button_count": live_html.count('class="service-card__more"'),
        "old_round_link_count": live_html.count('class="round-link"'),
        "menu_style_marker": HEADER_MARKER in live_html,
        "service_routes_found": sum(1 for href in ROUTES.values() if href in live_html),
        "verified": (
            int(response.status) == 200
            and live_html.count('class="service-card__more"') == 8
            and all(href in live_html for href in ROUTES.values())
            and HEADER_MARKER in live_html
        ),
    }
css_url = "https://stroy-garant1.ru/css/homepage-system.css?v=20261206-1"
css_request = urllib.request.Request(css_url, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
with urllib.request.urlopen(css_request, timeout=30) as response:
    css_live = response.read(200000).decode("utf-8", errors="replace")
    report["public_verification"]["stylesheet"] = {
        "status": int(response.status),
        "url": response.geturl(),
        "cta_style_marker": CTA_MARKER in css_live,
        "button_selector_present": ".service-card__more" in css_live,
        "verified": int(response.status) == 200 and CTA_MARKER in css_live and ".service-card__more" in css_live,
    }

# Check public menu abbreviation survives HTML rendering.
report["public_verification"]["short_label_sample"] = {
    "old_label_absent": "Вспашка земли на дачном участке" not in live_html,
    "short_label_present": "Вспашка участка" in live_html,
}
report["status"] = "success" if (
    report["public_verification"]["homepage"]["verified"]
    and report["public_verification"]["stylesheet"]["verified"]
    and report["public_verification"]["short_label_sample"]["short_label_present"]
    and report["public_verification"]["short_label_sample"]["old_label_absent"]
) else "written_but_public_verification_incomplete"

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "homepage-design-implementation.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
)
print("HOMEPAGE_DESIGN_IMPLEMENTATION", report["status"],
      "menu labels:", replacement_total, "cards:", len(updated_cards))
if report["status"] != "success":
    raise RuntimeError("Файлы записаны, но публичная проверка не подтвердила все изменения. См. артефакт.")
