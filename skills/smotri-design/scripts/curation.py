"""Assign a job to each reference. A visible object is not proof of an operation."""
import re
import frames

ROLES = ("задача", "приём", "граница")


def domain(query):
    if re_has_product_card(query):
        return "commerce"
    if re.search(frames.MAP, query):
        return "map"
    hit = frames.subject(query)
    return hit[0] if hit else None


def re_has_product_card(query):
    return re.search(r"карточк\w* товар|product card", query) and not re.search(frames.MONEY, query)


# Match the evidence in individual frames, not in titles, tests or speculative lessons.
TOPICS = {
    "card": (
        (r"виртуальн\w* карт", r"выбор|выпуск", "Найди условия у места выпуска. Две разные карты и их цены проверь отдельно."),
        (r"банковск\w* карт", r"две|двух|рядом", "Сопоставь карты в одном масштабе. Силуэт должен читаться и на телефоне."),
        (r"виртуальн\w* карт|кошельк", r"остат|сумм", "Раздели деньги на карте и в кошельке. Внешний вид карты не доказывает её тариф.")),
    "cash": (
        ("банкомат", "баланс|сумм|услуг", "Найди, где человек выбирает операцию. Проверь способ снятия в документации."),
        ("банкомат|клавиш", "рука|экран|клавиатур", "Проверь, видно ли действие руки и место контакта."),
        ("карт[уыа]|кошельк", "сумм|остат", "Отдели демонстрацию от подтверждённой выдачи денег.")),
    "tap": (
        ("виртуальн.+карт|бесконтакт|apple pay|google pay", "кошел|оплат|платить", "Проверь связь карты с мобильным кошельком и условия подключения."),
        ("телефон|банковск.+карт", "рук|наклон", "Сохрани зону контакта при кадрировании."),
        ("сумм|баланс", "платеж|перевод", "Не путай запрос операции с успехом.")),
    "map": (
        ("карт[аеыуы]", "маршрут|улиц|метро", "Сверь метку и маршрут."),
        ("карт[аеыуы]", "район|дорог|точк", "Проверь читаемость при отдалении."),
        ("карт[аеыуы]", "список|адрес", "Проверь, сохранится ли выбор при смене вида.")),
}


def assign(result, args, db, studies, screens, card, norm):
    q = norm(" ".join(filter(None, [args.query, args.goal, args.fact])))
    topic = domain(q)
    roles = []
    existing = result["references"]
    pinned = args.route or args.view or (result.get("motion") or {}).get("still")
    if topic in TOPICS and not pinned and result["kit"]["id"] in ("finance", "landing", "map", "service", "mobile", "checkout"):
        catalog = {w["id"]: w for w in db["works"]}
        blocked = set(result["excluded"])
        used = set()
        sources = set()
        for idx, (object_rx, context_rx, test) in enumerate(TOPICS[topic]):
            scored = []
            for key, group in screens.items():
                if key in used or key in blocked or key not in studies:
                    continue
                w = catalog[key]
                for n, pic in enumerate(group["pictures"], 1):
                    seen = norm(pic["seen"])
                    if not re.search(object_rx, seen):
                        continue
                    if not idx and not pic["role"].startswith("Экран"):
                        continue
                    if topic == "map" and re.search(frames.MONEY, seen):
                        continue
                    related = bool(re.search(context_rx, seen))
                    if idx and not related:
                        continue
                    scored.append(((related, w["source"] not in sources,
                                    len(set(q.split()) & {x for x in seen.split() if len(x)>4})), key,n,pic))
            if not scored:
                continue
            _,key,n,pic = max(scored, key=lambda v:v[0])
            w = catalog[key]
            used.add(key)
            sources.add(w["source"])
            roles.append(dict(card(w,studies), why=test,role=ROLES[idx], evidence=dict(
                number=n, seen=pic["seen"], source=pic["source"], file=pic["file"], type=pic["role"]),
                analysis=studies[key], extra=screens[key]))
        if roles and roles[0]["role"] == ROLES[0]:
            sample = result["directions"][0]["route"]
            sample.update(sample=roles[0]["id"], look=roles[0]["why"])
            result["references"] = roles + [v for v in existing if v["id"] not in used][:3-len(roles)]
    todo = [name for name in ROLES if not any(r.get("role")==name for r in result["references"])]
    for ref in result["references"]:
        if "role" not in ref:
            ref["role"] = todo.pop(0)
        info = ref.get("analysis") or studies.get(ref["id"],{})
        ref["boundary"] = info.get("limit") or "Проверь границу аналогии по исходному кадру."
        ref["basis"] = "описание кадра" if ref.get("evidence") else "описание работы"
    result["art"]["anchors"] = [dict(id=r["id"], role=r["role"],why=r["why"],
         frame=r.get("evidence",{}).get("number"), boundary=r["boundary"]) for r in result["references"]]
    return topic


def related_material(result, args, topic):
    """These are leads to inspect. A local result is never proof of a website or tap."""
    import lab
    import json
    kit=result["kit"]["id"]
    need={
        "landing":"web direction photo", "brand":"brand studio type", "motion":"motion direction",
        "portfolio":"direction web", "social":"photo brand", "signage":"physical type",
        "packaging":"physical brand", "object":"physical photo", "print":"type physical",
        "media":"type local","culture":"local physical","icons":"brand type"
    }.get(kit,"product local")
    if topic in TOPICS:need="product web photo" if topic!="map" else "product physical local"
    if kit in ("checkout","admin","system","health","education","service","email"):need+=" access"
    directory=lab.rows("sources")
    selected=[]
    for group in need.split():
        opts=[s for s in directory if s["group"]==group]
        selected.append(opts[(args.variant-1)%len(opts)])
    lessons=list(lab.studies())
    current=[r["id"] for r in result["references"]]
    eligible=[r for r in lessons if (r["id"] in current or r["kit"]==kit) and r["id"] not in result["excluded"]]
    eligible.sort(key=lambda r:r["id"] not in current)
    refs=dict(sources=selected,studies=[{k:s[k] for k in ("id","name","proposal","mobile","check","url")} for s in eligible[:2]],
              status="Открой и проверь источники. Предложения для телефона — гипотезы.")
    groups={"finance":"sum unit","checkout":"sum label","landing":"scale rhythm","data":"scale sum",
        "commerce":"unit focus","packaging":"focus tone","media":"type rhythm","brand":"crop focus",
        "motion":"time label","map":"tone label","social":"crop type","mobile":"label time",
        "health":"label scale","admin":"label tone","email":"type tone","print":"type scale"}.get(kit,"type rhythm")
    if topic in ("card","cash"):groups="sum unit"
    if args.reduced:groups=groups.replace("time","rhythm")
    pool=lab.cases()
    refs["practice"]=[]
    for name in groups.split():
        choices=[r for r in pool if r["group"]==name]
        row=choices[(args.variant-1)%len(choices)]
        refs["practice"].append({k:row[k] for k in ("id","factor","exception")})
    if args.vision:
        if args.vision.stat().st_size>500000:raise ValueError("Ожидается компактная выдача vision.py search.")
        data=json.loads(args.vision.read_text(encoding="utf8"))
        if not isinstance(data,dict) or data.get("schema")!="smotri-neighbors-1" or not isinstance(data.get("results"),list):
            raise ValueError("Проверь формат локальной выдачи visual search.")
        from pathlib import Path
        refs["local"]=[]
        grid=data.get("tonalGrid")
        if grid is not None:
            if not isinstance(grid,list) or len(grid)!=9 or not all(type(v) is int and 0<=v<=255 for v in grid):
                raise ValueError("Нужна сетка тонов 3 × 3.")
            refs["tonalGrid"]=grid
        for row in data["results"][:3]:
            if not isinstance(row,dict) or not isinstance(row.get("file"),str) or Path(row["file"]).name!=row["file"] or row.get("region") not in ("full","left","right","top","bottom"):
                raise ValueError("Укажи локальное имя и область снимка.")
            if row.get("checked"):
                from datetime import date
                date.fromisoformat(row["checked"])
            if row.get("box") is not None:
                box=row["box"]
                if not isinstance(box,list) or len(box)!=4 or not all(type(x) in (int,float) and 0<=x<=1 for x in box) or box[0]>=box[2] or box[1]>=box[3]:
                    raise ValueError("Проверь границы области.")
            refs["local"].append(dict(file=row["file"],region=row["region"],checked=row.get("checked"),box=row.get("box"),state="проверить глазами"))
    result["art"]["research"]=refs
