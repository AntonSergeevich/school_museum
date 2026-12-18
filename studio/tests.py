import io
import json
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from museum.models import Document, ExcursionRequest, Exhibit, ExhibitImage, Hall, Person, TimelineEvent

TMP_MEDIA = tempfile.mkdtemp(prefix="studio-media-")


def jpeg(name="p.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (90, 120, 160)).save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class StudioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("irina", password="pass-12345", is_staff=True, first_name="Ирина")
        cls.user = User.objects.create_user("guest", password="pass-12345")
        cls.h1 = Hall.objects.create(title="Трасса", order=0)
        cls.h2 = Hall.objects.create(title="Самолёты", order=1)
        cls.a = Exhibit.objects.create(title="Шлем", hall=cls.h1, order=0, is_published=True)
        cls.b = Exhibit.objects.create(title="Планшет", hall=cls.h1, order=1, is_published=True)
        cls.c = Exhibit.objects.create(title="Штурвал", hall=cls.h2, order=0, is_published=True)
        cls.person = Person.objects.create(full_name="Петров Пётр Петрович")

    def setUp(self):
        self.client.force_login(self.staff)

    def api(self, url, data=None):
        return self.client.post(url, json.dumps(data or {}), content_type="application/json")

    def test_pages_open_for_staff(self):
        ExcursionRequest.objects.create(name="Класс 3А", phone="+79990000000", people=20, consent=True)
        Document.objects.create(title="Приказ", file=SimpleUploadedFile("a.pdf", b"%PDF-1.4"), category="archive", published_at="2024-01-01")
        for url in ["/studio/", "/studio/exhibits/", "/studio/exhibits/new/", f"/studio/exhibits/{self.a.pk}/",
                    "/studio/people/", f"/studio/people/{self.person.pk}/", "/studio/people/new/", "/studio/timeline/",
                    "/studio/halls/", f"/studio/halls/{self.h1.pk}/", "/studio/halls/new/", "/studio/requests/",
                    "/studio/requests/?status=all", "/studio/documents/", "/studio/search/?q=Шл"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get("/studio/"), "Здравствуйте, Ирина")
        self.assertEqual(self.client.get("/studio/search/?q=Шл").json()["results"][0]["title"], "Шлем")

    def test_only_staff(self):
        self.client.logout()
        r = self.client.get("/studio/exhibits/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/studio/login/", r["Location"])
        self.assertEqual(self.client.get("/studio/login/").status_code, 200)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/studio/").status_code, 302)
        r = self.api(f"/studio/api/toggle/exhibit/{self.a.pk}/", {"field": "is_published"})
        self.assertEqual(r.status_code, 302)
        self.a.refresh_from_db()
        self.assertTrue(self.a.is_published)

    def test_login_form(self):
        self.client.logout()
        r = self.client.post("/studio/login/", {"username": "irina", "password": "pass-12345", "next": "/studio/"})
        self.assertRedirects(r, "/studio/")

    def test_reorder_and_move_between_halls(self):
        r = self.api("/studio/api/reorder/exhibit/", {"ids": [self.c.pk, self.b.pk], "group": str(self.h2.pk)})
        self.assertEqual(r.json(), {"ok": True})
        self.b.refresh_from_db(); self.c.refresh_from_db()
        self.assertEqual((self.b.hall_id, self.b.order), (self.h2.pk, 1))
        self.assertEqual(self.c.order, 0)
        # «Без раздела»
        self.api("/studio/api/reorder/exhibit/", {"ids": [self.a.pk], "group": ""})
        self.a.refresh_from_db()
        self.assertIsNone(self.a.hall_id)
        self.api("/studio/api/reorder/hall/", {"ids": [self.h2.pk, self.h1.pk]})
        self.assertEqual(list(Hall.objects.order_by("order").values_list("pk", flat=True)), [self.h2.pk, self.h1.pk])

    def test_unknown_kind_or_field_rejected(self):
        self.assertEqual(self.api("/studio/api/reorder/user/", {"ids": [1]}).status_code, 404)
        self.assertEqual(self.api(f"/studio/api/toggle/exhibit/{self.a.pk}/", {"field": "slug"}).status_code, 404)
        self.assertEqual(self.api(f"/studio/api/delete/hall/{self.h1.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/studio/api/toggle/exhibit/{self.a.pk}/").status_code, 405)

    def test_toggle(self):
        r = self.api(f"/studio/api/toggle/exhibit/{self.a.pk}/", {"field": "is_featured"})
        self.assertEqual(r.json(), {"ok": True, "value": True})
        r = self.api(f"/studio/api/toggle/person/{self.person.pk}/", {"field": "is_published"})
        self.assertTrue(r.json()["value"])
        self.person.refresh_from_db()
        self.assertTrue(self.person.is_published and self.person.publication_checked)

    def test_upload_photos(self):
        r = self.client.post(f"/studio/api/upload/photo/{self.a.pk}/", {"file": jpeg()})
        self.assertTrue(r.json()["ok"])
        self.a.refresh_from_db()
        self.assertTrue(self.a.image)                 # первое фото стало главным
        r = self.client.post(f"/studio/api/upload/photo/{self.a.pk}/", {"file": jpeg("2.jpg")})
        second = ExhibitImage.objects.get(pk=r.json()["id"])
        self.assertEqual(second.order, 1)
        self.api(f"/studio/api/photo/{second.pk}/caption/", {"caption": "Вид сбоку"})
        second.refresh_from_db()
        self.assertEqual(second.caption, "Вид сбоку")
        self.assertTrue(self.api(f"/studio/api/photo/{second.pk}/main/").json()["ok"])
        r = self.client.post(f"/studio/api/upload/person/{self.person.pk}/", {"file": jpeg()})
        self.assertIn("/media/people/", r.json()["url"])
        r = self.client.post(f"/studio/api/upload/exhibit/{self.c.pk}/",
                             {"file": SimpleUploadedFile("x.exe", b"MZ")})
        self.assertEqual(r.status_code, 400)

    def test_upload_document_hidden_by_default(self):
        r = self.client.post("/studio/api/upload/document/",
                             {"file": SimpleUploadedFile("Приказ_1943.pdf", b"%PDF-1.4 test")})
        doc = Document.objects.get(pk=r.json()["id"])
        self.assertEqual(doc.title, "Приказ 1943")
        self.assertFalse(doc.is_published)

    def test_timeline_inline_save(self):
        r = self.api("/studio/api/timeline/", {"year": "1942", "title": "Открыта трасса", "text": ""})
        ev = TimelineEvent.objects.get(pk=r.json()["id"])
        self.api("/studio/api/timeline/", {"id": ev.pk, "year": "1942", "title": "Первый перегон", "text": "Октябрь"})
        ev.refresh_from_db()
        self.assertEqual((ev.title, ev.text), ("Первый перегон", "Октябрь"))
        self.assertEqual(self.api("/studio/api/timeline/", {"year": "", "title": "x"}).status_code, 400)
        self.assertTrue(self.api(f"/studio/api/delete/timeline/{ev.pk}/").json()["ok"])
        self.assertFalse(TimelineEvent.objects.exists())

    def test_request_status(self):
        req = ExcursionRequest.objects.create(name="Класс", phone="1", people=10, consent=True)
        self.api(f"/studio/api/request/{req.pk}/status/", {"status": "done"})
        req.refresh_from_db()
        self.assertEqual(req.status, "done")
        self.assertEqual(self.api(f"/studio/api/request/{req.pk}/status/", {"status": "x"}).status_code, 400)

    def test_person_publish_needs_check(self):
        url = f"/studio/people/{self.person.pk}/"
        data = {"full_name": self.person.full_name, "group": self.person.group, "is_published": "on"}
        r = self.client.post(url, data)
        self.assertContains(r, "отметьте, что публикация согласована")
        r = self.client.post(url, {**data, "publication_checked": "on"})
        self.assertRedirects(r, "/studio/people/")
        self.person.refresh_from_db()
        self.assertTrue(self.person.is_published)

    def test_exhibit_form_create_with_hall(self):
        r = self.client.get(f"/studio/exhibits/new/?hall={self.h2.pk}")
        self.assertContains(r, f'<option value="{self.h2.pk}" selected>')
        r = self.client.post("/studio/exhibits/new/", {"title": "Компас", "hall": self.h2.pk, "stay": "1"})
        ex = Exhibit.objects.get(title="Компас")
        self.assertRedirects(r, f"/studio/exhibits/{ex.pk}/")
