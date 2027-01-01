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
IGNORE=set("как в на с for of and экране интерфейс экран пример показать найти".split())


def intent(q):
    return next((r for r in INTENTS if re.search(r[1],q)),None)


def match(rows,groups,query,role,norm,terms):
    q=norm(query)
    rule=intent(q)
    words=terms(q)-IGNORE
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
            elif words and not words.issubset(shared) and q!=norm(w["id"]):
                continue
            score=len(shared)
            if rule and rule[0]=="date":
                score+=5*bool(re.search(r"пол[яе] дат|выбор\w* дат|столбц\w* дней|поверх форм|диапазон дат",seen))
            if rule and rule[0]=="cart":
                score+=3*bool(re.search(r"счетчик",seen))+3*bool(re.search(r"измен\w* цен",seen))
            found.append((-score,rank,n,w,dict(number=n,role=role,seen=pic["seen"],
                         source=pic["source"],file=pic["file"],topic=rule[0] if rule else "words")))
    best={}
    for _,_,_,w,frame in sorted(found,key=lambda v:v[:3]):
        best.setdefault(w["id"],(w,frame))
    return list(best.values())


def evidence(q,db,matched,limit,norm):
    rule=intent(norm(q))
    query=rule[2] if rule else q
    hits=atlas.search(db["references"],SimpleNamespace(query=query,source="",visual=False,limit=10))
    docs,analogies=[],[]
    for row in hits:
        item={k:row[k] for k in ("id","title","source","url","observation","limit")}
        if "документац" in row["source"].lower():docs.append(item)
        else:analogies.append(dict(item,transfer=row["transfer"]))
    return dict(visible=matched,documentation=docs[:limit],analogies=analogies[:limit],
                gap=None if matched else "Нет прямого совпадения в наблюдении одного кадра. Нужна проверка на продукте.",
                note="Источники атласа подобраны по теме. Последовательность действий и условия клиента проверь отдельно.")
