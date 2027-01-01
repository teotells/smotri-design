"""Turn an editorial decision into testable scenes, camera choices and transitions."""
import json
import re
import lab

CARD = [
    ("Выбор между картами","Два назначения","крупные карты на общей оси","Сопоставь назначение, цену выпуска и ограничение в двух колонках.",
     "Покажи оба имени и обе цены до подробностей. Проверь высоту первого окна.",
     "Раскрой пример первого пополнения для выбранного варианта.","Лишний декор отнимает место у второй цены."),
    ("Первая покупка","Сценарий","действие в среде и результат под ним","Начни с вопроса, за что человек платит. Свяжи выбор с подходящей картой.",
     "Сначала список сценариев, затем одна рекомендация и причина.",
     "Сопоставь выбранную ситуацию с исключением и объясни, как сменить вариант.","Сюжет может скрыть ограничение карты."),
    ("Полная стоимость","Расчёт","вертикальный разбор суммы","Поставь сумму покупки, отдельные сборы и итог на общей числовой оси.",
     "Оставь итог рядом с суммой, подробности раскрой ниже.",
     "Сравни первую операцию с повторной без разовых затрат.","При неизвестном курсе нельзя выдавать пример за котировку.")
]
SHOTS = [
    (r"банкомат|снят\w* налич","Наличные","рука подносит телефон к бесконтактному считывателю банкомата",
     "крупный план сбоку, в кадре телефон и зона считывания","Проверь способ снятия у эмитента. Не показывай выдачу денег одновременно с первым касанием."),
    (r"подпис|музык","Подписка","слушатель надевает наушники","по плечи, свет из окна, оставить направление взгляда","Поддержку сервиса и дату списания подтвердить текстом."),
    (r"путеше|поезд[ок]|отел","Поездка","путешественник берёт багаж у выхода","общий план, диагональ от ручки к выходу","Пейзаж задаёт контекст. Не обещать приём карты отелем."),
    (r"плат\w* телефон|бесконтакт|apple pay|google pay","На кассе","телефон у платёжного терминала","уровень руки, продавец вне фокуса","Сверить ориентацию телефона и терминала, не рисовать успешное списание."),
    (r"покупк|магазин","Покупка","человек забирает покупку на кассе","средний план, движение товара из рук в руки","Пакет иллюстрирует контекст, способ оплаты требует отдельного подтверждения.")
]
ROLES = {
    "Арт-директор":"Какой фрагмент потеряет смысл при замене бренда?",
    "Продуктовый дизайнер":"Что выбрать, сколько это стоит и как отменить ошибку?",
    "Графический дизайнер":"Сравни силуэт в миниатюре, оптические оси и переносы в натуральную величину.",
    "Фоторедактор":"Укажи предмет действия на каждой ширине, проверь свет, руки и правдоподобие.",
    "Моушн-дизайнер":"Сравни старт, середину, повтор, прерывание и статичный эквивалент.",
    "Редактор":"Сверь каждое существенное обещание, цену и срок с разрешённым источником.",
    "Потенциальный клиент":"Без объяснения автора перескажи предложение и назови причину сомнения."
}


def read(path):
    if path.stat().st_size>250000:raise ValueError("Сократи локальный JSON до 250 КБ.")
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict):raise ValueError("Нужен объект JSON.")
    return data


def author(path):
    data=read(path)
    keys=set("title first geometry proof next mobile abandon".split())
    if set(data)!=keys or not all(isinstance(v,str) and 0<len(v.strip())<=600 for v in data.values()):
        raise ValueError("Для авторской идеи нужны текстовые поля "+", ".join(sorted(keys)))
    return dict(data,origin="автор",approval=False)


def storyboard(profile, q, kit, excluded, detail, financial=False):
    disabled=bool(re.search(r"без (?:готовых |новых )?(?:фото|изображен)|(?:фото|снимки) запрещ|no photos|without (?:images|photos)|^фото$",excluded))
    vector=kit in ("brand","icons","system","editor","data","admin","checkout")
    cues=[(name,thing,camera,risk) for rx,name,thing,camera,risk in SHOTS if re.search(rx,q)]
    if not financial or disabled or vector:cues=[]
    cues=[row for rx,*row in SHOTS if tuple(row) in cues and not re.search(rx,excluded)]
    if not cues:
        cues=[("Целое",detail or profile["anchor"],profile["camera"],profile["limit"]),
              ("Подробность",profile["anchor"],"Увеличь значимую деталь, сохрани связь с целым.",profile["next"])]
    mode="оригинал и типографика" if disabled or vector else "оригинал, при необходимости GPT ImageGen"
    shots=[]
    for i,(name,thing,camera,risk) in enumerate(cues):
        side=("справа","слева")[i%2]
        framing="Сохрани точку действия в центре кадра 4:5. Для 16:9 оставь свободное поле "+side+"."
        if disabled or vector:
            camera="Только доступные тексты, числа и разрешённые исходники."
            framing="Сверь узкую и широкую версии без фотографии."
        shots.append(dict(name=name,subject=thing,camera=camera,framing=framing,verify=risk,
            prompt=None if vector or disabled else f"{thing}. {camera}. {framing} Свет и фактура как в утверждённой серии. Без текста, логотипов и имитации интерфейса."))
    return dict(mode=mode,shots=shots,proofsheet="Собери серию рядом. Сверь направление света, масштаб, температуру и повтор ракурсов. Проверь каждую обрезку на месте.")


def movement(profile, static, anchor, effect):
    still="Сохрани опору и сразу покажи конечное состояние с подписью."
    return dict(anchor=anchor,trigger="Только после действия или входа в сцену. Не задерживать доступ к содержанию.",
        phases=[still] if static else ["Показать исходную опору.",effect,"Остановить при достижении результата."],
        interruption="При повторе начать с текущего положения. Не дублировать операцию. При отмене вернуть фокус.",
        reduced=still,remove="Убери движение, если оно мешает повтору или не помогает проследить изменение.")


def attach(result,args,topic):
    kit=result["kit"]["id"]
    profile=next(r for r in lab.rows("craft") if r["kit"]==kit)
    art=result["art"]
    page=result.get("page") or {}
    principal=page.get("focus")
    brief=result["brief"]
    fact=art["fact"]
    q=" ".join(filter(None,[args.query,args.goal,args.detail,fact,*brief["given"],*brief["requires"],*([line for block in page.get("blocks",[]) for line in block["body"]])])).lower()
    excluded=args.exclusions+" "+" ".join(brief["deferred"]).lower()
    card=(topic=="card" or re.search(r"виртуальн\w* карт|банковск\w* карт|\bvisa\b",q)) and kit in ("landing","finance","service","mobile")
    compare=card and re.search(r"между|дв[уеа]|выб[ои]|сравн|\bили\b|разниц|кажд|подойд",q) and not re.search(r"единственн\w* карт|одн[ау] (?:виртуальн\w* )?карт",q)
    order=[2,0,1] if principal=="price" else [1,0,2] if principal in ("example","terms") else [0,1,2]
    price_blocked=bool(re.search(r"цен|стоим|тариф|price|сбор|сумм",excluded))
    card_concepts=compare and not (args.route or args.view or args.director.case or args.series or args.action)
    if card_concepts and price_blocked:
        order=[0,1,2]
    import focus
    lens=None
    move=result.get("motion") or {}
    if not (card or args.route or args.view or args.director.case or args.series or args.action or args.reduced
            or move.get("action") not in (None,"compare") or principal and page["reason"]["field"]!="inferred"):
        lens=focus.select(kit,q,excluded)
        if lens:focus.compose(result,args,profile,lens)
    anchor=profile["anchor"]
    action=profile["motion"]
    if card:
        anchor="назначение выбранной карты" if price_blocked else "карта и сумма к зачислению"
        action="Сохрани выбранную карту при раскрытии условий." if price_blocked else "Покажи изменение составляющих суммы, сохраняя выбор карты и исходную валюту."
    hero=(page.get("blocks") or [{}])[0]
    for i,(idea,option) in enumerate(zip(art["ideas"],result["directions"])):
        variation=idea["study"]["origin"]
        if card_concepts:
            name,proof,geometry,first,mobile,after,risk=CARD[order[i]]
            if price_blocked and order[i]==0:
                first="Рядом с каждой картой покажи назначение и ограничения."
                mobile="Сначала покажи различия двух вариантов."
                risk="Важное условие оказалось только под раскрытием."
                after="Открой пример выбранного действия."
            if price_blocked and order[i]==2:
                name,proof,geometry="Границы применения","Ограничение","матрица совместимости"
                first,mobile,after,risk=("Сопоставь ограничения по строкам.","Сначала главное различие, затем остальные строки.",
                       "Раскрой исключение для выбранной строки.","Не приписывай карте неподтверждённую функцию.")
            idea["study"]=dict(origin=variation,principle=proof,instruction=first,test=risk)
            idea.update(title=name,scene=first,mobile=mobile,continuation=after,risk=risk,anchor=anchor,
                        premise=fact,test="Сверь назначение и ограничения до выбора. "+risk)
            import direction
            option["route"].update(name=name,scene=first,narrow=mobile,verify=idea["test"],when=proof)
            option.update(composition=geometry+". "+first,mobile=mobile,motion=action,
                material="Сохрани утверждённые пропорции и оформление карт. Мягкий боковой свет без отблеска на номинале.",
                type="Название 24/28, условия 16/22. Табличные цифры, валюта рядом с числом." if not price_blocked else "Названия 24/28, условия 16/22 на общей оси.",
                color="Используй утверждённые цвета продукта. Продублируй различие словами.",
                avoid="Не скрывай условия между слайдами и не рисуй статус одобрения.")
            if not args.style and not args.director.rules:
                option["perception"]="Сравни силуэт, доступность условий и путь к выбору."
                option["name"]=name
            idea["axes"]=dict(entry=name,object="карта",structure=geometry,action=proof,evidence=proof,mobile=mobile)
            idea["history"]=direction.nearest(idea["axes"],args.director.history)
        else:
            proof=args.detail or idea["axes"]["evidence"]
            geometry=idea["axes"]["structure"]
            first,mobile=idea["scene"],idea["mobile"]
            after,risk=idea["continuation"],idea["risk"]
            if lens:anchor=idea["anchor"]
        idea["direction"]=dict(entry=first,proof=proof,geometry=geometry,anchor=anchor,
            next=after,mobile=mobile,abandon=risk,light=option["material"],type=option["type"],
            rhythm=[profile["first"], profile["next"],hero.get("transition") or profile["limit"]],
            motion=movement(profile,args.reduced or (result.get("motion") or {}).get("mode")=="static",anchor,action))
    if card_concepts or lens:
        if move and not move.get("action"):
            main=art["ideas"][0]
            move.update(title=main["title"],anchor=main["anchor"],question=main["test"],test=main["test"],
                        reduced=main["mobile"])
            if move["mode"]!="static":move.update(sequence=action,alternative=main["mobile"])
        import direction
        for row in art["comparisons"]:
            a,b=[next(r for r in art["ideas"] if r["route"]==key) for key in row["routes"]]
            shared=direction.same(a["axes"],b["axes"])
            row.update(same=shared,different=[k for k in direction.AXES if k not in shared],inspect=len(shared)>3)
    if card_concepts:
        art["contrast"]=dict(id="choice",kits=[kit],title="Сравнимость карт",
            good="Одинаковые признаки стоят на общей оси.",bad="Второе условие исчезло в узком окне.",
            test="Попроси назвать различие до прокрутки.",factor="Виден ли выбор на обеих ширинах?")
    if args.idea:art["independent"]=author(args.idea)
    if args.reduced or move.get("mode")=="static":
        for option in result["directions"]:
            option["motion"]=move.get("reduced") or "Сразу показать результат без движения."
    for idea in art["ideas"]:
        idea["direction"]["basis"]=dict(fact=fact,claims=hero.get("claims",[]),change=brief.get("change"))
        if brief.get("change"):idea["direction"]["motion"]["test"]=brief["change"]
    art["seriesPlan"]=storyboard(profile,q,kit,excluded.strip(),args.detail,card or topic in ("cash","tap"))
    for n,shot in enumerate(art["seriesPlan"]["shots"]):
        shot.update(palette=result["directions"][0].get("palette",[]),order=n+1,
            purpose="Узнать задачу" if n==0 else "Проверить другую ситуацию или значимую деталь")
    art["reviewSheet"]=[dict(role=k,question=v,material=ref) for (k,v),ref in zip(ROLES.items(),
        ["первое окно и вся полоса в миниатюре","основное действие и ошибка","текст и ритм при 100% и 200%",
         "контактный лист и оба кадрирования","старт, изменение, прерывание и статика","источник и точная строка","неподписанный экран и вопрос из брифа"])]
    art["review"]=dict(roles=ROLES,order=["снимок без пояснений","сверка с брифом","одна правка","новый снимок"],
        voice="Модельный разбор. Опрос людей учитывается отдельно.")
    focus.verify_fit(result,args,card_concepts or lens)
    art["release"]="6.5"


def show(art):
    print("\nОпоры для просмотра")
    for anchor in art["anchors"]:
        print(anchor["role"],anchor["id"],"·",anchor["why"])
    print("Источники для проверки",", ".join(s["name"] for s in art["research"]["sources"]))
    print("Материалы",art["seriesPlan"]["mode"])
    for shot in art["seriesPlan"]["shots"]:print(shot["name"],"·",shot["camera"],"·",shot["verify"])
    extras(art)


def extras(art):
    if art.get("decision"):
        d=art["decision"]
        print("Основание",d["trace"]["phrase"],"·",d["choice"])
        if art.get("retrieval"):print("Кадры",art["retrieval"]["reason"])
        if art.get("taste"):print("Из сравнений",art["taste"]["consider"])
    if art["fit"]["inspect"]!=art["fit"]["first"]:print("Сначала проверь",art["fit"]["inspect"],"·",art["fit"]["why"])
    for shot in art["research"].get("local",[]):print("Сверить локально",shot["file"],shot["region"])
    for r in art.get("memory",{}).get("use",[]):print("Выбор",r["after"],"·",r["reason"])
    if art.get("brand"):print("Бренд",art["brand"]["id"],"·",art["brand"]["signature"])
    if art.get("independent"):print("Авторская проба",art["independent"]["title"])
