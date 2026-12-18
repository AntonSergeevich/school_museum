from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "studio"

urlpatterns = [
    path("login/", auth_views.LoginView.as_view(template_name="studio/login.html",
                                                redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(next_page=reverse_lazy("studio:login")), name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("exhibits/", views.exhibits, name="exhibits"),
    path("exhibits/new/", views.exhibit_edit, name="exhibit_new"),
    path("exhibits/<int:pk>/", views.exhibit_edit, name="exhibit"),
    path("people/", views.people, name="people"),
    path("people/new/", views.person_edit, name="person_new"),
    path("people/<int:pk>/", views.person_edit, name="person"),
    path("timeline/", views.timeline, name="timeline"),
    path("halls/", views.halls, name="halls"),
    path("halls/new/", views.hall_edit, name="hall_new"),
    path("halls/<int:pk>/", views.hall_edit, name="hall"),
    path("requests/", views.requests_list, name="requests"),
    path("documents/", views.documents, name="documents"),
    path("documents/<int:pk>/", views.document_edit, name="document"),
    path("search/", views.search, name="search"),
    path("api/reorder/<slug:kind>/", views.api_reorder, name="api_reorder"),
    path("api/toggle/<slug:kind>/<int:pk>/", views.api_toggle, name="api_toggle"),
    path("api/delete/<slug:kind>/<int:pk>/", views.api_delete, name="api_delete"),
    path("api/upload/<slug:kind>/", views.api_upload, name="api_upload_new"),
    path("api/upload/<slug:kind>/<int:pk>/", views.api_upload, name="api_upload"),
    path("api/timeline/", views.api_timeline_save, name="api_timeline"),
    path("api/photo/<int:pk>/caption/", views.api_photo_caption, name="api_photo_caption"),
    path("api/photo/<int:pk>/main/", views.api_photo_main, name="api_photo_main"),
    path("api/request/<int:pk>/status/", views.api_request_status, name="api_request_status"),
]
