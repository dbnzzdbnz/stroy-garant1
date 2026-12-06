from __future__ import annotations

import os
import re
import sys
import json
import html
import hashlib
from pathlib import Path
from html.parser import HTMLParser

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_HEADER_SHA256 = "246a3648787596137bb0b1dcb11a73c8ae10ee4807783a6c3969c9ea7b088df1"
TASK_MARKER = "SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06"

class HtmlNode:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []

    def text(self):
        parts = []
        for child in self.children:
            parts.append(child.text() if isinstance(child, HtmlNode) else child)
        return " ".join(" ".join(parts).split())

    def findall(self, predicate):
        found = [self] if predicate(self) else []
        for child in self.children:
            if isinstance(child, HtmlNode):
                found.extend(child.findall(predicate))
        return found

class HtmlTreeParser(HTMLParser):
    VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = HtmlNode("document", [])
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = HtmlNode(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(HtmlNode(tag, attrs, self.stack[-1]))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                self.stack = self.stack[:index]
                break

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)

def class_tokens(node):
    return node.attrs.get("class", "").split()

def first_node(nodes):
    return nodes[0] if nodes else None

def matching_div_end(source: str, opening_start: int) -> tuple[int, int]:
    token = re.compile(r"</?div\b[^>]*>", re.IGNORECASE)
    depth = 0
    opening_end = None
    for match in token.finditer(source, opening_start):
        raw = match.group(0)
        if raw.lower().startswith("</"):
            depth -= 1
            if depth == 0:
                return opening_end, match.start()
        elif not raw.rstrip().endswith("/>"):
            depth += 1
            if depth == 1:
                opening_end = match.end()
    raise RuntimeError("Не удалось определить границы текущей сетки mega-menu.")

def esc(value: str) -> str:
    return html.escape(value or "", quote=True)

api = SiteFilesApiClient.from_environment()

# Re-read and guard the exact live file before any mutation.
old_bytes = api.read_bytes("site-header.php")
old_hash = hashlib.sha256(old_bytes).hexdigest()
if old_hash != EXPECTED_HEADER_SHA256:
    raise RuntimeError(
        "Файл site-header.php изменился после аудита; запись отменена. "
        f"Ожидался SHA-256 {EXPECTED_HEADER_SHA256}, получен {old_hash}."
    )

header = old_bytes.decode("utf-8-sig")
if TASK_MARKER in header:
    raise RuntimeError("Маркер нового меню уже найден; повторная запись не выполняется.")

# Find and parse the current .mega-menu__grid. Only this grid will be replaced.
grid_match = re.search(
    r'<div\b(?=[^>]*\bclass=["\'][^"\']*\bmega-menu__grid\b)[^>]*>',
    header,
    re.IGNORECASE,
)
if not grid_match:
    raise RuntimeError("Не найдена активная .mega-menu__grid в site-header.php.")

grid_open_end, grid_close_start = matching_div_end(header, grid_match.start())
grid_inner = header[grid_open_end:grid_close_start]
grid_parser = HtmlTreeParser()
grid_parser.feed(grid_inner)
category_nodes = grid_parser.root.findall(
    lambda node: node.tag == "section" and "mega-category" in class_tokens(node)
)

# Read the homepage card metadata to map exact existing image paths and full parent labels.
index_bytes = api.read_bytes("index.php")
index_text = index_bytes.decode("utf-8-sig")
index_html = re.sub(r"<\?php.*?\?>", "", index_text, flags=re.DOTALL | re.IGNORECASE)
index_parser = HtmlTreeParser()
index_parser.feed(index_html)

homepage_cards = {}
for card in index_parser.root.findall(
    lambda node: node.tag == "article" and "service-card" in class_tokens(node)
):
    parent = card.parent
    if not parent or "service-grid" not in class_tokens(parent):
        continue
    h3 = first_node(card.findall(lambda node: node.tag == "h3"))
    img = first_node(card.findall(lambda node: node.tag == "img"))
    link = first_node(card.findall(lambda node: node.tag == "a"))
    if not h3 or not img or not link:
        continue
    href = link.attrs.get("href", "").strip()
    if not href:
        continue
    homepage_cards[href] = {
        "title": h3.text(),
        "image": img.attrs.get("src", "").strip(),
        "alt": img.attrs.get("alt", "").strip(),
    }

if len(category_nodes) != 8:
    raise RuntimeError(f"Ожидалось 8 родительских категорий, найдено {len(category_nodes)}.")
if len(homepage_cards) != 8:
    raise RuntimeError(f"Ожидалось 8 карточек главного блока, найдено {len(homepage_cards)}.")

categories = []
for node in category_nodes:
    h3 = first_node(node.findall(lambda child: child.tag == "h3"))
    parent_link = first_node(h3.findall(lambda child: child.tag == "a")) if h3 else None
    if not parent_link:
        raise RuntimeError("У родительской категории отсутствует действующая ссылка.")
    parent_href = parent_link.attrs.get("href", "").strip()
    card = homepage_cards.get(parent_href)
    if not card or not card["image"]:
        raise RuntimeError(f"Для направления {parent_href} не найдена оригинальная фотография главной страницы.")

    title = card["title"] or parent_link.attrs.get("aria-label") or parent_link.attrs.get("title") or parent_link.text()
    subcategories = []
    for group in node.findall(lambda child: "mega-subgroup" in class_tokens(child)):
        h4 = first_node(group.findall(lambda child: child.tag == "h4"))
        sub_link = first_node(h4.findall(lambda child: child.tag == "a")) if h4 else None
        if not sub_link:
            continue
        href = sub_link.attrs.get("href", "").strip()
        raw_label = sub_link.text()
        display_label = (
            sub_link.attrs.get("aria-label", "").strip()
            or sub_link.attrs.get("title", "").strip()
            or raw_label
        )
        if not href or not display_label:
            raise RuntimeError(f"Обнаружена подкатегория без корректных названия или URL: {href!r}")
        subcategories.append({
            "label": display_label,
            "href": href,
            "title": sub_link.attrs.get("title", "").strip(),
            "aria_label": sub_link.attrs.get("aria-label", "").strip(),
        })
    if not subcategories:
        raise RuntimeError(f"Для категории «{title}» не найдены прямые подкатегории.")
    categories.append({
        "title": title,
        "href": parent_href,
        "image": card["image"],
        "alt": card["alt"] or title,
        "subcategories": subcategories,
    })

# Keep existing top and bottom wrappers; rebuild only the two-column content region.
tabs = []
panels = []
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

for index, category in enumerate(categories, start=1):
    key = str(index)
    active = index == 1
    selected = "true" if active else "false"
    hidden = "" if active else " hidden"
    tabs.append(
        f'<button class="mega-menu__category{" is-active" if active else ""}" '
        f'type="button" role="tab" id="sg-mega-tab-{key}" '
        f'aria-controls="sg-mega-panel-{key}" aria-selected="{selected}" '
        f'tabindex="{0 if active else -1}" data-mega-tab="{key}">'
        f'<span class="mega-menu__category-icon">{category_icons[index-1]}</span>'
        f'<span class="mega-menu__category-label">{esc(category["title"])}</span>'
        f'<span class="mega-menu__category-arrow">{arrow_svg}</span>'
        f'</button>'
    )

    subcategory_tiles = []
    for sub in category["subcategories"]:
        title_attr = sub["title"] or sub["aria_label"] or sub["label"]
        aria_attr = sub["aria_label"] or title_attr
        subcategory_tiles.append(
            f'<a class="mega-menu__subcategory" href="{esc(sub["href"])}" '
            f'title="{esc(title_attr)}" aria-label="{esc(aria_attr)}">'
            f'<span class="mega-menu__subcategory-label">{esc(sub["label"])}</span>'
            f'<span class="mega-menu__subcategory-arrow">{arrow_svg}</span>'
            f'</a>'
        )

    panels.append(
        f'<section class="mega-menu__panel{" is-active" if active else ""}" '
        f'role="tabpanel" id="sg-mega-panel-{key}" aria-labelledby="sg-mega-tab-{key}" '
        f'tabindex="0" data-mega-panel="{key}"{hidden}>'
        f'<div class="mega-menu__showcase">'
        f'<a class="mega-menu__photo-card" href="{esc(category["href"])}" '
        f'aria-label="Все услуги: {esc(category["title"])}">'
        f'<img src="{esc(category["image"])}" alt="{esc(category["alt"])}" '
        f'loading="lazy" decoding="async">'
        f'<span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ {index:02d}</span>'
        f'<span class="mega-menu__photo-title">{esc(category["title"])}</span>'
        f'<span class="mega-menu__photo-action">Все услуги направления {external_svg}</span>'
        f'</a>'
        f'<div class="mega-menu__subcategory-area">'
        f'<div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span>'
        f'<span class="mega-menu__subcategory-count">{len(category["subcategories"]):02d} раздела</span></div>'
        f'<div class="mega-menu__subcategories">{"".join(subcategory_tiles)}</div>'
        f'</div></div></section>'
    )

new_layout = (
    '<div class="mega-menu__layout" data-mega-menu>'
    '<div class="mega-menu__sidebar" role="tablist" aria-label="Родительские категории услуг">'
    + "".join(tabs) +
    '</div><div class="mega-menu__content">' + "".join(panels) +
    '</div></div>'
)

new_header = header[:grid_match.start()] + new_layout + header[grid_close_start + len("</div>"):]

# Update the small explanatory copy to match the new hover/tap behavior.
new_header = new_header.replace(
    "Выберите направление, подраздел или отдельную услугу — у каждого раздела есть своя страница.",
    "Наведите на направление слева — справа появятся фотография и подкатегории с прямыми ссылками."
)

# Add a single dedicated style block at the end of the last existing style block,
# after all old responsive rules so the new two-column design takes precedence.
style_opens = list(re.finditer(r"<style\b", new_header, re.IGNORECASE))
if not style_opens:
    raise RuntimeError("В site-header.php не найден существующий блок стилей.")
last_style_start = style_opens[-1].start()
last_style_close_match = re.search(r"</style\s*>", new_header[last_style_start:], re.IGNORECASE)
if not last_style_close_match:
    raise RuntimeError("Не найден конец последнего блока стилей.")
style_close = last_style_start + last_style_close_match.start()
if ".mega-menu__grid" not in new_header[last_style_start:style_close]:
    raise RuntimeError("Последний блок стилей не содержит прежние правила mega-menu; безопасная точка вставки не подтверждена.")

css = r"""
/* SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06 */
.mega-menu { width: min(1360px, calc(100vw - 36px)); }
.mega-menu__layout {
  display: grid;
  grid-template-columns: minmax(230px, 270px) minmax(0, 1fr);
  gap: 22px;
  align-items: stretch;
  min-width: 0;
  padding: 2px 0 8px;
}
.mega-menu__sidebar {
  display: grid;
  align-content: start;
  gap: 9px;
  min-width: 0;
  padding: 4px 15px 8px 0;
  border-right: 1px solid #e5eee0;
}
.mega-menu__category {
  appearance: none;
  display: grid;
  grid-template-columns: 38px minmax(0, 1fr) 22px;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 58px;
  margin: 0;
  padding: 10px 11px;
  border: 1px solid #e5eee0;
  border-radius: 14px;
  background: linear-gradient(135deg, #fff 0%, #f9fcf6 100%);
  color: #173c26;
  text-align: left;
  font: inherit;
  font-size: 12px;
  font-weight: 850;
  line-height: 1.28;
  cursor: pointer;
  box-shadow: 0 5px 16px rgba(8,39,25,.045);
  transition: color .2s ease, background .2s ease, border-color .2s ease,
              box-shadow .2s ease, transform .2s ease;
}
.mega-menu__category:hover,
.mega-menu__category.is-active,
.mega-menu__category:focus-visible {
  border-color: #9dc66b;
  outline: none;
  color: #10321f;
  background: linear-gradient(110deg, #edf7e2 0%, #f7fbef 66%, #f0f8d7 100%);
  box-shadow: 0 10px 25px rgba(40,91,31,.13);
  transform: translateX(3px);
}
.mega-menu__category-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: #edf5e6;
  color: #3c7c25;
  transition: color .2s ease, background .2s ease, transform .2s ease;
}
.mega-menu__category-icon svg {
  width: 19px;
  height: 19px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.65;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.mega-menu__category:hover .mega-menu__category-icon,
.mega-menu__category.is-active .mega-menu__category-icon {
  color: #fff;
  background: #245c2d;
  transform: scale(1.05);
}
.mega-menu__category-arrow,
.mega-menu__subcategory-arrow {
  display: grid;
  place-items: center;
  color: #7d9d6c;
  transition: color .2s ease, transform .2s ease;
}
.mega-menu__arrow { width: 17px; height: 17px; }
.mega-menu__category:hover .mega-menu__category-arrow,
.mega-menu__category.is-active .mega-menu__category-arrow {
  color: #397c23;
  transform: translateX(3px);
}
.mega-menu__content { min-width: 0; min-height: 355px; }
.mega-menu__panel { display: none; min-width: 0; }
.mega-menu__panel.is-active { display: block; animation: sgMegaPanelIn .22s ease both; }
.mega-menu__panel:focus { outline: none; }
@keyframes sgMegaPanelIn {
  from { opacity: 0; transform: translateY(5px); }
  to { opacity: 1; transform: translateY(0); }
}
.mega-menu__showcase {
  display: grid;
  grid-template-columns: minmax(220px, .78fr) minmax(0, 1.22fr);
  align-items: stretch;
  gap: 18px;
  min-width: 0;
}
.mega-menu__photo-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  isolation: isolate;
  min-width: 0;
  min-height: 350px;
  padding: 22px;
  overflow: hidden;
  border: 1px solid rgba(9,43,26,.1);
  border-radius: 20px;
  color: #fff;
  background: #153a25;
  box-shadow: 0 12px 30px rgba(8,39,25,.15);
  text-decoration: none;
}
.mega-menu__photo-card::before {
  position: absolute;
  z-index: -1;
  inset: 0;
  content: "";
  background: linear-gradient(180deg, rgba(7,28,17,.03) 15%, rgba(7,28,17,.12) 42%, rgba(5,27,17,.88) 100%);
}
.mega-menu__photo-card img {
  position: absolute;
  z-index: -2;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform .45s cubic-bezier(.2,.7,.2,1);
}
.mega-menu__photo-card:hover img { transform: scale(1.055); }
.mega-menu__photo-card:focus-visible {
  outline: 3px solid #d9f53c;
  outline-offset: 3px;
}
.mega-menu__photo-kicker {
  margin-bottom: 10px;
  color: #d9f53c;
  font-size: 9px;
  font-weight: 900;
  letter-spacing: .16em;
}
.mega-menu__photo-title {
  max-width: 330px;
  color: #fff;
  font-size: clamp(18px, 1.8vw, 25px);
  font-weight: 900;
  line-height: 1.12;
  text-wrap: balance;
}
.mega-menu__photo-action {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  width: fit-content;
  margin-top: 16px;
  padding: 10px 13px;
  border: 1px solid rgba(255,255,255,.28);
  border-radius: 999px;
  color: #102b1c;
  background: #d9f53c;
  font-size: 10px;
  font-weight: 900;
  transition: gap .2s ease, background .2s ease, transform .2s ease;
}
.mega-menu__external { width: 14px; height: 14px; flex: none; }
.mega-menu__photo-card:hover .mega-menu__photo-action {
  gap: 13px;
  background: #e8fb69;
  transform: translateY(-2px);
}
.mega-menu__subcategory-area { min-width: 0; padding: 2px 2px 6px 0; }
.mega-menu__subcategory-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 0 0 13px;
  padding: 3px 1px 11px;
  border-bottom: 1px solid #e7eee2;
  color: #173c26;
  font-size: 13px;
  font-weight: 900;
}
.mega-menu__subcategory-count {
  flex: none;
  padding: 5px 8px;
  border-radius: 999px;
  color: #4a762c;
  background: #f0f6e8;
  font-size: 9px;
  font-weight: 850;
  letter-spacing: .04em;
}
.mega-menu__subcategories {
  columns: 2;
  column-gap: 12px;
  min-width: 0;
}
.mega-menu__subcategory {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-height: 70px;
  margin: 0 0 11px;
  padding: 13px 13px 13px 15px;
  break-inside: avoid;
  border: 1px solid #e1eadb;
  border-left: 4px solid #c8dcb9;
  border-radius: 13px;
  color: #264b30;
  background: linear-gradient(135deg, #fff 0%, #f9fcf6 100%);
  box-shadow: 0 5px 15px rgba(8,39,25,.045);
  text-decoration: none;
  font-size: 11px;
  font-weight: 820;
  line-height: 1.35;
  transition: color .2s ease, border-color .2s ease, background .2s ease,
              box-shadow .2s ease, transform .2s ease;
}
.mega-menu__subcategory:nth-child(4n+1) { min-height: 82px; }
.mega-menu__subcategory:nth-child(4n+2) { min-height: 66px; }
.mega-menu__subcategory:nth-child(4n+3) { min-height: 74px; }
.mega-menu__subcategory:nth-child(4n) { min-height: 60px; }
.mega-menu__subcategory-label { min-width: 0; }
.mega-menu__subcategory-arrow {
  flex: none;
  width: 27px;
  height: 27px;
  border-radius: 9px;
  background: #edf5e6;
  color: #4d812e;
}
.mega-menu__subcategory:hover,
.mega-menu__subcategory:focus-visible {
  z-index: 1;
  border-color: #a7cf7e;
  border-left-color: #5b9e16;
  outline: none;
  color: #10351f;
  background: linear-gradient(115deg, #eaf6dc 0%, #f6fbe9 65%, #e4f2c5 100%);
  box-shadow: 0 12px 25px rgba(42,91,29,.15);
  transform: translateY(-3px);
}
.mega-menu__subcategory:hover .mega-menu__subcategory-arrow,
.mega-menu__subcategory:focus-visible .mega-menu__subcategory-arrow {
  color: #fff;
  background: #397c23;
  transform: translateX(3px);
}
.mega-menu__bottom { position: relative; }
@media (max-width: 1080px) {
  .mega-menu__layout { grid-template-columns: minmax(205px, 235px) minmax(0, 1fr); gap: 16px; }
  .mega-menu__showcase { grid-template-columns: minmax(190px, .7fr) minmax(0, 1.3fr); gap: 13px; }
  .mega-menu__photo-card { min-height: 330px; padding: 17px; }
  .mega-menu__subcategory { padding: 11px; font-size: 10.5px; }
}
@media (max-width: 860px) {
  .mega-menu__layout { grid-template-columns: 1fr; gap: 15px; }
  .mega-menu__sidebar {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
    padding: 0 0 13px;
    border-right: 0;
    border-bottom: 1px solid #e5eee0;
  }
  .mega-menu__category { min-height: 54px; grid-template-columns: 32px minmax(0,1fr) 18px; gap: 7px; padding: 8px; font-size: 11px; }
  .mega-menu__category-icon { width: 31px; height: 31px; border-radius: 9px; }
  .mega-menu__category-icon svg { width: 17px; height: 17px; }
  .mega-menu__content { min-height: 0; }
  .mega-menu__showcase { grid-template-columns: minmax(190px, .72fr) minmax(0, 1.28fr); }
}
@media (max-width: 600px) {
  .mega-menu { width: calc(100vw - 16px); max-height: 78vh; padding: 0 10px 13px; }
  .mega-menu__top { margin: 0 -10px 12px; padding: 15px 13px; }
  .mega-menu__sidebar { grid-template-columns: repeat(2, minmax(0,1fr)); gap: 7px; }
  .mega-menu__category { grid-template-columns: 27px minmax(0,1fr) 15px; gap: 6px; min-height: 49px; padding: 7px; font-size: 10px; }
  .mega-menu__category-icon { width: 26px; height: 26px; }
  .mega-menu__category-icon svg { width: 15px; height: 15px; }
  .mega-menu__showcase { grid-template-columns: 1fr; gap: 13px; }
  .mega-menu__photo-card { min-height: 180px; padding: 17px; }
  .mega-menu__photo-title { font-size: 20px; }
  .mega-menu__subcategory-heading { font-size: 12px; }
  .mega-menu__subcategories { columns: 2; column-gap: 8px; }
  .mega-menu__subcategory {
    min-height: 64px;
    margin-bottom: 8px;
    padding: 10px 8px 10px 10px;
    border-radius: 11px;
    border-left-width: 3px;
    font-size: 10px;
  }
  .mega-menu__subcategory:nth-child(4n+1) { min-height: 74px; }
  .mega-menu__subcategory:nth-child(4n+2) { min-height: 58px; }
  .mega-menu__subcategory:nth-child(4n+3) { min-height: 68px; }
  .mega-menu__subcategory:nth-child(4n) { min-height: 56px; }
  .mega-menu__subcategory-arrow { width: 23px; height: 23px; }
  .mega-menu__arrow { width: 14px; height: 14px; }
}
@media (prefers-reduced-motion: reduce) {
  .mega-menu__category,
  .mega-menu__category-icon,
  .mega-menu__category-arrow,
  .mega-menu__photo-card img,
  .mega-menu__photo-action,
  .mega-menu__subcategory,
  .mega-menu__subcategory-arrow,
  .mega-menu__panel.is-active {
    transition: none !important;
    animation: none !important;
  }
}
"""
new_header = new_header[:style_close] + css + "\n" + new_header[style_close:]

# Add keyboard-, pointer- and touch-operable switching after the nav-services details block.
details_match = re.search(
    r'<details\b(?=[^>]*\bclass=["\'][^"\']*\bnav-services\b)[^>]*>',
    new_header,
    re.IGNORECASE,
)
if not details_match:
    raise RuntimeError("Не найден контейнер details.nav-services.")
details_close = re.search(r"</details\s*>", new_header[details_match.end():], re.IGNORECASE)
if not details_close:
    raise RuntimeError("Не найден закрывающий тег details.nav-services.")
details_end = details_match.end() + details_close.end()

js = r"""
<script>
/* SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06 */
(function () {
  function initTwoColumnMegaMenu() {
    document.querySelectorAll('[data-mega-menu]').forEach(function (root) {
      if (root.dataset.megaReady === 'true') return;
      var tabs = Array.prototype.slice.call(root.querySelectorAll('[data-mega-tab]'));
      var panels = Array.prototype.slice.call(root.querySelectorAll('[data-mega-panel]'));
      if (!tabs.length || !panels.length) return;

      function activate(key) {
        tabs.forEach(function (tab) {
          var active = tab.getAttribute('data-mega-tab') === key;
          tab.classList.toggle('is-active', active);
          tab.setAttribute('aria-selected', active ? 'true' : 'false');
          tab.tabIndex = active ? 0 : -1;
        });
        panels.forEach(function (panel) {
          var active = panel.getAttribute('data-mega-panel') === key;
          panel.classList.toggle('is-active', active);
          panel.hidden = !active;
        });
        root.setAttribute('data-active-category', key);
      }

      tabs.forEach(function (tab, index) {
        var key = tab.getAttribute('data-mega-tab');
        tab.addEventListener('pointerenter', function () {
          if (window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
            activate(key);
          }
        });
        tab.addEventListener('focus', function () { activate(key); });
        tab.addEventListener('click', function () { activate(key); });
        tab.addEventListener('keydown', function (event) {
          var nextIndex = index;
          if (event.key === 'ArrowDown' || event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
          else if (event.key === 'ArrowUp' || event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
          else if (event.key === 'Home') nextIndex = 0;
          else if (event.key === 'End') nextIndex = tabs.length - 1;
          else return;
          event.preventDefault();
          tabs[nextIndex].focus();
          activate(tabs[nextIndex].getAttribute('data-mega-tab'));
        });
      });

      root.dataset.megaReady = 'true';
      activate(tabs[0].getAttribute('data-mega-tab'));
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initTwoColumnMegaMenu, { once: true });
  } else {
    initTwoColumnMegaMenu();
  }
})();
</script>
"""
new_header = new_header[:details_end] + "\n" + js + new_header[details_end:]

# Verify source-level invariants before writing.
if new_header.count(TASK_MARKER) != 2:
    raise RuntimeError("Ожидалось два маркера реализации: в CSS и JS.")
if len(categories) != 8:
    raise RuntimeError("Внутренняя ошибка сборки: родительских категорий не 8.")
child_count = sum(len(c["subcategories"]) for c in categories)
if child_count != 25:
    raise RuntimeError(f"Ожидалось сохранить 25 прямых ссылок на подкатегории, получено {child_count}.")
if new_header.count('data-mega-tab=') != 8 or new_header.count('data-mega-panel=') != 8:
    raise RuntimeError("Не совпало число вкладок и панелей.")
for category in categories:
    if category["image"] not in new_header:
        raise RuntimeError(f"В сборку не попало изображение {category['image']}.")
    if category["href"] not in new_header:
        raise RuntimeError(f"В сборку не попал URL родительского раздела {category['href']}.")
    for sub in category["subcategories"]:
        if sub["href"] not in new_header:
            raise RuntimeError(f"В сборку не попал URL подкатегории {sub['href']}.")

new_bytes = new_header.encode("utf-8")
if len(new_bytes) > 1024 * 1024:
    raise RuntimeError("Изменённый файл превышает лимит Site Handler write_bytes 1 MiB.")

# Recheck before writing to guard against concurrent edits.
current_hash = api.hash("site-header.php").get("sha256")
if current_hash != EXPECTED_HEADER_SHA256:
    raise RuntimeError(
        "Контрольная сумма изменилась непосредственно перед записью; запись отменена. "
        f"Текущий SHA-256: {current_hash}"
    )

write_result = api.write_bytes("site-header.php", new_bytes, create_parents=False)
written_hash = api.hash("site-header.php").get("sha256")
expected_new_hash = hashlib.sha256(new_bytes).hexdigest()
if written_hash != expected_new_hash:
    # Try safe rollback only through the Site Handler backup identifier if one was returned.
    raise RuntimeError(
        "После записи SHA-256 не совпадает с подготовленным файлом. "
        f"Ожидался {expected_new_hash}; получен {written_hash}. "
        "Проверьте резервную копию Site Handler перед дальнейшими изменениями."
    )
readback = api.read_bytes("site-header.php")
if readback != new_bytes:
    raise RuntimeError("Контрольное повторное чтение site-header.php отличается от записанной версии.")

# Report actual backup metadata but never include any secret fields.
safe_write = {}
if isinstance(write_result, dict):
    for key in ("backup_id", "backup_path", "backup_name", "backup_file", "size_bytes", "sha256", "path", "created"):
        if key in write_result:
            safe_write[key] = write_result[key]

result = {
    "status": "success",
    "site": "https://stroy-garant1.ru/",
    "file": "site-header.php",
    "old_sha256": old_hash,
    "new_sha256": written_hash,
    "size_bytes": len(new_bytes),
    "backup_metadata": safe_write,
    "parent_categories": [
        {"title": c["title"], "href": c["href"], "image": c["image"], "subcategory_count": len(c["subcategories"])}
        for c in categories
    ],
    "parent_count": len(categories),
    "subcategory_link_count": child_count,
    "data_tab_count": new_header.count('data-mega-tab='),
    "data_panel_count": new_header.count('data-mega-panel='),
    "css_marker_present": "/* " + TASK_MARKER + " */" in new_header,
    "js_marker_present": "<script>\n/* " + TASK_MARKER + " */" in new_header,
    "database_modified": False,
    "other_site_files_modified": False,
    "file_verified_after_write": True,
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "mega-menu-implementation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
