from django.urls import path

from . import views

app_name = "ajira"

urlpatterns = [
    path("", views.job_list, name="job_list"),
    path("zangu/", views.my_applications, name="my_applications"),
    path("ombi/<int:pk>/ondoa/", views.withdraw_application, name="withdraw_application"),
    path("<int:pk>/", views.job_detail, name="job_detail"),
    path("<int:pk>/omba/", views.apply_job, name="apply_job"),
    # Dashibodi ya mkuu wa shule — link ya kipekee yenye token.
    path("shule/<uuid:token>/", views.head_dashboard, name="head_dashboard"),
    path(
        "shule/<uuid:token>/tangazo/mpya/",
        views.head_job_create,
        name="head_job_create",
    ),
    path(
        "shule/<uuid:token>/tangazo/<int:pk>/",
        views.head_job_detail,
        name="head_job_detail",
    ),
    path(
        "shule/<uuid:token>/tangazo/<int:pk>/hariri/",
        views.head_job_edit,
        name="head_job_edit",
    ),
    path(
        "shule/<uuid:token>/tangazo/<int:pk>/hali/",
        views.head_job_status,
        name="head_job_status",
    ),
    path(
        "shule/<uuid:token>/maombi/<int:pk>/<str:action>/",
        views.head_application_action,
        name="head_application_action",
    ),
]
