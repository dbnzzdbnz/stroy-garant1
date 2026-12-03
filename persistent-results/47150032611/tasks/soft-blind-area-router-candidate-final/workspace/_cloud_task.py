from pathlib import Path
import os,sys,re,json,hashlib,subprocess,shutil
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("site-page-router.php")
live_sha=hashlib.sha256(raw).hexdigest()
expected="dc1fdba7b0f8298a1c9ef0457225d93df58c4bd054594800c39a6a292f9bfceb"
if live_sha!=expected: raise RuntimeError("Live PHP router changed after audit; candidate not created.")
text=raw.decode("utf-8-sig")
key="if (($service['slug'] ?? '') === 'myagkaya-otmostka-vokrug-doma') {"
start=text.find(key)
if start<0: raise RuntimeError("Target route not found.")
m=re.search(r"\r?\n\s{4}if \(\(\$service\['slug'\] \?\? ''\) ===",text[start+len(key):])
if not m: raise RuntimeError("Could not isolate target branch.")
end=start+len(key)+m.start()
block=text[start:end]

def one(old,new,label):
 global block
 c=block.count(old)
 if c!=1: raise RuntimeError(label+" occurrence count="+str(c))
 block=block.replace(old,new,1)

one("$pageBodyHtml = <<<'SGHTML'","$main = <<<'SGHTML'","body variable")
one('$pageTitle = "Мягкая отмостка вокруг дома — устройство водоотводящего покрытия";',
    '$pageTitle = "Мягкая отмостка вокруг дома — устройство и монтаж | Строй Гарант";',"title")
one('$pageDescription = "Мягкая отмостка вокруг дома: подготовка основания, гидроизоляционный слой, дренирующая засыпка, геотекстиль, уклоны и отвод воды."; ',
    '$pageDescription = "Устройство мягкой отмостки вокруг дома: варианты с водоотводящей мембраной, гравийной засыпкой или газонным покрытием. Конструкцию подбирают по грунту, рельефу и точке отвода воды."; ',
    "description") if '$pageDescription = "Мягкая отмостка вокруг дома: подготовка основания, гидроизоляционный слой, дренирующая засыпка, геотекстиль, уклоны и отвод воды."; ' in block else None
if "Устройство мягкой отмостки вокруг дома:" not in block:
 p=r'\$pageDescription = "Мягкая отмостка вокруг дома: подготовка основания, гидроизоляционный слой, дренирующая засыпка, геотекстиль, уклоны и отвод воды\.";'
 block,n=re.subn(p,'$pageDescription = "Устройство мягкой отмостки вокруг дома: варианты с водоотводящей мембраной, гравийной засыпкой или газонным покрытием. Конструкцию подбирают по грунту, рельефу и точке отвода воды."; ',block,count=1)
 if n!=1: raise RuntimeError("Description replacement failed.")
one('$pageHeroTitle = "Мягкая отмостка вокруг дома";',
    '$pageHeroTitle = "Мягкая отмостка вокруг дома";\n        $pageHeroEyebrow = \'ОТМОСТКА И ВОДООТВЕДЕНИЕ\';\n        $pageHeroIntro = \'Мягкая отмостка с водоотводящим слоем и финишем из гравия или газона. Конструкцию выбирают по грунту, рельефу и условиям вокруг дома.\';\n        $pageHeroImage = \'/assets/soft-blind-area-gravel-finish.webp\';\n        $pageSocialImage = \'/assets/soft-blind-area-gravel-finish.webp\';',"hero")

gallery="""</p>
<div class="service-gallery">
<figure><img src="/assets/soft-blind-area-gravel-finish.webp" alt="Мягкая отмостка с аккуратной гравийной засыпкой вдоль фасада частного дома" width="512" height="512" loading="eager"><figcaption>Финишное покрытие из гравия</figcaption></figure>
<figure><img src="/assets/soft-blind-area-membrane-installation.webp" alt="Монтаж водоотводящей мембраны на подготовленное основание вокруг дома" width="512" height="512" loading="lazy"><figcaption>Устройство водоотводящего слоя</figcaption></figure>
<figure><img src="/assets/soft-blind-area-layer-cutaway.webp" alt="Послойная конструкция мягкой отмостки с мембраной и дренирующей засыпкой" width="512" height="512" loading="lazy"><figcaption>Схема слоёв конструкции</figcaption></figure>
<figure><img src="/assets/soft-blind-area-lawn-finish.webp" alt="Скрытая мягкая отмостка с газонным покрытием вокруг дома" width="512" height="512" loading="lazy"><figcaption>Вариант с газонным покрытием</figcaption></figure>
</div>
<h2>Принцип работы конструкции</h2>"""
block,n=re.subn(r'</p>\s*<h2>Принцип работы конструкции</h2>',lambda _:gallery,block,count=1,flags=re.S)
if n!=1: raise RuntimeError("Could not insert image gallery after introduction.")

variants="""<h2>Варианты мягкой отмостки</h2>
<p><strong>Декоративная засыпка.</strong> Гравий или щебень оформляет полосу вдоль фасада, но сама по себе засыпка не заменяет водоотводящий слой и не должна считаться самостоятельной защитой фундамента от воды.</p>
<p><strong>Конструкция с водоотводящей мембраной.</strong> Вода проходит через верхнюю засыпку и предусмотренные фильтрующие слои, затем направляется по мембране к проектной точке сброса. Важны непрерывность полотна, защита от повреждения и примыкание к цоколю.</p>
<p><strong>Скрытая конструкция под газоном.</strong> Сверху устраивают плодородный слой и газон, а водоотводящие элементы остаются под ним. Учитывают толщину грунта, полив, уход за травой и сохранение уклонов.</p>
<p>Выбор зависит от грунта, рельефа, водостоков, нагрузок и места, куда можно безопасно отвести воду. Если по периметру планируется движение автомобиля или тяжёлой техники, может потребоваться отдельное рассчитанное покрытие.</p>"""
block,n=re.subn(r'<h2>Где применима мягкая отмостка</h2>\s*<p>.*?</p>',lambda _:variants,block,count=1,flags=re.S)
if n!=1: raise RuntimeError("Could not replace the target application/variants section.")
cost="""<h2>От чего зависит стоимость</h2>
<p>На расчёт влияют длина и ширина полосы, состояние грунта и старого покрытия, объём подготовки основания, выбранная мембрана и финишный материал, узлы примыкания, отвод воды, доступ техники и необходимость выемки или перемещения грунта. Точный состав работ и материалов определяют после изучения участка; универсальные толщины слоёв и цену без исходных данных указывать некорректно.</p>
"""
block,n=re.subn(r'(?=<h2>Что предоставить для расчёта</h2>)',lambda _:cost,block,count=1)
if n!=1: raise RuntimeError("Could not add cost factors section.")

candidate=text[:start]+block+text[end:]
required=[
 "$main = <<<'SGHTML'",
 '$pageHeroEyebrow = \'ОТМОСТКА И ВОДООТВЕДЕНИЕ\';',
 'Устройство мягкой отмостки вокруг дома:',
 '<h2>Варианты мягкой отмостки</h2>',
 '<h2>От чего зависит стоимость</h2>',
 'soft-blind-area-layer-cutaway.webp'
]
for token in required:
 if token not in candidate: raise RuntimeError("Candidate verification failed: "+token)

class H:
 def __init__(self):
  from html.parser import HTMLParser
  class P(HTMLParser):
   def __init__(self,o): super().__init__(convert_charrefs=True); self.o=o; self.anchor=0
   def handle_starttag(self,t,a):
    a=dict(a)
    if t=="h2": self.o.h2+=1
    if t=="details": self.o.faq+=1
    if t=="a": self.anchor+=1
    if t=="img":
     self.o.img.append(a)
     if self.anchor: self.o.linked=True
   def handle_endtag(self,t):
    if t=="a" and self.anchor: self.anchor-=1
  self.h2=0; self.faq=0; self.img=[]; self.linked=False; self.p=P(self)
 def feed(self,s): self.p.feed(s)
bs=block.find("$main = <<<'SGHTML'")
bs=block.find("\n",bs)+1; be=block.find("\nSGHTML;",bs)
if be<0: raise RuntimeError("PHP heredoc terminator missing.")
body=block[bs:be]; hp=H();hp.feed(body)
if len(hp.img)!=4 or hp.linked: raise RuntimeError("Image count/link invariant failed.")
if any(x.get("width")!="512" or x.get("height")!="512" for x in hp.img): raise RuntimeError("Image sizes missing.")
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
php_path=out/"site-page-router-candidate.php";php_path.write_bytes(candidate.encode("utf-8"))
import difflib
diff="".join(difflib.unified_diff(text.splitlines(True),candidate.splitlines(True),
 fromfile="site-page-router.php (live source)",tofile="site-page-router.php (candidate)"))
(out/"soft-blind-area-router.patch.txt").write_text(diff,encoding="utf-8")
php=shutil.which("php")
lint={"available":bool(php),"status":"not_run"}
if php:
 p=subprocess.run([php,"-l",str(php_path)],capture_output=True,text=True,timeout=60)
 lint={"available":True,"status":"success" if p.returncode==0 else "failed","stdout":p.stdout[:2000],"stderr":p.stderr[:2000]}
 if p.returncode: raise RuntimeError("PHP syntax validation failed.")

report={
 "status":"success","mode":"prepared_candidate_only","production_written":False,
 "target_file":"site-page-router.php","live_sha256":live_sha,
 "candidate_sha256":hashlib.sha256(candidate.encode("utf-8")).hexdigest(),
 "candidate_size_bytes":len(candidate.encode("utf-8")),"diff_size_bytes":len(diff.encode("utf-8")),
 "changes":[
  "Route existing page content through $main, the variable consumed by the service wrapper, rather than the overwritten $pageBodyHtml.",
  "Set page-specific hero eyebrow, introductory copy, image, title and description.",
  "Add four independent static square images in the existing service-gallery component.",
  "Explain decorative gravel, membrane drainage and hidden lawn variants.",
  "Add cost factors without unverified numerical pricing."
 ],
 "qa":{"h2_count":hp.h2,"faq_count":hp.faq,"image_count":len(hp.img),"images_static_not_linked":True,
       "dimensions":[512,512],"robots_changed":False,"sitemap_changed":False,"php_lint":lint},
 "required_assets":[x.get("src") for x in hp.img],
 "deployment_requirements":[
  "Use the approved Cloud Agent ЛАНШАФТ stream and sbx.files_v2 to back up the live router, upload four image assets and update only the intended target branch.",
  "After deployment, verify server SHA-256, HTTP 200 on assets, rendered metadata, H1/H2/FAQ, canonical, robots, internal links, desktop/mobile layout and CTA.",
  "No production write or sitemap/robots change was performed in this preparation task."
 ]
}
(out/"soft-blind-area-router-candidate-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("ROUTER_CANDIDATE_PREPARED=SUCCESS")
print("LIVE_SHA256="+live_sha)
print("CANDIDATE_SHA256="+report["candidate_sha256"])
print("IMAGE_REFERENCES="+str(len(hp.img))+" H2="+str(hp.h2)+" FAQ="+str(hp.faq))
print("PHP_LINT="+lint["status"])
print("PRODUCTION_WRITTEN=false")
