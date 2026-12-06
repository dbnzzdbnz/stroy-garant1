from __future__ import annotations
import os, re, sys, json, html, hashlib
from pathlib import Path
from html.parser import HTMLParser

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_SHA256 = "a09ef1eb8321b1d6eeb51e318ff6800d85fb616df73fde76dd79fa87175fec16"
MARKER = "SG_MOBILE_TWO_COLUMN_CATALOG_2026_12_06"

class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []
    def text(self):
        return " ".join(" ".join((x.text() if isinstance(x, Node) else x) for x in self.children).split())
    def findall(self, pred):
        out = [self] if pred(self) else []
        for x in self.children:
            if isinstance(x, Node):
                out.extend(x.findall(pred))
        return out

class Parser(HTMLParser):
    VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document", [])
        self.stack = [self.root]
    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)
    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, attrs, self.stack[-1]))
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                self.stack = self.stack[:i]
                break
    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)

def esc(value):
    return html.escape(value or "", quote=True)

def url_depth(value):
    return len([part for part in (value or "").split("/") if part])

def matching_div_end(source, opening_start):
    token = re.compile(r"</?div\b[^>]*>", re.IGNORECASE)
    depth = 0
    open_end = None
    for match in token.finditer(source, opening_start):
        raw = match.group(0)
        if raw.lower().startswith("</"):
            depth -= 1
            if depth == 0:
                return open_end, match.start(), match.end()
        elif not raw.rstrip().endswith("/>"):
            depth += 1
            if depth == 1:
                open_end = match.end()
    raise RuntimeError("Не удалось определить границы блока sg-mobile-service-groups.")

api = SiteFilesApiClient.from_environment()
old_bytes = api.read_bytes("site-header.php")
old_sha = hashlib.sha256(old_bytes).hexdigest()
if old_sha != EXPECTED_SHA256:
    raise RuntimeError(
        "site-header.php изменился после аудита; мобильная правка отменена. "
        f"Ожидался {EXPECTED_SHA256}, получен {old_sha}"
    )
header = old_bytes.decode("utf-8-sig")
if MARKER in header:
    raise RuntimeError("Мобильный каталог с этим маркером уже установлен.")

# Get the exact eight existing homepage parent cards and image paths.
index_text = api.read_bytes("index.php").decode("utf-8-sig")
index_html = re.sub(r"<\?php.*?\?>", "", index_text, flags=re.DOTALL | re.IGNORECASE)
index_parser = Parser()
index_parser.feed(index_html)
homepage_cards = {}
for card in index_parser.root.findall(
    lambda n: n.tag == "article" and "service-card" in n.attrs.get("class", "").split()
):
    if not card.parent or "service-grid" not in card.parent.attrs.get("class", "").split():
        continue
    h3 = next(iter(card.findall(lambda n: n.tag == "h3")), None)
    img = next(iter(card.findall(lambda n: n.tag == "img")), None)
    link = next(iter(card.findall(lambda n: n.tag == "a")), None)
    if not h3 or not img or not link:
        continue
    href = link.attrs.get("href", "").strip()
    if href:
        homepage_cards[href] = {
            "title": h3.text(),
            "image": img.attrs.get("src", "").strip(),
            "alt": img.attrs.get("alt", "").strip(),
        }
if len(homepage_cards) != 8:
    raise RuntimeError(f"Ожидалось 8 карточек главного блока, найдено {len(homepage_cards)}.")

# Read the old mobile catalogue and preserve its complete list of deep service links.
group_open = re.search(
    r'<div\b(?=[^>]*\bclass=["\'][^"\']*\bsg-mobile-service-groups\b)[^>]*>',
    header, re.IGNORECASE
)
if not group_open:
    raise RuntimeError("Не найден исходный блок sg-mobile-service-groups.")
inner_start, close_start, outer_end = matching_div_end(header, group_open.start())
original_groups_inner = header[inner_start:close_start]
groups_parser = Parser()
groups_parser.feed(original_groups_inner)

groups = groups_parser.root.findall(
    lambda n: n.tag == "details" and "sg-mobile-service-group" in n.attrs.get("class", "").split()
)
if len(groups) != 8:
    raise RuntimeError(f"Ожидалось 8 мобильных групп, найдено {len(groups)}.")

categories = []
all_original_child_hrefs = set()
all_original_anchor_hrefs = set()
for group in groups:
    summary = next(iter(group.findall(lambda n: n.tag == "summary")), None)
    parent_anchor = next(iter(group.findall(
        lambda n: n.tag == "a" and "sg-mobile-category-link" in n.attrs.get("class", "").split()
    )), None)
    if not summary or not parent_anchor:
        raise RuntimeError("Мобильная группа без названия или родительской ссылки.")
    parent_title = summary.text()
    parent_href = parent_anchor.attrs.get("href", "").strip()
    card = homepage_cards.get(parent_href)
    if not card or not card["image"]:
        raise RuntimeError(f"Не найдено изображение главного блока для {parent_title!r} ({parent_href}).")

    subcategories = []
    for anchor in group.findall(lambda n: n.tag == "a" and bool(n.attrs.get("href", "").strip())):
        href = anchor.attrs.get("href", "").strip()
        all_original_anchor_hrefs.add(href)
        if href == parent_href:
            continue
        if url_depth(href) == url_depth(parent_href) + 1:
            raw_text = anchor.text()
            label = anchor.attrs.get("aria-label", "").strip() or anchor.attrs.get("title", "").strip() or raw_text
            title_attr = anchor.attrs.get("title", "").strip() or anchor.attrs.get("aria-label", "").strip() or label
            if label and href not in {x["href"] for x in subcategories}:
                subcategories.append({"label": label, "href": href, "title": title_attr})
                all_original_child_hrefs.add(href)

    if not subcategories:
        raise RuntimeError(f"Для мобильной категории {parent_title!r} не найдены прямые подкатегории.")
    categories.append({
        "title": card["title"] or parent_title,
        "href": parent_href,
        "image": card["image"],
        "alt": card["alt"] or parent_title,
        "subcategories": subcategories,
    })

if len(categories) != 8:
    raise RuntimeError("Собрано не восемь направлений.")
child_count = sum(len(c["subcategories"]) for c in categories)
if child_count != 25:
    raise RuntimeError(f"Ожидалось сохранить 25 прямых подкатегорий, получено {child_count}.")

category_icons = [
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 4C10 4 5 7 4 14c0 3 2 5 5 5 7-1 10-6 11-15Z"/><path d="M4 21c3-6 7-9 13-13"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 17h15l2 2H5z"/><path d="M7 17v-5h6l3 5M13 12l3-4 3 2-2 4"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C9 8 5 11 5 15a7 7 0 0 0 14 0c0-4-4-7-7-12Z"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21V10M12 10C7 9 5 6 5 4c4 0 7 2 7 6ZM12 10c0-4 3-6 7-6 0 4-2 7-7 8Z"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 18 2 2 12-12-2-2L4 18Z"/><path d="m14 4 2-2 4 4-2 2"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 17h15l2 2H5z"/><path d="M8 17v-4h5l3 4M13 13l4-5 3 2-3 5"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M12 8v4l3 2"/></svg>',
]
arrow_svg = '<svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg>'
external_svg = '<svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg>'

mobile_tabs = []
mobile_panels = []
for number, category in enumerate(categories, start=1):
    key = str(number)
    active = number == 1
    mobile_tabs.append(
        f'<button class="mega-menu__category{" is-active" if active else ""}" '
        f'type="button" role="tab" id="sg-mobile-mega-tab-{key}" '
        f'aria-controls="sg-mobile-mega-panel-{key}" aria-selected="{"true" if active else "false"}" '
        f'tabindex="{0 if active else -1}" data-mega-tab="{key}">'
        f'<span class="mega-menu__category-icon">{category_icons[number-1]}</span>'
        f'<span class="mega-menu__category-label">{esc(category["title"])}</span>'
        f'<span class="mega-menu__category-arrow">{arrow_svg}</span></button>'
    )
    tiles = []
    for sub in category["subcategories"]:
        tiles.append(
            f'<a class="mega-menu__subcategory" href="{esc(sub["href"])}" '
            f'title="{esc(sub["title"])}" aria-label="{esc(sub["title"])}">'
            f'<span class="mega-menu__subcategory-label">{esc(sub["label"])}</span>'
            f'<span class="mega-menu__subcategory-arrow">{arrow_svg}</span></a>'
        )
    mobile_panels.append(
        f'<section class="mega-menu__panel{" is-active" if active else ""}" '
        f'role="tabpanel" id="sg-mobile-mega-panel-{key}" '
        f'aria-labelledby="sg-mobile-mega-tab-{key}" tabindex="0" '
        f'data-mega-panel="{key}"{" " if active else " hidden"}>'
        f'<div class="mega-menu__showcase">'
        f'<a class="mega-menu__photo-card" href="{esc(category["href"])}" '
        f'aria-label="Все услуги: {esc(category["title"])}">'
        f'<img src="{esc(category["image"])}" alt="{esc(category["alt"])}" loading="lazy" decoding="async">'
        f'<span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ {number:02d}</span>'
        f'<span class="mega-menu__photo-title">{esc(category["title"])}</span>'
        f'<span class="mega-menu__photo-action">Все услуги направления {external_svg}</span></a>'
        f'<div class="mega-menu__subcategory-area">'
        f'<div class="mega-menu__subcategory-heading"><span>Подкатегории</span>'
        f'<span class="mega-menu__subcategory-count">{len(category["subcategories"]):02d} раздела</span></div>'
        f'<div class="mega-menu__subcategories">{"".join(tiles)}</div>'
        f'</div></div></section>'
    )

mobile_widget = (
    '<div class="sg-mobile-mega-intro">Нажмите на направление — справа появятся фотография и подкатегории</div>'
    '<div class="mega-menu__layout sg-mobile-mega-layout" data-mega-menu>'
    '<div class="mega-menu__sidebar" role="tablist" aria-label="Родительские категории услуг">'
    + "".join(mobile_tabs) +
    '</div><div class="mega-menu__content">' + "".join(mobile_panels) +
    '</div></div>'
    '<details class="sg-mobile-service-fallback">'
    '<summary>Полный список услуг и вложенных подразделов</summary>'
    '<div class="sg-mobile-service-groups">' + original_groups_inner + '</div>'
    '</details>'
)

# Replace the original mobile groups container but retain every original nested link in the fallback.
new_header = header[:group_open.start()] + mobile_widget + header[outer_end:]

# Add compact mobile styling after the desktop chooser styles, ensuring it overrides responsive collapse rules.
mobile_css = r"""
/* SG_MOBILE_TWO_COLUMN_CATALOG_2026_12_06 */
.sg-mobile-mega-intro {
  margin: 0 0 9px;
  color: #647568;
  font-size: 10px;
  font-weight: 700;
  line-height: 1.4;
}
.sg-mobile-mega-layout {
  display: grid !important;
  grid-template-columns: minmax(104px, .76fr) minmax(0, 1.24fr) !important;
  gap: 9px !important;
  align-items: start;
  min-width: 0;
  padding: 3px 0 12px;
}
.sg-mobile-mega-layout .mega-menu__sidebar {
  display: grid !important;
  grid-template-columns: minmax(0, 1fr) !important;
  gap: 6px;
  min-width: 0;
  padding: 0 7px 0 0;
  border-right: 1px solid #e5eee0;
  border-bottom: 0;
}
.sg-mobile-mega-layout .mega-menu__category {
  display: flex;
  justify-content: flex-start;
  min-width: 0;
  min-height: 44px;
  padding: 7px 8px;
  border-radius: 10px;
  font-size: 9px;
  line-height: 1.22;
  text-align: left;
}
.sg-mobile-mega-layout .mega-menu__category-icon,
.sg-mobile-mega-layout .mega-menu__category-arrow { display: none; }
.sg-mobile-mega-layout .mega-menu__category-label { min-width: 0; overflow-wrap: anywhere; }
.sg-mobile-mega-layout .mega-menu__content { min-width: 0; min-height: 0; }
.sg-mobile-mega-layout .mega-menu__panel { min-width: 0; }
.sg-mobile-mega-layout .mega-menu__showcase {
  display: grid !important;
  grid-template-columns: minmax(0, 1fr) !important;
  gap: 9px;
}
.sg-mobile-mega-layout .mega-menu__photo-card {
  min-height: 112px;
  padding: 10px;
  border-radius: 12px;
}
.sg-mobile-mega-layout .mega-menu__photo-kicker { margin-bottom: 5px; font-size: 7px; }
.sg-mobile-mega-layout .mega-menu__photo-title { font-size: 12px; line-height: 1.12; }
.sg-mobile-mega-layout .mega-menu__photo-action {
  gap: 5px;
  margin-top: 7px;
  padding: 6px 8px;
  font-size: 8px;
}
.sg-mobile-mega-layout .mega-menu__external { width: 11px; height: 11px; }
.sg-mobile-mega-layout .mega-menu__subcategory-area { min-width: 0; padding: 0; }
.sg-mobile-mega-layout .mega-menu__subcategory-heading {
  gap: 5px;
  margin: 0 0 7px;
  padding: 0 0 6px;
  font-size: 9px;
}
.sg-mobile-mega-layout .mega-menu__subcategory-count { padding: 4px 5px; font-size: 7px; }
.sg-mobile-mega-layout .mega-menu__subcategories {
  columns: 2 !important;
  column-gap: 6px;
}
.sg-mobile-mega-layout .mega-menu__subcategory {
  min-height: 56px !important;
  margin: 0 0 6px;
  padding: 7px;
  border-left-width: 2px;
  border-radius: 9px;
  font-size: 8px;
  line-height: 1.25;
  gap: 4px;
  overflow-wrap: anywhere;
}
.sg-mobile-mega-layout .mega-menu__subcategory-arrow {
  flex: none;
  width: 18px;
  height: 18px;
  border-radius: 6px;
}
.sg-mobile-mega-layout .mega-menu__arrow { width: 11px; height: 11px; }
.sg-mobile-service-fallback {
  margin: 2px 0 8px;
  border: 1px solid #e2ebdb;
  border-radius: 12px;
  background: #f9fcf6;
}
.sg-mobile-service-fallback > summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 13px;
  color: #36573c;
  cursor: pointer;
  list-style: none;
  font-size: 10px;
  font-weight: 850;
}
.sg-mobile-service-fallback > summary::-webkit-details-marker { display: none; }
.sg-mobile-service-fallback > summary::after {
  content: "+";
  color: #5b9e16;
  font-size: 17px;
  line-height: 1;
}
.sg-mobile-service-fallback[open] > summary::after { content: "−"; }
.sg-mobile-service-fallback > .sg-mobile-service-groups {
  padding: 0 9px 10px;
}
@media (max-width: 359px) {
  .sg-mobile-mega-layout {
    grid-template-columns: minmax(0, 1fr) !important;
  }
  .sg-mobile-mega-layout .mega-menu__sidebar {
    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    padding: 0 0 8px;
    border-right: 0;
    border-bottom: 1px solid #e5eee0;
  }
  .sg-mobile-mega-layout .mega-menu__photo-card { min-height: 100px; }
}
"""
style_opens = list(re.finditer(r"<style\b", new_header, re.IGNORECASE))
if not style_opens:
    raise RuntimeError("В site-header.php не найден блок CSS.")
last_style_start = style_opens[-1].start()
style_end_match = re.search(r"</style\s*>", new_header[last_style_start:], re.IGNORECASE)
if not style_end_match:
    raise RuntimeError("Не найден конец последнего блока CSS.")
style_close = last_style_start + style_end_match.start()
new_header = new_header[:style_close] + mobile_css + "\n" + new_header[style_close:]

# Pre-write integrity checks: the desktop chooser still exists and every deep URL remains present.
if new_header.count("SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06") != 2:
    raise RuntimeError("Исходный desktop-chooser JS/CSS marker утрачен.")
if MARKER not in new_header:
    raise RuntimeError("Не удалось вставить CSS маркер мобильного каталога.")
for href in all_original_anchor_hrefs:
    if href not in new_header:
        raise RuntimeError(f"При перестройке мобильного каталога потерян исходный URL {href}")
for category in categories:
    for src in (category["image"], category["href"]):
        if src not in new_header:
            raise RuntimeError(f"В мобильную разметку не попал проверенный ресурс {src}")
    for child in category["subcategories"]:
        if child["href"] not in new_header:
            raise RuntimeError(f"В мобильную разметку не попала подкатегория {child['href']}")
if new_header.count('data-mega-tab=') != 16 or new_header.count('data-mega-panel=') != 16:
    raise RuntimeError("Ожидалось по 8 вкладок и панелей в desktop и mobile меню.")
if new_header.count('class="sg-mobile-service-fallback"') != 1:
    raise RuntimeError("Не создан блок полного списка услуг для сохранения глубокой навигации.")

new_bytes = new_header.encode("utf-8")
if len(new_bytes) > 1024 * 1024:
    raise RuntimeError("Изменённый site-header.php превышает лимит Site Handler write_bytes 1 MiB.")
if api.hash("site-header.php").get("sha256") != EXPECTED_SHA256:
    raise RuntimeError("site-header.php изменился непосредственно перед записью; запись отменена.")

write_result = api.write_bytes("site-header.php", new_bytes, create_parents=False)
new_sha = hashlib.sha256(new_bytes).hexdigest()
readback = api.read_bytes("site-header.php")
readback_sha = hashlib.sha256(readback).hexdigest()
if readback != new_bytes or readback_sha != new_sha:
    raise RuntimeError("Не удалось подтвердить точную запись и повторное чтение site-header.php.")

backup_response = api.backup_list(limit=100)
backup_items = backup_response.get("items", backup_response.get("backups", []))
backup_matches = []
if isinstance(backup_items, list):
    for item in backup_items:
        if isinstance(item, dict):
            combined = " ".join(str(item.get(k, "")) for k in ("path","original_path","target","destination"))
            if "site-header.php" in combined:
                backup_matches.append({
                    k: item[k] for k in ("id","backup_id","path","original_path","target","destination","created_at","created","size","sha256","name")
                    if k in item
                })

result = {
    "status": "success",
    "file": "site-header.php",
    "old_sha256": old_sha,
    "new_sha256": new_sha,
    "size_bytes": len(new_bytes),
    "mobile_parent_categories": [
        {"title": c["title"], "href": c["href"], "image": c["image"], "subcategory_count": len(c["subcategories"])}
        for c in categories
    ],
    "mobile_parent_count": len(categories),
    "mobile_subcategory_link_count": child_count,
    "preserved_original_mobile_anchor_count": len(all_original_anchor_hrefs),
    "preserved_original_mobile_anchor_hrefs": sorted(all_original_anchor_hrefs),
    "desktop_tab_count": 8,
    "mobile_tab_count": 8,
    "desktop_panel_count": 8,
    "mobile_panel_count": 8,
    "full_deep_link_fallback_present": True,
    "fallback_original_anchor_count": len(all_original_anchor_hrefs),
    "site_handler_backup_matches": backup_matches,
    "database_modified": False,
    "other_site_files_modified": False,
    "readback_verified": True,
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "mobile-mega-menu-implementation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
