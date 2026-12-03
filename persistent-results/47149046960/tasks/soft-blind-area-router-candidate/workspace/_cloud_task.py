from pathlib import Path
import os, sys, re, json, hashlib, subprocess, shutil
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
target_path="site-page-router.php"
raw=api.read_bytes(target_path)
before_sha=hashlib.sha256(raw).hexdigest()
expected="dc1fdba7b0f8298a1c9ef0457225d93df58c4bd054594800c39a6a292f9bfceb"
if before_sha != expected:
    raise RuntimeError("The live router changed since the read-only audit; refusing to prepare a patch against an unreviewed version.")
text=raw.decode("utf-8-sig")
target="if (($service['slug'] ?? '') === 'myagkaya-otmostka-vokrug-doma') {"
start=text.find(target)
if start < 0:
    raise RuntimeError("Target service branch not found.")
next_match=re.search(r"\r?\n\s{4}if \(\(\$service\['slug'\] \?\? ''\) ===",text[start+len(target):])
if not next_match:
    raise RuntimeError("Could not isolate the target service branch safely.")
end=start+len(target)+next_match.start()
block=text[start:end]

# Confirm the exact original form of the known body assignment, then route the
# already-authored page body into the variable consumed by the service wrapper.
old_assignment="$pageBodyHtml = <<<'SGHTML'"
if block.count(old_assignment)!=1:
    raise RuntimeError("Expected exactly one page-body heredoc assignment in the target service branch.")
block=block.replace(old_assignment,"$main = <<<'SGHTML'",1)

old_meta='$pageTitle = "Мягкая отмостка вокруг дома — устройство водоотводящего покрытия";'
new_meta='$pageTitle = "Мягкая отмостка вокруг дома — устройство и монтаж | Строй Гарант";'
if block.count(old_meta)!=1: raise RuntimeError("Target page Title differs from audited version.")
block=block.replace(old_meta,new_meta,1)

old_description='$pageDescription = "Мягкая отмостка вокруг дома: подготовка основания, гидроизоляционный слой, дренирующая засыпка, геотекстиль, уклоны и отвод воды.";'
new_description='$pageDescription = "Устройство мягкой отмостки вокруг дома: варианты с водоотводящей мембраной, гравийной засыпкой или газонным покрытием. Конструкцию подбирают по грунту, рельефу и точке отвода воды.";'
if block.count(old_description)!=1: raise RuntimeError("Target page Description differs from audited version.")
block=block.replace(old_description,new_description,1)

hero_old='$pageHeroTitle = "Мягкая отмостка вокруг дома";'
hero_new=hero_old+"""
        $pageHeroEyebrow = 'ОТМОСТКА И ВОДООТВЕДЕНИЕ';
        $pageHeroIntro = 'Мягкая отмостка с продуманным водоотводящим слоем и финишем из гравия или газона. Конструкцию выбирают по грунту, рельефу и условиям вокруг дома.';
        $pageHeroImage = '/assets/soft-blind-area-gravel-finish.webp';
        $pageSocialImage = '/assets/soft-blind-area-gravel-finish.webp';"""
if block.count(hero_old)!=1: raise RuntimeError("Target page hero title differs from audited version.")
block=block.replace(hero_old,hero_new,1)

# Insert four independent static photographs, not linked to originals and with
# intrinsic dimensions; no lightbox, zoom, hover or carousel behaviour.
intro_end="</p>\r\n<h2>Принцип работы конструкции</h2>"
gallery="""</p>
<div class="service-gallery">
<figure><img src="/assets/soft-blind-area-gravel-finish.webp" alt="Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома" width="512" height="512" loading="eager"><figcaption>Финишное покрытие из гравия</figcaption></figure>
<figure><img src="/assets/soft-blind-area-membrane-installation.webp" alt="Монтаж водоотводящей мембраны на подготовленное основание вокруг дома" width="512" height="512" loading="lazy"><figcaption>Устройство водоотводящего слоя</figcaption></figure>
<figure><img src="/assets/soft-blind-area-layer-cutaway.webp" alt="Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой" width="512" height="512" loading="lazy"><figcaption>Схема слоёв конструкции</figcaption></figure>
<figure><img src="/assets/soft-blind-area-lawn-finish.webp" alt="Скрытая мягкая отмостка с газонным покрытием вокруг дома" width="512" height="512" loading="lazy"><figcaption>Вариант с газонным покрытием</figcaption></figure>
</div>
<h2>Принцип работы конструкции</h2>"""
if block.count(intro_end)!=1: raise RuntimeError("Could not find the audited intro-section insertion point.")
block=block.replace(intro_end,gallery,1)

old_app="""<h2>Где применима мягкая отмостка</h2>
<p>Такое решение подходит не для всех условий. Нужно учитывать осадки, тип грунта, нагрузку от прохода и обслуживания, близость корней растений, снеговую уборку и риск размыва. Если по периметру регулярно ездит техника или требуется жёсткая эксплуатационная дорожка, может потребоваться другой тип покрытия или отдельная усиленная полоса.</p>"""
new_app="""<h2>Варианты мягкой отмостки</h2>
<p><strong>Декоративная засыпка.</strong> Гравий или щебень оформляет полосу вдоль фасада и связывает её с дорожками и озеленением. Сама по себе такая засыпка не заменяет водоотводящий слой и не должна считаться самостоятельной защитой фундамента от воды.</p>
<p><strong>Конструкция с водоотводящей мембраной.</strong> Вода проходит через верхнюю засыпку и предусмотренные фильтрующие слои, затем направляется по мембране к проектной точке сброса. Важны непрерывность полотна, защита от повреждения, примыкание к цоколю и возможность обслуживания водоприёмника.</p>
<p><strong>Скрытая конструкция под газоном.</strong> Сверху устраивают плодородный слой и газон, а водоотводящие элементы остаются под ним. При выборе такого решения учитывают толщину грунта, полив, уход за травой и сохранение уклонов подземного слоя.</p>
<p>Выбор между вариантами зависит от грунта, рельефа, водостоков, нагрузок и места, куда можно безопасно отвести воду. Если по периметру планируется движение автомобиля или тяжёлой техники, может потребоваться отдельное покрытие с рассчитанным основанием.</p>"""
if block.count(old_app)!=1: raise RuntimeError("Expected applicability section differs; refusing broad replacement.")
block=block.replace(old_app,new_app,1)

# Add a factual, non-numeric cost section; no unverified pricing or guarantees.
cost_marker='<h2>Что предоставить для расчёта</h2>'
cost_section="""<h2>От чего зависит стоимость</h2>
<p>На расчёт влияют длина и ширина полосы, состояние грунта и старого покрытия, объём подготовки основания, выбранная мембрана и финишный материал, узлы примыкания, организация отвода воды, доступ техники и необходимость выемки или перемещения грунта. Точный состав работ и материалов определяют после изучения участка; универсальные толщины слоёв и цену без исходных данных указывать некорректно.</p>
"""
if block.count(cost_marker)!=1: raise RuntimeError("Could not find the audited estimate section.")
block=block.replace(cost_marker,cost_section+cost_marker,1)

old_links="""<ul><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/shcheben-i-graviy/">Щебень и гравий</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/">Отмостка из тротуарной плитки</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/ustroystvo-drenazha/">Устройство дренажа</a></li></ul>"""
new_links="""<ul>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/">Все варианты отмостки вокруг дома</a></li>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/shcheben-i-graviy/">Отмостка из щебня и гравия</a></li>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/betonnaya-otmostka/">Бетонная отмостка</a></li>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/">Отмостка из тротуарной плитки</a></li>
<li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/ustroystvo-drenazha/">Устройство дренажа</a></li>
</ul>"""
if block.count(old_links)!=1: raise RuntimeError("Expected internal-links section differs.")
block=block.replace(old_links,new_links,1)

old_cta="""<h2>Запросить расчёт</h2><p>Опишите тип грунта, размеры отмостки и желаемый верхний материал. Приложите план участка и фотографии цоколя, водостоков и мест, где задерживается вода.</p>"""
new_cta="""<h2>Запросить расчёт</h2>
<p>Для предварительной оценки укажите размеры периметра, тип грунта (если известен), желаемое покрытие и места, где после дождя задерживается вода. Приложите план участка и фотографии цоколя, существующей отмостки и водостоков.</p>
<p><a href="/kontakty/">Свяжитесь со «Строй Гарант»</a>, чтобы обсудить условия участка и следующий шаг.</p>"""
if block.count(old_cta)!=1: raise RuntimeError("Expected CTA section differs.")
block=block.replace(old_cta,new_cta,1)

candidate=text[:start]+block+text[end:]
# Static invariants: only the target branch is replaced and downstream wrapper
# still consumes $main; no global robot, sitemap or common-template edits.
if candidate.count("$pageTitle = \"Мягкая отмостка вокруг дома — устройство и монтаж | Строй Гарант\"")!=1:
    raise RuntimeError("Candidate Title invariant failed.")
if "$pageBodyHtml = <<<'SGHTML'" in block:
    raise RuntimeError("The body assignment would still be overwritten.")
if "$main = <<<'SGHTML'" not in block:
    raise RuntimeError("The target branch is not routed through the common service wrapper.")
if candidate.count("if (($service['slug'] ?? '') === 'myagkaya-otmostka-vokrug-doma')")!=1:
    raise RuntimeError("Target branch count changed unexpectedly.")
if candidate.count('src="/assets/soft-blind-area-')!=4:
    raise RuntimeError("Expected exactly four image references.")
if "noindex" in block:
    raise RuntimeError("Robots directives were changed unexpectedly.")
if candidate.count("SGHTML;") < text.count("SGHTML;"):
    raise RuntimeError("Heredoc terminator count decreased.")

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
php_path=out/"site-page-router-candidate.php"
php_path.write_bytes(candidate.encode("utf-8"))
diff_path=out/"soft-blind-area-router.patch.txt"
try:
    import difflib
    diff="".join(difflib.unified_diff(text.splitlines(True),candidate.splitlines(True),
        fromfile="site-page-router.php (live read-only source)",tofile="site-page-router.php (candidate)"))
    diff_path.write_text(diff,encoding="utf-8")
except Exception:
    diff_path.write_text("Diff generation unavailable; compare source and candidate hashes.",encoding="utf-8")

php_lint={"available":False,"status":"not_run"}
php_exe=shutil.which("php")
if php_exe:
    p=subprocess.run([php_exe,"-l",str(php_path)],capture_output=True,text=True,timeout=60)
    php_lint={"available":True,"status":"success" if p.returncode==0 else "failed",
              "stdout":p.stdout[:2000],"stderr":p.stderr[:2000]}
    if p.returncode!=0:
        raise RuntimeError("PHP syntax validation failed on the candidate router.")

# Verify structural HTML and image rules without opening the image files.
body_start=block.find("$main = <<<'SGHTML'")
body_start=block.find("\n",body_start)+1
body_end=block.find("\nSGHTML;",body_start)
body=block[body_start:body_end]
from html.parser import HTMLParser
class H(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.h2=0; self.details=0; self.images=[]; self.anchors=0; self.bad_linked_image=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="h2": self.h2+=1
        if tag=="details": self.details+=1
        if tag=="img": self.images.append(a)
        if tag=="a": self.anchors+=1
hp=H(); hp.feed(body)
if len(hp.images)!=4: raise RuntimeError("Expected four images in page body.")
if any("href" in i for i in hp.images): raise RuntimeError("An image must not be wrapped in a link.")
if any(i.get("width")!="512" or i.get("height")!="512" for i in hp.images): raise RuntimeError("Image dimensions are missing or inconsistent.")

report={
 "status":"success","mode":"prepared_candidate_only","production_written":False,
 "target_file":target_path,"live_sha256":before_sha,
 "candidate_sha256":hashlib.sha256(candidate.encode("utf-8")).hexdigest(),
 "candidate_size_bytes":len(candidate.encode("utf-8")),
 "diff_size_bytes":diff_path.stat().st_size,
 "target_branch_changes":[
  "Route existing page content through $main so the downstream service wrapper does not overwrite it.",
  "Set page-specific hero eyebrow, intro, hero image, title and description.",
  "Insert four static square images using existing service-gallery markup; no linked images or zoom behavior.",
  "Differentiate decorative gravel, membrane drainage and hidden lawn construction options.",
  "Add a non-numeric cost factors section and relevant internal links.",
  "Add a safe contacts-page CTA; no invented prices, schedules, guarantees or company experience."
 ],
 "qa":{
  "h2_count":hp.h2,"faq_count":hp.details,"image_count":len(hp.images),
  "images_static_not_linked":True,"image_dimensions":[512,512],
  "robots_changed":False,"sitemap_changed":False,
  "php_lint":php_lint,
  "php_cli_note":None if php_exe else "PHP CLI is not installed on this runner; deploy-side PHP validation is still required."
 },
 "required_assets":[i["src"] for i in hp.images],
 "deployment_requirements":[
  "Use the approved Cloud Agent ЛАНШАФТ stream and sbx.files_v2 to create a backup, upload the four image files, replace site-page-router.php and verify server SHA-256.",
  "Confirm image assets are reachable (HTTP 200) and review rendered HTML, metadata, breadcrumbs, links, desktop/mobile layout and form/CTA.",
  "Do not change robots or sitemap in this candidate; target URL is already present in sitemap and currently index,follow."
 ]
}
(out/"soft-blind-area-router-candidate-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("ROUTER_CANDIDATE_PREPARED=SUCCESS")
print("LIVE_SHA256="+before_sha)
print("CANDIDATE_SHA256="+report["candidate_sha256"])
print("IMAGE_REFERENCES="+str(len(hp.images)))
print("H2="+str(hp.h2)+" FAQ="+str(hp.details))
print("PHP_LINT="+php_lint["status"])
print("PRODUCTION_WRITTEN=false")
