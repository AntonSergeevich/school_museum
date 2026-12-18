from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps import GenericSitemap
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic import TemplateView

from museum import views
from museum.models import Exhibit, Hall, Person

sitemaps = {
    "exhibits": GenericSitemap({"queryset": Exhibit.published.all(), "date_field": "updated_at"}),
    "halls": GenericSitemap({"queryset": Hall.objects.filter(is_published=True)}),
    "people": GenericSitemap({"queryset": Person.objects.filter(is_published=True)}),
}

urlpatterns = [
    path("cabinet/", admin.site.urls),
    path("studio/", include("studio.urls")),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("favicon.ico", views.static_redirect, {"path": "img/favicon.ico"}),
    path("apple-touch-icon.png", views.static_redirect, {"path": "img/apple-touch-icon.png"}),
    path("apple-touch-icon-precomposed.png", views.static_redirect, {"path": "img/apple-touch-icon.png"}),
    path("robots.txt", TemplateView.as_view(template_name="robots.txt", content_type="text/plain")),
    path("", include("museum.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
