from __future__ import annotations
import html, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()

def get_text(path):
    return api.read_bytes(path).decode("utf-8", errors="replace")

def extract_rule(source, selector):
    pattern = re.compile(re.escape(selector) + r"\s*\{")
    match = pattern.search(source)
    if not match:
        return None
    start = match.start()
    pos = match.end() - 1
    depth = 0
    quote = None
    escaped = False
    for i in range(pos, len(source)):
        ch = source[i]
        if quote:
            if escaped:
                escaped = False
            elif ord(ch) == 92:
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return source[start:i + 1]
    return source[start:start + 800]

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

header = get_text("site-header.php")
home = get_text("index.php")
report = {
    "hashes": {
        "site-header.php": api.hash("site-header.php").get("sha256"),
        "index.php": api.hash("index.php").get("sha256"),
    },
    "header": {},
    "homepage": {},
}

for sel in [
    ".mega-menu", ".mega-menu__top", ".mega-menu__grid", ".mega-menu__column",
    ".mega-category", ".mega-category h3", ".mega-category a",
    ".mega-menu__links", ".mega-menu__link", ".mega-menu__bottom",
    ".mega-menu a", ".mega-menu__grid a",
]:
    rule = extract_rule(header, sel)
    if rule:
        report["header"].setdefault("css_rules", {})[sel] = rule

for sel in [
    ".service-grid", ".service-card", ".service-card__body",
    ".service-card h3", ".service-card p", ".round-link",
]:
    rule = extract_rule(home, sel)
    if rule:
        report["homepage"].setdefault("css_rules", {})[sel] = rule

# Collect every service navigation link with text, href, nearby category heading and full aria/title.
anchors = []
for m in re.finditer(r"<a\b([^>]*)>(.*?)</a\s*>", header, re.I | re.S):
    attrs = dict((k.lower(), v or "") for k, v in re.findall(r"([\w:-]+)\s*=\s*['\"]([^'\"]*)['\"]", m.group(1)))
    classes = attrs.get("class", "")
    if "mega" in classes or m.start() >= max(header.find('class="mega-menu'), 0):
        label = clean_text(m.group(2))
        if label:
            anchors.append({
                "text": label,
                "href": html.unescape(attrs.get("href", "")),
                "title": html.unescape(attrs.get("title", "")),
                "aria": html.unescape(attrs.get("aria-label", "")),
                "class": classes,
            })
report["header"]["menu_links"] = anchors[:500]
report["header"]["link_count"] = len(anchors)

# Category titles near the mega-menu root.
menu_pos = header.find('class="mega-menu')
if menu_pos >= 0:
    menu_section = header[menu_pos:]
    report["header"]["menu_headings"] = [
        clean_text(x) for x in re.findall(r"<h[2-5]\b[^>]*>(.*?)</h[2-5]\s*>", menu_section, re.I | re.S)[:120]
    ]
    report["header"]["menu_start"] = menu_section[:3000]

# Get the entire service grid markup up to the matching outer div close.
grid_pos = home.find('class="service-grid')
if grid_pos < 0:
    grid_pos = home.find("class='service-grid")
if grid_pos >= 0:
    open_div = home.rfind("<div", 0, grid_pos)
    depth = 0
    close_end = None
    for m in re.finditer(r"</?div\b[^>]*>", home[open_div:], re.I | re.S):
        tag = m.group(0)
        if re.match(r"</div", tag, re.I):
            depth -= 1
            if depth == 0:
                close_end = open_div + m.end()
                break
        elif not re.match(r"<div[^>]*?/?>", tag, re.I | re.S) or not tag.rstrip().endswith("/>"):
            depth += 1
    grid_markup = home[open_div:close_end] if close_end else home[open_div:open_div + 18000]
    report["homepage"]["service_grid_markup"] = grid_markup[:30000]
    cards = []
    for article in re.findall(r"<article\b[^>]*class=['\"][^'\"]*service-card[^'\"]*['\"][^>]*>.*?</article\s*>", grid_markup, re.I | re.S):
        title_match = re.search(r"<h[2-5]\b[^>]*>(.*?)</h[2-5]\s*>", article, re.I | re.S)
        desc_match = re.search(r"<p\b[^>]*>(.*?)</p\s*>", article, re.I | re.S)
        links = []
        for a in re.finditer(r"<a\b([^>]*)>(.*?)</a\s*>", article, re.I | re.S):
            attrs = dict((k.lower(), v or "") for k, v in re.findall(r"([\w:-]+)\s*=\s*['\"]([^'\"]*)['\"]", a.group(1)))
            links.append({"href": attrs.get("href"), "class": attrs.get("class"), "aria": attrs.get("aria-label"), "title": attrs.get("title"), "text": clean_text(a.group(2))})
        cards.append({
            "title": clean_text(title_match.group(1)) if title_match else "",
            "description": clean_text(desc_match.group(1)) if desc_match else "",
            "links": links,
        })
    report["homepage"]["cards"] = cards
else:
    report["homepage"]["service_grid_markup"] = None
    report["homepage"]["cards"] = []

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "menu-and-cards-review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("MENU_AND_CARDS_REVIEW_COMPLETE", report["header"].get("link_count"), len(report["homepage"]["cards"]))
