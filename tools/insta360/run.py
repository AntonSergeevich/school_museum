"""Склейка снимков Insta360 X4 (.insp) в панорамы 360° для тура.

    pip install opencv-python-headless numpy pillow
    python tools/insta360/run.py папка_с_insp папка_результата

Что делает: читает заводскую калибровку линз из хвоста .insp, переводит две «рыбьи»
полусферы в эквидистантную проекцию 8192×4096, выравнивает шов оптическим потоком
(убирает двоение близких предметов) и закрывает штатив внизу круглой плашкой музея.
Нужна только для подготовки файлов на своём компьютере, на сервере не используется.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cv2  # noqa: E402
import nadir  # noqa: E402
import stitch2  # noqa: E402

# Поправка взаимного положения линз (поворот задней линзы и масштаб), подобрана по швам
# снимков этой камеры; остаток параллакса выравнивает оптический поток.
LENS_FIX = (0.0, -0.8, -0.4, 1.01)

if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    disc = nadir.make_disc()
    for f in sorted(src.glob("*.insp")):
        pano = nadir.apply(stitch2.stitch_flow(str(f), 8192, LENS_FIX), disc=disc)
        out = dst / (f.stem + ".jpg")
        cv2.imwrite(str(out), pano, [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(out)
