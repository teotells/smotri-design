"""Local, opt-in visual search. No uploads, downloads or executable model code."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

VERSION = "smotri-vision-1"
EXT = {".png", ".jpg", ".jpeg", ".webp"}
WHOLE = [0., 0., 1., 1.]
TILES = {"top":[0.,0.,1.,.5], "bottom":[0.,.5,1.,1.],
         "left":[0.,0.,.5,1.], "right":[.5,0.,1.,1.]}


def libraries():
    try:
        import numpy as np
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("Для локального анализа нужны numpy и Pillow.") from exc
    return np, Image, ImageOps


def open_picture(path):
    np, Image, ops = libraries()
    if path.suffix.lower() not in EXT or path.is_symlink() or not path.is_file():
        raise ValueError("Нужен обычный файл PNG, JPEG или WebP.")
    with Image.open(path) as im:
        if im.width * im.height > 40000000 or min(im.size) < 8:
            raise ValueError("Допустимо от 8 px по стороне до 40 Мп.")
        raw = ops.exif_transpose(im).convert("RGBA")
        white = Image.new("RGB", raw.size, "white")
        white.paste(raw, mask=raw.getchannel("A"))
        return white


def region(im, box):
    if len(box)!=4 or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
        raise ValueError("Укажи четыре границы фрагмента от 0 до 1.")
    xy = [round(x * im.size[i%2]) for i,x in enumerate(box)]
    if min(xy[2]-xy[0],xy[3]-xy[1]) < 4:
        raise ValueError("Слишком маленький фрагмент.")
    return im.crop(xy)


def describe(im):
    """Compare a layout at two scales. Bright flat areas are not automatically whitespace."""
    np, Image, _ = libraries()
    rgb = np.array(im.resize((128,128),Image.Resampling.LANCZOS), dtype=float)/255
    gray = rgb @ np.array([.2126,.7152,.0722])
    dy, dx = np.gradient(gray)
    edge = np.hypot(dx,dy)
    def blocks(a,n=8):
        return a.reshape(n,128//n,n,128//n).mean((1,3))
    light, detail = blocks(gray),blocks(edge)
    weights = np.abs(light-np.median(light)) + detail * 4
    center = [float(((np.arange(8)+.5)/8 @ weights.sum(axis=ax)) / weights.sum())
              if weights.sum()>1e-7 else .5 for ax in (0,1)]
    quiet = (detail < .014) & (blocks(gray**2)-light**2 < .003)
    def norm(grid):
        return grid / max(float(np.max(grid)),.04)
    def vals(a): return np.round(np.array(a).ravel(),5).tolist()
    colors = im.resize((96,96)).quantize(colors=5)
    pal = colors.getpalette()
    palette = ["#%02x%02x%02x"%tuple(pal[i*3:i*3+3]) for _,i in sorted(colors.getcolors(),reverse=True)]
    return dict(size=list(im.size), palette=palette, light=round(float(gray.mean()),4),
                contrast=round(float(gray.std()),4), texture=round(float(edge.mean()),4),
                quietShare=round(float(quiet.mean()),4), quietCells=vals(quiet.astype(float)),
                symmetry=round(1-float(abs(gray-gray[:,::-1]).mean()),4),
                center=vals(center), vertical=vals(gray.reshape(16,-1).mean(1)),
                edges=vals(norm(detail)), masses=vals(norm(weights)), rgb=vals(rgb.mean((0,1))))


class Clip:
    """Two CLIP ONNX encoders from the same local model, isolated from the network."""
    def __init__(self, root):
        self.root = Path(root)
        self.sessions = {}
        self.files = {k:self.root/(k+"_model_quantized.onnx") for k in ("text","vision")}
        self.files["tokens"] = self.root/"tokenizer.json"
        h=hashlib.sha256()
        for path in self.files.values():
            if not path.is_file() or path.is_symlink():
                raise ValueError("Не найден компонент CLIP "+path.name)
            with path.open("rb") as f:
                for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
        self.key=h.hexdigest()

    def model(self, kind):
        if kind not in self.sessions:
            try:
                import onnxruntime as ort
                cfg=ort.SessionOptions()
                cfg.intra_op_num_threads=2
                self.sessions[kind]=ort.InferenceSession(str(self.files[kind]),cfg,providers=["CPUExecutionProvider"])
            except Exception as exc:
                raise ValueError("Проверь onnxruntime и локальную модель CLIP.") from exc
        return self.sessions[kind]

    def encode(self, image=None, text=None):
        np, Image, ops=libraries()
        if text is not None:
            try:
                from tokenizers import Tokenizer
                tok=Tokenizer.from_file(str(self.files["tokens"]))
                if not hasattr(tok,"encode"): tok=tok.compile()
                ids=tok.encode(text).ids
                if len(ids)>77:ids=ids[:76]+ids[-1:]
                inputs={"input_ids": np.array([ids],dtype="int64")}
            except Exception as exc:
                raise ValueError("Проверь tokenizers и tokenizer.json.") from exc
            model=self.model("text")
        else:
            im=ops.fit(image,(224,224),method=Image.Resampling.BICUBIC)
            data=(np.asarray(im)/255-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]
            inputs={"pixel_values":data.transpose(2,0,1)[None].astype("float32")}
            model=self.model("vision")
        try:
            v=model.run(None,inputs)[0][0]
            if v.shape!=(512,) or not np.isfinite(v).all() or not np.linalg.norm(v):
                raise ValueError("Некорректный вектор.")
            return (v/np.linalg.norm(v)).round(7).tolist()
        except Exception as exc:
            raise ValueError("Для этой команды нужны совместимые энкодеры CLIP ViT-B/32.") from exc


def build(folder, tiles=False, model=None):
    if not folder.is_dir():raise ValueError("Укажи папку с разрешёнными изображениями.")
    inputs=sorted(p for p in folder.iterdir() if p.suffix.lower() in EXT and not p.name.startswith("."))
    if not 1<=len(inputs)<=500: raise ValueError("Выбери от 1 до 500 снимков в одной папке.")
    boxes={"full":WHOLE}
    if tiles:boxes.update(TILES)
    items=[]
    for p in inputs:
        im=open_picture(p)
        for tag,box in boxes.items():
            sub=region(im,box)
            item=dict(file=p.name,region=tag,box=box,features=describe(sub))
            if model:item["vector"]=model.encode(image=sub)
            items.append(item)
    return dict(schema=VERSION,model=model.key if model else None,items=items)


def vector(val,n):
    if not isinstance(val,list) or len(val)!=n or not all(type(x) in (float,int) and math.isfinite(x) and abs(x)<=1.001 for x in val):
        raise ValueError("Несовместимые признаки изображения.")
    return val


def score(a,b,mode):
    def closeness(k,n):
        return 1-sum(abs(x-y) for x,y in zip(vector(a[k],n),vector(b[k],n)))/n
    geometry=.38*closeness("edges",64)+.37*closeness("masses",64)+.25*closeness("quietCells",64)
    color=closeness("rgb",3)
    return {"layout":geometry, "color":color, "mixed":geometry*.7+color*.3}[mode]


def search(db, query=None, text=None, model=None, mode="layout", limit=5, box=WHOLE, areas="all"):
    if db.get("schema")!=VERSION or not db.get("items"):raise ValueError("Неверный индекс.")
    if bool(text)==bool(query):raise ValueError("Укажи снимок или непустую фразу.")
    if text and not model:raise ValueError("Для фразы нужен --clip и индекс той же модели.")
    if model and model.key!=db.get("model"):raise ValueError("Модель отличается от модели индекса.")
    im=region(open_picture(query),box) if query else None
    feat=describe(im) if im else None
    target=model.encode(image=im,text=text) if model else None
    hits=[]
    for row in db["items"]:
        if areas=="full" and row["region"]!="full" or areas=="tiles" and row["region"]=="full":continue
        geom=score(feat,row["features"],mode) if feat else None
        cos=sum(a*b for a,b in zip(target,vector(row["vector"],512))) if model else None
        val=cos if text else geom if cos is None else .6*cos+.4*geom
        hits.append(dict(checked=row.get("checked"),file=Path(row["file"]).name,region=row["region"],box=row["box"],
            similarity=round(val,5),clip=round(cos,5) if model else None,appearance=round(geom,5) if feat else None))
    hits.sort(key=lambda v:-v["similarity"])
    tonal=None
    if im:
        from PIL import ImageStat
        grid=im.convert("L").resize((90,90))
        tonal=[round(ImageStat.Stat(grid.crop((x,y,x+30,y+30))).mean[0]) for y in (0,30,60) for x in (0,30,60)]
    return dict(schema="smotri-neighbors-1",tonalGrid=tonal,mode="text-image" if text else mode,
                results=hits[:limit],note="Открой файл в разрешённой папке и сравни действие и соседство. Сходство не измеряет качество.")


def main():
    parser=argparse.ArgumentParser(description="Локальное сравнение изображений")
    sub=parser.add_subparsers(dest="op",required=True)
    for name in ("index","inspect","search"):
        p=sub.add_parser(name)
        p.add_argument("path",type=Path)
        if name!="inspect":p.add_argument("--clip",type=Path)
        if name=="index":
            p.add_argument("--tiles",action="store_true")
            p.add_argument("--checked",help="Дата сверки YYYY-MM-DD")
        if name!="index":p.add_argument("--box",type=float,nargs=4,default=WHOLE)
        if name=="search":
            who=p.add_mutually_exclusive_group(required=True)
            who.add_argument("--image",type=Path)
            who.add_argument("--text")
            p.add_argument("--mode",choices=("layout","color","mixed"),default="layout")
            p.add_argument("--areas",choices=("all","full","tiles"),default="all")
            p.add_argument("--limit",type=int,choices=range(1,31),default=5)
    a=parser.parse_args()
    try:
        model=Clip(a.clip) if getattr(a,"clip",None) else None
        if a.op=="inspect":out=describe(region(open_picture(a.path),a.box))
        elif a.op=="index":
            out=build(a.path,a.tiles,model)
            if a.checked:
                from datetime import date
                date.fromisoformat(a.checked)
                for row in out["items"]:row["checked"]=a.checked
        else:
            if a.path.stat().st_size>64000000:raise ValueError("Слишком большой индекс.")
            out=search(json.loads(a.path.read_text(encoding="utf8")),a.image,a.text,model,a.mode,a.limit,a.box,a.areas)
        print(json.dumps(out,ensure_ascii=False,allow_nan=False))
    except (OSError,ValueError,KeyError,AttributeError,TypeError,OverflowError,RecursionError) as exc:
        parser.error(str(exc))


if __name__=="__main__":main()
