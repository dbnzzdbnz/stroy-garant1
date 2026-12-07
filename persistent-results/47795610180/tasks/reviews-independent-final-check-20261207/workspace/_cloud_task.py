import json, os, re
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright
ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
BASE="https://stroy-garant1.ru/"
report={"started_utc":datetime.now(timezone.utc).isoformat(),"database_accessed":False,"database_modified":False,"site_files_modified":False}
names=["Елена М.","Андрей К.","Ольга С.","Сергей П.","Мария В.","Дмитрий Н.","Наталья Р.","Алексей Т.","Екатерина Л.","Михаил Д."]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="chrome",headless=True)
 page=b.new_page(viewport={"width":1440,"height":1000})
 r=page.goto(BASE,wait_until="domcontentloaded",timeout=30000)
 data=page.locator(".review-card").evaluate_all("""els=>els.map(e=>({name:e.querySelector('.review-card__person strong')?.innerText.trim(),image:e.querySelector('.review-avatar img')?.getAttribute('src'),alt:e.querySelector('.review-avatar img')?.getAttribute('alt')}))""")
 report["homepage"]={"status":r.status if r else None,"review_card_count":len(data),"names":data,"all_expected_names": [x["name"] for x in data]==names}
 r2=page.goto(BASE+"otzyvy/",wait_until="domcontentloaded",timeout=30000)
 dom=page.evaluate("""() => ({
  title:document.title,
  objectRows:document.querySelectorAll('.sg-object-row').length,
  demoReviewNodes:document.querySelectorAll('.sg-demo-review').length,
  reviewContents:document.querySelectorAll('.sg-object-row__content').length,
  eyebrowNodes:document.querySelectorAll('.sg-object-row__eyebrow').length,
  numberedDemoNodes:[...document.querySelectorAll('body *')].filter(e=>e.children.length===0 && /ДЕМОНСТРАЦИОННЫЙ ПРИМЕР\\s*[·№]?\\s*\\d+/i.test(e.textContent||'')).length,
  hasNumberedDemoText:/ДЕМОНСТРАЦИОННЫЙ ПРИМЕР\\s*[·№]?\\s*\\d+/i.test(document.body.innerText),
  hasDisclaimer:/не являются реальными отзывами клиентов/i.test(document.body.innerText)
 })""")
 report["otzyvy"]={"status":r2.status if r2 else None,**dom}
 page.screenshot(path=str(ART/"otzyvy-readonly-final-check.png"),full_page=True)
 b.close()
report["status"]="success" if report["homepage"]["status"]==200 and report["homepage"]["all_expected_names"] and report["otzyvy"]["status"]==200 and not report["otzyvy"]["hasNumberedDemoText"] and report["otzyvy"]["hasDisclaimer"] else "needs_review"
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
(ART/"reviews-independent-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
