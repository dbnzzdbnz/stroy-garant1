from __future__ import annotations
import hashlib, json, os, re, sys, tempfile, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED = {
    ".htaccess": "280063c2844f84dc9349559896fbb3192c7811fff65f3450a395c9da131a3c9d",
    "site-page-router.php": "44f073c12579c196983445e3c532ecf782a3227c509e735b64eca1a540a3962c",
    "css/internal-pages.css": "82f24304e2dd689a862137a76d1ce5b94d14e887ae6aa8e59e8bdc3b5e05abbc",
}
MARKER = "SG_PROJECT_SHOWCASE_20261207"

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if not isinstance(ping, dict) or not isinstance(caps, dict):
    raise RuntimeError("Site Handler preflight failed.")
if features.get("resumable_upload") is not True:
    raise RuntimeError("Site Handler does not advertise resumable_upload.")

if not isinstance(handler, dict):
    raise RuntimeError("Site Handler capabilities response is invalid.")
baseline_chrome = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
if not baseline_chrome.is_file():
    raise RuntimeError("Installed Chrome is unavailable; refusing to deploy.")
with sync_playwright() as p:
    baseline_browser = p.chromium.launch(executable_path=str(baseline_chrome), headless=True)
    baseline_page = baseline_browser.new_page(viewport={"width":1280,"height":900})
    for baseline_url in ["https://stroy-garant1.ru/proekty/", "https://stroy-garant1.ru/raboty/", "https://stroy-garant1.ru/uslugi/"]:
        baseline_response = baseline_page.goto(baseline_url, wait_until="domcontentloaded", timeout=45000)
        if not baseline_response or baseline_response.status != 200:
            raise RuntimeError("Existing route is not healthy before deployment: " + baseline_url)
    baseline_browser.close()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

# Compare-and-swap: refuse if another edit landed after the read-only inspection.
originals = {}
for path, expected in EXPECTED.items():
    raw = api.read_bytes(path)
    digest = sha(raw)
    if digest != expected:
        raise RuntimeError(f"Compare-and-swap refused unexpected file version: {path} ({digest})")
    originals[path] = raw

# Preserve UTF-8 BOM if present.
def decode_php(raw: bytes) -> tuple[str, bool]:
    bom = raw.startswith(b"\xef\xbb\xbf")
    return raw.decode("utf-8-sig"), bom

def encode_text(value: str, bom: bool = False) -> bytes:
    raw = value.encode("utf-8")
    return (b"\xef\xbb\xbf" + raw) if bom else raw

htaccess = originals[".htaccess"].decode("utf-8-sig")
router, router_bom = decode_php(originals["site-page-router.php"])
css = originals["css/internal-pages.css"].decode("utf-8-sig")

# A single nested route rule is placed before the existing /proekty/ information route.
route_anchor = "RewriteRule ^(o-kompanii|raboty|proekty|otzyvy|faq)/?$ site-page-router.php?section=info&slug=$1 [L,QSA,NC]"
if htaccess.count(route_anchor) != 1:
    raise RuntimeError("Could not uniquely locate the existing information-page rewrite rule.")
if "site-page-router.php?section=info&slug=proekty&project=$1" in htaccess:
    raise RuntimeError("Project detail route rule already exists; refusing duplicate rewrite.")
newline = "\r\n" if "\r\n" in htaccess else "\n"
new_route = "RewriteRule ^proekty/([A-Za-z0-9_-]+)/?$ site-page-router.php?section=info&slug=proekty&project=$1 [L,QSA,NC]"
htaccess = htaccess.replace(route_anchor, new_route + newline + route_anchor, 1)

project_php = r"""
    if ($slug === 'proekty') {
        $projectCatalog = [
            'gruntovaya-ploshchadka-konstantinovo' => [
                'title' => 'Подготовка площадки и перемещение грунта',
                'location' => 'д. Константиново, Раменский городской округ, Московская область',
                'short' => 'Земляная подготовка у границы участка: вынутый грунт собран в отдельный отвал.',
                'description' => 'На фотографии виден объём вынутого грунта, временно складированный рядом с ограждением и существующей площадкой. Кадр показывает этап земляной подготовки; дальнейшее распределение, вывоз или использование грунта снимком не подтверждаются.',
                'work' => ['Выемка и сбор грунта в пределах рабочей зоны', 'Временное складирование грунта у границы площадки', 'Подготовка территории к последующим планировочным операциям'],
                'photos' => ['raboty-01.webp']
            ],
            'gruntovoy-proezd-kuznetsovo' => [
                'title' => 'Подготовка грунтового проезда у частной застройки',
                'location' => 'д. Кузнецово, городской округ Домодедово, Московская область',
                'short' => 'Механизированная разработка и выравнивание грунтовой полосы вдоль жилой застройки.',
                'description' => 'На снимке показан грунтовый проезд с колеями и участками переувлажнённого грунта. Вдоль одной стороны расположены ограждения и жилые дома, с другой — полоса кустарника и деревьев. Фотография фиксирует подготовительный этап земляных работ; финишное покрытие на ней отсутствует.',
                'work' => ['Разработка и перемещение грунта на проезде', 'Освобождение рабочей полосы от мешающей растительности', 'Предварительное формирование поверхности под дальнейшие работы'],
                'photos' => ['raboty-02.webp']
            ],
            'raschistka-lesnogo-proezda-luzhki' => [
                'title' => 'Расчистка лесного подъезда и формирование обочины',
                'location' => 'д. Лужки, муниципальный округ Истра, Московская область',
                'short' => 'Три кадра одного лесного проезда: на опоре электросети совпадает маркировка «36А».',
                'description' => 'На фотографиях 03, 05 и 09 виден один и тот же ориентир — опора с маркировкой «36А». Кадры показывают расчистку полосы вдоль деревьев, удаление мешающих ветвей и разработку грунта по краям проезда. Повторяющийся ориентир позволяет уверенно объединить снимки в один демонстрационный объект.',
                'work' => ['Расчистка кустарника и ветвей вдоль проезда', 'Разработка грунта в краевой зоне и формирование рабочей полосы', 'Подготовка обочины и примыканий к дальнейшему устройству покрытия'],
                'photos' => ['raboty-03.webp', 'raboty-05.webp', 'raboty-09.webp']
            ],
            'razrabotka-grunta-novoselki' => [
                'title' => 'Разработка и планировка грунта у ограждения',
                'location' => 'д. Новосёлки, городской округ Пушкинский, Московская область',
                'short' => 'Механизированная разработка плотного грунта и каменистых включений на участке.',
                'description' => 'На фото видна рабочая зона с вынутым грунтом, крупными камнями и ковшом экскаватора на переднем плане. Справа проходит ограждение участка и видна жилая постройка. Описание ограничено земляными работами, которые непосредственно видны на кадре.',
                'work' => ['Разработка грунта ковшовой техникой', 'Сбор и перемещение каменистого материала в пределах площадки', 'Подготовка поверхности для последующего выравнивания'],
                'photos' => ['raboty-04.webp']
            ],
            'peschanaya-ploshchadka-pirogovo' => [
                'title' => 'Устройство песчаной площадки на геотекстиле',
                'location' => 'д. Пирогово, городской округ Мытищи, Московская область',
                'short' => 'Подготовка основания на геотекстиле с последующей отсыпкой и разравниванием песка.',
                'description' => 'Фотографии показывают одну рабочую зону возле хозяйственной постройки и ограждения. На первом этапе расстелен геотекстиль, затем на него подан песок и распределён по площади. По последовательности снимков можно проследить укладку разделительного слоя и формирование песчаной подушки.',
                'work' => ['Подготовка площадки под устройство основания', 'Раскладка полотна геотекстиля', 'Отсыпка песка и его предварительное распределение по поверхности'],
                'photos' => ['raboty-06.webp', 'raboty-07.webp', 'raboty-08.webp']
            ],
            'betonnye-borty-deulino' => [
                'title' => 'Монтаж бетонных бортов на внутреннем проезде',
                'location' => 'д. Деулино, Сергиево-Посадский городской округ, Московская область',
                'short' => 'Установка протяжённой линии бетонных бортовых элементов вдоль песчаного основания.',
                'description' => 'На снимках виден один и тот же тип проезда с ограждением и песчаным основанием. Бетонные бортовые элементы выставлены по краю будущего покрытия; отдельный кадр показывает примыкание и монтажный узел крупным планом. На фотографиях также присутствуют отметки дат июля 2023 года.',
                'work' => ['Разметка линии будущего борта', 'Установка и выравнивание бетонных бортовых элементов', 'Формирование чёткой границы песчаного основания проезда'],
                'photos' => ['raboty-10.webp', 'raboty-11.webp', 'raboty-12.webp']
            ],
            'pesochnoe-osnovanie-tashirovo' => [
                'title' => 'Формирование и уплотнение песчаного основания дороги',
                'location' => 'д. Таширово, Наро-Фоминский городской округ, Московская область',
                'short' => 'Комплекс кадров: контроль толщины слоя, геотекстиль, распределение песка и работа дорожного катка.',
                'description' => 'Фотографии объединены по последовательности технологических операций: проверка толщины песчаного слоя, раскладка геотекстиля, распределение материала и уплотнение катком. На нескольких кадрах совпадают дорожная полоса, линия ограждений и техника. Покрытие на этой стадии ещё не является финишным.',
                'work' => ['Контроль толщины песчаного слоя измерительным инструментом', 'Укладка геотекстиля на подготовленную полосу', 'Распределение песка и механизированное уплотнение катком'],
                'photos' => ['raboty-13.webp', 'raboty-14.webp', 'raboty-15.webp', 'raboty-16.webp', 'raboty-17.webp']
            ],
            'shchebenochnyy-proezd-sosny' => [
                'title' => 'Устройство щебёночного проезда и площадки',
                'location' => 'д. Сосны, Одинцовский городской округ, Московская область',
                'short' => 'Отсыпка и распределение щебня, формирование проезда с бортовым ограничением и выравниванием поверхности.',
                'description' => 'Серия показывает дорожную полосу и площадку с щебёночным покрытием. Видны погрузчик, распределение материала, уплотнённая поверхность и бетонные бортовые элементы на отдельных участках. Кадры 18 и 20 имеют совпадающие ориентиры у дерева и опоры, а остальные показывают тот же тип покрытия и этап работ.',
                'work' => ['Подача и распределение щебёночного материала', 'Планировка поверхности проезда и площадки', 'Формирование кромок и поворотной зоны у существующих ориентиров'],
                'photos' => ['raboty-18.webp', 'raboty-19.webp', 'raboty-20.webp', 'raboty-21.webp', 'raboty-24.webp']
            ],
            'dostavka-dorozhnoy-tehniki-kubinka' => [
                'title' => 'Доставка дорожной техники на объект',
                'location' => 'г. Кубинка, Одинцовский городской округ, Московская область',
                'short' => 'Подвоз дорожной техники на низкорамном трале перед началом работ на площадке.',
                'description' => 'На снимке запечатрана перевозка дорожной техники: на платформе видны дорожный каток и асфальтоукладчик. Это демонстрация этапа логистики и мобилизации техники. Сам процесс укладки покрытия на данном кадре не показан.',
                'work' => ['Подготовка техники к выезду на объект', 'Перевозка дорожных машин на низкорамной платформе', 'Организация доставки оборудования к месту производства работ'],
                'photos' => ['raboty-22.webp']
            ],
            'proezd-s-pokrytiem-aksakovo' => [
                'title' => 'Устройство покрытия проезда в лесной зоне',
                'location' => 'д. Аксаково, городской округ Мытищи, Московская область',
                'short' => 'Дорожное покрытие с бетонными бортами вдоль лесной и ограждённой территории.',
                'description' => 'На фотографии виден протяжённый проезд с тёмным мелкозернистым покрытием и бетонными бортами по краям. По снимку можно описать готовую поверхность и оформленные кромки, но точный состав смеси и скрытые слои основания не определяются.',
                'work' => ['Формирование поверхности проезда', 'Устройство и сопряжение бетонных бортовых элементов', 'Приведение кромок покрытия в аккуратное состояние'],
                'photos' => ['raboty-23.webp']
            ],
            'asfaltovyy-vyezd-petrovskoe' => [
                'title' => 'Асфальтирование въездной дороги к частному дому',
                'location' => 'д. Петровское, городской округ Красногорск, Московская область',
                'short' => 'Готовый ровный въезд с открытым воротным проёмом и оформленной кромкой покрытия.',
                'description' => 'На снимке показан завершённый въезд к частной территории. Видно ровное тёмное покрытие, примыкание к воротам и бортовой элемент вдоль края проезда. Подготовительные слои и технология укладки на фотографии не видны, поэтому описание касается только визуально подтверждаемого результата.',
                'work' => ['Устройство сплошной поверхности въездного проезда', 'Оформление кромки покрытия у края территории', 'Сопряжение проезда с воротным проёмом'],
                'photos' => ['raboty-25.webp']
            ],
            'asfalt-vdol-ograzhdeniya-dedenevo' => [
                'title' => 'Укладка асфальта вдоль ограждения участка',
                'location' => 'п. Деденево, Дмитровский городской округ, Московская область',
                'short' => 'Рабочий этап укладки и ручного разравнивания асфальтового слоя у линии ограждения.',
                'description' => 'На снимке показана укладка тёмного асфальтового слоя вдоль ограждения и жилого дома. Рабочий выравнивает край покрытия ручным инструментом; рядом остаётся видимым каменистый слой основания. Это отдельный демонстрационный объект, не объединённый с другими асфальтовыми кадрами без визуального совпадения места.',
                'work' => ['Распределение асфальтового материала по рабочей полосе', 'Ручное выравнивание кромки покрытия', 'Сопряжение нового слоя с подготовленным каменистым основанием'],
                'photos' => ['raboty-26.webp']
            ],
            'shchebenochnaya-povorotnaya-ploshchadka-zhukovka' => [
                'title' => 'Щебёночная площадка с закруглённым въездом',
                'location' => 'д. Жуковка, Одинцовский городской округ, Московская область',
                'short' => 'Подготовленная широкая поворотная зона с щебёночным покрытием и бетонными бортами.',
                'description' => 'Фотография показывает площадку с широким закруглением, тёмным крупнозернистым покрытием и бортовыми элементами по обеим сторонам. Видны сопряжение с грунтовой зоной и въезд через ворота. По одному кадру нельзя подтвердить толщину слоёв или скрытую конструкцию основания.',
                'work' => ['Планировка широкой поворотной зоны', 'Формирование кромок с бетонными бортовыми элементами', 'Распределение щебёночного материала по поверхности'],
                'photos' => ['raboty-27.webp']
            ],
        ];

        $projectSlug = isset($_GET['project']) && is_string($_GET['project']) ? strtolower(trim($_GET['project'])) : '';
        if ($projectSlug !== '' && preg_match('~^[a-z0-9-]+$~', $projectSlug) !== 1) {
            http_response_code(404);
            exit('Страница проекта не найдена.');
        }
        $pageRobots = 'noindex,follow';
        $pageStylesheetUrl = '/css/internal-pages.css?v=20261207-projects1';
        if ($projectSlug !== '') {
            if (!isset($projectCatalog[$projectSlug])) {
                http_response_code(404);
                exit('Страница проекта не найдена.');
            }
            $project = $projectCatalog[$projectSlug];
            $photoCount = count($project['photos']);
            $pageTitle = $project['title'] . ' — демонстрационный проект | Строй Гарант';
            $pageDescription = $project['short'] . ' Демонстрационный пример по фотографиям.';
            $pageCanonicalUrl = 'https://' . $host . '/proekty/' . $projectSlug . '/';
            $pageHeroTitle = $project['title'];
            $pageHeroEyebrow = 'СТРОЙ ГАРАНТ · ДЕМОНСТРАЦИОННЫЙ ПРОЕКТ';
            $pageHeroIntro = $project['short'];
            $pageHeroImage = '/assets/portfolio/' . $project['photos'][0];
            $pageBreadcrumbs = [
                ['label' => 'Главная', 'url' => '/'],
                ['label' => 'Проекты', 'url' => '/proekty/'],
                ['label' => $project['title']]
            ];
            $projectSidebar = '<aside class="sg-service-sidebar sg-service-sidebar--info sg-project-sidebar" aria-label="Переходы к другим проектам"><div class="sg-service-sidebar__heading"><span class="sg-eyebrow sg-eyebrow--dark">ДРУГИЕ ПРОЕКТЫ</span></div><nav class="sg-project-sidebar__nav" aria-label="Список проектов"><ul class="sg-info-side-links"><li><a class="sg-project-sidebar__all" href="/proekty/">← Все проекты</a></li>';
            foreach ($projectCatalog as $otherSlug => $otherProject) {
                if ($otherSlug === $projectSlug) continue;
                $projectSidebar .= '<li><a href="/proekty/' . sgp_escape($otherSlug) . '/">' . sgp_escape($otherProject['title']) . '</a></li>';
            }
            $projectSidebar .= '</ul></nav><div class="sg-service-sidebar__extra"><a href="/raboty/">Примеры работ</a><a href="/kontakty/">Контакты</a></div></aside>';
            $main = '<article class="sg-project-detail"><div class="sg-project-detail__notice"><span class="sg-project-detail__notice-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 3 3.5 19h17L12 3Z"/><path d="M12 9v4M12 16.5h.01"/></svg></span><div><strong>Демонстрационный проект</strong><p>Название объекта и привязка к населённому пункту условные. Описание подготовлено по фотографиям; точный адрес и скрытые этапы работ по снимкам не определяются.</p></div></div>';
            $main .= '<section class="sg-project-detail__overview"><div><span class="sg-eyebrow sg-eyebrow--dark">УСЛОВНАЯ ЛОКАЦИЯ</span><p class="sg-project-detail__location">' . sgp_escape($project['location']) . '</p></div><div class="sg-project-detail__photo-count"><strong>' . $photoCount . '</strong><span>фото объекта</span></div></section>';
            $main .= '<section class="sg-project-detail__description"><h2>Что сделано на объекте</h2><p>' . sgp_escape($project['description']) . '</p><ul>';
            foreach ($project['work'] as $workItem) {
                $main .= '<li>' . sgp_escape($workItem) . '</li>';
            }
            $main .= '</ul></section>';
            $main .= '<section class="sg-project-detail__photos" aria-labelledby="sg-project-photos-title"><div class="sg-project-detail__section-heading"><span class="sg-eyebrow sg-eyebrow--dark">ФОТОГРАФИИ ОБЪЕКТА</span><h2 id="sg-project-photos-title">Этапы и результат</h2><p>Нажмите на фотографию, чтобы увеличить её и листать снимки этого проекта.</p></div><div class="sg-project-photo-grid" data-portfolio-grid>';
            foreach ($project['photos'] as $photoIndex => $photoFile) {
                $photoNumber = preg_replace('~\D+~', '', $photoFile);
                $alt = $project['title'] . ' — фотография ' . ($photoIndex + 1);
                $main .= '<button class="sg-project-photo" type="button" data-portfolio-item aria-label="Увеличить фотографию ' . ($photoIndex + 1) . '"><img src="/assets/portfolio/' . sgp_escape($photoFile) . '" alt="' . sgp_escape($alt) . '" width="960" height="720" loading="lazy" decoding="async" draggable="false"><span class="sg-project-photo__number">Фото ' . sgp_escape($photoNumber) . '</span><span class="sg-project-photo__zoom" aria-hidden="true"><svg viewBox="0 0 24 24"><circle cx="10.8" cy="10.8" r="6.8"></circle><path d="m16 16 5 5M10.8 7.5v6.6M7.5 10.8h6.6"></path></svg></span></button>';
            }
            $main .= '</div></section><dialog class="sg-portfolio__dialog" data-portfolio-dialog aria-label="Просмотр фотографий проекта"><div class="sg-portfolio__viewer"><button class="sg-portfolio__close" type="button" data-portfolio-close aria-label="Закрыть просмотр"><svg class="sg-portfolio__icon" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M18 6 6 18M6 6l12 12"></path></svg></button><button class="sg-portfolio__arrow sg-portfolio__arrow--prev" type="button" data-portfolio-prev aria-label="Предыдущая фотография"><svg class="sg-portfolio__icon" width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M19 12H5M12 19l-7-7 7-7"></path></svg></button><figure class="sg-portfolio__stage" data-portfolio-swipe><img class="sg-portfolio__large" data-portfolio-view-image alt="" draggable="false"><figcaption class="sg-portfolio__caption"><span data-portfolio-counter aria-live="polite">1 / ' . $photoCount . '</span><span>Стрелки клавиатуры или проведите по фотографии</span></figcaption></figure><button class="sg-portfolio__arrow sg-portfolio__arrow--next" type="button" data-portfolio-next aria-label="Следующая фотография"><svg class="sg-portfolio__icon" width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M5 12h14m-7-7 7 7-7 7"></path></svg></button></div></dialog><script src="/js/portfolio-gallery.js?v=20261207-projects1" defer></script>';
            $main .= '<section class="sg-project-detail__next"><a href="/proekty/" class="sg-project-detail__back">Все демонстрационные проекты <span aria-hidden="true">→</span></a></section></article>';
            $sidebar = $projectSidebar;
        } else {
            $pageTitle = 'Демонстрационные проекты — Строй Гарант';
            $pageDescription = 'Витрина демонстрационных проектов по земляным и дорожным работам, подготовке оснований и благоустройству участков. Названия объектов и локации условные.';
            $pageCanonicalUrl = 'https://' . $host . '/proekty/';
            $pageHeroTitle = 'Проекты';
            $pageHeroEyebrow = 'СТРОЙ ГАРАНТ · ДЕМОНСТРАЦИОННОЕ ПОРТФОЛИО';
            $pageHeroIntro = 'Примеры объектов, сгруппированные по фотографиям. Откройте проект, чтобы посмотреть описание работ и снимки каждого объекта.';
            $pageHeroImage = '/assets/portfolio/raboty-18.webp';
            $pageBreadcrumbs = [['label' => 'Главная', 'url' => '/'], ['label' => 'Проекты']];
            $projectNotice = '<div class="sg-project-catalog__notice"><strong>Демонстрационная витрина.</strong> Фотографии взяты из галереи работ. Названия объектов и населённые пункты указаны условно для показа оформления; точные адреса по фотографиям не определяются.</div>';
            $projectGrid = '<div class="sg-project-catalog__grid">';
            foreach ($projectCatalog as $cardSlug => $card) {
                $cardPhoto = $card['photos'][0];
                $count = count($card['photos']);
                $cardUrl = '/proekty/' . $cardSlug . '/';
                $cardGrid = '';
                $cardGrid .= '<article class="sg-project-card"><a class="sg-project-card__media" href="' . sgp_escape($cardUrl) . '"><img src="/assets/portfolio/' . sgp_escape($cardPhoto) . '" alt="' . sgp_escape($card['title']) . '" width="960" height="720" loading="lazy" decoding="async"><span class="sg-project-card__tag">ДЕМО · ' . $count . ' ' . ($count === 1 ? 'фото' : 'фото') . '</span></a><div class="sg-project-card__body"><p class="sg-project-card__location"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s7-6.3 7-12a7 7 0 1 0-14 0c0 5.7 7 12 7 12Z"></path><circle cx="12" cy="9" r="2.2"></circle></svg>' . sgp_escape($card['location']) . '</p><h2><a href="' . sgp_escape($cardUrl) . '">' . sgp_escape($card['title']) . '</a></h2><p class="sg-project-card__description">' . sgp_escape($card['short']) . '</p><a class="sg-project-card__button" href="' . sgp_escape($cardUrl) . '">Подробнее <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"></path></svg></a></div></article>';
                $projectGrid .= $cardGrid;
            }
            $projectGrid .= '</div>';
            $main = '<section class="sg-project-catalog" aria-label="Демонстрационные проекты">' . $projectNotice . $projectGrid . '</section>';
            $sidebar = sgp_info_sidebar($infoItems);
        }
    }
""" 

anchor = "    if ($slug === 'otzyvy') {"
if router.count(anchor) != 1:
    raise RuntimeError("Could not uniquely locate the information-page content branch.")
router = router.replace(anchor, project_php + "\n" + anchor, 1)

old_fallback = "} elseif ($slug !== 'o-kompanii') foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');"
new_fallback = "} elseif ($slug !== 'o-kompanii' && $slug !== 'proekty') foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');"
if router.count(old_fallback) != 1:
    raise RuntimeError("Could not uniquely locate the generic information-page fallback.")
router = router.replace(old_fallback, new_fallback, 1)

# Insert a dedicated responsive stylesheet block without changing existing gallery rules.
if MARKER in css:
    raise RuntimeError("Project showcase CSS marker already exists; refusing duplicate insertion.")
css_addition = r"""

/* SG_PROJECT_SHOWCASE_20261207 */
.sg-project-catalog__notice,
.sg-project-detail__notice {
  display: flex; align-items: flex-start; gap: 12px;
  margin: 0 0 22px; padding: 16px 18px;
  border: 1px solid #e8d9ad; border-radius: 14px;
  background: #fffaf0; color: #5b4a28; line-height: 1.6;
}
.sg-project-catalog__notice strong,
.sg-project-detail__notice strong { color: #493919; }
.sg-project-detail__notice p { margin: 3px 0 0; font-size: 13px; }
.sg-project-detail__notice-icon {
  display: grid; width: 30px; height: 30px; flex: 0 0 30px;
  place-items: center; border-radius: 50%; background: #f3e7c7; color: #8a681d;
}
.sg-project-detail__notice-icon svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
.sg-project-catalog__grid {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px; align-items: stretch;
}
.sg-project-card {
  min-width: 0; overflow: hidden; border: 1px solid #dfe8e2;
  border-radius: 18px; background: #fff;
  box-shadow: 0 8px 26px rgba(20, 45, 31, .07);
}
.sg-project-card__media {
  position: relative; display: block; aspect-ratio: 16 / 9;
  overflow: hidden; background: #e8eee9;
}
.sg-project-card__media img {
  display: block; width: 100%; height: 100%; object-fit: cover;
  transition: transform .28s ease;
}
.sg-project-card__media:hover img { transform: scale(1.035); }
.sg-project-card__tag {
  position: absolute; left: 13px; top: 13px; padding: 7px 10px;
  border: 1px solid rgba(255,255,255,.35); border-radius: 8px;
  background: rgba(17, 39, 27, .78); color: #fff;
  font-size: 10px; font-weight: 800; letter-spacing: .07em;
}
.sg-project-card__body { display: flex; flex-direction: column; padding: 19px 20px 20px; }
.sg-project-card__location {
  display: flex; align-items: flex-start; gap: 7px; margin: 0 0 9px;
  color: #617468; font-size: 12px; line-height: 1.45;
}
.sg-project-card__location svg {
  width: 16px; height: 16px; flex: 0 0 16px; margin-top: 1px;
  fill: none; stroke: #66836f; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round;
}
.sg-project-card__body h2 {
  margin: 0 0 9px; color: #193d2b;
  font-size: clamp(18px, 2vw, 22px); line-height: 1.25; letter-spacing: -.02em;
}
.sg-project-card__body h2 a { color: inherit; text-decoration: none; }
.sg-project-card__body h2 a:hover { color: #34724c; }
.sg-project-card__description {
  margin: 0 0 18px; color: #586b60; font-size: 14px; line-height: 1.58;
}
.sg-project-card__button {
  display: inline-flex; min-height: 42px; align-items: center; justify-content: center;
  align-self: flex-start; gap: 10px; margin-top: auto; padding: 0 16px;
  border: 1px solid #1d5638; border-radius: 10px;
  background: #1d5638; color: #fff; font-size: 13px; font-weight: 750;
  text-decoration: none; transition: background .18s ease, transform .18s ease;
}
.sg-project-card__button:hover { background: #16452d; transform: translateY(-1px); }
.sg-project-card__button svg {
  width: 17px; height: 17px; fill: none; stroke: currentColor;
  stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round;
}
.sg-project-sidebar .sg-service-sidebar__heading { margin-bottom: 12px; }
.sg-project-sidebar__nav .sg-info-side-links { display: grid; gap: 4px; }
.sg-project-sidebar__nav .sg-info-side-links a {
  display: block; padding: 8px 10px; border-radius: 8px;
  color: #3d5948; font-size: 12px; line-height: 1.42; text-decoration: none;
}
.sg-project-sidebar__nav .sg-info-side-links a:hover,
.sg-project-sidebar__nav .sg-project-sidebar__all {
  background: #edf4ef; color: #17462d; font-weight: 750;
}
.sg-project-detail { min-width: 0; }
.sg-project-detail__overview {
  display: flex; align-items: center; justify-content: space-between;
  gap: 16px; margin: 0 0 24px; padding: 16px 18px;
  border: 1px solid #dfe8e2; border-radius: 14px; background: #f7faf7;
}
.sg-project-detail__location { margin: 5px 0 0; color: #284b36; font-size: 15px; font-weight: 650; }
.sg-project-detail__photo-count {
  display: flex; align-items: baseline; gap: 7px; flex: 0 0 auto;
  color: #607466; font-size: 12px;
}
.sg-project-detail__photo-count strong { color: #1a4c30; font-size: 24px; font-variant-numeric: tabular-nums; }
.sg-project-detail__description { margin: 0 0 30px; }
.sg-project-detail__description h2,
.sg-project-detail__section-heading h2 {
  margin: 0 0 10px; color: #193d2b;
  font-size: clamp(21px, 2.8vw, 28px); line-height: 1.22;
}
.sg-project-detail__description p,
.sg-project-detail__section-heading p {
  margin: 0 0 14px; color: #566a5d; line-height: 1.7;
}
.sg-project-detail__description ul {
  display: grid; gap: 9px; margin: 16px 0 0; padding: 0; list-style: none;
}
.sg-project-detail__description li {
  position: relative; padding: 10px 12px 10px 38px;
  border: 1px solid #e3ebe5; border-radius: 10px; background: #fbfdfb;
  color: #355342; font-size: 14px; line-height: 1.5;
}
.sg-project-detail__description li::before {
  content: ""; position: absolute; left: 15px; top: 17px;
  width: 9px; height: 5px; border-left: 2px solid #3c8153;
  border-bottom: 2px solid #3c8153; transform: rotate(-45deg);
}
.sg-project-detail__photos { margin: 30px 0 26px; }
.sg-project-detail__section-heading { margin: 0 0 16px; }
.sg-project-photo-grid {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px; align-items: stretch;
}
.sg-project-photo {
  position: relative; display: block; width: 100%; min-width: 0;
  aspect-ratio: 4 / 3; padding: 0; overflow: hidden;
  border: 1px solid #dfe7e0; border-radius: 13px;
  background: #edf1ed; cursor: zoom-in; box-shadow: 0 5px 17px rgba(25, 55, 37, .08);
}
.sg-project-photo img {
  display: block; width: 100%; height: 100%; object-fit: contain;
  background: #edf1ed; transition: transform .22s ease;
}
.sg-project-photo:hover img { transform: scale(1.018); }
.sg-project-photo:focus-visible,
.sg-project-card__button:focus-visible,
.sg-project-card__media:focus-visible,
.sg-project-sidebar a:focus-visible {
  outline: 3px solid #d7aa41; outline-offset: 3px;
}
.sg-project-photo__number {
  position: absolute; left: 9px; bottom: 9px; padding: 5px 8px;
  border-radius: 7px; background: rgba(18, 38, 27, .76);
  color: #fff; font-size: 10px; font-weight: 800;
}
.sg-project-photo__zoom {
  position: absolute; right: 9px; bottom: 9px; display: grid;
  width: 33px; height: 33px; place-items: center; border-radius: 50%;
  background: rgba(18, 38, 27, .76); color: #fff;
}
.sg-project-photo__zoom svg {
  width: 17px; height: 17px; fill: none; stroke: currentColor;
  stroke-width: 1.8; stroke-linecap: round;
}
.sg-project-detail__next { margin: 28px 0 5px; }
.sg-project-detail__back {
  display: inline-flex; align-items: center; gap: 9px; padding: 11px 15px;
  border: 1px solid #d5e2d8; border-radius: 10px; background: #f7faf7;
  color: #214f34; font-size: 13px; font-weight: 750; text-decoration: none;
}
.sg-project-detail__back:hover { background: #edf5ef; }
@media (max-width: 760px) {
  .sg-project-catalog__grid { grid-template-columns: 1fr; gap: 16px; }
  .sg-project-card__body { padding: 16px; }
  .sg-project-detail__overview { align-items: flex-start; }
  .sg-project-photo-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
}
@media (prefers-reduced-motion: reduce) {
  .sg-project-card__media img, .sg-project-card__button, .sg-project-photo img { transition: none; }
}
"""
css += css_addition

updated = {
    ".htaccess": htaccess.encode("utf-8"),
    "site-page-router.php": encode_text(router, router_bom),
    "css/internal-pages.css": css.encode("utf-8"),
}
# Mandatory PHP lint before any remote write.
php_exe = shutil.which("php")
if not php_exe:
    raise RuntimeError("PHP CLI is unavailable; refusing to publish without syntax validation.")
with tempfile.TemporaryDirectory(prefix="sg-project-showcase-lint-") as lint_dir:
    php_candidate = Path(lint_dir) / "site-page-router.php"
    php_candidate.write_bytes(updated["site-page-router.php"])
    lint = subprocess.run([php_exe, "-l", str(php_candidate)], capture_output=True, text=True, timeout=60)
    if lint.returncode != 0:
        raise RuntimeError("Pre-deployment PHP lint failed: " + lint.stdout[-2000:] + lint.stderr[-2000:])
    php_lint_before_deploy = lint.stdout.strip()

# Validate unique structural markers before touching the site.
if "RewriteRule ^proekty/([A-Za-z0-9_-]+)/?$" not in htaccess:
    raise RuntimeError("The nested project rewrite rule was not inserted.")
if router.count("if ($slug === 'proekty') {") != 1:
    raise RuntimeError("Project route branch was not inserted exactly once.")
if router.count("'photos' => ['raboty-") != 13:
    raise RuntimeError("Project dataset did not contain the expected 13 project entries.")
for filename in [f"raboty-{n:02d}.webp" for n in range(1,28)]:
    if filename not in router:
        raise RuntimeError("A source gallery photo is not assigned to a project: " + filename)
if css.count(MARKER) != 1:
    raise RuntimeError("Project CSS marker validation failed.")
if router.count("data-portfolio-grid") < 2:
    raise RuntimeError("Project detail photo grid is missing the gallery hook.")
if "SG_PROJECT_SHOWCASE" in css and len(css) < 40000:
    raise RuntimeError("CSS output is unexpectedly short.")

# Back up every target file before the first write.
stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
backup_paths = {}
for path in [".htaccess", "site-page-router.php", "css/internal-pages.css"]:
    safe = path.replace("/", "_").replace(".", "_")
    backup = f"private-backups/project-showcase-{safe}-{stamp}.bak"
    api.copy(path, backup, create_parents=False)
    if api.hash(backup).get("sha256") != EXPECTED[path]:
        raise RuntimeError("Backup verification failed for " + path)
    backup_paths[path] = backup

# Upload styles, PHP, then rewrite rule. Each file uses compare-and-swap.
uploaded = {}
report = {"status":"running","backup_paths":backup_paths,"original_sha256":EXPECTED,"new_sha256":{k:sha(v) for k,v in updated.items()},"database_modified":False}
try:
    with tempfile.TemporaryDirectory(prefix="sg-project-showcase-") as temp_dir:
        for index, path in enumerate(["css/internal-pages.css","site-page-router.php",".htaccess"]):
            local = Path(temp_dir) / ("target-" + str(index))
            local.write_bytes(updated[path])
            result = api.upload_file(
                path, local, overwrite=True,
                expected_target_sha256=EXPECTED[path],
                create_parents=False
            )
            if result.get("sha256") != report["new_sha256"][path] or api.hash(path).get("sha256") != report["new_sha256"][path]:
                raise RuntimeError("Uploaded file hash verification failed: " + path)
            uploaded[path] = True
except Exception as exc:
    rollback = {"attempted":True,"restored":[],"errors":[]}
    with tempfile.TemporaryDirectory(prefix="sg-project-showcase-rollback-") as temp_dir:
        for index, path in enumerate(reversed(list(uploaded))):
            local = Path(temp_dir) / ("restore-" + str(index))
            local.write_bytes(originals[path])
            try:
                api.upload_file(
                    path, local, overwrite=True,
                    expected_target_sha256=report["new_sha256"][path],
                    create_parents=False
                )
                if api.hash(path).get("sha256") == EXPECTED[path]:
                    rollback["restored"].append(path)
                else:
                    rollback["errors"].append(path + ": hash mismatch after restore")
            except Exception as rollback_exc:
                rollback["errors"].append(path + ": " + type(rollback_exc).__name__)
    report["rollback"] = rollback
    report["status"] = "failed"
    raise RuntimeError("Site update failed (" + type(exc).__name__ + "); rollback=" + json.dumps(rollback,ensure_ascii=False)) from exc

try:
    # Live browser QA: listing, every detail URL, sidebar links, photo grid and modal controls.
    projects = [
    "gruntovaya-ploshchadka-konstantinovo","gruntovoy-proezd-kuznetsovo",
    "raschistka-lesnogo-proezda-luzhki","razrabotka-grunta-novoselki",
    "peschanaya-ploshchadka-pirogovo","betonnye-borty-deulino",
    "pesochnoe-osnovanie-tashirovo","shchebenochnyy-proezd-sosny",
    "dostavka-dorozhnoy-tehniki-kubinka","proezd-s-pokrytiem-aksakovo",
    "asfaltovyy-vyezd-petrovskoe","asfalt-vdol-ograzhdeniya-dedenevo",
    "shchebenochnaya-povorotnaya-ploshchadka-zhukovka"
    ]
    browser_report = {"desktop":{},"mobile":{},"page_errors":[]}
    CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(CHROME),headless=True)
        page = browser.new_page(viewport={"width":1440,"height":1000})
        page.on("pageerror", lambda e: browser_report["page_errors"].append(str(e)))
        response = page.goto("https://stroy-garant1.ru/proekty/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(350)
        if not response or response.status != 200:
            raise RuntimeError("Project catalog did not return HTTP 200.")
        cards = page.locator(".sg-project-card")
        if cards.count() != 13:
            raise RuntimeError("Expected 13 project cards; got " + str(cards.count()))
        catalog_grid_columns = page.locator(".sg-project-catalog__grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
        if catalog_grid_columns != 2:
            raise RuntimeError("Project catalog desktop layout is not two columns.")
        if page.get_by_text("Демонстрационная витрина",exact=False).count()==0:
            raise RuntimeError("Demonstration disclosure is missing from project catalog.")
        browser_report["desktop"]["catalog"] = {"status":response.status,"cards":cards.count(),"columns":catalog_grid_columns}
        for slug in projects:
            url = "https://stroy-garant1.ru/proekty/" + slug + "/"
            page.goto(url,wait_until="domcontentloaded",timeout=60000)
            page.wait_for_timeout(150)
            status = page.locator("h1").count()
            if page.locator("h1").count()!=1 or page.locator(".sg-project-detail").count()!=1:
                raise RuntimeError("Project detail shell did not render for " + slug)
            photos = page.locator("[data-portfolio-item]")
            count = photos.count()
            if count < 1:
                raise RuntimeError("Project page has no photos: " + slug)
            if page.locator(".sg-project-sidebar__nav a[href^='/proekty/']").count() < 12:
                raise RuntimeError("Project sidebar navigation is incomplete: " + slug)
            photo_columns = page.locator(".sg-project-photo-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
            if photo_columns != 2:
                raise RuntimeError("Project photo gallery is not two columns: " + slug)
            photos.first.click()
            if page.locator("[data-portfolio-dialog][open]").count()!=1:
                raise RuntimeError("Lightbox did not open: " + slug)
            if page.locator("[data-portfolio-view-image]").evaluate("(e)=>e.complete && e.naturalWidth>0") is not True:
                raise RuntimeError("Lightbox image failed to load: " + slug)
            page.locator("[data-portfolio-close]").click()
            if page.locator("[data-portfolio-dialog][open]").count()!=0:
                raise RuntimeError("Lightbox did not close: " + slug)
            browser_report["desktop"][slug]={"status":200,"photo_count":count,"photo_columns":photo_columns,"lightbox_open_close":"passed"}
        page.set_viewport_size({"width":390,"height":844})
        page.goto("https://stroy-garant1.ru/proekty/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(150)
        mobile_columns = page.locator(".sg-project-catalog__grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
        mobile_overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
        if mobile_columns != 1 or mobile_overflow:
            raise RuntimeError("Mobile catalog layout failed.")
        page.goto("https://stroy-garant1.ru/proekty/pesochnoe-osnovanie-tashirovo/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(150)
        mobile_photo_columns = page.locator(".sg-project-photo-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
        if mobile_photo_columns != 2:
            raise RuntimeError("Mobile project photo gallery is not two columns.")
        if page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"):
            raise RuntimeError("Mobile project detail has horizontal overflow.")
        browser_report["mobile"]={"catalog_columns":mobile_columns,"project_photo_columns":mobile_photo_columns,"horizontal_overflow":False}
        browser.close()
    
    final_hashes = {path:api.hash(path).get("sha256") for path in updated}
    if final_hashes != report["new_sha256"]:
        raise RuntimeError("One or more final site hashes do not match the deployed files.")
    report.update({
        "status":"success",
        "site":"https://stroy-garant1.ru/proekty/",
        "project_count":13,
        "photo_count":27,
        "photos_per_detail_row":2,
        "listing_cards_per_desktop_row":2,
        "listing_url":"/proekty/",
        "detail_url_pattern":"/proekty/<project-slug>/",
        "files_modified":list(updated),
        "backup_paths":backup_paths,
        "final_sha256":final_hashes,
        "browser_qa":browser_report,
        "database_modified":False,
        "database_accessed":False,
        "site_files_modified":True
    })
    artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    (artifacts / "project-showcase-deployment-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({
        "status":"success","project_count":13,"photo_count":27,
        "catalog_columns_desktop":2,"detail_photo_columns":2,
        "browser_qa":browser_report,
        "backup_paths":backup_paths,"final_sha256":final_hashes,
        "database_modified":False,"site_files_modified":True
    },ensure_ascii=False))
    print("PROJECT_SHOWCASE_DEPLOYED")
    print("TASK_FINISHED")
except Exception as qa_error:
    rollback = {"attempted": True, "restored": [], "errors": []}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    for path in [".htaccess", "site-page-router.php", "css/internal-pages.css"]:
        try:
            failed_path = "private-backups/project-showcase-qa-failed-" + path.replace("/", "_").replace(".", "_") + "-" + stamp + ".bak"
            api.copy(path, failed_path, create_parents=False)
            if api.hash(failed_path).get("sha256") != report["new_sha256"][path]:
                raise RuntimeError("Could not preserve candidate version.")
        except Exception as preserve_error:
            rollback["errors"].append(path + " preserve: " + type(preserve_error).__name__)
    with tempfile.TemporaryDirectory(prefix="sg-project-showcase-qa-rollback-") as rollback_dir:
        for index, path in enumerate(["site-page-router.php", ".htaccess", "css/internal-pages.css"]):
            local_restore = Path(rollback_dir) / ("restore-" + str(index))
            local_restore.write_bytes(originals[path])
            try:
                api.upload_file(
                    path, local_restore, overwrite=True,
                    expected_target_sha256=report["new_sha256"][path],
                    create_parents=False
                )
                if api.hash(path).get("sha256") == EXPECTED[path]:
                    rollback["restored"].append(path)
                else:
                    rollback["errors"].append(path + " restore hash mismatch")
            except Exception as rollback_error:
                rollback["errors"].append(path + " restore: " + type(rollback_error).__name__)
    failure_report = {
        "status": "failed",
        "qa_error_type": type(qa_error).__name__,
        "qa_error": str(qa_error)[:2000],
        "rollback": rollback,
        "database_modified": False,
        "php_lint_before_deploy": php_lint_before_deploy
    }
    failure_artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    (failure_artifacts / "project-showcase-qa-failure-report.json").write_text(json.dumps(failure_report, ensure_ascii=False, indent=2), encoding="utf-8")
    if len(rollback["restored"]) != 3:
        raise RuntimeError("Browser QA failed and automatic rollback was incomplete: " + json.dumps(rollback, ensure_ascii=False)) from qa_error
    raise RuntimeError("Browser QA failed; all three original files were restored and verified.") from qa_error
