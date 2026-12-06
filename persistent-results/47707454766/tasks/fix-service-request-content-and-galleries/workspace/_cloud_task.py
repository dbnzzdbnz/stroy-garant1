from __future__ import annotations
import os, sys, re, json, hashlib, datetime, traceback
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru"
TARGET = SITE + "/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukladka-rulonnogo-gazona/"
URLS = ["https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/vertikalnoe-proektirovanie/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-avtopoliva/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-lesnykh-uchastkov/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/eskiznyy-proekt/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/generalnyy-plan/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-podpornykh-stenok/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/landshaftnoe-osveshchenie/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/plan-pokrytiy/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/landshaftnyy-arkhitektor/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-livnevoy-kanalizatsii/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/dendroplan/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-malykh-arkhitekturnykh-form/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/geoplastika/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/3d-vizualizatsiya/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-drenazhnykh-sistem/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/tekhnicheskiy-proekt-blagoustroystva-uchastka/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/drugie-uslugi/tseny-na-landshaftnyy-dizayn/","https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/drugie-uslugi/landshaftnoe-osveshchenie-uchastka/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-traktorom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-mini-traktorom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-uchastka-pod-gazon/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-pod-ogorod/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-s-vyravnivaniem-zemli/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/kultivatsiya-zemli/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-motoblokom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/obustroystvo-gazona/ustroystvo-posevnogo-gazona/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukladka-rulonnogo-gazona/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukhod-za-gazonom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/obustroystvo-gazona/gazon-pod-klyuch/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/podnyatie-zemelnogo-uchastka/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/otsypka-uchastka-gruntom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/rulonnyy-gazon/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/vyravnivanie-uchastka/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/vyravnivanie-zemli-motoblokom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/vyravnivanie-uchastka-traktorom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/tseny-na-vyravnivanie-uchastka/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/kopka-transhei/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/zemlyanye-raboty-vruchnuyu/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/podgotovka-pochvy-pod-gazon/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/ustroystvo-drenazha/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/drenazh-vokrug-doma/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/osushenie-uchastka/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/drenazh-fundamenta/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/koltsevoy-drenazh-vokrug-doma/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/montazh-sistemy-avtopoliva/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/avtopoliv-gazona/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/montazh-livnevoy-kanalizatsii/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/montazh-vodostokov/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/montazh-vodootvodnykh-lotkov/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/obustroystvo-kanavy/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/dopolnitelnye-raboty/novogodnee-osveshchenie-zagorodnogo-doma/","https://stroy-garant1.ru/uslugi/ozelenenie/posadka-rasteniy/posadka-derevev/","https://stroy-garant1.ru/uslugi/ozelenenie/posadka-rasteniy/posadka-krupnomerov/","https://stroy-garant1.ru/uslugi/ozelenenie/posadka-rasteniy/posadka-khvoynykh-rasteniy/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/moshchenie-trotuarnoy-plitki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-trotuarnoy-plitki-na-gotovoe-osnovanie/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/moshchenie-dorozhek-s-ustroystvom-peschanogo-osnovaniya/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-plitki-s-nezhyostkim-osnovaniem/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-trotuarnoy-plitki-na-betonnoe-osnovanie/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/moshchenie-parkovki-s-podgotovkoy-kapitalnogo-osnovaniya/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-bordyurnogo-kamnya/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-dorozhnogo-bordyura/","https://stroy-garant1.ru/uslugi/blagoustroystvo/moshchenie-i-plitka/tsena-ukladki-trotuarnoy-plitki-za-m2/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/shcheben-i-graviy/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/betonnaya-otmostka/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/ustroystvo-uteplyonnoy-otmostki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-lentochnogo-fundamenta/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-plity-fundamenta/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-svayno-vintovogo-fundamenta/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-tsokolnogo-etazha/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/myagkaya-otmostka-vokrug-doma/","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-pod-mashinu/","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-iz-bu-dorozhnykh-plit/","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/stoyanka-iz-shchebnya/","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-iz-betona/","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/ploshchadka-pod-avtomobil-iz-trotuarnoy-plitki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/ekoparkovka-iz-gazonnoy-reshyotki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/ustroystvo-zaezda-na-uchastok/","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/ukladka-dorozhek-na-dache/","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-shchebnya/","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-spilov-dereva/","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-betona/","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-dosok/","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/sadovye-dorozhki-iz-bruschatki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/ukladka-dorozhek-iz-plitki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ustanovka-zaborov-pod-klyuch/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/zabory-iz-profnastila/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/kirpichnye-zabory/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/zabory-iz-metallicheskogo-shtaketnika/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ukladka-prirodnogo-kamnya/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ukladka-plitnyaka/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ukladka-trotuarnoy-bruschatki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ukladka-granitnoy-bruschatki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ustroystvo-podpornykh-stenok/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/monolitnyy-fundament/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/fundamentnaya-plita-pod-garazh/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/uteplenie-fundamenta-doma/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ukladka-georeshyotki/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/ukreplenie-otkosov/","https://stroy-garant1.ru/uslugi/blagoustroystvo/drugie-raboty/tseny-na-blagoustroystvo/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-plodovykh-derevev/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-yablon/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-grush/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-sliv/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-yagodnykh-kustarnikov/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-derevev/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/korchyovka-pney-ekskavatorom/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/udalenie-korney-pney/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/udalenie-pney-drobleniem/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/khimicheskoe-udalenie-pney/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/frezerovanie-pney/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/udalenie-derevev/spil-derevev/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/udalenie-derevev/valka-derevev/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/udalenie-derevev/vyvoz-spilennykh-derevev/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/udalenie-derevev/vyrubka-derevev/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/uborka-i-raschistka-uchastka/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/tseny-na-raschistku-uchastka/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/pokos-travy/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/pokos-travy-trimmerom/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/raskorchyovka-uchastka/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/vyrubka-kustarnikov/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/izmelchenie-vetok-v-shchepu/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/raschistka-territorii/vyvoz-musora-s-dachnogo-uchastka/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-na-uchastke/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-vruchnuyu/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-v-snt/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-traktorom/","https://stroy-garant1.ru/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-motoblokom/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-starykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazh-shchitovykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-chastnykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazh-kirpichnykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazh-karkasnykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-zdaniy-i-sooruzheniy/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazhnye-raboty-zimoy/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/sposoby-demontazha-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-betonnogo-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-lentochnogo-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-kirpichnogo-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-setki-rabitsy/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-metallicheskogo-shtaketnika/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zhelezobetonnogo-zabora/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-kirpichnogo-zabora/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-proflista/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-derevyannogo-zabora/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/snos-dachnykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-derevyannykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-sgorevshikh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-bani/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/snos-saraev/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-verandy/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/vyvoz-betonnykh-plit-s-uchastka/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-styazhki/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-trotuarnoy-plitki/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-otmostki/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-pechi-v-dome/","https://stroy-garant1.ru/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/inzhenernyy-zamer/"]
GALLERY_URLS = ["https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-mini-traktorom/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-uchastka-pod-gazon/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-pod-ogorod/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/obustroystvo-gazona/ustroystvo-posevnogo-gazona/","https://stroy-garant1.ru/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukladka-rulonnogo-gazona/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/montazh-sistemy-avtopoliva/","https://stroy-garant1.ru/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/avtopoliv-gazona/","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/sposoby-demontazha-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-betonnogo-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-lentochnogo-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-kirpichnogo-fundamenta/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zhelezobetonnogo-zabora/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/snos-dachnykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-derevyannykh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-sgorevshikh-domov/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-bani/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/snos-saraev/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-verandy/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/vyvoz-betonnykh-plit-s-uchastka/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-trotuarnoy-plitki/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-otmostki/","https://stroy-garant1.ru/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-pechi-v-dome/"]
FILES = ["site-header.php", "site-footer.php", "css/service-pages.css", "js/contact-ui.js"]
EXPECTED_SHA = {
 "site-header.php": "15e9b89cce8da91db1f5c08fd6f0da50ecf6df4fd31bfe87bf96d3e9af877fd6",
 "site-footer.php": "9d0bca2a4970bf09d35f71225095e8cbd5ca4b3a33e8500cc8615b9d12b5365d",
 "css/service-pages.css": "b188ca877acd5e218775bb5436b8dcd97fc32b87c3d35907612371e706b76c3f",
 "js/contact-ui.js": "31f560d0fb83b37c073b3597eb69f5f686d595b5965f349c400a8e04b003a984",
}

def sha(raw: bytes) -> str:
 return hashlib.sha256(raw).hexdigest()

api = SiteFilesApiClient.from_environment()
originals = {}
for path in FILES:
 raw = api.read_bytes(path)
 actual = sha(raw)
 if actual != EXPECTED_SHA[path]:
  raise RuntimeError("Live source changed since audit; refusing to overwrite " + path + " (expected " + EXPECTED_SHA[path] + ", found " + actual + ")")
 originals[path] = raw

header = originals["site-header.php"].decode("utf-8-sig")
footer = originals["site-footer.php"].decode("utf-8-sig")
css = originals["css/service-pages.css"].decode("utf-8-sig")
js = originals["js/contact-ui.js"].decode("utf-8-sig")

# Patch the guard so an already rendered request form is relocated even on pages
# where the informational sidebar would otherwise prevent creating a new form.
old_sidebar_guard = "    if (document.querySelector('.sg-service-sidebar--info')) return;\n"
new_sidebar_guard = (
 "    const existingRequestBlock = document.querySelector('[data-sg-service-request], .sg-service-request');\n"
 "    if (!existingRequestBlock && document.querySelector('.sg-service-sidebar--info')) return;\n"
)
if js.count(old_sidebar_guard) != 1:
 raise RuntimeError("The audited service sidebar guard was not found exactly once.")
js = js.replace(old_sidebar_guard, new_sidebar_guard, 1)

# Reuse the existing form across the document; only construct the template if
# a page genuinely has no request block. This prevents a second copy.
old_creation_start = (
 "    if (serviceMain.querySelector('[data-sg-service-request]')) return;\n"
 "    const template = document.createElement('template');\n"
)
new_creation_start = (
 "    let requestBlock = document.querySelector('[data-sg-service-request], .sg-service-request');\n"
 "    if (!requestBlock) {\n"
 "      const template = document.createElement('template');\n"
)
if js.count(old_creation_start) != 1:
 raise RuntimeError("The audited request form creation block was not found exactly once.")
js = js.replace(old_creation_start, new_creation_start, 1)

old_creation_end = (
 "    const requestBlock = template.content.firstElementChild;\n"
 "    if (!requestBlock) return;\n"
)
new_creation_end = (
 "      requestBlock = template.content.firstElementChild;\n"
 "    }\n"
 "    if (!requestBlock) return;\n"
)
if js.count(old_creation_end) != 1:
 raise RuntimeError("The request form template completion block was not found exactly once.")
js = js.replace(old_creation_end, new_creation_end, 1)

old_position = """    // Put the request block in a full-width grid row before the sidebar and page content.
    // On mobile this prevents the long service navigation from pushing the form far below the fold.
    const serviceLayout = serviceMain.closest('.sg-service-layout');
    const serviceSidebar = serviceLayout
      ? Array.from(serviceLayout.children).find(child =>
          child.matches('.sg-service-sidebar:not(.sg-service-sidebar--info)'))
      : null;
    if (serviceLayout && !serviceLayout.classList.contains('sg-service-layout--catalog')) {
      serviceLayout.insertBefore(requestBlock, serviceSidebar || serviceMain);
    } else {
      serviceMain.prepend(requestBlock);
    }"""
new_position = """    // Keep the request form inside the same content column as the service text and photos.
    // Prefer a short intro/lead; on pages without one, place it just before the gallery or
    // after the first content block. The actual anchor is selected separately on each page.
    const placementRoot = textRoot || serviceMain;
    const insertionPoint = placementRoot.querySelector('.sg-lead') ||
      placementRoot.querySelector('.sg-service-page-intro') ||
      serviceMain.querySelector('.sg-service-page-intro');
    const gallery = placementRoot.querySelector('.service-gallery') ||
      serviceMain.querySelector('.service-gallery');
    if (insertionPoint?.parentNode && !insertionPoint.contains(requestBlock)) {
      insertionPoint.parentNode.insertBefore(requestBlock, insertionPoint.nextSibling);
    } else if (gallery?.parentNode) {
      gallery.parentNode.insertBefore(requestBlock, gallery);
    } else if (placementRoot.firstElementChild && !placementRoot.firstElementChild.contains(requestBlock)) {
      placementRoot.insertBefore(requestBlock, placementRoot.firstElementChild.nextSibling);
    } else {
      placementRoot.prepend(requestBlock);
    }
    // Final safety check: the form must belong to the service content column.
    if (!serviceMain.contains(requestBlock)) serviceMain.prepend(requestBlock);"""
if js.count(old_position) != 1:
 raise RuntimeError("The audited CTA insertion logic was not found exactly once.")
js = js.replace(old_position, new_position, 1)

JS_MARKER = "SG_SERVICE_REQUEST_CONTENT_COLUMN_20261207"
if JS_MARKER in js:
 raise RuntimeError("The new service request content-column marker already exists.")
js = js.replace(
 "  // SG_SERVICE_REQUEST_AND_SVG_REFRESH_20261206",
 "  // SG_SERVICE_REQUEST_AND_SVG_REFRESH_20261206\n  // " + JS_MARKER,
 1
)

CSS_MARKER = "SG_SERVICE_GALLERY_GRID_20261207"
if CSS_MARKER in css:
 raise RuntimeError("The gallery layout patch marker already exists.")

gallery_css = r"""
/* SG_SERVICE_GALLERY_GRID_20261207 */
/* Service photos: consistent two-column cards, with the full image and caption clipped to the rounded frame. */
.service-gallery {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: stretch;
  gap: 18px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  margin: 28px 0 34px;
  box-sizing: border-box;
}
.service-gallery > figure {
  display: flex;
  flex-direction: column;
  align-self: stretch;
  min-width: 0;
  max-width: 100%;
  margin: 0 !important;
  padding: 0;
  overflow: hidden;
  border: 1px solid #e3ebdf;
  border-radius: 17px;
  background: #fff;
  box-shadow: 0 9px 24px rgba(29, 59, 39, .075);
}
.service-gallery > figure > img {
  display: block !important;
  width: 100% !important;
  max-width: 100% !important;
  height: auto !important;
  max-height: none !important;
  margin: 0 !important;
  border-radius: 16px 16px 0 0 !important;
  object-fit: cover;
  background: #f3f7ef;
}
.service-gallery > figure > figcaption {
  display: flex;
  flex: 1 0 auto;
  align-items: center;
  min-height: 48px;
  margin: 0 !important;
  padding: 12px 14px 13px;
  border-top: 1px solid #e6eee2;
  background-color: #f5f8f2;
  background-image: linear-gradient(180deg, #f8fbf6 0%, #f2f7ef 100%);
  color: #354d3b;
  font-size: 13px;
  font-weight: 700;
  line-height: 1.45;
  text-align: left;
  overflow-wrap: anywhere;
  box-sizing: border-box;
}
.service-gallery > figure:last-child:nth-child(odd):not(:first-child) {
  grid-column: 1 / -1;
  width: calc(50% - 9px);
  max-width: calc(50% - 9px);
  justify-self: center;
}
.service-gallery > figure:only-child {
  grid-column: 1 / -1;
  width: 100%;
  max-width: 100%;
}
@media (max-width: 640px) {
  .service-gallery {
    gap: 10px;
    margin: 22px 0 28px;
  }
  .service-gallery > figure {
    border-radius: 13px;
  }
  .service-gallery > figure > img {
    border-radius: 12px 12px 0 0 !important;
  }
  .service-gallery > figure > figcaption {
    min-height: 44px;
    padding: 10px 10px 11px;
    font-size: 11.5px;
    line-height: 1.4;
  }
  .service-gallery > figure:last-child:nth-child(odd):not(:first-child) {
    width: calc(50% - 5px);
    max-width: calc(50% - 5px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .service-gallery > figure {
    scroll-behavior: auto;
  }
}
"""
updated_css = css.rstrip() + "\n\n" + gallery_css.strip() + "\n"

CSS_OLD = "/css/service-pages.css?v=20261206-3"
CSS_NEW = "/css/service-pages.css?v=20261207-gallery1"
JS_OLD = "/js/contact-ui.js?v=20261206-service-cta2"
JS_NEW = "/js/contact-ui.js?v=20261207-service-layout1"
if header.count(CSS_OLD) != 1:
 raise RuntimeError("Expected CSS cache version not found exactly once.")
if footer.count(JS_OLD) != 1:
 raise RuntimeError("Expected JS cache version not found exactly once.")
updated_header = header.replace(CSS_OLD, CSS_NEW, 1)
updated_footer = footer.replace(JS_OLD, JS_NEW, 1)

updated = {
 "site-header.php": updated_header.encode("utf-8"),
 "site-footer.php": updated_footer.encode("utf-8"),
 "css/service-pages.css": updated_css.encode("utf-8"),
 "js/contact-ui.js": js.encode("utf-8"),
}
stamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
backups = {}
changed = []

# Create explicit rollback copies before touching any live file.
for path in FILES:
 backup_path = f"private-backups/{path.replace('/', '_')}.{stamp}.{sha(originals[path])[:10]}.bak"
 copy_result = api.copy(path, backup_path, create_parents=True)
 backups[path] = {"path": backup_path, "copy_result": copy_result}

def rollback():
 results = []
 for path in reversed(changed):
  try:
   api.write_bytes(path, originals[path], create_parents=True)
   rb = api.read_bytes(path)
   results.append({"path": path, "restored": rb == originals[path], "sha256": sha(rb)})
  except Exception as exc:
   results.append({"path": path, "restored": False, "error": repr(exc)[:300]})
 return results

for path in FILES:
 if api.read_bytes(path) != originals[path]:
  raise RuntimeError("File changed after backup; refusing to overwrite " + path)

report = {
 "status": "preparing", "changed_files": [], "backups": backups,
 "browser_desktop": {}, "browser_mobile": {}, "failures": [],
 "database_modified": False, "sitemap_modified": False
}

try:
 for path in FILES:
  wr = api.write_bytes(path, updated[path], create_parents=True)
  changed.append(path)
  rb = api.read_bytes(path)
  if rb != updated[path]:
   raise RuntimeError("Read-after-write mismatch for " + path)
  changed_record = {"path": path, "bytes_before": len(originals[path]), "bytes_after": len(rb),
                    "sha256_before": sha(originals[path]), "sha256_after": sha(rb), "write_result": wr}
  # Include only safe metadata; never emit credentials or environment variables.
  if "updated_files" not in locals():
   updated_files = []
  updated_files.append(changed_record)

 report = {
  "status": "written",
  "site": SITE,
  "registered_service_pages": len(URLS),
  "gallery_pages_expected": len(GALLERY_URLS),
  "changed_files": updated_files,
  "backups": backups,
  "request_logic": "Reuse and move the existing request block into .sg-service-main after the page lead/intro; create only when no block exists; do not duplicate.",
  "gallery_logic": "Two-column CSS grid with rounded image frames, styled captions and responsive two-column mobile layout.",
  "database_modified": False,
  "sitemap_modified": False,
  "write_readback_verified": True,
  "browser_desktop": {},
  "browser_mobile": {},
  "browser_errors": [],
  "failures": []
 }

 # Desktop verification across all 159 registered service pages.
 page_errors = []
 with sync_playwright() as p:
  browser = p.chromium.launch(channel="msedge", headless=True)
  desktop = browser.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
  desktop.set_default_navigation_timeout(20000)
  desktop.route("**/*", lambda route: route.abort() if route.request.resource_type in ("image", "font", "media") else route.continue_())
  for i, url in enumerate(URLS, 1):
   local_errors = []
   desktop.on("pageerror", lambda e, bucket=local_errors: bucket.append(str(e)[:250]))
   try:
    response = desktop.goto(url, wait_until="domcontentloaded", timeout=20000)
    if response is None:
     raise RuntimeError("No navigation response")
    desktop.wait_for_timeout(160)
    metrics = desktop.evaluate("""() => {
      const main=document.querySelector('.sg-service-main:not(.sg-service-main--full)')||document.querySelector('.sg-service-main');
      const blocks=Array.from(document.querySelectorAll('.sg-service-request'));
      const request=blocks[0];
      const rect=e=>{if(!e)return null;const r=e.getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.y+scrollY),width:Math.round(r.width),height:Math.round(r.height)}};
      const galleries=Array.from(document.querySelectorAll('.service-gallery'));
      return {
        title:document.title,
        mainRect:rect(main),
        requestCount:blocks.length,
        requestInsideMain:!!(main&&request&&main.contains(request)),
        requestRect:rect(request),
        requestRelativeTop:main&&request?Math.round(request.getBoundingClientRect().top-main.getBoundingClientRect().top):null,
        galleries:galleries.map(g=>{
          const gs=getComputedStyle(g), figs=Array.from(g.children);
          return {
            display:gs.display,
            columns:gs.gridTemplateColumns.trim().split(/\\s+/).length,
            columnTemplate:gs.gridTemplateColumns,
            cardCount:figs.length,
            cards:figs.map(f=>{
              const fs=getComputedStyle(f), img=f.querySelector('img'), cap=f.querySelector('figcaption'),
                    is=img?getComputedStyle(img):null, cs=cap?getComputedStyle(cap):null;
              return {
                radius:parseFloat(fs.borderTopLeftRadius)||0,
                overflow:fs.overflow,
                imageRadius:is?parseFloat(is.borderTopLeftRadius)||0:0,
                captionPadding:cs?cs.padding:"0px",
                captionBackground:cs?cs.backgroundColor:"transparent",
                captionWeight:cs?parseInt(cs.fontWeight,10)||0:0
              };
            })
          };
        }),
        horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth
      };
    }""")
    issues=[]
    if response.status != 200: issues.append("http_" + str(response.status))
    if metrics["requestCount"] != 1: issues.append("request_count_" + str(metrics["requestCount"]))
    if not metrics["requestInsideMain"]: issues.append("request_outside_main")
    if metrics["requestRelativeTop"] is None or metrics["requestRelativeTop"] > 850: issues.append("request_too_low")
    for gi,g in enumerate(metrics["galleries"]):
     if g["display"]!="grid" or g["columns"]!=2: issues.append("gallery_not_two_columns")
     for c in g["cards"]:
      if c["radius"]<10 or c["overflow"]!="hidden" or c["imageRadius"]<8: issues.append("gallery_card_not_rounded")
      if c["captionPadding"] in ("0px","0px 0px","") or c["captionBackground"]=="transparent" or c["captionWeight"]<600: issues.append("gallery_caption_style")
    if metrics["horizontalOverflow"]: issues.append("horizontal_overflow")
    result={"url":url,"h1":(metrics["title"] or "")[:160],"http":response.status,"requestCount":metrics["requestCount"],
            "requestInsideMain":metrics["requestInsideMain"],"requestRelativeTop":metrics["requestRelativeTop"],
            "galleryCount":len(metrics["galleries"]),"galleries":metrics["galleries"],"horizontalOverflow":metrics["horizontalOverflow"],
            "pageErrors":local_errors,"issues":sorted(set(issues))}
    report["browser_desktop"][url]=result
    if issues:
     report["failures"].append(result)
    if local_errors:
     report["browser_errors"].append({"url":url,"errors":local_errors})
   except Exception as exc:
    report["failures"].append({"url":url,"error":repr(exc)[:350]})
   finally:
    # Remove listeners by replacing the page after the loop only; the bucket is per navigation.
    pass
  desktop.close()

  # Mobile verification for all 23 pages containing service-gallery, including the target.
  mobile=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,device_scale_factor=1)
  mobile.set_default_navigation_timeout(20000)
  mobile.route("**/*", lambda route: route.abort() if route.request.resource_type in ("image", "font", "media") else route.continue_())
  for url in GALLERY_URLS:
   try:
    response=mobile.goto(url,wait_until="domcontentloaded",timeout=20000)
    if response is None: raise RuntimeError("No navigation response")
    mobile.wait_for_timeout(160)
    metrics=mobile.evaluate("""() => {
      const main=document.querySelector('.sg-service-main:not(.sg-service-main--full)')||document.querySelector('.sg-service-main');
      const blocks=Array.from(document.querySelectorAll('.sg-service-request'));
      const request=blocks[0];
      const rect=e=>{if(!e)return null;const r=e.getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.y+scrollY),width:Math.round(r.width),height:Math.round(r.height)}};
      const galleries=Array.from(document.querySelectorAll('.service-gallery'));
      return {
        requestCount:blocks.length,requestInsideMain:!!(main&&request&&main.contains(request)),
        requestRect:rect(request),requestRelativeTop:main&&request?Math.round(request.getBoundingClientRect().top-main.getBoundingClientRect().top):null,
        horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,
        galleries:galleries.map(g=>{const s=getComputedStyle(g);return {display:s.display,columns:s.gridTemplateColumns.trim().split(/\\s+/).length,
          cards:Array.from(g.children).map(f=>{const fs=getComputedStyle(f),img=f.querySelector('img'),cap=f.querySelector('figcaption'),is=img?getComputedStyle(img):null,cs=cap?getComputedStyle(cap):null;
            return {radius:parseFloat(fs.borderTopLeftRadius)||0,overflow:fs.overflow,imageRadius:is?parseFloat(is.borderTopLeftRadius)||0:0,
              captionPadding:cs?cs.padding:"0px",captionBackground:cs?cs.backgroundColor:"transparent",captionWeight:cs?parseInt(cs.fontWeight,10)||0:0};})};})
      };
    }""")
    issues=[]
    if response.status!=200:issues.append("http_"+str(response.status))
    if metrics["requestCount"]!=1:issues.append("request_count")
    if not metrics["requestInsideMain"]:issues.append("request_outside_main")
    if metrics["requestRelativeTop"] is None or metrics["requestRelativeTop"]>850:issues.append("request_too_low")
    if metrics["horizontalOverflow"]:issues.append("horizontal_overflow")
    for g in metrics["galleries"]:
     if g["display"]!="grid" or g["columns"]!=2:issues.append("gallery_not_two_columns")
     for c in g["cards"]:
      if c["radius"]<10 or c["overflow"]!="hidden" or c["imageRadius"]<8:issues.append("gallery_card_not_rounded")
      if c["captionPadding"] in ("0px","0px 0px","") or c["captionBackground"]=="transparent" or c["captionWeight"]<600:issues.append("gallery_caption_style")
    item={"url":url,"http":response.status,"requestCount":metrics["requestCount"],"requestInsideMain":metrics["requestInsideMain"],
          "requestRelativeTop":metrics["requestRelativeTop"],"galleryCount":len(metrics["galleries"]),"galleries":metrics["galleries"],
          "horizontalOverflow":metrics["horizontalOverflow"],"issues":sorted(set(issues))}
    report["browser_mobile"][url]=item
    if issues:report["failures"].append(item)
   except Exception as exc:
    report["failures"].append({"url":url,"mobile_error":repr(exc)[:350]})
  mobile.close()

  # Capture the actual target design at desktop and mobile widths without blocking its photos.
  shots={}
  visual_desktop=browser.new_page(viewport={"width":1440,"height":1100},device_scale_factor=1)
  for device,width,height,mobile_mode in [("desktop",1440,1100,False),("mobile",390,844,True)]:
   visual_desktop.set_viewport_size({"width":width,"height":height})
   try:
    resp=visual_desktop.goto(TARGET,wait_until="domcontentloaded",timeout=25000)
    visual_desktop.wait_for_timeout(900)
    if resp is None or resp.status!=200:raise RuntimeError("Target preview did not return HTTP 200")
    shot=Path(os.environ["CLOUD_TASK_ARTIFACTS"])/("ukladka-rulonnogo-gazona-after-"+device+".png")
    visual_desktop.screenshot(path=str(shot),full_page=True)
    shots[device]=shot.name
   except Exception as exc:
    report["failures"].append({"url":TARGET,"preview_device":device,"error":repr(exc)[:350]})
  visual_desktop.close()
  browser.close()
 report["screenshots"]=shots

 report["summary"]={
  "pages_checked_desktop":len(report["browser_desktop"]),
  "request_inside_content_pages":sum(1 for x in report["browser_desktop"].values() if x.get("requestInsideMain")),
  "request_count_failures":sum(1 for x in report["browser_desktop"].values() if x.get("requestCount")!=1),
  "request_position_failures":sum(1 for x in report["browser_desktop"].values() if not x.get("requestInsideMain") or x.get("requestRelativeTop") is None or x.get("requestRelativeTop")>850),
  "gallery_pages_checked_desktop":sum(1 for x in report["browser_desktop"].values() if x.get("galleryCount",0)>0),
  "gallery_pages_checked_mobile":len(report["browser_mobile"]),
  "gallery_style_failures":sum(1 for x in report["browser_desktop"].values() if any("gallery_" in i for i in x.get("issues",[]))),
  "mobile_overflow_failures":sum(1 for x in report["browser_mobile"].values() if x.get("horizontalOverflow")),
  "http_errors":sum(1 for x in report["browser_desktop"].values() if x.get("http")!=200),
  "page_exceptions":len(report["browser_errors"]),
  "failed_pages":len(report["failures"])
 }
 # If a visual invariant fails, restore the exact pre-change bytes and verify rollback.
 if report["summary"]["pages_checked_desktop"]!=len(URLS):
  raise RuntimeError("Desktop verification did not finish all registered pages.")
 if report["summary"]["request_count_failures"] or report["summary"]["request_position_failures"] or report["summary"]["gallery_style_failures"] or report["summary"]["mobile_overflow_failures"]:
  raise RuntimeError("Browser QA found layout regressions: "+json.dumps(report["summary"],ensure_ascii=False))
 report["status"]="success"
except Exception as exc:
 report["status"]="failed"
 report["error"]=repr(exc)[:1200]
 report["rollback"]=rollback()
 report["final_hashes"]={}
 for path in FILES:
  try:report["final_hashes"][path]=sha(api.read_bytes(path))
  except Exception:pass
 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
 (out/"service-request-gallery-fix-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({"status":report["status"],"error":report.get("error"),"summary":report.get("summary"),"rollback":report.get("rollback"),"screenshots":report.get("screenshots")},ensure_ascii=False,indent=2))
 raise SystemExit(1)

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"service-request-gallery-fix-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"status":report["status"],"summary":report["summary"],"changed_files":[{"path":x["path"],"sha256_after":x["sha256_after"],"backup":backups[x["path"]]["path"]} for x in report["changed_files"]],"screenshots":report["screenshots"],"database_modified":False,"sitemap_modified":False},ensure_ascii=False,indent=2))
