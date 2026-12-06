from __future__ import annotations
import hashlib, json, os, re, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED = {
    "site-header.php": "598ce1cfadd5da652558390685a3946f140a5fad3faca6b872c160cf7c78a023",
    "site-page-router.php": "9b655b62f7572a5269c595327adbd0cc79245eded7dee58abcba9a3e7da8612a",
    "css/internal-pages.css": "60e2b68d628054c352547c91370465b8d91ff493571ab9b87f896a75fc2e515f",
}
MARKER = "SG_SERVICE_COMPANY_VISUALS_20261207"

api = SiteFilesApiClient.from_environment()
# Read-only preflight immediately before modification.
handler = api.handler_capabilities()
ping = api.ping()
capabilities = api.capabilities(refresh=True)
features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
if not isinstance(features, dict):
    features = {}
handler_meta = handler.get("capabilities", {}).get("handler", {}) if isinstance(handler, dict) else {}
db_state = {"configured": features.get("database") is True, "checked": False, "connected": None}
if db_state["configured"]:
    db_ping = api.db_ping()
    db_state.update({"checked": True, "connected": db_ping.get("connected") is True})
if not isinstance(ping, dict) or not isinstance(capabilities, dict):
    raise RuntimeError("Site Handler preflight failed.")
if features.get("resumable_upload") is not True:
    raise RuntimeError("Site Handler does not advertise resumable_upload.")

# Confirm the 20 generated site images exist and are intact enough to publish.
object_names = [
"uslugi-illustration-01-landscape-garden.png",
"uslugi-illustration-02-earthworks-excavator.png",
"uslugi-illustration-03-drainage-trench.png",
"uslugi-illustration-04-automatic-irrigation.png",
"uslugi-illustration-05-rolled-turf.png",
"uslugi-illustration-06-paving-path.png",
"uslugi-illustration-07-tree-planting.png",
"uslugi-illustration-08-gravel-parking.png",
"uslugi-illustration-09-stone-retaining-wall.png",
"uslugi-illustration-10-garden-terrace.png",
"uslugi-illustration-11-site-clearing.png",
"uslugi-illustration-12-mini-tractor.png",
"uslugi-illustration-13-stormwater-channel.png",
"uslugi-illustration-14-geodetic-survey.png",
"uslugi-illustration-15-garden-fence.png",
"uslugi-illustration-16-stone-patio.png",
"uslugi-illustration-17-lawn-edging.png",
"uslugi-illustration-18-foundation-excavation.png",
"uslugi-illustration-19-conifer-planting.png",
"uslugi-illustration-20-complete-garden.png",
]
object_assets = []
for name in object_names:
    path = "assets/illustrative-objects/" + name
    st = api.stat(path)
    digest = api.hash(path).get("sha256")
    size = st.get("size")
    if not isinstance(size, int) or size < 10000 or not isinstance(digest, str) or len(digest) != 64:
        raise RuntimeError("Illustrative image verification failed: " + path)
    object_assets.append({"path": path, "size": size, "sha256": digest})

# Read the exact current versions and enforce compare-and-swap.
paths = list(EXPECTED)
originals = {}
hashes = {}
for path in paths:
    raw = api.read_bytes(path)
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED[path]:
        raise RuntimeError("File changed since audit; refusing to overwrite: " + path)
    originals[path] = raw
    hashes[path] = digest

header_text = originals["site-header.php"].decode("utf-8-sig")
router_text = originals["site-page-router.php"].decode("utf-8-sig")
css_text = originals["css/internal-pages.css"].decode("utf-8-sig")

# Fix both desktop and mobile mega-menu images: all 16 src values become root-relative.
relative_img_count = len(re.findall(r'src="assets/urban-service-parent-[^"]+"', header_text))
if relative_img_count != 16:
    raise RuntimeError(f"Expected 16 relative mega-menu img sources, found {relative_img_count}.")
header_text = re.sub(
    r'src="assets/(urban-service-parent-[^"]+)"',
    r'src="/assets/\1"',
    header_text
)
if len(re.findall(r'src="/assets/urban-service-parent-[^"]+"', header_text)) < 16:
    raise RuntimeError("Not all desktop/mobile mega-menu sources were converted to root-relative URLs.")

# Exact replacement for the /uslugi/ directory branch.
old_catalog = r'''$main='<div class="sg-service-page-intro"><p class="sg-eyebrow sg-eyebrow--dark">НАПРАВЛЕНИЯ РАБОТ</p><h2>Выберите направление</h2><p>Выберите направление и перейдите к нужной категории работ.</p></div>' . sgp_service_catalog($registry) . sgp_placeholder_section('Дополнительная информация о каталоге');'''
if router_text.count(old_catalog) != 1:
    raise RuntimeError("Could not uniquely locate the /uslugi/ catalog placeholder.")
new_catalog = r'''
        $pageDescription = 'Каталог услуг Строй Гарант: ландшафтный дизайн, земляные работы, инженерные коммуникации, озеленение, благоустройство, расчистка, демонтаж и инженерные замеры.';
        $pageHeroEyebrow = 'УСЛУГИ И БЛАГОУСТРОЙСТВО УЧАСТКА';
        $pageHeroIntro = 'От подготовки грунта и инженерных систем до газона, посадок и мощения. Выберите направление или откройте подробный список работ.';
        $pageRobots = 'index,follow,max-image-preview:large';
        $pageStylesheetUrl = '/css/internal-pages.css?v=20261207-service-company-visuals1';

        $homepageCategories = [
            ['number'=>'01','slug'=>'landshaftnyy-dizayn','title'=>'Ландшафтный дизайн','description'=>'Проектирование сада, рельефа и функциональных зон участка.','url'=>'/uslugi/landshaftnyy-dizayn/','image'=>'/assets/urban-service-parent-01-landscape-design-2026.png','alt'=>'Иллюстрация ландшафтного дизайна и озеленённой территории','icon'=>'<path d="M20 4C10 4 5 7 4 14c0 3 2 5 5 5 7-1 10-6 11-15Z"></path><path d="M4 21c3-6 7-9 13-13"></path>'],
            ['number'=>'02','slug'=>'landshaftnye-raboty','title'=>'Ландшафтные работы','description'=>'Планировка территории, подготовка грунта и устройство газона.','url'=>'/uslugi/landshaftnye-raboty/','image'=>'/assets/urban-service-parent-02-landscape-works-2026.png','alt'=>'Иллюстрация земляных работ на участке с компактной техникой','icon'=>'<path d="M4 17h15l2 2H5z"></path><path d="M7 17v-5h6l3 5M13 12l3-4 3 2-2 4"></path>'],
            ['number'=>'03','slug'=>'inzhenernye-kommunikatsii','title'=>'Инженерные коммуникации','description'=>'Дренаж, автополив и решения для отвода дождевой воды.','url'=>'/uslugi/inzhenernye-kommunikatsii/','image'=>'/assets/urban-service-parent-03-engineering-communications-2026.png','alt'=>'Иллюстрация монтажа инженерных и дренажных коммуникаций','icon'=>'<path d="M12 3C9 8 5 11 5 15a7 7 0 0 0 14 0c0-4-4-7-7-12Z"></path>'],
            ['number'=>'04','slug'=>'ozelenenie','title'=>'Озеленение','description'=>'Посадка деревьев, кустарников и создание цветников.','url'=>'/uslugi/ozelenenie/','image'=>'/assets/urban-service-parent-04-greening-2026.png','alt'=>'Иллюстрация посадки деревьев и озеленения территории','icon'=>'<path d="M12 21V10M12 10C7 9 5 6 5 4c4 0 7 2 7 6ZM12 10c0-4 3-6 7-6 0 4-2 7-7 8Z"></path>'],
            ['number'=>'05','slug'=>'blagoustroystvo','title'=>'Благоустройство','description'=>'Мощение дорожек, устройство площадок, парковок и отмостки.','url'=>'/uslugi/blagoustroystvo/','image'=>'/assets/urban-service-parent-05-site-improvement-2026.png','alt'=>'Иллюстрация мощения тротуарной плитки и благоустройства','icon'=>'<path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"></path>'],
            ['number'=>'06','slug'=>'uborka-i-raschistka','title'=>'Уборка и расчистка','description'=>'Расчистка территории, покос, обрезка и уборка растительных отходов.','url'=>'/uslugi/uborka-i-raschistka/','image'=>'/assets/urban-service-parent-06-cleanup-clearing-2026.png','alt'=>'Иллюстрация расчистки и уборки территории','icon'=>'<path d="m4 18 2 2 12-12-2-2L4 18Z"></path><path d="m14 4 2-2 4 4-2 2"></path>'],
            ['number'=>'07','slug'=>'snos-i-demontazh','title'=>'Снос и демонтаж','description'=>'Демонтаж старых строений, фундаментов и ограждений.','url'=>'/uslugi/snos-i-demontazh/','image'=>'/assets/urban-service-parent-07-demolition-2026.png','alt'=>'Иллюстрация демонтажных работ на строительной площадке','icon'=>'<path d="M4 17h15l2 2H5z"></path><path d="M8 17v-4h5l3 4M13 13l4-5 3 2-3 5"></path>'],
            ['number'=>'08','slug'=>'inzhenernyy-zamer','title'=>'Инженерный замер','description'=>'Геодезические измерения и подготовка данных для планирования.','url'=>'/uslugi/inzhenernyy-zamer/','image'=>'/assets/urban-service-parent-08-engineering-survey-2026.png','alt'=>'Иллюстрация инженерного и геодезического измерения участка','icon'=>'<circle cx="12" cy="12" r="8"></circle><path d="M12 2v4M12 18v4M2 12h4M18 12h4M12 8v4l3 2"></path>'],
        ];
        $featuredGrid = '<div class="service-grid" aria-label="Основные направления услуг">';
        foreach ($homepageCategories as $card) {
            $featuredGrid .= '<article class="service-card"><div class="service-card__image"><img src="' . sgp_escape($card['image']) . '" alt="' . sgp_escape($card['alt']) . '" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24">' . $card['icon'] . '</svg></span></div><div class="service-card__body"><span class="service-card__number">' . sgp_escape($card['number']) . '</span><h3>' . sgp_escape($card['title']) . '</h3><p>' . sgp_escape($card['description']) . '</p><a class="service-card__more" href="' . sgp_escape($card['url']) . '" aria-label="Подробнее: ' . sgp_escape($card['title']) . '" title="Открыть раздел: ' . sgp_escape($card['title']) . '"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true">' . sgp_icon('arrow-right', 'sg-inline-icon') . '</span></a></div></article>';
        }
        $featuredGrid .= '</div>';

        $objectVisuals = [
            ['title'=>'Сад с газоном и посадками','description'=>'Пример сочетания открытой газонной зоны, деревьев и посадочных групп.','image'=>'/assets/illustrative-objects/uslugi-illustration-01-landscape-garden.png'],
            ['title'=>'Планировка грунта','description'=>'Иллюстрация механизированной подготовки и выравнивания поверхности участка.','image'=>'/assets/illustrative-objects/uslugi-illustration-02-earthworks-excavator.png'],
            ['title'=>'Дренажная траншея','description'=>'Пример устройства дренажного слоя с трубой и щебёночной обсыпкой.','image'=>'/assets/illustrative-objects/uslugi-illustration-03-drainage-trench.png'],
            ['title'=>'Автоматический полив','description'=>'Иллюстрация системы полива для поддержания газона и посадок.','image'=>'/assets/illustrative-objects/uslugi-illustration-04-automatic-irrigation.png'],
            ['title'=>'Рулонный газон','description'=>'Пример покрытия из рулонной дернины после укладки.','image'=>'/assets/illustrative-objects/uslugi-illustration-05-rolled-turf.png'],
            ['title'=>'Садовая дорожка','description'=>'Иллюстрация мощения с аккуратными примыканиями и бордюрным оформлением.','image'=>'/assets/illustrative-objects/uslugi-illustration-06-paving-path.png'],
            ['title'=>'Посадка деревьев','description'=>'Пример подготовки посадочного места и размещения дерева.','image'=>'/assets/illustrative-objects/uslugi-illustration-07-tree-planting.png'],
            ['title'=>'Площадка под автомобиль','description'=>'Иллюстрация парковочной зоны с гравийным покрытием и ограничителями.','image'=>'/assets/illustrative-objects/uslugi-illustration-08-gravel-parking.png'],
            ['title'=>'Подпорная стенка','description'=>'Пример укрепления перепада высот природным камнем.','image'=>'/assets/illustrative-objects/uslugi-illustration-09-stone-retaining-wall.png'],
            ['title'=>'Террасирование участка','description'=>'Иллюстрация организации территории с разными уровнями и ступенями.','image'=>'/assets/illustrative-objects/uslugi-illustration-10-garden-terrace.png'],
            ['title'=>'Расчистка территории','description'=>'Пример участка после удаления нежелательной растительности.','image'=>'/assets/illustrative-objects/uslugi-illustration-11-site-clearing.png'],
            ['title'=>'Работа мини-трактора','description'=>'Иллюстрация культивации и подготовки почвы компактной техникой.','image'=>'/assets/illustrative-objects/uslugi-illustration-12-mini-tractor.png'],
            ['title'=>'Ливневое водоотведение','description'=>'Пример линейного канала для сбора и отвода дождевой воды.','image'=>'/assets/illustrative-objects/uslugi-illustration-13-stormwater-channel.png'],
            ['title'=>'Инженерный замер','description'=>'Иллюстрация геодезического оборудования на площадке.','image'=>'/assets/illustrative-objects/uslugi-illustration-14-geodetic-survey.png'],
            ['title'=>'Ограждение участка','description'=>'Пример аккуратного ограждения по границе территории.','image'=>'/assets/illustrative-objects/uslugi-illustration-15-garden-fence.png'],
            ['title'=>'Площадка для отдыха','description'=>'Иллюстрация мощёной площадки с местом для отдыха.','image'=>'/assets/illustrative-objects/uslugi-illustration-16-stone-patio.png'],
            ['title'=>'Оформление кромки газона','description'=>'Пример разделения газона и посадочной зоны.','image'=>'/assets/illustrative-objects/uslugi-illustration-17-lawn-edging.png'],
            ['title'=>'Земляные работы у фундамента','description'=>'Иллюстрация подготовки грунта в зоне строения.','image'=>'/assets/illustrative-objects/uslugi-illustration-18-foundation-excavation.png'],
            ['title'=>'Хвойные посадки','description'=>'Пример озеленения участка декоративными хвойными растениями.','image'=>'/assets/illustrative-objects/uslugi-illustration-19-conifer-planting.png'],
            ['title'=>'Комплексное благоустройство','description'=>'Иллюстрация сочетания газона, дорожек, посадок и инженерных элементов.','image'=>'/assets/illustrative-objects/uslugi-illustration-20-complete-garden.png'],
        ];
        $visualGallery = '<section class="sg-object-gallery" aria-labelledby="sg-object-gallery-title"><div class="sg-object-gallery__header"><span class="sg-eyebrow sg-eyebrow--dark">ТЕМАТИЧЕСКИЕ ПРИМЕРЫ</span><h2 id="sg-object-gallery-title">Какие объекты и задачи мы рассматриваем</h2><p>Ниже — визуальные ориентиры по основным видам благоустройства, земляных и инженерных работ.</p></div><p class="sg-object-gallery__notice">Важно: все 20 изображений сгенерированы для иллюстрации направлений. Это не фотографии фактически выполненных заказов и не свидетельства клиентов.</p><div class="sg-object-gallery__list">';
        foreach ($objectVisuals as $index => $object) {
            $number = str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT);
            $alt = 'ИИ-визуализация: ' . $object['title'];
            $visualGallery .= '<article class="sg-object-row"><figure class="sg-object-row__image"><img src="' . sgp_escape($object['image']) . '" alt="' . sgp_escape($alt) . '" width="256" height="205" loading="lazy" decoding="async"><figcaption>Тематическая визуализация</figcaption></figure><div class="sg-object-row__content"><span class="sg-object-row__eyebrow">ПРИМЕР НАПРАВЛЕНИЯ · ' . $number . '</span><h3>' . sgp_escape($object['title']) . '</h3><p>' . sgp_escape($object['description']) . '</p></div></article>';
        }
        $visualGallery .= '</div></section>';

        $reviewNote = '<section class="sg-client-review-note" aria-labelledby="sg-client-review-title"><div><span class="sg-eyebrow sg-eyebrow--dark">ОТЗЫВЫ КЛИЕНТОВ</span><h2 id="sg-client-review-title">Мнение заказчика — только с согласия автора</h2><p>Подлинные отзывы и оценки публикуются с разрешения клиентов. Тематические изображения выше помогают показать виды работ, но не используются как фотографии заказчиков или доказательства рейтинга.</p><p class="sg-client-review-note__small">Чтобы добавить отзывы с фотографиями объектов, нужны реальные тексты, подтверждение автора и разрешение на публикацию фото.</p></div><a class="sg-client-review-note__link" href="/kontakty/">Обсудить ваш объект ' . sgp_icon('arrow-right', 'sg-arrow-icon') . '</a></section>';

        $main = '<div class="sg-service-page-intro"><p class="sg-eyebrow sg-eyebrow--dark">НАПРАВЛЕНИЯ РАБОТ</p><h2>Выберите направление</h2><p>Выберите направление и перейдите к нужной категории работ.</p></div>' . $featuredGrid . '<div class="sg-catalog-full"><h2>Подробный каталог услуг</h2><p>Ниже собраны категории, подразделы и отдельные услуги с переходом на подробные страницы.</p>' . sgp_service_catalog($registry) . '</div>' . $visualGallery . $reviewNote;
'''
router_text = router_text.replace(old_catalog, new_catalog, 1)

# Exact replacement for the information-page intro and placeholder sections on /o-kompanii/.
old_info_intro = r'''$main='<div class="sg-service-page-intro"><p class="sg-eyebrow sg-eyebrow--dark">ИНФОРМАЦИЯ О КОМПАНИИ</p><h2>' . sgp_escape($title) . '</h2><p>Страница подготовлена к наполнению. Основные блоки уже размечены для последующего добавления материалов.</p></div>';'''
if router_text.count(old_info_intro) != 1:
    raise RuntimeError("Could not uniquely locate the information-page intro.")
new_info_intro = r'''
    if ($slug === 'o-kompanii') {
        $pageTitle = 'О компании — земляные работы и благоустройство участков | Строй Гарант';
        $pageDescription = 'Строй Гарант: земляные работы, ландшафтный дизайн, инженерные коммуникации, озеленение и благоустройство участков. Подход к организации работ и этапы взаимодействия.';
        $pageHeroTitle = 'О компании';
        $pageHeroEyebrow = 'СТРОЙ ГАРАНТ · НАШ ПОДХОД';
        $pageHeroIntro = 'Помогаем продумать участок целиком — от подготовки грунта и инженерных решений до газона, посадок, дорожек и удобных площадок.';
        $pageRobots = 'index,follow,max-image-preview:large';
        $pageStylesheetUrl = '/css/internal-pages.css?v=20261207-service-company-visuals1';
        $main = <<<'SGABOUTPAGE'
<section class="sg-about" aria-label="О компании Строй Гарант">
  <section class="sg-about__lead">
    <span class="sg-eyebrow sg-eyebrow--dark">КОМПЛЕКСНЫЙ ПОДХОД К УЧАСТКУ</span>
    <h2>Участок складывается из деталей. Мы связываем их в единую систему.</h2>
    <p>Земляные работы, инженерные сети, водоотведение, газон, посадки и мощение влияют друг на друга. Поэтому при планировании важно учитывать не только отдельную операцию, но и то, как она вписывается в будущую территорию.</p>
    <p>Строй Гарант объединяет направления, которые помогают подготовить участок, организовать его пространство и привести разные элементы к согласованному результату. Состав работ определяется задачей, исходным состоянием территории и условиями доступа.</p>
    <a class="sg-about__button" href="/kontakty/">Обсудить ваш участок <span aria-hidden="true">→</span></a>
  </section>

  <section class="sg-about__section">
    <div class="sg-about__section-heading">
      <span class="sg-eyebrow sg-eyebrow--dark">ЧТО ВАЖНО В РАБОТЕ</span>
      <h2>Понятная организация на каждом этапе</h2>
      <p>Рабочее решение должно учитывать особенности объекта и быть объяснимым заказчику — от объёма подготовки до финальных деталей.</p>
    </div>
    <div class="sg-about__benefits">
      <article class="sg-about__benefit">
        <span class="sg-about__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 5h16M4 12h10M4 19h16"/><path d="m17 9 3 3-3 3"/></svg></span>
        <h3>Состав работ по задаче</h3>
        <p>Разбираем, что действительно нужно объекту, и не добавляем операции без понятной причины.</p>
      </article>
      <article class="sg-about__benefit">
        <span class="sg-about__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 19V5M4 19h16"/><path d="m7 15 4-4 3 2 5-6"/></svg></span>
        <h3>Учёт исходных условий</h3>
        <p>Принимаем во внимание рельеф, грунт, водоотведение, существующие постройки и подъезд к рабочей зоне.</p>
      </article>
      <article class="sg-about__benefit">
        <span class="sg-about__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 3 4 7v5c0 5 3.5 8 8 9 4.5-1 8-4 8-9V7z"/><path d="m8 12 2.5 2.5L16 9"/></svg></span>
        <h3>Согласованные решения</h3>
        <p>Обсуждаем порядок операций, материалы и объёмы до начала работ, чтобы у сторон было единое понимание задачи.</p>
      </article>
      <article class="sg-about__benefit">
        <span class="sg-about__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M3 7h18M6 3v8M18 3v8M5 13h14l2 8H3z"/></svg></span>
        <h3>Последовательность этапов</h3>
        <p>Подготовительные, инженерные и финишные работы планируются в логичном порядке, чтобы не переделывать готовые участки.</p>
      </article>
    </div>
  </section>

  <section class="sg-about__section sg-about__section--soft">
    <div class="sg-about__section-heading">
      <span class="sg-eyebrow sg-eyebrow--dark">КАК МЫ РАБОТАЕМ</span>
      <h2>От первого обсуждения до завершения работ</h2>
    </div>
    <ol class="sg-about__steps">
      <li><span>01</span><div><h3>Обсуждаем задачу</h3><p>Уточняем, каким вы хотите видеть участок, какие зоны и работы нужны, что уже есть на территории.</p></div></li>
      <li><span>02</span><div><h3>Оцениваем условия</h3><p>Разбираем объём, состояние грунта, рельеф, доступ техники и возможные ограничения объекта.</p></div></li>
      <li><span>03</span><div><h3>Согласуем план и смету</h3><p>Фиксируем состав операций, материалы, технику и очередность. Дополнительные работы обсуждаются отдельно.</p></div></li>
      <li><span>04</span><div><h3>Выполняем и проверяем</h3><p>Следуем согласованной последовательности и обращаем внимание на сопряжение работ между собой.</p></div></li>
    </ol>
  </section>

  <section class="sg-about__section">
    <div class="sg-about__section-heading">
      <span class="sg-eyebrow sg-eyebrow--dark">НАПРАВЛЕНИЯ</span>
      <h2>Какие задачи можно обсудить</h2>
      <p>Можно обратиться по отдельной услуге или обсудить несколько взаимосвязанных этапов для одного участка.</p>
    </div>
    <div class="sg-about__directions">
      <a href="/uslugi/landshaftnyy-dizayn/">Ландшафтный дизайн <span>→</span></a>
      <a href="/uslugi/landshaftnye-raboty/">Земляные и ландшафтные работы <span>→</span></a>
      <a href="/uslugi/inzhenernye-kommunikatsii/">Дренаж и инженерные коммуникации <span>→</span></a>
      <a href="/uslugi/ozelenenie/">Озеленение и посадки <span>→</span></a>
      <a href="/uslugi/blagoustroystvo/">Мощение и благоустройство <span>→</span></a>
      <a href="/uslugi/uborka-i-raschistka/">Уборка и расчистка территории <span>→</span></a>
      <a href="/uslugi/snos-i-demontazh/">Снос и демонтаж <span>→</span></a>
      <a href="/uslugi/inzhenernyy-zamer/">Инженерный замер <span>→</span></a>
    </div>
  </section>

  <section class="sg-about__section sg-about__equipment">
    <div>
      <span class="sg-eyebrow sg-eyebrow--dark">ТЕХНИКА И ОРГАНИЗАЦИЯ</span>
      <h2>Подходящая техника — под условия площадки</h2>
    </div>
    <p>Размер и тип техники выбирают с учётом объёма работ, ширины проездов, состояния покрытия и близости строений или посадок. На одном объекте важна производительность, на другом — аккуратность и возможность работать в ограниченном пространстве. Эти условия учитываются при обсуждении состава работ и организации площадки.</p>
  </section>

  <section class="sg-about__cta">
    <div><span class="sg-eyebrow">СТРОЙ ГАРАНТ</span><h2>Расскажите, что хотите изменить на участке</h2><p>Обсудим задачу, исходные условия и подходящий состав работ — без лишних операций в смете.</p></div>
    <a class="sg-about__button" href="/kontakty/">Связаться с нами <span aria-hidden="true">→</span></a>
  </section>
</section>
SGABOUTPAGE;
    } else {
        $main='<div class="sg-service-page-intro"><p class="sg-eyebrow sg-eyebrow--dark">ИНФОРМАЦИЯ О КОМПАНИИ</p><h2>' . sgp_escape($title) . '</h2><p>Страница подготовлена к наполнению. Основные блоки уже размечены для последующего добавления материалов.</p></div>';
    }'''
router_text = router_text.replace(old_info_intro, new_info_intro, 1)

old_placeholder_loop = r'''foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');'''
if router_text.count(old_placeholder_loop) != 1:
    raise RuntimeError("Could not uniquely locate the info-route placeholder loop.")
new_placeholder_loop = r'''if ($slug !== 'o-kompanii') foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');'''
router_text = router_text.replace(old_placeholder_loop, new_placeholder_loop, 1)

if MARKER in css_text:
    raise RuntimeError("The page visual styles have already been applied.")
if "sg-object-gallery" in router_text or "sg-about__lead" in router_text:
    raise RuntimeError("Target page content appears to have been applied already; refusing duplicate insertion.")

css_append = r"""

/* SG_SERVICE_COMPANY_VISUALS_20261207 */
.sg-object-gallery {
  margin: 44px 0 34px;
}
.sg-object-gallery__header {
  max-width: 860px;
  margin: 0 0 18px;
}
.sg-object-gallery__header h2,
.sg-client-review-note h2 {
  margin: 8px 0 10px;
  color: #173a28;
  font-size: clamp(24px, 3vw, 32px);
  line-height: 1.18;
  letter-spacing: -.025em;
}
.sg-object-gallery__header p {
  margin: 0;
  color: #5c6e62;
}
.sg-object-gallery__notice {
  margin: 18px 0;
  padding: 14px 17px;
  border: 1px solid #dbe8d9;
  border-radius: 13px;
  background: #f3f8f1;
  color: #50644f;
  font-size: 13px;
  line-height: 1.55;
}
.sg-object-gallery__list {
  display: grid;
  gap: 14px;
}
.sg-object-row {
  display: grid;
  grid-template-columns: minmax(220px, 280px) minmax(0, 1fr);
  gap: 22px;
  align-items: center;
  min-width: 0;
  padding: 13px;
  border: 1px solid #e0e9df;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 8px 24px rgba(23, 58, 40, .055);
}
.sg-object-row__image {
  position: relative;
  min-width: 0;
  aspect-ratio: 5 / 4;
  margin: 0;
  overflow: hidden;
  border-radius: 13px;
  background: #eef4ea;
}
.sg-object-row__image img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.sg-object-row__image figcaption {
  position: absolute;
  left: 9px;
  bottom: 9px;
  padding: 5px 9px;
  border: 1px solid rgba(255,255,255,.32);
  border-radius: 999px;
  color: #fff;
  background: rgba(15, 40, 25, .72);
  font-size: 10px;
  font-weight: 750;
  line-height: 1.3;
}
.sg-object-row__content {
  min-width: 0;
  padding: 6px 12px 6px 0;
}
.sg-object-row__eyebrow {
  display: inline-flex;
  margin: 0 0 8px;
  color: #5b8c3d;
  font-size: 10px;
  font-weight: 850;
  letter-spacing: .11em;
}
.sg-object-row__content h3 {
  margin: 0 0 8px;
  color: #173a28;
  font-size: clamp(17px, 2vw, 21px);
  line-height: 1.25;
}
.sg-object-row__content p {
  margin: 0;
  color: #5d6e63;
  font-size: 14px;
  line-height: 1.6;
}
.sg-client-review-note {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  margin: 38px 0 14px;
  padding: clamp(20px, 3vw, 32px);
  border: 1px solid #dce8dc;
  border-radius: 20px;
  background: linear-gradient(125deg, #f3f8ef 0%, #fff 76%);
  box-shadow: 0 10px 28px rgba(23, 58, 40, .05);
}
.sg-client-review-note > div {
  max-width: 760px;
}
.sg-client-review-note h2 {
  font-size: clamp(21px, 2.6vw, 27px);
}
.sg-client-review-note p {
  margin: 0 0 8px;
  color: #5b6d60;
  font-size: 14px;
  line-height: 1.6;
}
.sg-client-review-note__small {
  font-size: 12px !important;
}
.sg-client-review-note__link {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  gap: 9px;
  min-height: 46px;
  padding: 0 17px;
  border-radius: 999px;
  color: #153b27;
  background: #d9f53c;
  font-size: 12px;
  font-weight: 850;
  text-decoration: none;
  transition: transform .18s ease, background .18s ease;
}
.sg-client-review-note__link:hover {
  transform: translateY(-2px);
  background: #e6fa6c;
}
.sg-about {
  max-width: 1100px;
  margin: 0 auto;
  color: #20372a;
}
.sg-about__lead {
  margin: 0 0 34px;
  padding: clamp(24px, 4vw, 42px);
  border: 1px solid #dce8db;
  border-radius: 23px;
  background: linear-gradient(132deg, #f3f8f1 0%, #fff 70%);
  box-shadow: 0 12px 32px rgba(23, 58, 40, .06);
}
.sg-about__lead h2,
.sg-about__section-heading h2,
.sg-about__equipment h2,
.sg-about__cta h2 {
  margin: 10px 0 14px;
  color: #173a28;
  font-size: clamp(24px, 3.2vw, 34px);
  line-height: 1.18;
  letter-spacing: -.025em;
}
.sg-about__lead p,
.sg-about__section-heading p,
.sg-about__equipment p,
.sg-about__cta p {
  max-width: 860px;
  color: #5b6d60;
  font-size: 15px;
  line-height: 1.7;
}
.sg-about__button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-height: 48px;
  margin-top: 12px;
  padding: 0 20px;
  border-radius: 999px;
  color: #173a28;
  background: #d9f53c;
  font-size: 13px;
  font-weight: 850;
  text-decoration: none;
  box-shadow: 0 8px 18px rgba(147, 177, 42, .16);
  transition: transform .18s ease, background .18s ease;
}
.sg-about__button:hover {
  transform: translateY(-2px);
  background: #e5f86a;
}
.sg-about__section {
  margin: 36px 0;
}
.sg-about__section-heading {
  max-width: 800px;
  margin-bottom: 20px;
}
.sg-about__section-heading p {
  margin: 0;
}
.sg-about__benefits {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.sg-about__benefit {
  padding: 22px;
  border: 1px solid #e0e9df;
  border-radius: 17px;
  background: #fff;
  box-shadow: 0 7px 22px rgba(23, 58, 40, .045);
}
.sg-about__icon {
  display: grid;
  width: 44px;
  height: 44px;
  place-items: center;
  margin-bottom: 13px;
  border-radius: 13px;
  color: #326b40;
  background: #eff6e8;
}
.sg-about__icon svg {
  width: 24px;
  height: 24px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.sg-about__benefit h3,
.sg-about__steps h3 {
  margin: 0 0 7px;
  color: #173a28;
  font-size: 17px;
  line-height: 1.3;
}
.sg-about__benefit p,
.sg-about__steps p {
  margin: 0;
  color: #617165;
  font-size: 13px;
  line-height: 1.6;
}
.sg-about__section--soft {
  padding: clamp(22px, 3.5vw, 34px);
  border: 1px solid #e2ebdf;
  border-radius: 20px;
  background: #f6f9f3;
}
.sg-about__steps {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.sg-about__steps li {
  display: flex;
  gap: 14px;
  padding: 18px;
  border: 1px solid #e0e9df;
  border-radius: 15px;
  background: #fff;
}
.sg-about__steps li > span {
  display: inline-flex;
  flex: 0 0 40px;
  width: 40px;
  height: 40px;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  color: #365f34;
  background: #edf5e6;
  font-size: 12px;
  font-weight: 900;
}
.sg-about__directions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.sg-about__directions a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 50px;
  padding: 12px 16px;
  border: 1px solid #e0e9df;
  border-radius: 13px;
  color: #244b30;
  background: #fff;
  font-size: 13px;
  font-weight: 750;
  text-decoration: none;
  transition: border-color .18s ease, transform .18s ease;
}
.sg-about__directions a:hover {
  transform: translateY(-1px);
  border-color: #9cbe80;
}
.sg-about__directions a span {
  color: #6b993e;
  font-size: 20px;
}
.sg-about__equipment {
  display: grid;
  grid-template-columns: minmax(0, .8fr) minmax(0, 1.2fr);
  gap: 24px;
  align-items: start;
  padding: 25px;
  border: 1px solid #e0e9df;
  border-radius: 18px;
  background: #fff;
}
.sg-about__equipment h2 {
  font-size: clamp(21px, 2.6vw, 28px);
}
.sg-about__equipment p {
  margin: 0;
}
.sg-about__cta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  margin: 36px 0 12px;
  padding: clamp(24px, 3.5vw, 36px);
  border-radius: 22px;
  color: #fff;
  background: linear-gradient(125deg, #102d1d, #245639);
  box-shadow: 0 14px 34px rgba(12, 45, 28, .15);
}
.sg-about__cta .sg-eyebrow {
  color: #dcebbf;
}
.sg-about__cta h2 {
  color: #fff;
}
.sg-about__cta p {
  margin: 0;
  color: rgba(255,255,255,.84);
}
.sg-about__cta .sg-about__button {
  flex: 0 0 auto;
  margin: 0;
}
@media (max-width: 820px) {
  .sg-object-row { grid-template-columns: minmax(180px, 240px) minmax(0, 1fr); gap: 16px; }
  .sg-about__equipment { grid-template-columns: 1fr; gap: 8px; }
}
@media (max-width: 640px) {
  .sg-object-row { grid-template-columns: 1fr; gap: 12px; }
  .sg-object-row__image { aspect-ratio: 16 / 9; }
  .sg-object-row__content { padding: 2px 6px 8px; }
  .sg-client-review-note,
  .sg-about__cta { align-items: flex-start; flex-direction: column; }
  .sg-about__benefits,
  .sg-about__steps,
  .sg-about__directions { grid-template-columns: 1fr; }
  .sg-about__equipment { padding: 20px; }
  .sg-object-gallery__header h2,
  .sg-client-review-note h2 { font-size: 24px; }
}
"""
css_text += "\n\n" + css_append
header_bytes_before = originals["site-header.php"]
router_bytes_before = originals["site-page-router.php"]
css_bytes_before = originals["css/internal-pages.css"]

# Preserve UTF-8 BOM if present.
def encode_like_original(text: str, original: bytes) -> bytes:
    payload = text.encode("utf-8")
    return (b"\xef\xbb\xbf" + payload) if original.startswith(b"\xef\xbb\xbf") else payload

header_after = encode_like_original(header_text, header_bytes_before)
router_after = encode_like_original(router_text, router_bytes_before)
css_after = encode_like_original(css_text, css_bytes_before)
new_files = {
    "site-page-router.php": router_after,
    "css/internal-pages.css": css_after,
    "site-header.php": header_after,
}
for path, raw in new_files.items():
    if raw == originals[path]:
        raise RuntimeError("No changes were produced for " + path)
    if path == "site-page-router.php":
        if "sg-object-gallery" not in router_text or "sg-about__lead" not in router_text:
            raise RuntimeError("Expected new catalog and company content was not inserted.")
    if path == "css/internal-pages.css" and MARKER not in router_text and "SG_SERVICE_COMPANY_VISUALS_20261207" not in css_text:
        raise RuntimeError("CSS marker missing.")

# Create and verify site-side backups before any write.
stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
backups = {}
for path in paths:
    safe = path.replace("/", "_")
    backup = f"private-backups/{safe}.{stamp}.{hashes[path][:10]}.bak"
    api.copy(path, backup)
    backup_hash = api.hash(backup).get("sha256")
    if backup_hash != hashes[path]:
        raise RuntimeError("Backup hash verification failed: " + backup)
    backups[path] = {"path": backup, "sha256_verified": backup_hash}

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
local_originals = {}
local_new = {}
for path in paths:
    key = path.replace("/", "_")
    local_originals[path] = out / (key + ".original")
    local_originals[path].write_bytes(originals[path])
    local_new[path] = out / (key + ".new")
    local_new[path].write_bytes(new_files[path])

# Apply compare-and-swap uploads. If one fails, restore earlier writes from local originals.
write_results = {}
written = []
try:
    for path in ["site-page-router.php", "css/internal-pages.css", "site-header.php"]:
        result = api.upload_file(
            path,
            local_new[path],
            overwrite=True,
            expected_target_sha256=hashes[path],
            create_parents=False,
        )
        current_hash = api.hash(path).get("sha256")
        expected_new_hash = hashlib.sha256(new_files[path]).hexdigest()
        if current_hash != expected_new_hash:
            raise RuntimeError("Read-back hash mismatch after upload: " + path)
        write_results[path] = {
            "bytes_before": len(originals[path]),
            "bytes_after": len(new_files[path]),
            "sha256_before": hashes[path],
            "sha256_after": current_hash,
            "upload": result,
        }
        written.append(path)
except Exception as exc:
    rollback_results = []
    for path in reversed(written):
        try:
            current_hash = api.hash(path).get("sha256")
            result = api.upload_file(
                path,
                local_originals[path],
                overwrite=True,
                expected_target_sha256=current_hash,
                create_parents=False,
            )
            rollback_results.append({"path": path, "restored": True, "result": result})
        except Exception as rollback_exc:
            rollback_results.append({"path": path, "restored": False, "error": type(rollback_exc).__name__})
    raise RuntimeError("Page update failed; rollback results: " + json.dumps(rollback_results)) from exc

# Verify image assets have absolute root paths in HTML and all generated images return HTTP 200.
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    results = {"desktop": {}, "mobile": {}}
    page_errors = []
    asset_http = []
    for mode, viewport in (("desktop", {"width": 1440, "height": 1100}), ("mobile", {"width": 390, "height": 844})):
        context = browser.new_context(viewport=viewport, device_scale_factor=1)
        page = context.new_page()
        page.on("pageerror", lambda e: page_errors.append(str(e)[:250]))
        for key, url in {
            "home": "https://stroy-garant1.ru/",
            "services": "https://stroy-garant1.ru/uslugi/",
            "about": "https://stroy-garant1.ru/o-kompanii/",
            "nested": "https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/",
        }.items():
            rec = {"url": url, "http": None, "issue": None}
            try:
                response = page.goto(url, wait_until="domcontentloaded", timeout=25000)
                rec["http"] = response.status if response else None
                page.wait_for_timeout(350)
                if rec["http"] != 200:
                    rec["issue"] = "http_not_200"
                # All mega-menu img src paths must be root-relative on every route.
                menu = page.locator(".mega-menu__photo-card img").evaluate_all(
                    """els=>els.map(i=>({src:i.getAttribute('src'),absolute:i.src}))"""
                )
                rec["mega_menu_image_count"] = len(menu)
                rec["mega_menu_root_relative_count"] = sum(1 for x in menu if isinstance(x.get("src"), str) and x["src"].startswith("/assets/"))
                if len(menu) != 16 or rec["mega_menu_root_relative_count"] != 16:
                    rec["issue"] = rec["issue"] or "mega_menu_image_paths_not_root_relative"
                # Confirm the eight shared asset URLs are available on every tested route.
                if key == "nested":
                    unique = sorted(set(x["absolute"] for x in menu if x.get("absolute")))
                    for asset_url in unique:
                        result = context.request.get(asset_url, timeout=15000)
                        asset_http.append({"url": asset_url, "status": result.status})
                        if result.status != 200:
                            rec["issue"] = rec["issue"] or "mega_menu_asset_http_error"
                if key == "services":
                    rec["service_grid_count"] = page.locator(".service-grid").count()
                    rec["service_card_count"] = page.locator(".service-grid .service-card").count()
                    rec["object_row_count"] = page.locator(".sg-object-gallery .sg-object-row").count()
                    rec["review_note_count"] = page.locator(".sg-client-review-note").count()
                    rec["placeholder_count"] = page.locator(".sg-fillable-slot").count()
                    rec["service_grid_columns"] = page.locator(".service-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns") if rec["service_grid_count"] else None
                    if rec["service_grid_count"] != 1 or rec["service_card_count"] != 8:
                        rec["issue"] = rec["issue"] or "service_grid_not_8_cards"
                    if rec["object_row_count"] != 20 or rec["review_note_count"] != 1:
                        rec["issue"] = rec["issue"] or "illustrative_object_rows_or_review_note_missing"
                    if rec["placeholder_count"] != 0:
                        rec["issue"] = rec["issue"] or "catalog_placeholder_remains"
                    rows = page.locator(".sg-object-row__image img").evaluate_all(
                        """els=>els.map(i=>({src:i.getAttribute('src'),absolute:i.src,alt:i.alt}))"""
                    )
                    rec["object_image_count"] = len(rows)
                    if len(rows) != 20 or not all((x.get("src") or "").startswith("/assets/illustrative-objects/") for x in rows):
                        rec["issue"] = rec["issue"] or "illustrative_image_paths_incomplete"
                    for image in rows:
                        r = context.request.get(image["absolute"], timeout=15000)
                        if r.status != 200:
                            rec["issue"] = rec["issue"] or "illustrative_image_http_error"
                    if mode == "desktop":
                        page.screenshot(path=str(out / "uslugi-after-desktop.png"), full_page=False)
                    else:
                        page.screenshot(path=str(out / "uslugi-after-mobile.png"), full_page=False)
                if key == "about":
                    rec["about_root_count"] = page.locator(".sg-about").count()
                    rec["about_h2_count"] = page.locator(".sg-about h2").count()
                    rec["about_placeholder_count"] = page.locator(".sg-fillable-slot").count()
                    rec["about_benefits_count"] = page.locator(".sg-about__benefit").count()
                    rec["about_steps_count"] = page.locator(".sg-about__steps li").count()
                    if rec["about_root_count"] != 1 or rec["about_h2_count"] < 4 or rec["about_placeholder_count"] != 0:
                        rec["issue"] = rec["issue"] or "about_content_missing_or_placeholder"
                    if mode == "desktop":
                        page.screenshot(path=str(out / "about-after-desktop.png"), full_page=True)
                    else:
                        page.screenshot(path=str(out / "about-after-mobile.png"), full_page=False)
                rec["horizontal_overflow"] = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
                if rec["horizontal_overflow"]:
                    rec["issue"] = rec["issue"] or "horizontal_overflow"
            except Exception as exc:
                rec["issue"] = type(exc).__name__ + ": " + str(exc)[:240]
            results[mode][key] = rec
        context.close()
    browser.close()

# Evaluate the complete QA matrix. The services/about pages are the primary content targets;
# homepage and one nested page are regression routes for mega-menu assets.
required = [(mode, key) for mode in ("desktop", "mobile") for key in ("home", "services", "about", "nested")]
failures = [{"mode": mode, "page": key, **results[mode][key]} for mode, key in required if results[mode][key].get("issue")]
if any(x["status"] != 200 for x in asset_http):
    failures.append({"type": "asset_http", "failures": [x for x in asset_http if x["status"] != 200]})

report = {
 "status": "success" if not failures and len(asset_http) == 8 else "validation_failed",
 "site": "https://stroy-garant1.ru",
 "preflight": {
   "handler_version": handler_meta.get("version") if isinstance(handler_meta,dict) else None,
   "site_files_api_reachable": True, "credentials_emitted": False,
   "database": db_state, "database_modified": False
 },
 "changes": write_results,
 "backups": backups,
 "mega_menu": {
   "relative_sources_before": relative_img_count,
   "root_relative_sources_after": 16,
   "asset_http_checks": asset_http
 },
 "services_page": {
   "category_cards": 8,
   "detailed_catalog_preserved": True,
   "illustrative_object_rows": 20,
   "review_note": "Authentic reviews and star ratings are not fabricated; genuine text and permissions are needed before publication."
 },
 "about_page": {
   "placeholder_sections_removed": True,
   "benefit_cards": 4,
   "process_steps": 4
 },
 "browser": results,
 "page_errors": page_errors,
 "failures": failures,
 "database_modified": False
}
(out / "site-catalog-about-mega-menu-update-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("SITE_CATALOG_ABOUT_UPDATE=" + report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2)[:30000])
if report["status"] != "success":
    raise RuntimeError("Final browser QA failed: " + json.dumps(failures,ensure_ascii=False)[:5000])
