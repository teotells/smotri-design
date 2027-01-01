"""Portable brand contract. Contrast and declared use are auditable, recognition is a human test."""
import argparse
import json
import re
from pathlib import Path
from craft import read

CHANNELS={
 "site":("Сайт","Полное имя на широкой полосе. На узкой проверь компактный знак и доступное имя ссылки.","Сравни первый экран, длинный раздел и возврат в меню.",True),
 "app":("Приложение","Отдай приоритет рабочим данным. Характер оставь в акценте и смене состояния.","Сверь крупный системный шрифт, тёмную тему и ошибку.",True),
 "avatar":("Аватар","Сохрани один символ и внешний просвет в круге и квадрате. Поле по диагонали не считай полезным.","Проверь силуэт при 24, 32 и 64 px. Ниже минимума запроси оптическую версию.",False),
 "banner":("Баннер","Свяжи одно обещание и один предмет. Не переноси всю шапку сайта.","Проверь широкий и узкий кроп, оставь сообщение вне зон обрезки.",True),
 "social":("Публикация","Проведи одну характерную деталь от обложки к последнему кадру. Оставь зону под элементы платформы.","Сравни миниатюру в ленте и вертикальный показ без звука.",True),
 "email":("Письмо","Вынеси действие и срок в живой текст. Используй резервную гарнитуру.","Проверь ширину 320 px, отключение изображений и инверсию клиента.",False),
 "print":("Печать","Выведи знак в векторе. Перевод цвета согласуй с профилем типографии. Уточни поля и минимальный размер в мм.","Сверь оттиск 1:1, тонкие просветы и одноцветную версию.",False)
}
REQUIRED=set("schema id signature logo colors pairs fonts weights materials light voice motion avoid".split())


def valid_text(t):
    return isinstance(t,str) and 0<len(t.strip())<=750


def ratio(a,b):
    def light(color):
        def channel(i):
            x=int(color[i:i+2],16)/255
            return x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4
        return sum(w*channel(i) for w,i in zip((.2126,.7152,.0722),(1,3,5)))
    x,y=sorted([light(a),light(b)])
    return (y+.05)/(x+.05)


def check(b):
    if not isinstance(b,dict) or set(b)!=REQUIRED or b["schema"]!="smotri-brand-1":raise ValueError("Сверь поля с sample-brand.json.")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,48}",b["id"]):raise ValueError("Проверь id бренда.")
    if not all(valid_text(b[k]) for k in ("signature","materials","light","voice")):raise ValueError("Уточни отличия, свет, материал и голос.")
    c=b["colors"]
    if not isinstance(c,dict) or not 2<=len(c)<=64 or not all(re.fullmatch("[a-z][a-z0-9-]{0,38}",k) and re.fullmatch("#[0-9a-fA-F]{6}",v) for k,v in c.items()):
        raise ValueError("Для цветов нужны токены и шестизначные HEX.")
    if not isinstance(b["pairs"],list) or not b["pairs"]:raise ValueError("Укажи пары для обычного текста.")
    for pair in b["pairs"]:
        if not isinstance(pair,list) or len(pair)!=2 or not all(k in c for k in pair):raise ValueError("Неизвестная пара цветов.")
    f=b["fonts"]
    if not isinstance(f,dict) or set(f)!={"body","display","fallback"} or not all(re.fullmatch(r"[\w .-]{1,72}",n) and n.strip() for n in f.values()):raise ValueError("Проверь семейства шрифтов.")
    if not isinstance(b["weights"],list) or not b["weights"] or not all(type(n)==int and 1<=n<=1000 for n in b["weights"]):raise ValueError("Проверь начертания.")
    m=b["motion"]
    if not isinstance(m,dict) or set(m)!={"gesture","maxMs","still"} or type(m["maxMs"])!=int or not 0<=m["maxMs"]<=60000 or not all(valid_text(m[k]) for k in ("gesture","still")):raise ValueError("Проверь движение и статичный вариант.")
    logo=b["logo"]
    if (not isinstance(logo,dict) or set(logo)!={"full","symbol","mono","minFull","minSymbol","clear"} or
        not all(valid_text(logo[k]) for k in ("full","symbol","mono")) or
        not all(type(logo[k])==int and logo[k]>0 for k in ("minFull","minSymbol")) or
        type(logo["clear"]) not in (float,int) or not 0<=logo["clear"]<=10):raise ValueError("Проверь версии знака, минимум в px и отступ в долях высоты.")
    if not isinstance(b["avoid"],list) or not all(map(valid_text,b["avoid"])):raise ValueError("Проверь список запретов.")
    return b


def contrast(b):
    out=[]
    for x,y in b["pairs"]:
        value=ratio(b["colors"][x],b["colors"][y])
        out.append(dict(foreground=x,background=y,ratio=round(value,3),passAA=value>=4.5))
    return out


def ready(b):
    if not all(x["passAA"] for x in contrast(check(b))):raise ValueError("Контраст пары текста ниже 4,5. Проверь brand.py audit.")
    return b


def plan(b,static=False):
    ready(b)
    channels={}
    for k,(name,scene,test,animated) in CHANNELS.items():
        logo="symbol" if k in ("avatar","app") else "mono" if k=="print" else "full"
        m=b["motion"]
        moves=not static and animated and m["maxMs"]>0
        channels[k]=dict(name=name,scene=scene,test=test,logo=b["logo"][logo],
            font=b["fonts"]["fallback" if k=="email" else "display" if k in ("banner","social","print") else "body"] if k!="avatar" else None,
            pair=b["pairs"][0],signature=b["signature"],motion=m["gesture"] if moves else m["still"],
            maxMs=m["maxMs"] if moves else 0)
    return dict(b,contrast=contrast(b),channels=channels,recognition="Убери имя и сравни носители с двумя другими брендами. Запиши, какой признак назвали без подсказки.")


def audit(b,usage=None):
    contrasts=contrast(check(b))
    issues=[]
    def issue(k,field,action):
        issues.append(dict(channel=k,field=field,check=action))
    for r in contrasts:
        if not r["passAA"]:issue("tokens","pair","Проверь "+r["foreground"]+" на "+r["background"]+" при обычном размере.")
    keys="logo width clear pair colors font weight voice signature light materials duration gesture".split()
    if usage is not None:
        if not isinstance(usage,dict) or not usage or not set(usage)<=set(CHANNELS):raise ValueError("Нужны записи известных носителей.")
        for key,row in usage.items():
            if not isinstance(row,dict) or set(row)-set(keys):raise ValueError("Неизвестное поле носителя "+key)
            logo=b["logo"]
            signs=[logo["symbol"]] if key=="avatar" else [logo[x] for x in ("symbol","full","mono")]
            if row.get("logo") not in signs:issue(key,"logo","Проверь мастер и допустимую версию знака.")
            w=row.get("width")
            minimum=logo["minSymbol"] if row.get("logo")==logo["symbol"] else logo["minFull"]
            if key!="print" and (type(w) not in (int,float) or not minimum<=w<=100000):issue(key,"width","Проверь минимум "+str(minimum)+" px.")
            gap=row.get("clear")
            if type(gap) not in (int,float) or not logo["clear"]<=gap<=100:issue(key,"clear","Проверь охранное поле.")
            if key!="avatar":
                if row.get("pair") not in b["pairs"]:issue(key,"pair","Сверь пару фона и текста.")
                if row.get("font") not in (list(b["fonts"].values()) if key!="email" else [b["fonts"]["fallback"]]):issue(key,"font","Проверь гарнитуру для носителя.")
                if row.get("weight") not in b["weights"]:issue(key,"weight","Сверь начертание с исходным файлом.")
                if row.get("voice")!=b["voice"]:issue(key,"voice","Проверь правило формулировки на реальном тексте.")
            colors=row.get("colors",{})
            if not isinstance(colors,dict) or not colors or any(b["colors"].get(k)!=v or k not in b["colors"] for k,v in colors.items()):
                issue(key,"colors","Сверь значения токенов.")
            elif key!="avatar" and row.get("pair") in b["pairs"] and not all(k in colors for k in row["pair"]):
                issue(key,"colors","Приведи значения обоих цветов текста и фона.")
            for prop in ("signature","light","materials"):
                if row.get(prop)!=b[prop] and not (prop!="signature" and prop in row and row[prop] is None):
                    issue(key,prop,"Сверь правило или явно отметь отсутствие съёмки.")
            t=row.get("duration")
            maximum=b["motion"]["maxMs"] if CHANNELS[key][3] else 0
            if type(t)!=int or not 0<=t<=maximum:issue(key,"duration","Проверь длительность, предел "+str(maximum)+" мс.")
            if row.get("gesture")!=b["motion"]["gesture" if t else "still"]:issue(key,"gesture","Сверь характер движения или статику.")
    return dict(contrast=contrasts,issues=issues,checked=list(usage or {}),ok=not issues,
                scope="Сверены заявленные параметры. Снимок, оригинал логотипа, голос и цветопробу проверь вручную.")


def css(b):
    ready(b)
    prefix="--"+b["id"]+"-"
    out=[":root {"]
    for k,v in b["colors"].items():out.append("  "+prefix+"color-"+k+": "+v+";")
    for k,v in b["fonts"].items():out.append("  "+prefix+'font-'+k+': "'+v+'";')
    for i,n in enumerate(b["weights"]):out.append("  "+prefix+"weight-"+str(i)+": "+str(n)+";")
    return "\n".join(out+["  "+prefix+"motion-max: "+str(b["motion"]["maxMs"])+"ms;","}",
        "@media (prefers-reduced-motion: reduce) {", "  :root { "+prefix+"motion-max: 0ms; }","}"])


def attach(result,args):
    b=ready(read(args.brand))
    if args.brand_id and b["id"]!=args.brand_id:raise ValueError("Несовпадение --brand-id и профиля.")
    args.brand_id=b["id"]
    art=result["art"]
    on=args.channel or {"print":"print","packaging":"print","email":"email","mobile":"app","social":"social"}.get(art["kit"],"site")
    prepared=plan(b,args.reduced or (result.get("motion") or {}).get("mode")=="static")
    current=prepared.pop("channels")[on]
    art["brand"]=dict(prepared,channel=on,application=current)
    for shot in art["seriesPlan"]["shots"]:
        shot.update(light=b["light"],materials=b["materials"],palette=list(b["colors"].values()))
        if shot["prompt"]:
            shot["prompt"]+=" "+b["light"]+" "+b["materials"]+" Палитра "+", ".join(shot["palette"])+"."
            if b["avoid"]:shot["prompt"]+=" Исключить "+", ".join(b["avoid"])+"."
    for idea,opt in zip(art["ideas"],result["directions"]):
        d=idea["direction"]
        d.update(signature=b["signature"],light=b["light"],type=current["font"] or "Только знак",channel=on)
        m=d["motion"]
        m.update(maxMs=current["maxMs"],reduced=b["motion"]["still"])
        if current["maxMs"]:m["phases"].insert(1,current["motion"])
        else:m["phases"]=[current["motion"]]
        opt.update(palette=list(b["colors"].values()),color="Сверь пары текста и фона по профилю.",
                   type=d["type"],motion=current["motion"],material=b["materials"]+" "+b["light"])


def main():
    p=argparse.ArgumentParser(description="Система бренда и проверка носителей")
    p.add_argument("op",choices=("plan","audit","css"))
    p.add_argument("profile",type=Path)
    p.add_argument("--uses",type=Path)
    p.add_argument("--static",action="store_true")
    a=p.parse_args()
    try:
        b=read(a.profile)
        if a.uses and a.op!="audit":raise ValueError("--uses относится к audit.")
        if a.op=="css":print(css(b));return
        out=audit(b,read(a.uses) if a.uses else None) if a.op=="audit" else plan(b,a.static)
        print(json.dumps(out,ensure_ascii=False,indent=2))
        if out.get("ok") is False:raise SystemExit(1)
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:p.error(str(exc))


if __name__=="__main__":main()
