from pathlib import Path
import os, sys, re, json, hashlib, subprocess, shutil
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("site-page-router.php")
before_sha=hashlib.sha256(raw).hexdigest()
expected="dc1fdba7b0f8298a1c9ef0457225d93df58c4bd054594800c39a6a292f9bfceb"
if before_sha != expected:
    raise RuntimeError("The live router changed since the audit; refusing to prepare a patch against an unreviewed version.")
text=raw.decode("utf-8-sig")
target="if (($service['slug'] ?? '') === 'myagkaya-otmostka-vokrug-doma') {"
start=text.find(target)
if start < 0: raise RuntimeError("Target service branch not found.")
next_match=re.search(r"\r?\n\s{4}if \(\(\$service\['slug'\] \?\? ''\) ===",text[start+len(target):])
if not next_match: raise RuntimeError("Could not isolate target branch.")
end=start+len(target)+next_match.start()
block=text[start:end]

def replace_once(old,new,label):
    global block
    n=block.count(old)
    if n!=1: raise RuntimeError(f"{label}: expected exactly one occurrence; got {n}.")
    block=block.replace(old,new,1)

replace_once("$pageBodyHtml = <<<'SGHTML'","$main = <<<'SGHTML'","page body assignment")
replace_once(
 '$pageTitle = "Мягкая отмостка вокруг дома — устройство водоотводящего покрытия";',
 '$pageTitle = "Мягкая отмостка вокруг дома — устройство и монтаж | Строй Гарант";',
 "Title"
)
replace_once(
 '$pageDescription = "Мягкая отмостка вокруг дома: подготовка основания, гидроизоляционный слой, дренирующая засыпка, геотекстиль, уклоны и отвод воды."; ',
 '$pageDescription = "Устройство мягкой отмостки вокруг дома: варианты с водоотводящей мембраной, гравийной засыпкой или газонным покрытием. Конструкцию подбирают по грунту, рельефу и точке отвода воды."; ',
 "Description"
) if '$pageDescription = "Мягкая отмостка вокруг дома: подготовка основания, гидроизоляционный слой, дренирующая засыпка, геотекстиль, уклоны и отвод воды."; ' in block else None

# If line-end whitespace differs, use a newline-agnostic targeted expression.
if "Устройство мягкой отмостки вокруг дома:" not in block:
    p=r'\$pageDescription = "Мягкая отмостка вокруг дома: подготовка основания, гидроизоляционный слой, дренирующая засыпка, геотекстиль, уклоны и отвод воды\.";'
    block,n=re.subn(p,'$pageDescription = "Устройство мягкой отмостки вокруг дома: варианты с водоотводящей мембраной, гравийной засыпкой или газонным покрытием. Конструкцию подбирают по грунту, рельефу и точке отвода воды."; ',block,count=1)
    if n!=1: raise RuntimeError("Description targeted replacement failed.")
replace_once(
 '$pageHeroTitle = "Мягкая отмостка вокруг дома";',
 '$pageHeroTitle = "Мягкая отмостка вокруг дома";\n        $pageHeroEyebrow = \'ОТМОСТКА И ВОДООТВЕДЕНИЕ\';\n        $pageHeroIntro = \'Мягкая отмостка с продуманным водоотводящим слоем и финишем из гравия или газона. Конструкцию выбирают по грунту, рельефу и условиям вокруг дома.\';\n        $pageHeroImage = \'/assets/soft-blind-area-gravel-finish.webp\';\n        $pageSocialImage = \'/assets/soft-blind-area-gravel-finish.webp\';',
 "hero"
)

gallery="""</p>
<div class="service-gallery">
<figure><img src="/assets/soft-blind-area-gravel-finish.webp" alt="Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома" width="512" height="512" loading="eager"><figcaption>Финишное покрытие из гравия</figcaption></figure>
<figure><img src="/assets/soft-blind-area-membrane-installation.webp" alt="Монтаж водоотводящей мембраны на подготовленное основание вокруг дома" width="512" height="512" loading="lazy"><figcaption>Устройство водоотводящего слоя</figcaption></figure>
<figure><img src="/assets/soft-blind-area-layer-cutaway.webp" alt="Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой" width="512" height="512" loading="lazy"><figcaption>Схема слоёв конструкции</figcaption></figure>
<figure><img src="/assets/soft-blind-area-lawn-finish.webp" alt="Скрытая мягкая отмостка с газонным покрытием вокруг дома" width="512" height="512" loading="lazy"><figcaption>Вариант с газонным покрытием</figcaption></figure>
</div>
<h2>Принцип работы конструкции</h2>"""
block,n=re.subn(r'</p>\s*<h2>Принцип работы конструкции</h2>',lambda m:gallery,block,count=1,flags=re.S)
if n!=1: raise RuntimeError("Intro/gallery insertion point not found exactly once.")

variants="""<h2>Варианты мягкой отмостки</h2>
<p><strong>Декоративная засыпка.</strong> Гравий или щебень оформляет полосу вдоль фасада и связывает её с дорожками и озеленением. Сама по себе такая засыпка не заменяет водоотводящий слой и не должна считаться самостоятельной защитой фундамента от воды.</p>
<p><strong>Конструкция с водоотводящей мембраной.</strong> Вода проходит через верхнюю засыпку и предусмотренные фильтрующие слои, затем направляется по мембране к проектной точке сброса. Важны непрерывность полотна, защита от повреждения, примыкание к цоколю и возможность обслуживания водоприёмника.</p>
<p><strong>Скрытая конструкция под газоном.</strong> Сверху устраивают плодородный слой и газон, а водоотводящие элементы остаются под ним. При выборе такого решения учитывают толщину грунта, полив, уход за травой и сохранение уклонов подземного слоя.</p>
<p>Выбор между вариантами зависит от грунта, рельефа, водостоков, нагрузок и места, куда можно безопасно отвести воду. Если по периметру планируется движение автомобиля или тяжёлой техники, может потребоваться отдельное покрытие с рассчитанным основанием.</p>"""
block,n=re.subn(r'<h2>Где применима мягкая отмостка</h2>\s*<p>.*?</p>',lambda m:variants,block,count=1,flags=re.S)
if n!=1: raise RuntimeError("Applicability section could not be located for targeted replacement.")

cost="""<h2>От чего зависит стоимость</h2>
<p>На расчёт влияют длина и ширина полосы, состояние грунта и старого покрытия, объём подготовки основания, выбранная мембрана и финишный материал, узлы примыкания, организация отвода воды, доступ техники и необходимость выемки или перемещения грунта. Точный состав работ и материалов определяют после изучения участка; универсальные толщины слоёв и цену без исходных данных указывать некорректно.</p>
"""
block,n=re.subn(r'(?=<h2>Что предоставить для расчёта</h2>)',lambda m:cost,block,count=1)
if n!=1: raise RuntimeError("Could not add the cost factors section.")

links="""<h2>Связанные работы</h2>
<ul>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/">Все варианты отмостки вокруг дома</a></li>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/shcheben-i-graviy/">Отмостка из щебня и гравия</a></li>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/betonnaya-otmostka/">Бетонная отмостка</a></li>
<li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/">Отмостка из тротуарной плитки</a></li>
<li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/ustroystvo-drenazha/">Устройство дренажа</a></li>
</ul>"""
block,n=re.subn(r'<h2>Связанные работы</h2>\s*<ul>.*?</ul>',lambda m:links,block,count=1,flags=re.S)
if n!=1: raise RuntimeError("Related links section could not be updated.")
cta="""<h2>Запросить расчёт</h2>
<p>Для предварительной оценки укажите размеры периметра, тип грунта (если известен), желаемое покрытие и места, где после дождя задерживается вода. Приложите план участка и фотографии цоколя, существующей отмостки и водостоков.</p>
<p><a href="/kontakty/">Свяжитесь со «Строй Гарант»</a>, чтобы обсудить условия участка и следующий шаг.</p>"""
block,n=re.subn(r'<h2>Запросить расчёт</h2>\s*<p>.*?</p>',lambda m:cta,block,count=1,flags=re.S)
if n!=1: raise RuntimeError("CTA section could not be updated.")

candidate=text[:start]+block+text[end:]
for token in [
 '$main = <<\'SGHTML\'',
 '$pageHeroEyebrow = \'ОТМОСТКА И ВОДООТВЕДЕНИЕ\';',
 'Устройство мягкой отмостки вокруг дома:',
 '<h2>Варианты мягкой отмостки</h2>',
 '<h2>От чего зависит стоимость</h2>',
 'soft-blind-area-layer-cutaway.webp'
]:
    if token not in candidate: raise RuntimeError("Candidate verification failed: "+token)

class H:
    def __init__(self):
        from html.parser import HTMLParser
        class Parser(HTMLParser):
            def __init__(self,outer):
                super().__init__(convert_charrefs=True); self.o=outer; self.anchor_depth=0
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=="h2": self.o.h2+=1
                if tag=="details": self.o.faq+=1
                if tag=="a": self.anchor_depth+=1
                if tag=="img":
                    self.o.imgs.append(a)
                    if self.anchor_depth: self.o.linked_image=True
            def handle_endtag(self,tag):
                if tag=="a" and self.anchor_depth: self.anchor_depth-=1
        self.h2=0; self.faq=0; self.imgs=[]; self.linked_image=False
        self.parser=Parser(self)
    def feed(self,s): self.parser.feed(s)
body_start=block.find("$main = <<<'SGHTML'")
body_start=block.find("\n",body_start)+1
body_end=block.find("\nSGHTML;",body_start)
if body_end<0: raise RuntimeError("Heredoc terminator not found.")
body=block[body_start:body_end]
stats=H();stats.feed(body)
if len(stats.imgs)!=4: raise RuntimeError("Expected 4 images, found "+str(len(stats.imgs)))
if stats.linked_image: raise RuntimeError("One of the images is linked and might open a large image.")
if any(x.get("width")!="512" or x.get("height")!="512" for x in stats.imgs):
    raise RuntimeError("Image dimensions are missing or inconsistent.")

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
php_path=out/"site-page-router-candidate.php"; php_path.write_bytes(candidate.encode("utf-8"))
import difflib
diff="".join(difflib.unified_diff(text.splitlines(True),candidate.splitlines(True),
    fromfile="site-page-router.php (live read-only source)",tofile="site-page-router.php (candidate)"))
(out/"soft-blind-area-router.patch.txt").write_text(diff,encoding="utf-8")

php_cli=shutil.which("php")
php_lint={"available":bool(php_cli),"status":"not_run"}
if php_cli:
    p=subprocess.run([php_cli,"-l",str(php_path)],capture_output=True,text=True,timeout=60)
    php_lint={"available":True,"status":"success" if p.returncode==0 else "failed",
              "stdout":p.stdout[:2000],"stderr":p.stderr[:2000]}
    if p.returncode: raise RuntimeError("PHP syntax validation failed on candidate.")

report={
 "status":"success","mode":"prepared_candidate_only","production_written":False,
 "target_file":"site-page-router.php","live_sha256":before_sha,
 "candidate_sha256":hashlib.sha256(candidate.encode("utf-8")).hexdigest(),
 "candidate_size_bytes":len(candidate.encode("utf-8")),
 "diff_size_bytes":len(diff.encode("utf-8")),
 "changes":[
  "Route existing soft-blind-area page body through $main, the variable consumed by the service wrapper, instead of the overwritten $pageBodyHtml.",
  "Set page-specific hero eyebrow, introductory copy, hero/social image, title and meta description.",
  "Insert four static square images in the existing service-gallery component without linking the images.",
  "Explicitly distinguish decorative gravel, membrane drainage and hidden lawn variants.",
  "Add cost factors without unverified numerical prices.",
  "Add links to parent, gravel, concrete, paving and drainage pages, plus a contacts CTA."
 ],
 "qa":{"h2_count":stats.h2,"faq_count":stats.faq,"image_count":len(stats.imgs),
       "images_static_not_linked":True,"dimensions":[512,512],"robots_changed":False,
       "sitemap_changed":False,"php_lint":php_lint,
       "php_cli_note":None if php_cli else "PHP CLI is not installed on this runner; deploy-side PHP validation is required."},
 "required_assets":[x.get("src") for x in stats.imgs],
 "deployment_requirements":[
  "Use the approved Cloud Agent ЛАНШАФТ stream and sbx.files_v2 to back up the live router, upload all four image assets and replace only the intended site-page-router.php file.",
  "After deployment, verify file SHA-256, HTTP 200 on all four images, rendered title/description/H1/canonical/robots, FAQ, internal links, desktop/mobile layout and CTA.",
  "Do not change robots or sitemap in this candidate; no production writes were made."
 ]
}
(out/"soft-blind-area-router-candidate-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("ROUTER_CANDIDATE_PREPARED=SUCCESS")
print("LIVE_SHA256="+before_sha)
print("CANDIDATE_SHA256="+report["candidate_sha256"])
print("IMAGE_REFERENCES="+str(len(stats.imgs))+" H2="+str(stats.h2)+" FAQ="+str(stats.faq))
print("PHP_LINT="+php_lint["status"])
print("PRODUCTION_WRITTEN=false")
