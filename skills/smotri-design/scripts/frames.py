"""Evidence is scoped to one picture. An analogy is not an observed transition."""
import re
from types import SimpleNamespace
import atlas

# Every pattern in a row must match the SAME observation. Intent is not taken from titles.
INTENTS = (
    ("batch", r"(?:массов|группов|пакетн|bulk|batch)", "массовая правка",
     (r"массов|группов|несколько строк|выделенн\w* строк",r"измен|правк|назнач|примен|редакт")),
    ("decline",r"(?=.*(?:ошиб|отказ|отклон|сбой|fail|declin))(?=.*(?:оплат|платеж|payment|checkout))",
     "ошибка оплаты",(r"оплат|платеж|payment",r"ошибк|отказ|отклон|не прош|не удалос|неуспеш|declin|failed")),
    ("date",r"выб(?:ор\w*|рать) (?:дат|период)|диапазон дат|date ?(?:picker|range)","календарь",
     (r"\bкалендар",r"пол[яе] дат|выбор\w* дат|поверх форм|диапазон дат|недел|дн[яеи]|шкал\w* времени|столбц\w* дней|выделенн\w* дат")),
    ("cart",r"корзин|\bcart\b","корзина",
     (r"корзин|мой заказ|списке заказа",r"итог|счетчик|количеств|цен|доставк|товар|позици")),
)
IGNORE=set("как в на с for of and экране интерфейс экран пример показать найти кому за между двух две пожалуйста".split())
MONEY = r"(?:банковск|виртуальн|кредитн|дебетов|плат[её]жн|цифров)\w* карт[аыеуоймих]*\b|\bvisa\b|\bmastercard\b|virtual card"
MAP = r"карт\w* (?:местност|город|маршрут|мира|метро)|географ|\bmap\b"
def card_intent(q):
    if re.search(MAP,q) or "карточк" in q and not re.search(MONEY,q):
        return False
    return bool(re.search(MONEY,q) or re.search(r"\bкарт(?:а|ы|у|ой|ами|е|ах|ам)?\b",q) and
        re.search(r"поезд|выпус|подпис|пополн|кошел|оплат|платить|финтех|сравн|банкомат",q))

def subject(q):
    if re.search("банкомат|сняти[ея] налич|снять налич|withdraw|\\batm\\b",q):
        return ("cash",r"банкомат|купюр|\batm\b",r"сняти|снять|выдач\w* налич|withdraw" if re.search("снят|выдач|withdraw",q) else "")
    if re.search(r"apple pay|google pay|(?:платить|оплат\w*) телефон|tap to pay",q):
        return ("tap",r"apple pay|google pay|бесконтактн|считывател|(?:оплат|платить)\w* телефон",r"оплат|терминал|касс|считывател|платит" if re.search("плат|tap",q) else "")
    if card_intent(q):
        action=r"выбор|выбрать|сравн|переключ" if re.search("сравн|выб[ио]|выбер",q) else r"выпус|оформ" if re.search("выпус|оформ",q) else ""
        return ("card", r"виртуальн\w* карт[аыеуоймих]*\b|virtual card" if "виртуальн" in q or "virtual" in q else MONEY,action)
    return None

def record(row):
    """The older visual cards have layout, not observation. Preserve provenance."""
    out={k:row[k] for k in ("id","title","source","url","limit")}
    field=next((k for k in ("observation","layout") if row.get(k)),None)
    return dict(out,observation=row.get(field) if field else "Наблюдение отсутствует.",field=field)

def stems(words):
    # Conservative inflections, never substring-match a product card or картограф.
    return {re.sub(r"(?<=\w{4})(?:иями|ого|ыми|ими|ами|ах|ов|ой|ом|ую|ых|ое|ый|ая|ы|а|я|и|е|у)$","",w) for w in words}


def intent(q):
    return next((r for r in INTENTS if re.search(r[1],q)),None)


def match(rows,groups,query,role,norm,terms,related=None):
    q=norm(query)
    rule=intent(q)
    target=None if rule else subject(q)
    words=terms(q)-IGNORE
    roots=stems(words)
    extra=[]
    if rule:
        if rule[0]=="cart" and re.search(r"измен\w* цен|смен\w* цен",q):extra.append(r"измен\w* цен|смен\w* цен")
        if re.search(r"пуст\w*|\bempty\b",q):extra.append(r"пуст\w*|\bempty\b")
    found=[]
    for rank,w in enumerate(rows):
        for n,pic in enumerate(groups.get(w["id"],{}).get("pictures",[]),1):
            if pic["role"]!=role:continue
            seen=norm(pic["seen"])
            shared=words & terms(seen)
            if rule:
                if not all(re.search(rx,seen) for rx in (*rule[3],*extra)):continue
            elif target:
                topic, what, verb=target
                if not re.search(what,seen):continue
                conditions=[verb]
                if "подпис" in q:conditions.append("подпис")
                if "сравн" in q:conditions.append(r"сравн|две карт|два вариант|пара карт")
                if "яблок" in q or "apple pay" in q:conditions.append("apple pay")
                if "google pay" in q:conditions.append("google pay")
                if any(rx and not re.search(rx,seen) for rx in conditions):
                    if related is not None:
                        related.append(dict(id=w["id"],number=n,role=role,seen=pic["seen"],source=pic["source"],
                            file=pic["file"],gap="Предмет виден. Вся операция или уточнение запроса не подтверждены."))
                    continue
            elif words and not words.issubset(shared) and q!=norm(w["id"]):
                if not roots.issubset(stems(terms(seen))):continue
            elif not words and q!=norm(w["id"]):
                continue
            score=len(shared)
            if rule and rule[0]=="date":
                score+=5*bool(re.search(r"пол[яе] дат|выбор\w* дат|столбц\w* дней|поверх форм|диапазон дат",seen))
            if rule and rule[0]=="cart":
                score+=3*bool(re.search(r"счетчик",seen))+3*bool(re.search(r"измен\w* цен",seen))
            found.append((-score,rank,n,w,dict(number=n,role=role,seen=pic["seen"],
                         source=pic["source"],file=pic["file"],topic=rule[0] if rule else target[0] if target else "words")))
    best={}
    for _,_,_,w,frame in sorted(found,key=lambda v:v[:3]):
        best.setdefault(w["id"],(w,frame))
    return list(best.values())


def evidence(q,db,matched,limit,norm,related=()):
    rule=intent(norm(q))
    query=rule[2] if rule else q
    topic=subject(norm(q)) if not rule else None
    if topic:query={"card":"оплата","tap":"оплата","cash":"банкомат"}[topic[0]]
    hits=atlas.search(db["references"],SimpleNamespace(query=query,source="",visual=False,limit=10))
    docs,analogies=[],[]
    for row in hits:
        item=record(row)
        if "документац" in row["source"].lower():docs.append(item)
        else:analogies.append(dict(item,transfer=row["transfer"]))
    return dict(visible=matched,related=related[:limit],documentation=docs[:limit],analogies=analogies[:limit],
                gap=None if matched else "Нет прямого совпадения в наблюдении одного кадра. Нужна проверка на продукте.",
                note="Источники атласа подобраны по теме. Последовательность действий и условия клиента проверь отдельно.")
