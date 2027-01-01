"""Explicit install or verification of the optional CLIP ViT-B/32 files. No automatic downloads."""
import argparse
import hashlib
from pathlib import Path
import tempfile
from urllib.request import urlopen

BASE="https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main/"
FILES={
 "onnx/vision_model_quantized.onnx":"583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
 "onnx/text_model_quantized.onnx":"73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
 "tokenizer.json":"f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd"
}


def verify(folder):
    for key,wanted in FILES.items():
        path=folder/Path(key).name
        if path.is_symlink() or not path.is_file() or path.stat().st_size>160000000:raise ValueError("Проверь "+path.name)
        h=hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda:f.read(1024**2),b""):h.update(chunk)
        if h.hexdigest()!=wanted:raise ValueError("Контрольная сумма не совпала у "+path.name)


def install(folder):
    if folder.exists() or folder.is_symlink():raise ValueError("Для загрузки укажи новый каталог.")
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage=Path(tmp)/"model"
        stage.mkdir()
        for key in FILES:
            dest=stage/Path(key).name
            with urlopen(BASE+key,timeout=90) as remote,dest.open("xb") as out:
                for chunk in iter(lambda:remote.read(1024**2),b""):
                    out.write(chunk)
                    if out.tell()>160000000:raise ValueError("Слишком большой файл модели.")
        verify(stage)
        stage.rename(folder)


if __name__=="__main__":
    p=argparse.ArgumentParser(description="Проверка файлов CLIP. Для загрузки по сети укажи --download.")
    p.add_argument("directory",type=Path)
    p.add_argument("--download",action="store_true")
    a=p.parse_args()
    try:
        if a.download:install(a.directory)
        else:verify(a.directory)
        print("Проверены два энкодера и токенизатор.")
    except (ValueError,OSError) as exc:p.error(str(exc))
