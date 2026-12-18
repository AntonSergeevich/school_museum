"""Кабинет музея (/studio/): страницы для сотрудников и небольшие JSON-действия,
которые вызывает studio.js — перетаскивание порядка, публикация в один клик,
загрузка фото перетаскиванием, правка летописи прямо в списке."""
import datetime
import json
from pathlib import Path

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from museum.models import Document, ExcursionRequest, Exhibit, ExhibitImage, Hall, Person, TimelineEvent

from .forms import DocumentForm, ExhibitForm, HallForm, PersonForm

staff = staff_member_required(login_url="studio:login")

# Что можно переставлять и включать из списков. Только эти модели и поля — запрос
# с другим именем получит 404, даже от сотрудника.
SORTABLE = {"exhibit": Exhibit, "hall": Hall, "person": Person, "timeline": TimelineEvent,
            "photo": ExhibitImage, "document": Document}
TOGGLES = {"exhibit": (Exhibit, {"is_published", "is_featured"}), "hall": (Hall, {"is_published"}),
           "person": (Person, {"is_published"}), "document": (Document, {"is_published"})}
DELETABLE = {"exhibit": Exhibit, "person": Person, "timeline": TimelineEvent, "photo": ExhibitImage,
             "document": Document}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
DOC_EXT = {".pdf", ".doc", ".docx", ".odt", ".rtf", ".xls", ".xlsx", ".ppt", ".pptx", ".jpg", ".jpeg", ".png"}
MAX_UPLOAD = 40 * 1024 * 1024


def _json(request):
    try:
        return json.loads(request.body or b"{}")
    except ValueError:
        return {}


def _err(text, status=400):
    return JsonResponse({"ok": False, "error": text}, status=status)


def _thumb(f):
    return f.url if f else ""


# ------------------------------------------------------------------ страницы
@staff
def dashboard(request):
    new_requests = ExcursionRequest.objects.filter(status="new")
    ctx = {
        "counts": {
            "exhibits": Exhibit.objects.count(), "exhibits_hidden": Exhibit.objects.filter(is_published=False).count(),
            "people": Person.objects.count(), "people_hidden": Person.objects.filter(is_published=False).count(),
            "timeline": TimelineEvent.objects.count(), "documents": Document.objects.count(),
            "halls": Hall.objects.count(),
        },
        "new_requests": new_requests[:5], "new_requests_count": new_requests.count(),
        "no_photo": Exhibit.objects.filter(image="").order_by("order")[:6],
        "people_no_portrait": Person.objects.filter(portrait="").count(),
    }
    return render(request, "studio/dashboard.html", ctx)


@staff
def exhibits(request):
    halls = list(Hall.objects.annotate(n=Count("exhibits")).order_by("order", "title"))
    by_hall = {h.pk: [] for h in halls}
    loose = []
    for ex in Exhibit.objects.select_related("hall").order_by("order", "-created_at"):
        (by_hall.get(ex.hall_id) if ex.hall_id in by_hall else loose).append(ex)
    groups = [{"hall": h, "items": by_hall[h.pk]} for h in halls] + [{"hall": None, "items": loose}]
    return render(request, "studio/exhibits.html", {"groups": groups})


@staff
def exhibit_edit(request, pk=None):
    ex = get_object_or_404(Exhibit, pk=pk) if pk else None
    initial = {"hall": request.GET.get("hall")} if ex is None and request.GET.get("hall", "").isdigit() else None
    form = ExhibitForm(request.POST or None, request.FILES or None, instance=ex, initial=initial)
    if request.method == "POST" and form.is_valid():
        ex = form.save()
        messages.success(request, f"«{ex.title}» сохранён.")
        return redirect("studio:exhibit", pk=ex.pk) if "stay" in request.POST else redirect("studio:exhibits")
    return render(request, "studio/exhibit_form.html", {"form": form, "obj": ex,
                                                         "photos": ex.images.all() if ex else []})


@staff
def people(request):
    qs = Person.objects.order_by("full_name")
    return render(request, "studio/people.html", {"people": qs,
                                                  "hidden": qs.filter(is_published=False).count()})


@staff
def person_edit(request, pk=None):
    person = get_object_or_404(Person, pk=pk) if pk else None
    form = PersonForm(request.POST or None, request.FILES or None, instance=person)
    if request.method == "POST" and form.is_valid():
        person = form.save()
        messages.success(request, f"«{person.full_name}» сохранён.")
        return redirect("studio:person", pk=person.pk) if "stay" in request.POST else redirect("studio:people")
    return render(request, "studio/person_form.html", {"form": form, "obj": person})


@staff
def timeline(request):
    return render(request, "studio/timeline.html", {"events": TimelineEvent.objects.order_by("order", "year")})


@staff
def halls(request):
    return render(request, "studio/halls.html",
                  {"halls": Hall.objects.annotate(n=Count("exhibits")).order_by("order", "title")})


@staff
def hall_edit(request, pk=None):
    hall = get_object_or_404(Hall, pk=pk) if pk else None
    form = HallForm(request.POST or None, request.FILES or None, instance=hall)
    if request.method == "POST" and form.is_valid():
        hall = form.save()
        messages.success(request, f"Раздел «{hall.title}» сохранён.")
        return redirect("studio:halls")
    return render(request, "studio/hall_form.html", {"form": form, "obj": hall})


@staff
def requests_list(request):
    status = request.GET.get("status", "new")
    qs = ExcursionRequest.objects.all()
    counts = {s: qs.filter(status=s).count() for s, _ in ExcursionRequest.STATUSES}
    if status != "all":
        qs = qs.filter(status=status)
    tabs = [(s, label, counts[s]) for s, label in ExcursionRequest.STATUSES]
    return render(request, "studio/requests.html", {"items": qs, "status": status, "tabs": tabs,
                                                    "statuses": ExcursionRequest.STATUSES})


@staff
def documents(request):
    docs = Document.objects.exclude(category="pd").order_by("topic", "order", "-published_at")
    groups = {}
    for d in docs:
        groups.setdefault(d.topic or "Без темы", []).append(d)
    return render(request, "studio/documents.html", {"groups": groups.items(),
                                                     "categories": Document.CATEGORIES})


@staff
def document_edit(request, pk):
    doc = get_object_or_404(Document, pk=pk)
    form = DocumentForm(request.POST or None, instance=doc)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Документ сохранён.")
        return redirect("studio:documents")
    return render(request, "studio/document_form.html", {"form": form, "obj": doc})


# --------------------------------------------------------------- JSON-действия
@staff
@require_POST
def api_reorder(request, kind):
    model = SORTABLE.get(kind)
    if not model:
        raise Http404
    data = _json(request)
    ids = [int(i) for i in data.get("ids", []) if str(i).isdigit()]
    with transaction.atomic():
        objs = {o.pk: o for o in model.objects.filter(pk__in=ids)}
        for n, pk in enumerate(ids):
            o = objs.get(pk)
            if not o:
                continue
            fields = {"order": n}
            # экспонат перетащили в другой раздел
            if kind == "exhibit" and "group" in data:
                fields["hall_id"] = int(data["group"]) if str(data.get("group") or "").isdigit() else None
            model.objects.filter(pk=pk).update(**fields)
    return JsonResponse({"ok": True})


@staff
@require_POST
def api_toggle(request, kind, pk):
    model, allowed = TOGGLES.get(kind, (None, ()))
    field = _json(request).get("field", "is_published")
    if not model or field not in allowed:
        raise Http404
    obj = get_object_or_404(model, pk=pk)
    value = not getattr(obj, field)
    setattr(obj, field, value)
    update = [field]
    # Публикуя человека из кабинета, сотрудник подтверждает, что публикация согласована
    if kind == "person" and field == "is_published" and value:
        obj.publication_checked = True
        update.append("publication_checked")
    obj.save(update_fields=update)
    return JsonResponse({"ok": True, "value": value})


@staff
@require_POST
def api_delete(request, kind, pk):
    model = DELETABLE.get(kind)
    if not model:
        raise Http404
    get_object_or_404(model, pk=pk).delete()
    return JsonResponse({"ok": True})


def _check_file(f, allowed):
    if not f:
        return "Файл не получен."
    if f.size > MAX_UPLOAD:
        return "Файл больше 40 МБ. Уменьшите его и попробуйте снова."
    if Path(f.name).suffix.lower() not in allowed:
        return "Этот тип файла не подходит."
    return None


@staff
@require_POST
def api_upload(request, kind, pk=0):
    f = request.FILES.get("file")
    if kind == "document":
        err = _check_file(f, DOC_EXT)
        if err:
            return _err(err)
        title = Path(f.name).stem.replace("_", " ").strip() or "Документ"
        doc = Document(title=title[:255], topic=request.POST.get("topic", "")[:120], category="archive",
                       published_at=datetime.date.today(), is_published=False)
        doc.file.save(f.name, f, save=True)
        return JsonResponse({"ok": True, "id": doc.pk, "title": doc.title, "url": doc.file.url})
    err = _check_file(f, IMAGE_EXT)
    if err:
        return _err(err)
    if kind == "exhibit":
        obj = get_object_or_404(Exhibit, pk=pk)
        obj.image.save(f.name, f, save=False)
        obj.save()
        return JsonResponse({"ok": True, "url": obj.image.url})
    if kind == "photo":
        ex = get_object_or_404(Exhibit, pk=pk)
        last = ex.images.order_by("-order").first()
        im = ExhibitImage(exhibit=ex, order=(last.order + 1) if last else 0)
        im.image.save(f.name, f, save=False)
        im.save()
        if not ex.image:      # первое фото экспоната сразу становится главным
            ex.image.save(f.name, im.image.open("rb"), save=True)
        return JsonResponse({"ok": True, "id": im.pk, "url": im.image.url})
    if kind == "person":
        obj = get_object_or_404(Person, pk=pk)
        obj.portrait.save(f.name, f, save=False)
        obj.save()
        return JsonResponse({"ok": True, "url": obj.portrait.url})
    if kind == "hall":
        obj = get_object_or_404(Hall, pk=pk)
        obj.cover.save(f.name, f, save=False)
        obj.save()
        return JsonResponse({"ok": True, "url": obj.cover.url})
    raise Http404


@staff
@require_POST
def api_timeline_save(request):
    data = _json(request)
    year, title = str(data.get("year", "")).strip()[:20], str(data.get("title", "")).strip()[:200]
    text = str(data.get("text", "")).strip()
    pk = data.get("id")
    if pk:
        ev = get_object_or_404(TimelineEvent, pk=pk)
    else:
        last = TimelineEvent.objects.order_by("-order").first()
        ev = TimelineEvent(order=(last.order + 1) if last else 0)
    if not year or not title:
        return _err("Заполните год и название события.")
    ev.year, ev.title, ev.text = year, title, text
    ev.save()
    return JsonResponse({"ok": True, "id": ev.pk})


@staff
@require_POST
def api_photo_caption(request, pk):
    im = get_object_or_404(ExhibitImage, pk=pk)
    im.caption = str(_json(request).get("caption", ""))[:200]
    im.save(update_fields=["caption"])
    return JsonResponse({"ok": True})


@staff
@require_POST
def api_photo_main(request, pk):
    """Сделать фото из галереи главным."""
    im = get_object_or_404(ExhibitImage, pk=pk)
    ex = im.exhibit
    with im.image.open("rb") as fh:
        ex.image.save(Path(im.image.name).name, fh, save=True)
    return JsonResponse({"ok": True, "url": ex.image.url})


@staff
@require_POST
def api_request_status(request, pk):
    req = get_object_or_404(ExcursionRequest, pk=pk)
    status = _json(request).get("status")
    if status not in dict(ExcursionRequest.STATUSES):
        return _err("Неизвестный статус.")
    req.status = status
    req.save(update_fields=["status"])
    return JsonResponse({"ok": True})


@staff
def search(request):
    """Быстрый поиск по всему кабинету (строка поиска в шапке)."""
    q = request.GET.get("q", "").strip()
    res = []
    if len(q) >= 2:
        for ex in Exhibit.objects.filter(Q(title__icontains=q) | Q(inventory_number__icontains=q))[:8]:
            res.append({"type": "Экспонат", "title": ex.title, "url": f"/studio/exhibits/{ex.pk}/", "img": _thumb(ex.image)})
        for p in Person.objects.filter(full_name__icontains=q)[:8]:
            res.append({"type": "Человек", "title": p.full_name, "url": f"/studio/people/{p.pk}/", "img": _thumb(p.portrait)})
        for d in Document.objects.filter(title__icontains=q).exclude(category="pd")[:5]:
            res.append({"type": "Документ", "title": d.title, "url": f"/studio/documents/{d.pk}/", "img": ""})
    return JsonResponse({"results": res})
