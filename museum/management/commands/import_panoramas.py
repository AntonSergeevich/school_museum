"""Загрузка готовых панорам 360° из папки: python manage.py import_panoramas папка

Рядом с JPG можно положить panoramas.json — список точек тура по порядку:
[{"file": "029.jpg", "title": "Основная экспозиция", "start": true, "yaw": 0}, ...]
Без него берутся все JPG папки, название — имя файла. Повторный запуск не создаёт
дубликатов: точка с тем же названием обновляется. Ключ --hide-demo снимает с
публикации демо-панорамы из seed_demo.
"""
import json
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from museum.models import Hall, Panorama


class Command(BaseCommand):
    help = "Загрузить панорамы 360° из папки (с необязательным panoramas.json)"

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--hide-demo", action="store_true", help="снять с публикации демо-панорамы")

    def handle(self, folder, hide_demo=False, **opts):
        root = Path(folder)
        if not root.is_dir():
            raise CommandError(f"Нет папки {root}")
        manifest = root / "panoramas.json"
        if manifest.exists():
            items = json.loads(manifest.read_text(encoding="utf-8"))
        else:
            items = [{"file": p.name, "title": p.stem} for p in sorted(root.glob("*.jpg"))]
        if not items:
            raise CommandError("В папке нет JPG")

        for order, item in enumerate(items):
            path = root / item["file"]
            if not path.exists():
                raise CommandError(f"Нет файла {path}")
            pano = Panorama.objects.filter(title=item["title"]).first() or Panorama(title=item["title"])
            pano.order = order
            pano.is_start = bool(item.get("start"))
            pano.initial_yaw = float(item.get("yaw", 0))
            pano.initial_pitch = float(item.get("pitch", 0))
            pano.is_published = True
            if item.get("hall"):
                pano.hall = Hall.objects.filter(title=item["hall"]).first()
            with path.open("rb") as f:
                pano.image = File(f, name=path.name)
                pano.save()
            self.stdout.write(f"  {order + 1:2}. {pano.title}")

        if hide_demo:
            n = Panorama.objects.filter(title__endswith="(демо)").update(is_published=False)
            self.stdout.write(f"Демо-панорам скрыто: {n}")
        self.stdout.write(self.style.SUCCESS(f"Готово: {len(items)} панорам. Точки переходов "
                                             "расставьте в кабинете через «Режим разметки»."))
