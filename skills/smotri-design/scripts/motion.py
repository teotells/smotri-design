#!/usr/bin/env python3
"""Offline motion reference search, direction and gallery. No packages, telemetry or network."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1] / "references"
FILM = Path.home() / ".codex" / "skill-sources" / "research-smotr" / "movement" / "film"
STACKS = ("react", "js", "vue", "svelte", "web")
SOURCES = {"motion":"Motion", "bits":"React Bits", "awwwards":"Awwwards", "built":"Built for Motion",
           "animate":"Animate UI", "magic":"Magic UI", "aceternity":"Aceternity UI", "aria":"React Aria",
           "docs":"React Docs"}
# Defaults describe what matters in a scenario, not a requirement to animate it.
DEFAULT = {
    "landing":"reveal", "corporate":"layout", "commerce":"gallery", "checkout":"feedback",
    "finance":"data", "admin":"layout", "data":"data", "ai":"loading", "editor":"drag",
    "education":"feedback", "health":"form", "mobile":"menu", "map":"switch", "media":"scroll",
    "portfolio":"gallery", "culture":"type", "service":"form", "game":"physics", "icons":"vector",
    "motion":"feedback", "system":"switch", "immersive":"scene",
}
STOP = set(("а и или для от на при как под со из по без в к у над из этого сделай сделайте нужен нужно нужна "
            "анимация анимации анимацию анимированный анимировать сайт сайта сайтов интерфейс веб веба дизайн "
            "моушн реакт motion react bits javascript js vue svelte next nextjs web ui animation animated "
            "animations animate website component components for the a an of on with to and in examples example").split())
STATIC = re.compile(r"\b(?:без (?:лишн\w+ )?(?:движения|анимац\w*|интерактив\w*)|статич\w+ (?:верси\w*|экран\w*|макет\w*|заставк\w*)|"
                    r"не анимируй\w*|аним\w* не (?:нуж\w*|надо)|отключенн\w* анимац\w*|сокращени\w* движения|"
                    r"(?:no|without|disable) (?:motion|animations?)|reduced? motion|keep it still)\b")
PRINT = re.compile(r"\b(?:для печати|в печать|печатн\w*|полиграф\w*|обложк\w* pdf|print ready|for print|printed)\b")
WEB = re.compile(r"\b(?:сайт\w*|лендинг\w*|перв\w* экран|веб страниц\w*|промо ?(?:сайт|страниц)\w*|одностраничник\w*|микросайт\w*|website|microsite|homepage|landing page|web page|one page)\b")
CRITICAL = re.compile(
    r"\b(?:оплат\w*|платеж\w*|платить|денег|деньг\w*|сумм[аыуе]?|списани\w*|списа[нлт]\w*|транзак\w*|"
    r"сбп|3ds|3d secure|перевод\w* (?:средств|на карту|в банк\w*|между счетами|по номеру|по реквизитам)|(?:успешн\w*|отправить) перевод\w*|"
    r"вывод\w* средств|возврат\w* (?:покупк\w*|средств|по карте|на карту)|"
    r"эквайринг\w*|checkout|payments?|pay|payouts?|refunds?|transactions?|withdrawals?|debit|card (?:charge|authorization)|"
    r"double charge|(?:money|bank|pending) transfer)\b")
OUTCOME = re.compile(r"\b(?:отказ\w*|отклон\w*|успех\w*|успеш\w*|подтвержд\w*|статус\w*|списани\w*|"
                     r"возврат\w*|таймаут\w*|повторн\w*|в обработке|нет ответа|потерян\w*|declined?|failed|duplicate|retry|pending|success\w*|timeout|paid|delayed|rejected|confirmation)\b")
STILL_KITS = {"print","packaging","signage","object","slides","social","brand","email","culture","icons"}
MOVING = re.compile(r"\b(?:\w*анимац\w*|анимир\w*|оживи\w*|моуш\w*|переход\w* между|наведен\w*|прокрут\w*|скролл\w*|интерактив\w*|animat\w*|motion|scroll\w*|hover|webgl|gsap|lottie|rive)\b")
PHRASES = {
    "page": r"\b(?:exit animation|enter exit|animatepresence|layoutid|shared element)\b|(?:переход\w*|смен\w*) (?:между |на |со? |от |к )?(?:страниц|экран|маршрут|раздел)|page transitions?|view transitions?|роутер",
    "switch": r"(?:смен\w*|выбор\w*) (?:режим|тариф|вариант|размер|цвет|язык|темы)|вкладо?к|переключ|\btabs?\b",
    "menu": r"палитр\w* команд|command palette|\b(?:nav ?bar|mega ?menu|hamburger|navigation|дропдаун)\b",
    "scroll": r"(?:по |при |on )?(?:скролл|прокрут|scroll\w*(?: progress| driven))|progress (?:on |по )?scroll|\bscrolltrigger\b",
    "hover": r"(?:при |по |on )(?:наведен|фокус|hover)",
    "media": r"перемот\w*|перематыв\w*|(?:video|audio) (?:scrub|timeline|player)",
    "feedback": r"обратн\w+ связ|состояни\w* кнопк|результат операц|добав\w* в корзин|add to cart|mark as (?:un)?read|отмет\w* (?:как )?(?:не)?прочитан",
    "form": r"пол[ея] (?:ввода|поиска)|\b(?:input|forms?|поля|полями|поле|формы?|форме|форму|форма)\b",
    "loading": r"полос\w* (?:загруз|прогресс)|индикатор (?:ожидан|загруз)|\bloading\b",
    "layout": r"перестро\w* (?:сетк|списк)|фильтрац\w* (?:списк|сетк)|\breorder\b",
    "data": r"(?:обновлени\w*|изменени\w*|перестроени\w*) (?:цифр|чисел|сумм|данных|баланс|график|диаграмм|шкал)|\b(?:bar|line|pie|area) chart",
    "gallery": r"(?:листат|листан|смен|просмотр|перелист)\w* (?:фото|снимк|кадр|изображен)",
    "type": r"\bsplit text\b|кинетич\w* типограф|\b(?:букв|текст(?!ур)|заголов)\w*",
    "reveal": r"(?:перв\w+|главн\w+) экран|\bhero\b",
    "scene": r"\bthree js\b|\b3d\b|webgl|webgpu|r3f|трехмерн\w*|камер[аыеу]\b",
    "vector": r"\bsvg\b|пиктограмм|иконк|логотип",
    "dialog": r"bottom sheet|(?:раскры\w*|откры\w*|закры\w*|сверн\w*) (?:боков\w* )?панел|всплывающ\w* окн|выезжающ\w* панел|панел\w* (?:снизу|сбоку|поверх)",
    "ambient": r"\b(?:фон|фона|фоне|фоны|фоном|фонов\w*|backgrounds?)\b",
}
GENERIC = {"переход","страниц","страницы","переходы","экран","экрана","выбор","между","смена","форма","форм","формы","поле","поля","фон","фоне","фона","объект","первый","первого","маска","режима","page","transition","scrolltrigger","анимация","прогресс","обратная","связь","появление","карточки"}
# Phrases in a Russian brief often have a more precise match in the original demo title.
TERMS = {
    "копир":"copy", "перетаск":"drag", "загруз":"loading loader", "карточ":"card", "кнопк":"button",
    "подсказ":"tooltip", "указател":"cursor", "курсор":"cursor", "навед":"hover", "переключ":"toggle switch",
    "меню":"menu", "вкладк":"tabs", "галере":"gallery", "карусел":"carousel", "логотип":"logo",
    "букв":"letters", "чекбокс":"checkbox", "пружин":"spring", "текст":"text", "скролл":"scroll",
    "прокрут":"scroll", "фильтр":"filter", "сетк":"grid", "свайп":"swipe", "икон":"icon",
    "таблиц":"table", "диалог":"dialog", "спис":"list", "модал":"modal", "график":"chart graph",
    "аккордеон":"accordion", "глубин":"depth", "строк":"line", "счетчик":"counter", "размыт":"blur",
    "макет":"layout", "раскры":"disclosure accordion", "панел":"panel drawer", "навбар":"navbar navigation",
    "камера":"camera", "шейдер":"shader", "параллакс":"parallax", "прогресс":"progress", "заголов":"title",
}


@lru_cache(maxsize=1)
def data():
    return json.loads((ROOT / "motion.json").read_text(encoding="utf-8"))


def norm(s):
    return " ".join(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold().replace("ё","е")))


def tokens(s):
    return {w for w in norm(s).split() if len(w)>1 and w not in STOP}


def queries(q):
    words=tokens(q)
    return words|{en for prefix,v in TERMS.items() if any(w.startswith(prefix) for w in words) for en in v.split()}


STACK_NAMES = {"react":r"react|nextjs|next js|^next(?= |$)|реакт(?:е|а|ом)?|r3f|framer motion",
               "vue":r"vue(?: js)?|nuxt(?: js)?", "svelte":r"svelte(?:kit)?",
               "js":r"vanilla|javascript|(?<!three )(?<!next )js"}
NO_STACK = r"без|вместо|не на|не используй|no|not|without|avoid|instead of"


def stack_for(query):
    q=norm(query)
    if re.search(r"\b(?:css only|only (?:html and )?css|только (?:html и )?css|html (?:и |and )?css only|pure css|(?:без|no|without) (?:javascript|js))\b",q):return "web"
    blocked=False
    for key,pattern in STACK_NAMES.items():
        for m in re.finditer(r"\b(?:"+pattern+r")\b",q):
            if (re.search(r"\b(?:"+NO_STACK+r") $",q[:m.start()]) or
                    re.match(r" (?:не (?:использ\w*|нуж\w*|подходит)|is not (?:used|allowed))\b",q[m.end():])):
                blocked=True
            else:return key
    if blocked:return "web"


# Keys target a named interaction. Keep incidental nouns below explicit actions.
# Common negative phrases are constraints, not positive requests for those effects.
OMIT = re.compile(
    r"\b(?:без|никак\w*|убери|отключи\w*|исключи\w*|не (?:добавляй|используй|нуж\w*)|no|without|avoid|remove|skip|disable|do not use) "
    r"(?:(?:бесконечн\w*|выезжающ\w*|выпадающ\w*|резк\w*|лишн\w*|infinite|sliding|custom|autoplay) )?"
    r"(?:движения камер\w*|анимаци\w* (?:фон\w*|камер\w*)|camera (?:motion|movement)|3d(?: модел\w*| models?)?|webgl|"
    r"перел[её]т\w*(?: (?:фото|товара|снимка))?|скролл\w*|автопрокрутк\w*|автопле\w*|прокрутк\w*|скроллинг\w*|параллакс\w*|галере\w*|"
    r"меню|спиннер\w*|тряски|подпрыгиван\w*|размыт\w*|миган\w*|блик\w*|частиц\w*|курсор\w*|зум\w*|"
    r"scroll\w*|parallax|galler\w*|menu\w*|autoplay|spinner\w*|shak\w*|bounce\w*|zoom\w*|blur\w*|particles?|cursor\w*)\b")
SKIP = {
    "autoplay":r"автопрокрутк|автопле|autoplay", "scroll":r"скролл|прокрутк|scroll", "gallery":r"галере|galler", "menu":r"меню|menu",
    "parallax":r"параллакс|parallax","spinner":r"спиннер|spinner|infinite|бесконечн",
    "3d":r"3d|webgl", "camera":r"камер|camera","shake":r"тряск|shake","bounce":r"подпрыг|bounce",
    "blur":r"размыт|blur","particles":r"частиц|particle","cursor":r"курсор|cursor",
    "zoom":r"зум|zoom","flight":r"перелет|fly to cart","glare":r"блик|shimmer|glare"
}
ACTION_PATTERNS = {
    "compare": r"(?=.*(?:шторк|ползун|разделител|drag|slider|сравн))(?=.*(?:до и после|до после|сравн\w* (?:двух )?(?:снимк|фото|изображен)|before (?:and )?after|compare (?:two )?(?:photos|images)))",
    "scrub": r"перемот|перематыв|скраббинг|\bscrub\w*|(?:audio|video) (?:seek|timeline)|позиц\w* воспроизвед|ползун\w* (?:плеера|времени)",
    "dropzone": r"(?:drop ?zone|drag\w* (?:and drop )?files?|перетащ\w* (?:сюда )?файл|перетаск\w* (?:сюда )?файл|перенос\w* (?:сюда )?файл\w* (?:с диска|в окн|мышью)|зон\w* (?:перетаск|загруз)\w* файл)",
    "volume": r"(?:ползун\w*|регулятор\w*|настройк\w*) (?:уровня )?(?:громкост|звука)|volume (?:control|slider)",
    "archive": r"(?:свайп\w*|смах\w*|swipe\w*).{0,55}(?:строк|письм|архив|сообщен|row|inbox|archiv|message)",
    "board": r"(?=.*(?:канбан|kanban|между колонк|between columns))(?=.*(?:перет|перенос|drag|drop))",
    "reorder": r"(?=.*(?:drag|перетаск|перетащ|перенос))(?=.*(?:reorder|перестан|поряд|строк|списк|list item))",
    "route": r"(?=.*(?:карт[аеыу]|maps?|схеме|точк))(?=.*(?:маршрут|путь|routes?|нарис\w* дорог))",
    "load-more": r"показать еще|загрузить еще|подгруз\w* (?:следующ|еще|новых|част)|следующ\w* порци\w*|load more|show more (?:posts|results|items|stories)",
    "promo": r"промо ?код|купон\w* (?:на скидк|не подош|примен|провер)|примен\w* купон|promo ?code|(?:apply|validate|check) (?:a )?(?:discount code|coupon)",
    "quotes": r"(?=.*(?:отзыв|цитат|testimonial|customer review))(?=.*(?:карусел|переключ|перелист|слайд|carousel|slider|swip))",
    "contact-sheet": r"(?:все|вся).{0,20}(?:фото|снимк|серия|кадр|изображени).{0,18}(?:вместе|рядом|сразу|сетк|одновременно)|контактн\w+ лист|contact sheet|all (?:the )?(?:photos|slides|images) (?:side by side|at once|in a grid)",
    "shared": r"(?:из (?:списк\w*|лент\w|каталог\w|сетк\w).{0,40} (?:к|в|на) (?:карточк|подробн|страниц|стать|детал)|(?:list|index|grid) (?:to|into) (?:detail|product|article)|общ\w* (?:предмет|фото|элемент|объект|обложк|изображен|товар)|shared (?:element|image|object|photo)|layoutid)",
    "active-nav": r"(?=.*(?:пункт|навигаци|меню|оглавлен|nav\w*|section|table of contents))(?=.*(?:текущ|активн|индикатор|подсвет|current|active|underline))",
    "scroll-progress": r"(?=.*(?:чтени|стать[еияю]|прочитан|прокрут|скролл|reading|scroll))(?=.*(?:прогресс|progress|прочитан|полос\w* чтени|reading indicator))",
    "sticky-nav": r"(?=.*(?:шапк|навигаци|header|navbar))(?=.*(?:скролл|прокрут|липк|sticky|scroll))",
    "drawer": r"bottom sheet|нижн\w* (?:панел|шторк)|панел\w* снизу|шторк\w* (?:снизу|на телефон)",
    "command": r"command (?:menu|palette)|палитр\w* команд|список команд",
    "mega-menu": r"мега ?меню|многоуровнев\w* меню|mega ?menu|navigation menu",
    "mobile-menu": r"гамбургер|бургер|мобильн\w* меню|меню (?:в |на |для )?(?:телефон|смартфон)|mobile menu|hamburger",
    "accordion": r"\bfaq\b|аккордеон|раскры\w* (?:ответ|вопрос)|часто задаваем\w+ вопрос|сворачиван\w* (?:текста|описания)|accordion|disclosure",
    "date-range": r"\b(?:(?:выбор\w*|выбрать) (?:двух дат|дат|период\w*)|(?:период\w*|диапазон\w*|интервал\w*) дат|даты (?:заезда|поездки|выезда)|дат\w* заезда и выезда|date ?range(?: ?picker)?|range ?calendar|check in (?:and )?check out)\b",
    "date": r"\b(?:(?:выбор\w*|выбрать|выбир\w*) дат[ауы]|дат[ауые] (?:из |в |через )календар\w*|дейт ?пикер\w*|date ?picker|календар[ьяюе]|calendar)\b",
    "suggest": r"автодополн|автоподстанов|autocomplete|autosuggest|search suggestions|подсказки (?:при вводе|в поиске)",
    "tooltip": r"tooltip|подсказк\w* (?:при (?:навед|фокус)|над)|всплывающ\w* подсказк",
    "modal": r"модал|диалог|попап|\bmodal\b|\bdialog\b|popup",
    "toast": r"\btoast\b|уведомлен\w* с отмен|всплывающ\w* уведомлен|snackbar",
    "validation": r"валидац|(?:ошибк|неверн|некорректн).{0,40}(?:ввод|форм|пол[ея]|почт|парол|email)|invalid (?:input|email|field)|validation|form error",
    "focus": r"(?!.*(?:вкладо?к|\btabs\b))(?=.*(?:пол[еяю]|форм|input|field))(?=.*(?:фокус|focus))",
    "steps": r"многошагов|пошагов\w* форм|шаг\w* (?:в )?форм|multi ?step (?:form|wizard)",
    "copy": r"копир\w*|\bcopy(?:ing)?\b|clipboard|буфер обмена",
    "favorite": r"в избранн\w*|закладк\w*|\bfavou?rites?\b|bookmark",
    "cart": r"от выбора.{0,35}до корзин|добав\w*.{0,35}в корзин|\badd(?:ing)?\b.{0,35}\b(?:cart|basket)\b",
    "save": r"сохран\w* (?:форм|настро|чернов|изменен)|автосохран|\b(?:autosave|save (?:form|draft|changes))\b",
    "upload": r"загруз\w* (?:нов\w* )?(?:файл|фотографи|документ)|выгруз\w* файла|прогресс\w*.{0,24}файл|\bupload\w*\b",
    "skeleton": r"скелетон|плейсхолдер\w* загруз|заглушк\w*.{0,22}загруз|\bskeleton\w*",
    "loader": r"индикатор ожидания|ожидание ответа|загрузк\w* отчет|пока загружа|лоадер|спиннер|\b(?:loading indicator|loader|spinner|indeterminate progress)\b",
    "theme": r"переключ\w*.{0,20}тем[уы]|смен\w* тем[уы]|тёмн\w* режим|темн\w* режим|theme (?:toggle|switch)|dark mode",
    "billing": r"(?:тариф|цен\w*|оплат\w*) .{0,30}(?:месяц|год)|(?:месяц|год).{0,34}тариф|billing cycle|month(?:ly)?.{0,20}(?:year|annual)",
    "swatch": r"(?:выбор\w*|выбир\w*|выбран\w*|смен\w*|меня\w*|переключ\w*) (?:цвет|оттенк|отделк|материал)|свотч|swatch\w*|colou?r picker|(?:colou?r|material|finish) (?:selector|switch\w*|picker)|(?:change|switch|select)\w* (?:the )?(?:colou?r|materials?|finish)",
    "grid": r"(?=.*(?:сетк|grid|таблиц))(?=.*(?:спис|list))(?=.*(?:переключ|смена вида|toggle|switch))",
    "tabs": r"вкладо?к\w*|переключени\w* табов|\btabs\b|tab (?:switch|select|transition|indicator)",
    "filter": r"фильтрац|фильтр\w* (?:по |в |для )?(?:спис|товар|каталог|карт|сетк)|filter\w* (?:a )?(?:grid|list|results|products)",
    "flip": r"сортиров\w* (?:спис|таблиц|строк|поиск|выдач)|(?:sort|sorting|reorder) (?:a )?(?:list|table|rows)",
    "badge": r"счетчик\w* (?:непрочитан|сообщен|уведомлен)|unread (?:count|badge)",
    "chart": r"\bна графике\b|\bграфик(?:и|ов|ом|ами|ах)?\b|\bграфик[аеу] (?:продаж|роста|доход|выруч|цен|данн)|\bдиаграмм|\bcharts?\b",
    "photo-grid": r"лайтбокс|lightbox|(?:раскрыт|просмотр|открыт)\w* (?:фото|снимка|изображен).{0,22}(?:сетк|галере|крупн)",
    "carousel": r"карусел|фотогалере|перелистывани\w* слайд|листать фото|carousel|slideshow",
    "parallax": r"параллакс|parallax",
    "chapter": r"(?=.*(?:прокрутк|скролл|scroll))(?=.*(?:глав(?:а|у|е|ы|ам|ами)?\b|раздел|эпизод|слои|страты|chapter|scrollytell|strata))",
    "lens": r"(?:луп[аыуе]|увеличени\w* (?:фрагмента|детали)|magnif\w*|zoom (?:in )?on hover)",
    "magnet": r"магнитн\w* (?:кнопк|курсор)|magnetic (?:button|cursor)",
    "cursor": r"сво[йе] курсор|кастомн\w* курсор|след (?:за |от )?(?:указат|курсор)|custom cursor|cursor trail",
    "reveal-text": r"по (?:буквам|словам|строкам)|нарезк\w* текста|split text|word by word|letter by letter|text reveal",
    "ticker": r"бегущ\w* строк|marquee|text ticker",
    "headline": r"кинетич\w* типограф|анимац\w* заголов|kinetic (?:type|text)|animated headline",
    "mask": r"через маск\w*|маск\w* проявлен|mask reveal|clip path|through a (?:growing )?mask",
    "stroke": r"(?:прорисов|рисован|отрисов)\w*.{0,28}(?:штрих|лини|контур|пут|подпись)|draw.{0,28}(?:path|line|signature)|stroke dash",
    "logo": r"логотип|знак\w* бренд|\blogo\b",
    "icon": r"иконк|пиктограмм|\bicons?\b",
    "player": r"видеоплеер|аудиоплеер|плеер|(?:audio|video) (?:play|pause|controls)|play pause",
    "model": r"3d (?:модел|конфигуратор|объект|model|product)|(?:настро|осмотр|вращен)\w* (?:объекта|модели)|product configurator",
    "particles": r"частиц\w*|\bparticles?\b",
    "shader": r"(?=.*(?:фон|ambient|background))(?=.*(?:шейдер|shader|перелив|градиент|gradient))",
    "spring": r"пружин|упруг\w* возврат|\bspring\b",
    "press": r"отклик\w* кнопк|нажати\w* (?:на )?кнопк|button press|press feedback",
}


@lru_cache(maxsize=256)
def action_for(q):
    """The named object wins over loosely related words in the same brief."""
    q=OMIT.sub(" ",norm(q))
    for key,pattern in ACTION_PATTERNS.items():
        if (re.match(pattern,q) if pattern.startswith(("(?=","(?!")) else re.search(pattern,q)):
            if key=="swatch" and re.search(r"\b(?:3d|webgl|r3f|three js|трехмерн\w*)\b",q):
                return "model"
            return key


def omits(query):
    return [m[0] for m in OMIT.finditer(norm(query))]


def allowed(item, exclusions):
    if not exclusions:return True
    title=norm(item["title"])+" "+item.get("topic","")
    if re.search(SKIP["gallery"],exclusions) and re.search(r"сетк\w*|миниатюр|мозаик",item.get("study",{}).get("seen","")):return False
    return all(not (re.search(p,exclusions) and re.search(p,title)) for p in SKIP.values())


def local_still(q):
    """Keep a local opt-out separate when the brief also names a moving subject."""
    if not STATIC.search(q) or re.search(r"reduced? motion|сокращени\w* движения|вс[ею] (?:страниц\w*|движени\w*)",q):
        return []
    if (re.search(r"(?:статич\w* (?:перв\w* экран|hero)|(?:перв\w* экран|hero) без анимац\w*)",q)
            and re.search(r"(?:ниже|после|следующ\w* блок|below).{0,48}(?:прокрут|скролл|scroll|анимир|вход)",q)):
        return ["первый экран без анимации"]
    if (re.search(r"(?:текст\w* не анимируй|не анимируй (?:сам )?текст)",q)
            and re.search(r"индикатор|шкал|прогресс|метк\w* раздел",q)):
        return ["текст без анимации"]
    return []


def payment(q):
    q=re.sub(r"\b(?:not (?:a )?|не )(?:payment|checkout|оплат\w*|платеж\w*)\b","",q)
    return bool(CRITICAL.search(q) or (OUTCOME.search(q) and
                re.search(r"\b(?:банк\w*|банкомат\w*|кошелек|stripe|paypal|bank|psp|acquirer|wire transfer)\b",q)))


def print_job(q):
    paper,web = PRINT.search(q),WEB.search(q)
    if not paper:return False
    if not web or web[0]=="one page":return True
    if MOVING.search(q) and not re.search(r"\b(?:для печати|в печать|for print|print ready)\b",q):
        return False
    return paper.start()<web.start()


def kit_for(query, stack=None):
    """Supplement the design picker only when the medium or the operation is explicit."""
    q=norm(query)
    if print_job(q):return "print"
    if re.search(r"\b(?:настенн\w*|настольн\w*|перекидн\w*) календар\w*\b|\b(?:wall|desk) calendar\b",q) and not WEB.search(q):return "print"
    if payment(q) and OUTCOME.search(q) and not re.search(r"\b(?:письм\w*|email|рассылк\w*)\b",q):
        if re.search(r"\b(?:возврат\w* (?:со?|после|из) (?:формы |страницы )?оплат\w*|return from (?:checkout|payment))\b",q):
            return "checkout"
        return "finance" if re.search(r"перевод|вывод|возврат|refund|transfer|withdrawal",q) else "checkout"
    if WEB.search(q) and MOVING.search(q) and re.search(r"этикетк|упаковк|плакат|полиграф",q):return "landing"
    act=action_for(q)
    page=WEB.search(q)
    if act and page and not payment(q) and re.search(r"\b(?:кнопк\w*|компонент\w*|виджет\w*|вкладк\w*|аккордеон\w*|button|component|widget|tabs?|accordion)\b",q[:page.start()]):
        return "motion"
    if act=="route":return "map"
    if act=="cart" and not payment(q):return "commerce"
    if act=="board":return "admin"
    if act=="archive" and re.search(r"\b(?:native|mobile|свайп\w*)\b",q):return "mobile"
    if (stack or stack_for(q) or act in {"date", "date-range"}) and infer(q) and not re.search(
            r"\b(?:лендинг\w*|сайт\w*|портфолио|кабинет\w*|плакат\w*|письм\w*|логотип\w*|упаковк\w*|магазин\w*|"
            r"дашборд\w*|админ\w*|запис\w*|брониров\w*|настенн\w*|рассылк\w*|booking|landing|website|dashboard|checkout|poster|logo|packaging|newsletter)\b",q):
        return "motion"


def infer(query):
    q=norm(query)
    if payment(q) and OUTCOME.search(q):return "feedback"
    q=" ".join(OMIT.sub(" ",q).split())
    action=action_for(q)
    if action=="chart" and re.search(r"курсор|наведен|hover",q):return "hover"
    if action=="model" and re.search(PHRASES["hover"],q):return "hover"
    if action=="filter" and re.search(r"переключ|filter tabs",q):return "switch"
    if action:return data()["actions"][action]["topic"]
    words=q.split()
    scored=[]
    for key,guide in data()["topics"].items():
        # Short stems collide with common nouns. Prefer an explicit term or a multiword request.
        matches=[]
        for i,w in enumerate(words):
            if w in STOP or w in GENERIC or (key=="type" and w.startswith("текстур")):continue
            if any(w==c or (len(c)>=4 and w.startswith(c)) for c in guide["cues"] if c not in GENERIC):
                matches.append(i)
        phrase=re.search(PHRASES[key],q) if key in PHRASES else None
        if phrase:matches.append(len(q[:phrase.start()].split()))
        if not matches:continue
        pos=min(matches)
        score=20-min(pos,12)+min(len(set(matches))-1,2)*3
        if words[pos] in ("hero","лендинг","сайт","текст","контент","webgl","3d","svg"):score-=3
        if key in ("hover","drag","scroll","menu","dialog","loading","switch","gallery"):score+=2
        if phrase and key in ("page","scroll","media","scene","hover","data"):score+=6
        scored.append((score,key))
    if scored:return max(scored)[1]
    return "feedback" if payment(q) else None


def mix(a,b):
    same=a&b
    return len(same)*4+sum(any(x[:5]==y[:5] for y in b) for x in a-same if len(x)>=5)


def path_for(item):
    if "study" in item:
        for folder in (FILM.parent/"detail", FILM):
            p=folder/(item["id"]+".jpg")
            if p.is_file():return str(p)
    return ""


def describe(item,stack=None):
    v=item["urls"]
    seen=item.get("sample",{}).get("stack")
    choice=stack or seen or next(iter(v))
    return dict(item,url=v[choice],requested_stack=choice,observed_stack=seen,
                direct=choice==seen,frame=path_for(item))


@lru_cache(maxsize=1)
def catalog():
    return {r["id"]:r for r in data()["items"]}


@lru_cache(maxsize=1)
def layouts():
    rows = {}
    for kind in ("actions","topics"):
        for key,guide in data()[kind].items():
            for layout in guide["layouts"]:
                rows[layout["id"]] = dict(layout,topic=guide.get("topic",key),
                                           action=key if kind=="actions" else None)
    return rows


def action_examples(action,stack,variant,exclude,exclusions):
    """Use only an observed mechanism or another reviewed port of that mechanism."""
    rows=catalog()
    used={rows[k].get("family",k) for k in exclude if k in rows}
    hits=[]
    for k in data()["actions"][action]["refs"]:
        item=rows[k]
        if stack and stack not in item["urls"]:
            alt=item.get("versions",{}).get(stack)
            if not alt:continue
            item=rows[alt]
        family=item.get("family",item["id"])
        if family in used or not allowed(item,exclusions):continue
        used.add(family)
        hits.append(describe(item,stack))
    if not hits:return []
    start=(variant-1)%len(hits)
    return hits[start:]+hits[:start]


def curated_examples(action,query,stack,variant,exclude,exclusions):
    main=action_examples(action,stack,variant,exclude,exclusions)
    if action!="model" or not re.search(ACTION_PATTERNS["swatch"],query):return main
    material=action_examples("swatch",stack,variant,exclude,exclusions)
    return material[:1]+main[:1]


def find(query="",topic=None,stack=None,source=None,limit=4,variant=1,exclude=(),links=False,direct=False,literal=False):
    q=norm(query)
    if not literal and not source:
        source=next((k for k,v in SOURCES.items() if k!="motion" and re.search(r"\b"+norm(v)+r"\b",q)),None)
    if not literal and source:q=q.replace(norm(SOURCES[source]),"").strip()
    exclusions=" ".join(omits(q)) if not literal else ""
    if exclusions:q=" ".join(OMIT.sub(" ",q).split())
    words=queries(q)
    guess=topic or infer(q)
    action=action_for(q) if not literal else None
    if action and guess!=data()["actions"][action]["topic"]:action=None
    curated=curated_examples(action,q,stack,variant,exclude,exclusions) if action else []
    goals={r["id"]:len(curated)-i for i,r in enumerate(curated)}
    rows=[]
    by_id=catalog()
    # Exclude all ports of a reference the user rejected.
    blocked={by_id[k].get("family",k) for k in exclude if k in by_id}
    for r in by_id.values():
        if r.get("family",r["id"]) in blocked or (source and r["source"]!=SOURCES[source]):continue
        if not links and "study" not in r:continue
        if not allowed(r,exclusions):continue
        if stack and stack not in r["urls"]:continue
        if topic and r.get("topic")!=topic:continue
        observed=r.get("sample",{}).get("stack")
        if direct and (not observed or (stack and stack!=observed)):continue
        name=norm(r["title"])
        note=r.get("study",{})
        exact=q and q in (name,r["id"].lower())
        if literal and not exact:continue
        relevance=6*mix(words,tokens(name))+2*mix(words,tokens(note.get("seen","")))+mix(words,tokens(note.get("transfer","")))
        same=bool(guess and r.get("topic")==guess)
        if words and not exact and r["id"] not in goals and not (same or relevance):continue
        if action and not exact and r["id"] not in goals and not same and not (words & tokens(name)):continue
        score=1000 if exact else (60*same+relevance+12*bool(note)+12*(stack==observed and bool(stack)))
        if q and q in name:score+=45
        if r["id"] in goals:score+=210+20*goals[r["id"]]
        if not stack and not exact and r.get("family") and r["family"]!=r["id"]:score-=4
        rows.append((score,r))
    # Vary the example inside the most relevant group. Contrast with another source when possible.
    rows.sort(key=lambda x:(-x[0],x[1]["id"]))
    hits=[]
    while rows and len(hits)<limit:
        top=rows[0][0]
        pool=[r for score,r in rows if score>=top-(14 if hits else 5)]
        if stack and not hits:
            pool=[r for r in pool if r.get("sample",{}).get("stack")==stack] or pool
        used={x["source"] for x in hits}
        pool=[r for r in pool if r["source"] not in used] or pool
        r=pool[(variant-1)%len(pool)]
        hits.append(describe(r,stack))
        rows=[pair for pair in rows if pair[1] is not r and (literal or not r.get("family") or pair[1].get("family")!=r["family"])]
    return hits


def lessons(query="",topic=None,stack=None,series=None,limit=3):
    q=norm(query)
    terms=queries(q)
    guess=topic or infer(q)
    hits=[]
    for l in data()["lessons"]:
        if topic and topic!=l["topic"]:continue
        if stack and stack not in l["stack"]:continue
        if series and l["series"]!=series:continue
        name=norm(l["title"]+" "+" ".join(l["tools"]))
        score=6*mix(terms,tokens(name))+mix(terms,tokens(l["mechanism"]+" "+l["adapt"]))
        if q and (q==l["id"].lower() or q in name):score+=100
        if guess==l["topic"]:score+=12
        if terms and not score:continue
        hits.append((score,l))
    return [l for _,l in sorted(hits,key=lambda p:-p[0])[:limit]]


def plan(query,kit=None,route=None,topic=None,stack=None,variant=1,exclude=(),reduced=False,pinned=False,action=None):
    q=norm(query)
    stack=stack or stack_for(q)
    partial=local_still(q)
    limits=omits(q)+partial
    original=q
    q=" ".join(OMIT.sub(" ",q).split())
    view = layouts().get(route)
    if view:
        if topic and topic!=view["topic"]:raise ValueError("Проверь тему выбранной компоновки.")
        topic,action = view["topic"],view["action"]
        pinned=True
    if action:topic=data()["actions"][action]["topic"]
    scene=data()["routes"].get(route)
    if route and not scene and not view:raise ValueError("Не найдена композиция "+route)
    if scene and not kit:kit=route.split("-")[0]
    paper=print_job(q)
    display=bool(WEB.search(q) or re.search(r"\b(?:экран\w*|цифров\w*|демонстраци\w*|видеопрезентаци\w*|onscreen|digital|web|demo)\b",q))
    physical=kit in ("print","packaging","object","signage","email")
    if kit in STILL_KITS:
        eligible=topic or MOVING.search(q) or (kit=="culture" and display)
        if paper or not eligible or (physical and not display):
            if not pinned:return None
            paper=True
    money=payment(q)
    pending=money and OUTCOME.search(q)
    critical=money or kit in ("checkout","finance")
    guessed=infer(q)
    if view and (paper or critical):
        raise ValueError("Для печати и финансовых операций выбери композицию основного набора.")
    if scene and pinned and topic and not action and scene["topic"]!=topic:
        raise ValueError("Сценарий отличается от сценария выбранной композиции.")
    # A pinned page layout must not replace an explicit operation.
    action=action or (None if view or topic else action_for(q))
    if not action and not pinned and guessed=="loading" and not (scene and kit!="motion" and not MOVING.search(q)):
        action="loader"
    # A broad medium like landing page is weaker than the chosen composition.
    if scene and (pinned or (kit=="landing" and not money and not action and not MOVING.search(q)) or (not money and re.fullmatch(
            r"(?:(?:сайт\w*|лендинг\w*|дашборд\w*|портфолио|website|landing|dashboard|page|react) ?)+",q))):
        guessed=None
    task=topic or ("feedback" if pending else None) or guessed or (scene and scene["topic"]) or DEFAULT.get(kit)
    open_brief=not task and not kit and (stack or MOVING.search(q))
    if open_brief:
        task=("switch","scroll","page","dialog","type","layout","media","physics","vector")[variant-1]
    if action and pinned and not critical and not paper:
        task=data()["actions"][action]["topic"]
    if not task:
        if kit:return None
        if paper or reduced or STATIC.search(q):task="reveal"
        else:raise ValueError("Уточни действие или выбери --topic из списка topics.")
    if action and (critical or data()["actions"][action]["topic"]!=task):action=None
    use=scene and scene["topic"]==task and not action and not pending and not (money and kit not in ("checkout","finance"))
    if not pinned and (kit=="motion" and guessed or re.search(r"\b(?:анимац\w*|animate\w*|motion)\b",q) and guessed):
        use=False
    guide=dict(data()["topics"][task])
    if use:guide.update(scene)
    if action:guide.update(data()["actions"][action])
    if action=="model" and re.search(ACTION_PATTERNS["swatch"],q):
        guide.update(title="Смена материала на модели",
                     question="Видна ли разница двух отделок при одном ракурсе и свете?",
                     anchor="Сохрани выбранный угол камеры, масштаб, геометрию, свет и экспозицию.",
                     sequence="Отметь образец рядом с моделью. Дождись готовности карт поверхности и замени материал одним шагом. Укажи, какая отделка видна сейчас.",
                     alternative="Положи рядом два фрагмента одной детали с разной отделкой. Совмести масштаб, изгиб кромки и направление света.",
                     interrupt="Не сбрасывай ручной поворот при смене материала. Игнорируй запоздалую текстуру предыдущего выбора. При ошибке явно назови оставшуюся отделку.",
                     reduced="Покажи подписанные снимки с одной точки и образцы фактур. Выбранный материал отметь сразу.",
                     test="Смени материал дважды при вращении и задержи первую текстуру. Сверь рисунок на изгибе, название, артикул и неподвижный запасной кадр.",
                     still=data()["actions"]["swatch"]["still"])
    if action=="active-nav" and not re.search(r"оглавлен|скролл|прокрутк|scroll",q):
        guide.update(sequence="При открытии раздела выдели его название плотным начертанием на контрастной подложке. Оставь соседние пункты на месте.",
                     interrupt="При отменённом переходе верни метку к открытому разделу. Наведение не меняет выбор.",
                     test="Обойди ссылки клавишей Tab и выбери две подряд. Различимы ли рамка фокуса и отметка открытого раздела?")
    still=reduced or bool(paper or (STATIC.search(q) and not partial)) or (critical and not use and task not in ("feedback","form","dialog","loading"))
    rule="Сравни с неподвижной версией. Если действие и смысл понятны так же хорошо, убери лишнее движение."
    out=dict(topic=task,name=guide["name"],mode="static" if still else "prototype",
             stack=stack,question=guide["question"],anchor=guide["anchor"],reduced=guide["reduced"],
             test=guide["test"],constraint=rule)
    if limits:out["omit"]=limits
    if partial:out["scope"]="Применяй пробу только к указанному изменению. Оставь неподвижным остальное содержимое."
    if action=="contact-sheet":out["scope"]="Все снимки должны быть доступны без перелистывания."
    if action:out.update(action=action,name=guide["title"])
    if open_brief:
        out["scope"]="Действие не указано. Для первой пробы выбрана тема «"+guide["name"]+"». Уточнить можно через --topic."
    if re.search(r"\b(?:react native|реакт нейтив|expo)\b",original):
        out["scope"]="Примеры относятся к вебу. Для React Native проверь жесты, фокус и сокращение движения на устройстве. Переноси только принцип, без кода DOM."
    elif stack=="web" and re.search(r"\b(?:css|без js|no js|without js)\b",original):
        out["scope"]="У работ с пометкой web стек не установлен. Для варианта без скриптов проверь управление и возврат состояния в HTML и CSS."
    if use:out.update(route=route,title=scene["title"])
    if paper and not use:
        out.update(question="Что должно читаться в одном кадре?",anchor="Сохрани иерархию текста и знака в доступной области.",
                   reduced="Проверь окончательную композицию в размере носителя.",test="Сверь результат и макет на целевом носителе.")
        return out
    if critical:
        out["constraint"]="Сумму и получателя сохраняй на виду. Успех только после подтверждённого финального статуса операции. Нажатие, ожидание, таймаут и отказ не подтверждают успех."
        if use:
            if not still:
                out.update(sequence=guide["sequence"],
                           interrupt="Прерывание перехода не меняет данные и не создаёт повторной операции. При возврате сверь расчёт и статус с источником.",examples=[])
            return out
        out.update(anchor="Сохрани идентификатор операции, сумму и подпись текущего состояния.",
                   reduced="Покажи словами последний достоверный статус и доступное действие. При неизвестном результате сначала проверь исходную операцию без повторного списания.",
                   test="На тестовых данных проверь двойное нажатие, pending, потерю связи, отказ, поздний успех и возврат на экран. Сверь статус и число операций.")
        if not still:
            out.update(sequence="Сразу обозначь приём ввода. До финального результата оставь нейтральный статус рядом с операцией. При отказе покажи причину, если она известна.",
                       alternative="Оставь весь чек неподвижным. Меняй только строку статуса с доступным текстовым сообщением.",
                       interrupt="Не создавай вторую операцию при повторном вводе. Сопоставляй ответы с исходной операцией. Сверяй статус после возврата.",
                       examples=[])
        return out
    if not use:
        skip={k.lower() for k in exclude}
        if view and view["id"] in skip:raise ValueError("Выбранная компоновка исключена.")
        if action and guide["still"]["id"].lower() not in skip:
            ref=guide["still"]
            path=FILM.parents[1]/"screens"/(ref["id"]+"-"+str(ref["frame"])+".jpg")
            out["still"]=dict(ref,path=str(path) if path.is_file() else "")
        options=[r for r in guide["layouts"] if r["id"] not in skip]
        if not options:raise ValueError("Исключены все компоновки этого действия.")
        offset=(variant-1)%len(options)
        options=options[offset:]+options[:offset]
        if view:options.sort(key=lambda r:r["id"]!=view["id"])
        out["layouts"]=options
    if still:
        out["constraint"]="Убедись, что без анимации доступны все действия и понятны причина изменения и итог. Проверь клавиатуру и касание."
        return out
    if action:
        picked=curated_examples(action,q,stack,variant,exclude," ".join(limits))[:2]
        if stack=="react":
            ids=[p["id"] for p in picked]
            if action=="model" and re.search(ACTION_PATTERNS["swatch"],q):
                if ids==["MO173","RB104"]:
                    out["look"]="У диска проверь видимость метки выбора. У кроссовка проследи за краем подошвы при повороте. Смену покрытия при неподвижной камере проверь на самой модели."
            elif ids==guide["react_study"]["ids"]:
                out["look"]=guide["react_study"]["look"]
        elif stack=="js" and [p["id"] for p in picked]==["MO086","MO088"]:
            out["look"]="Сравни размер блика на одной грани при смене материала. На клетчатом основании проследи за положением камеры. Раздели эти два изменения."
    else:
        picked=find(original,task,stack,limit=2,variant=variant,exclude=exclude)
    out.update(sequence=guide["sequence"],alternative=guide["alternative"],interrupt=guide["interrupt"],
               examples=[{k:item[k] for k in ("id","title","url","observed_stack","requested_stack","direct")}for item in picked])
    lesson=lessons(q,task,stack,limit=1) or lessons(q,task,"web",limit=1)
    if action:
        lesson=[x for x in lesson if (queries(q)&tokens(x["title"]+" "+x["mechanism"]))-{"сделай","изменения","экрана","only"}]
    if lesson:out["lesson"]=lesson[0]["id"]
    if not picked and stack and q and tokens(q) and not action:
        # A title may describe a different subject than the selected action.
        other=find(original,stack=stack,limit=2,variant=variant,exclude=exclude,direct=True)
        near=[{k:r[k] for k in ("id","title","topic","url")}for r in other
              if r["topic"]!=task and tokens(q)&tokens(r["title"])]
        if near:out["related"]=near
    if not picked:out["boundary"]="Нет подходящих разборов при выбранных ограничениях. Принцип можно испытать отдельно."
    return out


def print_plan(p, show_layout=True):
    if not p:return
    print("\n"+("Статичная версия" if p["mode"]=="static" else "Проба движения"),"—",p["name"],"["+p["topic"]+"]")
    if p.get("scope"):print(p["scope"])
    if p.get("omit"):print("Учти запрос —",", ".join(p["omit"]))
    if p.get("route"):print(p["title"],"["+p["route"]+"]")
    print(p["question"],p["anchor"])
    if show_layout and p.get("layouts"):
        layout=p["layouts"][0]
        print("["+layout["id"]+"]",layout["name"],"—",layout["scene"])
        print("На телефоне —",layout["narrow"])
    for key,title in (("sequence","Проба"),("alternative","Другой подход"),("interrupt","Прерывание"),
                      ("reduced","Без движения"),("test","Проверка"),("constraint","Ограничение")):
        if key in p:print(title,"—",p[key])
    for x in p.get("examples",[]):
        print(x["id"],x["title"],"("+x["requested_stack"]+")",x["url"])
        if not x["direct"]:print("По кадрам изучена версия",x["observed_stack"])
    if "look" in p:print("В примерах —",p["look"])
    if "still" in p:
        r=p["still"]
        print("Кадр",r["frame"],"из ["+r["id"]+"]",r["title"],"—",r["source"])
        print(r["look"])
        if r["path"]:print(r["path"])
        print(r["url"])
    if "lesson"in p:print("Разбор реализации или принципа —",p["lesson"])
    if "boundary"in p:print(p["boundary"])
    for item in p.get("related",[]):
        print("Близко по названию, другая тема —",item["id"],item["title"],"["+item["topic"]+"]",item["url"])


def print_row(r):
    print("\n["+r["id"]+"]",r["title"])
    if "series" in r:
        print(r["series"],", ".join(r["tools"]))
        print(r["url"])
        for key,title in [("mechanism","Принцип"),("adapt","Применение"),("test","Проверка")]:print(title,"—",r[key])
        return
    print(r["source"],r["requested_stack"],r["url"])
    if r.get("versions"):
        print("Сравнить версии —",", ".join(k+" "+v for k,v in r["versions"].items()))
    for st,note in r.get("shared",{}).items():print(st,"—",note)
    if "boundary"in r:
        print(r["boundary"])
        return
    sample=r["sample"]
    if not r["direct"]:print("Просмотрена другая версия —",r["observed_stack"],r["urls"][r["observed_stack"]])
    method="Кадры из "+sample["browser"] if sample["method"]=="browser"else "Фрагмент превью"
    print(method,"/ примерное время кадров в секундах",", ".join(map(str,sample["times"])))
    if r["frame"]:print(r["frame"])
    for key,title in (("seen","Наблюдение"),("mind","Гипотеза"),("transfer","Перенос"),("test","Проверка")):
        print(title,"—",r["study"][key])


def album(output):
    if output.suffix.lower()!=".html":raise ValueError("Укажи новый файл с расширением .html.")
    template=(ROOT/"movement.html").read_text(encoding="utf-8")
    marker='<script src="library-motion.js"></script>'
    if template.count(marker)!=1:raise ValueError("Проверь версию шаблона.")
    payload=json.dumps(data(),ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    page=template.replace(marker,"<script>window.SMOTRI_MOTION="+payload+";</script>")
    page=page.replace("script-src 'self' file: 'unsafe-inline'", "script-src 'unsafe-inline'")
    with output.open("x",encoding="utf-8")as f:f.write(page)
    print(output.resolve())


def main():
    d=data()
    parser=argparse.ArgumentParser(description="Найти приём движения и проверить его применение")
    sub=parser.add_subparsers(dest="cmd",required=True)
    for cmd in ("stats","topics","routes","actions","layouts","find","plan","read","show","album"):
        c=sub.add_parser(cmd)
        if cmd=="album":
            c.add_argument("output",type=Path)
            continue
        c.add_argument("--json",action="store_true")
        if cmd=="layouts":
            c.add_argument("--topic",choices=d["topics"])
            c.add_argument("--action",choices=d["actions"],metavar="ID")
        if cmd=="show":c.add_argument("id",nargs="+",type=str.upper)
        if cmd in ("find","plan","read"):
            c.add_argument("query",nargs="?",default="")
            c.add_argument("--topic",choices=d["topics"])
            c.add_argument("--stack",choices=STACKS)
        if cmd in ("find","plan"):
            c.add_argument("--variant",type=int,choices=range(1,10),default=1)
            c.add_argument("--avoid",type=str.upper,action="append",default=[])
        if cmd=="plan":
            c.add_argument("--action",metavar="ID",help="Выбрать механику из списка actions")
            c.add_argument("--route",metavar="ID",help="Подобрать движение к композиции из списка routes")
            c.add_argument("--reduced",action="store_true",help="Вывести статичную версию")
        if cmd in ("find","read"):c.add_argument("--limit",type=int,default=4)
        if cmd=="find":
            c.add_argument("--source",choices=SOURCES)
            c.add_argument("--exact",action="store_true",help="Полное название или ID, без близких совпадений")
            c.add_argument("--direct",action="store_true",help="Изучена указанная версия")
            c.add_argument("--links",action="store_true",help="Включить ссылки без разбора")
        if cmd=="read":c.add_argument("--series",choices=d["summary"]["lesson_series"])
    a=parser.parse_args()
    if not 1<=getattr(a,"limit",1)<=100:parser.error("Выбери от 1 до 100 результатов.")
    rows={r["id"]:r for r in d["items"]}
    missing=set(getattr(a,"avoid",()))-rows.keys()
    if a.cmd=="plan":
        missing-={k.upper() for k in layouts()}
        missing-={v["still"]["id"] for v in d["actions"].values()}
    if missing:parser.error("Нет такого примера — "+", ".join(sorted(missing)))
    try:
        if a.cmd=="album":return album(a.output)
        if a.cmd=="stats":result=d["summary"]
        elif a.cmd=="topics":result={k:v["name"]for k,v in d["topics"].items()}
        elif a.cmd in ("routes","actions"):result={k:v["title"]for k,v in d[a.cmd].items()}
        elif a.cmd=="layouts":
            result=[v for v in layouts().values() if (not a.topic or v["topic"]==a.topic)
                    and (not a.action or v["action"]==a.action)]
            if not result:parser.error("Действие и тема не совпадают.")
        elif a.cmd=="show":
            rows.update({r["id"]:r for r in d["lessons"]})
            missing=set(a.id)-rows.keys()
            if missing:parser.error("Нет такого ID — "+", ".join(sorted(missing)))
            result=[describe(rows[k]) if "urls" in rows[k] else rows[k] for k in a.id]
        elif a.cmd=="read":
            result=lessons(a.query,a.topic,a.stack or stack_for(a.query),a.series,a.limit)
        elif a.cmd=="find":
            if a.direct and a.links:parser.error("Выбери либо проверенную версию, либо ссылки.")
            if a.exact and not norm(a.query):parser.error("Укажи название или ID для точного поиска.")
            result=find(a.query,a.topic,a.stack or (None if a.exact else stack_for(a.query)),a.source,a.limit,a.variant,a.avoid,a.links,a.direct,a.exact)
        else:
            if a.action:
                if a.action not in d["actions"]:parser.error("Неизвестное действие — "+a.action)
                if a.route or (a.topic and d["actions"][a.action]["topic"]!=a.topic):
                    parser.error("Укажи действие без конфликтующего сценария или композиции.")
            result=plan(a.query,route=a.route,pinned=bool(a.route),action=a.action,topic=a.topic,stack=a.stack,variant=a.variant,exclude=a.avoid,reduced=a.reduced)
    except FileExistsError:
        parser.error("Файл уже существует. Выбери новое имя.")
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    if a.json or a.cmd=="stats":print(json.dumps(result,ensure_ascii=False,indent=2))
    elif a.cmd in ("topics","routes","actions"):
        for k,v in result.items():print(k,"—",v)
    elif a.cmd=="layouts":
        for r in result:
            print("["+r["id"]+"]",r["name"],"—",r["scene"])
            print("На телефоне —",r["narrow"])
    elif a.cmd=="plan":print_plan(result)
    elif not result:print("Совпадений нет.")
    else:
        for r in result:print_row(r)


if __name__=="__main__":
    main()
