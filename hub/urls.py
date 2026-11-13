from django.urls import path

from . import views

app_name = "hub"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("masomo/<slug:slug>/", views.subject_detail, name="subject_detail"),
    path("share/", views.resource_create, name="resource_create"),
    path("resource/<int:pk>/", views.resource_detail, name="resource_detail"),
    path("resource/<int:pk>/file/", views.resource_file, name="resource_file"),
    path("resource/<int:pk>/download/", views.resource_download, name="resource_download"),
    path("resource/<int:pk>/delete/", views.resource_delete, name="resource_delete"),
    path("resource/<int:pk>/scheme.pdf", views.scheme_pdf, name="scheme_pdf"),
    path("resource/<int:pk>/scheme/status/", views.scheme_status, name="scheme_status"),
    path(
        "resource/<int:pk>/scheme/regenerate/",
        views.regenerate_scheme,
        name="regenerate_scheme",
    ),
    path("fungua/", views.unlock, name="unlock"),
    path("my-resources/", views.my_resources, name="my_resources"),
    path("profile/", views.profile_view, name="profile"),
    path("search/", views.search, name="search"),
    path("api/districts/", views.api_districts, name="api_districts"),
    path("api/schools/", views.api_schools, name="api_schools"),
    path("api/bridge/teacher/", views.bridge_teacher_sync, name="bridge_teacher_sync"),
    path("health/", views.health, name="health"),
]
