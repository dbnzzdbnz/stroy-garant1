from __future__ import annotations
import os, sys, json, re, hashlib, datetime, traceback
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
FILES = ["site-header.php", "site-footer.php", "css/service-pages.css", "js/contact-ui.js"]
originals = {}
for path in FILES:
    originals[path] = api.read_bytes(path)

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

header = originals["site-header.php"].decode("utf-8-sig")
footer = originals["site-footer.php"].decode("utf-8-sig")
css = originals["css/service-pages.css"].decode("utf-8-sig")
js = originals["js/contact-ui.js"].decode("utf-8-sig")

# Abort before any write if the live source differs from the exact audited state.
if header.count("/css/service-pages.css?v=20261206-1") != 1:
    raise SystemExit("Expected service-pages stylesheet cache marker not found exactly once.")
if not re.search(r"/js/contact-ui\.js\?v=[A-Za-z0-9._-]+", footer):
    raise SystemExit("Could not locate contact-ui.js reference in site-footer.php.")
if js.count("  const form = document.getElementById('sg-callback-form');") != 1:
    raise SystemExit("Expected contact-ui.js insertion point not found exactly once.")
if "SG_SERVICE_REQUEST_AND_SVG_REFRESH_20261206" in js or "SG_SERVICE_REQUEST_UI_CSS_20261206" in css:
    raise SystemExit("The service request block update marker already exists; refusing to duplicate.")
for path, raw in originals.items():
    if len(raw) >= 1_000_000:
        raise SystemExit(f"Unexpectedly large file for single-request update: {path}")

stamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
backup_paths = {}
for path in FILES:
    backup = f"private-backups/{path.replace('/', '_')}.{stamp}.{digest(originals[path])[:10]}.bak"
    result = api.copy(path, backup, create_parents=True)
    backup_paths[path] = {"path": backup, "copy_result": result}

markup = """<section class="sg-service-request" data-sg-service-request aria-labelledby="sg-service-request-title">
  <div class="sg-service-request__visual">
    <span class="sg-service-request__visual-kicker">СТРОЙ ГАРАНТ · БЛАГОУСТРОЙСТВО</span>
    <div class="sg-service-request__visual-copy">
      <h2>Подберём решение для вашего участка</h2>
      <p>Обсудим задачу, условия объекта и подходящий состав работ — без лишних операций в смете.</p>
      <ul class="sg-service-request__benefits">
        <li><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m5 12 4 4L19 6"></path></svg><span>Консультация по вашей задаче</span></li>
        <li><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m5 12 4 4L19 6"></path></svg><span>Подбор технологии и объёма работ</span></li>
        <li><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m5 12 4 4L19 6"></path></svg><span>Предварительная оценка стоимости</span></li>
      </ul>
    </div>
  </div>
  <div class="sg-service-request__content">
    <span class="sg-service-request__eyebrow">ОСТАВЬТЕ КОНТАКТЫ</span>
    <h2 id="sg-service-request-title">Заказать расчёт работ</h2>
    <p class="sg-service-request__description">Заполните форму — мы свяжемся с вами, уточним детали и подскажем дальнейшие шаги.</p>
    <form class="sg-callback-form sg-service-request__form" id="sg-service-request-form" action="/form-handler.php" method="post" data-sg-mail-form>
      <input type="hidden" name="form_name" value="Заявка с услуги — предварительный расчёт">
      <input type="hidden" name="page_url" value="">
      <div class="sg-form-honeypot" aria-hidden="true"><label>Оставьте поле пустым<input type="text" name="website" value="" tabindex="-1" autocomplete="off"></label></div>
      <label class="sg-service-request__field">Ваше имя
        <input type="text" name="name" autocomplete="name" maxlength="100" placeholder="Как к вам обращаться" required>
      </label>
      <label class="sg-service-request__field">Телефон
        <input type="tel" name="phone" inputmode="numeric" autocomplete="tel" placeholder="+7 (___) ___-__-__" maxlength="18" pattern="\\+7 \\(\\d{3}\\) \\d{3}-\\d{2}-\\d{2}" title="Введите номер в формате +7 (999) 999-99-99" required>
      </label>
      <label class="sg-consent sg-service-request__consent">
        <input type="checkbox" name="personal_data_consent" value="yes" required>
        <span>Даю согласие на обработку персональных данных в соответствии с <a href="/privacy-policy/" target="_blank" rel="noopener noreferrer">политикой конфиденциальности</a> и <a href="/personal-data-consent/" target="_blank" rel="noopener noreferrer">согласием на обработку данных</a>.</span>
      </label>
      <button class="sg-modal-submit sg-service-request__submit" type="submit"><span data-sg-submit-label>Отправить заявку</span><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M5 12h14"></path><path d="m13 6 6 6-6 6"></path></svg></button>
      <p class="sg-form-status sg-service-request__status" data-sg-form-status data-state="" role="status" aria-live="polite" hidden><span data-sg-status-message></span></p>
    </form>
    <p class="sg-service-request__privacy-note">Нажимая кнопку, вы подтверждаете согласие на обработку персональных данных.</p>
  </div>
</section>"""

js_insert = r'''
  // SG_SERVICE_REQUEST_AND_SVG_REFRESH_20261206
  const sgInitServicePageEnhancements = () => {
    const pathname = window.location.pathname || '/';
    if (!pathname.startsWith('/uslugi/') || pathname === '/uslugi/') return;
    if (document.querySelector('.sg-service-sidebar--info')) return;

    const serviceMain = document.querySelector('.sg-service-main:not(.sg-service-main--full)') ||
      document.querySelector('.sg-service-main');
    if (!serviceMain) return;

    const textRoot = serviceMain.querySelector('.sg-text-service');

    if (textRoot) {
      // Replace the CSS text plus with an inline SVG toggle on every FAQ item.
      textRoot.querySelectorAll('.sg-faq details > summary').forEach(summary => {
        if (summary.querySelector('[data-sg-faq-toggle]')) return;
        const label = document.createElement('span');
        label.className = 'sg-faq-summary__label';
        while (summary.firstChild) label.appendChild(summary.firstChild);
        const ns = 'http://www.w3.org/2000/svg';
        const icon = document.createElementNS(ns, 'svg');
        icon.setAttribute('class', 'sg-svg sg-faq-toggle');
        icon.setAttribute('viewBox', '0 0 24 24');
        icon.setAttribute('aria-hidden', 'true');
        icon.setAttribute('focusable', 'false');
        icon.setAttribute('data-sg-faq-toggle', '');
        icon.innerHTML = '<circle cx="12" cy="12" r="9"></circle><path d="M8 12h8"></path><path class="sg-faq-toggle__vertical" d="M12 8v8"></path>';
        summary.append(label, icon);
      });

      // Use a clean check-circle for the "Контроль деталей" feature.
      textRoot.querySelectorAll('.sg-feature').forEach(card => {
        const heading = card.querySelector('h3');
        if (!heading || heading.textContent.trim() !== 'Контроль деталей') return;
        const icon = card.querySelector('.sg-icon-wrap > svg.sg-svg');
        if (!icon) return;
        icon.setAttribute('viewBox', '0 0 24 24');
        icon.innerHTML = '<circle cx="12" cy="12" r="9"></circle><path d="m8 12 2.5 2.5 5.5-5"></path>';
      });

      // A directional arrow is more suitable than a success/check glyph on CTA links.
      textRoot.querySelectorAll('.sg-cta-link > svg.sg-svg').forEach(icon => {
        icon.setAttribute('viewBox', '0 0 24 24');
        icon.innerHTML = '<path d="M5 12h14"></path><path d="m13 6 6 6-6 6"></path>';
      });
    }

    if (serviceMain.querySelector('[data-sg-service-request]')) return;
    const template = document.createElement('template');
    template.innerHTML = __SG_SERVICE_REQUEST_MARKUP__;
    const requestBlock = template.content.firstElementChild;
    if (!requestBlock) return;

    const requestForm = requestBlock.querySelector('form[data-sg-mail-form]');
    const pageUrlField = requestForm?.querySelector('input[name="page_url"]');
    if (pageUrlField) pageUrlField.value = window.location.origin + window.location.pathname;

    let insertionPoint = null;
    if (textRoot) {
      insertionPoint = textRoot.querySelector('.sg-lead') ||
        textRoot.querySelector('.sg-service-page-intro') ||
        textRoot.firstElementChild;
    } else {
      insertionPoint = serviceMain.querySelector('.sg-service-page-intro') ||
        serviceMain.firstElementChild;
    }
    if (insertionPoint?.parentNode) {
      insertionPoint.parentNode.insertBefore(requestBlock, insertionPoint.nextSibling);
    } else {
      serviceMain.prepend(requestBlock);
    }
  };

  sgInitServicePageEnhancements();
'''
js_insert = js_insert.replace("__SG_SERVICE_REQUEST_MARKUP__", json.dumps(markup, ensure_ascii=False))
needle = "  const form = document.getElementById('sg-callback-form');\n"
if js.count(needle) != 1:
    raise SystemExit("JavaScript insertion marker count changed after source validation.")
updated_js = js.replace(needle, needle + js_insert + "\n", 1)

css_add = r"""
/* SG_SERVICE_REQUEST_UI_CSS_20261206 */
/* Ensure the lead panels use the full width of their service content column. */
.sg-service-main .sg-text-service > .sg-lead,
.sg-service-main .sg-lead {
  width: 100% !important;
  max-width: none !important;
  box-sizing: border-box;
}

/* Inline SVG FAQ plus/minus control. The previous CSS text glyph is disabled. */
.sg-service-main .sg-text-service .sg-faq details > summary::after {
  content: none !important;
  display: none !important;
}
.sg-service-main .sg-text-service .sg-faq details > summary {
  display: flex !important;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.sg-service-main .sg-text-service .sg-faq .sg-faq-summary__label {
  display: block;
  flex: 1 1 auto;
  min-width: 0;
}
.sg-service-main .sg-text-service .sg-faq .sg-faq-toggle {
  display: block;
  flex: 0 0 28px;
  width: 28px;
  height: 28px;
  padding: 3px;
  border: 1px solid #d8e6d9;
  border-radius: 50%;
  background: #f8fbf7;
  color: #387b43;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
  pointer-events: none;
  transition: background .2s ease, border-color .2s ease;
}
.sg-service-main .sg-text-service .sg-faq details[open] > summary .sg-faq-toggle {
  border-color: #b7d4b8;
  background: #edf6ec;
}
.sg-service-main .sg-text-service .sg-faq details[open] > summary .sg-faq-toggle__vertical {
  opacity: 0;
  transform: scaleY(0);
  transform-origin: center;
  transition: opacity .16s ease, transform .16s ease;
}

/* Reusable two-column request panel shared by service pages. */
.sg-service-request {
  display: grid;
  grid-template-columns: minmax(0, .94fr) minmax(0, 1.06fr);
  width: 100%;
  min-width: 0;
  margin: 30px 0 36px;
  overflow: hidden;
  border: 1px solid #dce7dc;
  border-radius: 22px;
  background: #fff;
  box-shadow: 0 12px 32px rgba(27, 56, 38, .09);
  color: #1d3528;
}
.sg-service-request__visual {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
  min-height: 470px;
  padding: clamp(24px, 3vw, 38px);
  overflow: hidden;
  color: #fff;
  background-color: #173c30;
  background-image:
    linear-gradient(180deg, rgba(10, 31, 24, .24) 0%, rgba(10, 31, 24, .85) 100%),
    url('/assets/callback-city-landscape.webp');
  background-size: cover;
  background-position: center center;
}
.sg-service-request__visual-kicker,
.sg-service-request__eyebrow {
  display: inline-flex;
  align-items: center;
  color: #6d923e;
  font-size: 10px;
  font-weight: 900;
  letter-spacing: .13em;
  line-height: 1.5;
  text-transform: uppercase;
}
.sg-service-request__visual-kicker {
  color: #e2efc9;
}
.sg-service-request__visual-copy h2 {
  margin: 0 0 12px;
  color: #fff;
  font-size: clamp(25px, 2.5vw, 34px);
  font-weight: 850;
  line-height: 1.12;
  letter-spacing: -.025em;
}
.sg-service-request__visual-copy p {
  max-width: 430px;
  margin: 0;
  color: rgba(255,255,255,.9);
  font-size: 14px;
  line-height: 1.65;
}
.sg-service-request__benefits {
  display: grid;
  gap: 10px;
  margin: 22px 0 0;
  padding: 0;
  list-style: none;
}
.sg-service-request__benefits li {
  display: flex;
  align-items: center;
  gap: 10px;
  color: rgba(255,255,255,.96);
  font-size: 12px;
  font-weight: 700;
  line-height: 1.45;
}
.sg-service-request__benefits svg {
  display: block;
  flex: 0 0 20px;
  width: 20px;
  height: 20px;
  padding: 3px;
  border: 1px solid rgba(226,239,201,.65);
  border-radius: 50%;
  fill: none;
  stroke: #e2efc9;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.sg-service-request__content {
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-width: 0;
  padding: clamp(24px, 3vw, 40px);
}
.sg-service-request__content h2 {
  margin: 8px 0 9px;
  color: #1a3326;
  font-size: clamp(24px, 2.25vw, 31px);
  font-weight: 850;
  line-height: 1.14;
  letter-spacing: -.025em;
}
.sg-service-request__description {
  margin: 0;
  color: #637368;
  font-size: 13px;
  line-height: 1.6;
}
.sg-service-request__form {
  display: grid;
  gap: 12px;
  margin-top: 20px;
}
.sg-service-request__form .sg-service-request__field {
  display: grid;
  gap: 7px;
  margin: 0;
  color: #31523a;
  font-size: 12px;
  font-weight: 850;
}
.sg-service-request__form input[type="text"],
.sg-service-request__form input[type="tel"] {
  width: 100%;
  min-height: 48px;
  padding: 0 14px;
  border: 1px solid #dce8d5;
  border-radius: 11px;
  outline: none;
  background: #fff;
  color: #193a25;
  font: inherit;
  font-size: 14px;
  box-sizing: border-box;
}
.sg-service-request__form input[type="text"]:focus,
.sg-service-request__form input[type="tel"]:focus {
  border-color: #79ae3c;
  box-shadow: 0 0 0 3px rgba(121,174,60,.13);
}
.sg-service-request__form .sg-service-request__consent {
  display: flex !important;
  align-items: flex-start;
  gap: 9px !important;
  margin: 2px 0 0;
  color: #718073 !important;
  font-size: 10px !important;
  font-weight: 600 !important;
  line-height: 1.55;
}
.sg-service-request__consent input {
  flex: 0 0 16px;
  width: 16px;
  height: 16px;
  margin: 1px 0 0;
  accent-color: #5b941f;
}
.sg-service-request__consent a {
  color: #4e8522;
  text-decoration: underline;
  text-underline-offset: 2px;
}
.sg-service-request__submit {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 50px;
  width: 100%;
  margin-top: 1px;
  padding: 0 20px;
  border: 0;
  border-radius: 999px;
  background: linear-gradient(110deg, #d9f53c, #c5e82a);
  color: #193019;
  font: inherit;
  font-size: 13px;
  font-weight: 900;
  cursor: pointer;
  box-shadow: 0 9px 22px rgba(174,209,38,.2);
  transition: transform .18s ease, box-shadow .18s ease, opacity .18s ease;
}
.sg-service-request__submit:hover {
  transform: translateY(-1px);
  box-shadow: 0 12px 25px rgba(174,209,38,.28);
}
.sg-service-request__submit:disabled {
  opacity: .62;
  cursor: wait;
  transform: none;
}
.sg-service-request__submit svg {
  display: block;
  width: 18px;
  height: 18px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.sg-service-request__status {
  margin: 0;
  padding: 11px 13px;
  border: 1px solid #e5e9d8;
  border-radius: 11px;
  background: #f7faef;
  color: #536b50;
  font-size: 12px;
  line-height: 1.5;
}
.sg-service-request__status[data-state="success"] {
  border-color: #b9dca0;
  background: #eff8e9;
  color: #285f2a;
}
.sg-service-request__status[data-state="error"] {
  border-color: #edc1b9;
  background: #fff3f0;
  color: #a13b2e;
}
.sg-service-request__privacy-note {
  margin: 10px 0 0;
  color: #89958a;
  font-size: 10px;
  line-height: 1.5;
}
@media (max-width: 900px) {
  .sg-service-request {
    grid-template-columns: minmax(0, 1fr);
  }
  .sg-service-request__visual {
    min-height: 310px;
  }
  .sg-service-request__content {
    padding: 27px clamp(22px, 5vw, 36px) 30px;
  }
}
@media (max-width: 520px) {
  .sg-service-request {
    margin: 24px 0 30px;
    border-radius: 17px;
  }
  .sg-service-request__visual {
    min-height: 270px;
    padding: 22px;
  }
  .sg-service-request__visual-copy h2 {
    font-size: 25px;
  }
  .sg-service-request__content {
    padding: 23px 20px 25px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .sg-service-request__submit,
  .sg-service-request__form input,
  .sg-service-request__form button,
  .sg-service-main .sg-text-service .sg-faq .sg-faq-toggle {
    transition: none !important;
  }
}
"""
updated_css = css.rstrip() + "\n\n" + css_add.strip() + "\n"

new_header, hcount = re.subn(
    r"/css/service-pages\.css\?v=20261206-1",
    "/css/service-pages.css?v=20261206-2",
    header,
    count=1
)
if hcount != 1:
    raise SystemExit("Could not bump service-pages.css cache version.")

new_footer, fcount = re.subn(
    r"(/js/contact-ui\.js\?v=)[A-Za-z0-9._-]+",
    r"\g<1>20261206-service-cta1",
    footer,
    count=1
)
if fcount != 1:
    raise SystemExit("Could not bump contact-ui.js cache version in site-footer.php.")

updated = {
    "site-header.php": new_header.encode("utf-8"),
    "site-footer.php": new_footer.encode("utf-8"),
    "css/service-pages.css": updated_css.encode("utf-8"),
    "js/contact-ui.js": updated_js.encode("utf-8"),
}
changed = []
try:
    for path in FILES:
        result = api.write_bytes(path, updated[path], create_parents=True)
        readback = api.read_bytes(path)
        if readback != updated[path]:
            raise RuntimeError(f"Read-after-write verification failed: {path}")
        changed.append({
            "path": path,
            "bytes_before": len(originals[path]),
            "bytes_after": len(readback),
            "sha256_before": digest(originals[path]),
            "sha256_after": digest(readback),
            "write_result": result
        })
except Exception:
    for path in reversed(changed):
        api.write_bytes(path["path"], originals[path["path"]], create_parents=True)
    raise

# Functional and responsive browser QA. Real lead submissions are never sent.
urls = [
    ("driveways_group", "https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/?sg-request-qa=20261206"),
    ("gravel_service", "https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-shchebnya/?sg-request-qa=20261206"),
    ("topographic_service", "https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/?sg-request-qa=20261206"),
]
qa = {"pages": {}, "browser_errors": [], "real_form_submissions": 0}
artifact_dir = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifact_dir.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    for slug, url in urls:
        qa["pages"][slug] = {}
        for viewport_name, width, height, mobile in [
            ("desktop", 1440, 1050, False),
            ("mobile", 390, 844, True)
        ]:
            page = browser.new_page(
                viewport={"width": width, "height": height},
                is_mobile=mobile,
                has_touch=mobile
            )
            page.on("pageerror", lambda error: qa["browser_errors"].append(str(error)[:240]))
            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1000)
            item = {"http": response.status if response else None, "title": page.title()}
            if response and response.status == 200:
                item["service_main_count"] = page.locator(".sg-service-main").count()
                item["request_block_count"] = page.locator(".sg-service-main [data-sg-service-request]").count()
                item["request_block"] = page.locator(".sg-service-request").evaluate_all("""els => els.map(el => {
                  const r=el.getBoundingClientRect(), p=el.parentElement.getBoundingClientRect();
                  const v=el.querySelector('.sg-service-request__visual');
                  const c=el.querySelector('.sg-service-request__content');
                  return {width:+r.width.toFixed(1),parentWidth:+p.width.toFixed(1),
                    columns:getComputedStyle(el).gridTemplateColumns,
                    visualWidth:+v.getBoundingClientRect().width.toFixed(1),
                    contentWidth:+c.getBoundingClientRect().width.toFixed(1),
                    background:getComputedStyle(v).backgroundImage};
                })""")
                item["form"] = page.locator("#sg-service-request-form").evaluate_all("""els => els.map(f => ({
                  action:f.getAttribute('action'),method:f.method,mailHandler:f.hasAttribute('data-sg-mail-form'),
                  pageUrl:f.querySelector('input[name="page_url"]')?.value,
                  nameRequired:!!f.querySelector('input[name="name"]')?.required,
                  phoneRequired:!!f.querySelector('input[name="phone"]')?.required,
                  consentRequired:!!f.querySelector('input[name="personal_data_consent"]')?.required,
                  consentValue:f.querySelector('input[name="personal_data_consent"]')?.value,
                  honeypot:!!f.querySelector('input[name="website"]'),
                  fields:Array.from(f.querySelectorAll('input')).map(x=>x.name)
                }))""")
                item["lead_width"] = page.locator(".sg-service-main .sg-lead").evaluate_all("""els => els.map(el => {
                  const r=el.getBoundingClientRect(), p=el.parentElement.getBoundingClientRect();
                  return {width:+r.width.toFixed(1),parentWidth:+p.width.toFixed(1),maxWidth:getComputedStyle(el).maxWidth};
                })""")
                item["faq"] = page.locator(".sg-text-service .sg-faq details").evaluate_all("""els => ({
                  details:els.length,
                  inlineSvg:els.filter(d=>d.querySelector('summary [data-sg-faq-toggle]')).length,
                  pseudoAfter:Array.from(els).slice(0,3).map(d=>getComputedStyle(d.querySelector('summary'),'::after').content)
                })""")
                item["control_details_icon"] = page.locator(".sg-text-service .sg-feature").evaluate_all("""els => {
                  const card=els.find(e=>e.querySelector('h3')?.textContent.trim()==='Контроль деталей');
                  const svg=card?.querySelector('.sg-icon-wrap > svg');
                  return {found:!!card,svg:svg?.outerHTML||null};
                }""")
                item["cta_link_icons"] = page.locator(".sg-text-service .sg-cta-link > svg").evaluate_all("els=>els.map(e=>e.innerHTML)")
                if mobile:
                    item["horizontal_overflow"] = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
                shot = artifact_dir / f"{slug}-{viewport_name}.png"
                page.screenshot(path=str(shot), full_page=False)
                item["screenshot"] = shot.name

                if slug == "driveways_group" and viewport_name == "desktop":
                    # Intercept the request locally; prove the new form is wired to the existing JS handler
                    # without sending a real visitor's lead to the server.
                    intercepted = {"count": 0}
                    def fake_handler(route):
                        intercepted["count"] += 1
                        route.fulfill(
                            status=422,
                            content_type="application/json",
                            body=json.dumps({"success": False, "message": "QA: тестовая отправка перехвачена браузером."}, ensure_ascii=False)
                        )
                    page.route("**/form-handler.php", fake_handler)
                    page.locator("#sg-service-request-form input[name='name']").fill("Тест проверки формы")
                    page.locator("#sg-service-request-form input[name='phone']").fill("+7 (999) 555-00-11")
                    page.locator("#sg-service-request-form input[name='personal_data_consent']").check()
                    page.locator("#sg-service-request-form button[type='submit']").click()
                    page.wait_for_timeout(450)
                    item["form_handler_test"] = {
                        "intercepted_requests": intercepted["count"],
                        "custom_status_visible": page.locator("#sg-service-request-form [data-sg-form-status]").is_visible(),
                        "status_state": page.locator("#sg-service-request-form [data-sg-form-status]").get_attribute("data-state"),
                        "status_text": page.locator("#sg-service-request-form [data-sg-status-message]").inner_text()
                    }
                    page.unroute("**/form-handler.php", fake_handler)
            qa["pages"][slug][viewport_name] = item
            page.close()
    browser.close()

# Hard acceptance checks
failures = []
for slug, variants in qa["pages"].items():
    for viewport_name, item in variants.items():
        if item.get("http") != 200: failures.append(f"{slug}/{viewport_name}: HTTP {item.get('http')}")
        if item.get("request_block_count") != 1: failures.append(f"{slug}/{viewport_name}: request block count != 1")
        if not item.get("form") or not item["form"][0].get("mailHandler"): failures.append(f"{slug}/{viewport_name}: new form is not registered for mail handler")
        if not item["form"][0].get("consentRequired"): failures.append(f"{slug}/{viewport_name}: consent checkbox not required")
        if not item.get("faq") or item["faq"]["inlineSvg"] != item["faq"]["details"]: failures.append(f"{slug}/{viewport_name}: FAQ SVG toggles missing")
        if viewport_name == "mobile" and item.get("horizontal_overflow") is not False: failures.append(f"{slug}/mobile: horizontal overflow")
        for lead in item.get("lead_width", []):
            if abs(lead["width"] - lead["parentWidth"]) > 2.0: failures.append(f"{slug}/{viewport_name}: lead is not full width")
if qa["browser_errors"]: failures.append("browser JavaScript errors were reported")
form_test = qa["pages"].get("driveways_group", {}).get("desktop", {}).get("form_handler_test", {})
if form_test.get("intercepted_requests") != 1 or form_test.get("custom_status_visible") is not True or form_test.get("status_state") != "error":
    failures.append("new request form did not exercise the existing contact-ui.js AJAX handler as expected")

report = {
    "status": "success" if not failures else "failed",
    "site": "https://stroy-garant1.ru/",
    "updated_files": changed,
    "backups": backup_paths,
    "features": {
        "faq_plus_svg": True,
        "lead_full_parent_width": True,
        "control_details_check_circle_svg": True,
        "cta_link_arrow_svg": True,
        "shared_service_request_block": True,
        "existing_background_image": "/assets/callback-city-landscape.webp",
        "existing_form_handler": "/form-handler.php",
        "required_personal_data_consent": True,
        "honeypot_preserved": True,
        "real_form_submissions_sent": 0
    },
    "browser_qa": qa,
    "failures": failures
}
(artifact_dir / "service-ui-deployment-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8"
)
print(json.dumps(report, ensure_ascii=False, indent=2))
if failures:
    raise SystemExit("Service UI deployment QA failed: " + "; ".join(failures))
