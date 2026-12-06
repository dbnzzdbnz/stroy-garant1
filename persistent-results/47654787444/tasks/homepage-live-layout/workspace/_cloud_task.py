from __future__ import annotations
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

report = {}
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width":1440,"height":960}, device_scale_factor=1)
    page.goto("https://stroy-garant1.ru/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(600)
    report["desktop"] = page.evaluate("""() => {
      const nav = document.querySelector('.nav-services');
      if (nav && 'open' in nav) nav.open = true;
      const menu = document.querySelector('.mega-menu');
      const rect = menu ? menu.getBoundingClientRect() : null;
      const links = menu ? [...menu.querySelectorAll('a')].map(a => {
        const r=a.getBoundingClientRect(), c=getComputedStyle(a);
        return {text:a.textContent.trim().replace(/\\\\s+/g,' '),href:a.getAttribute('href'),width:r.width,height:r.height,scrollWidth:a.scrollWidth,clientWidth:a.clientWidth,whiteSpace:c.whiteSpace,overflowWrap:c.overflowWrap};
      }) : [];
      const cards = [...document.querySelectorAll('.service-card')].map(card => ({
        title:card.querySelector('h3')?.textContent.trim(),
        href:card.querySelector('a')?.getAttribute('href'),
        cta:card.querySelector('a')?.textContent.trim()
      }));
      return {
        menuFound:!!menu, rect:rect?{x:rect.x,y:rect.y,width:rect.width,height:rect.height}:null,
        scrollHeight:menu?.scrollHeight, clientHeight:menu?.clientHeight,
        scrollWidth:menu?.scrollWidth, clientWidth:menu?.clientWidth,
        grid:menu?getComputedStyle(menu.querySelector('.mega-menu__grid')).gridTemplateColumns:null,
        links:links, cards
      };
    }""")
    page.set_viewport_size({"width":390,"height":844})
    page.wait_for_timeout(200)
    report["mobile"] = page.evaluate("""() => {
      const menu = document.querySelector('.mega-menu');
      const cards = [...document.querySelectorAll('.service-card')].map(card => {
        const a=card.querySelector('a'); const r=a?.getBoundingClientRect();
        return {title:card.querySelector('h3')?.textContent.trim(),href:a?.getAttribute('href'),buttonWidth:r?.width,buttonHeight:r?.height};
      });
      return {menuWidth:menu?.getBoundingClientRect().width,menuHeight:menu?.getBoundingClientRect().height,
        menuScrollHeight:menu?.scrollHeight,menuClientHeight:menu?.clientHeight,
        grid:menu?getComputedStyle(menu.querySelector('.mega-menu__grid')).gridTemplateColumns:null,
        cards};
    }""")
    browser.close()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out/"homepage-live-layout.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("LIVE_LAYOUT_CHECK_COMPLETE", report["desktop"].get("menuFound"), len(report["desktop"].get("links",[])))
