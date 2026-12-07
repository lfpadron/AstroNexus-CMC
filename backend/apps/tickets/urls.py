from django.urls import path

from . import views

app_name = "tickets"
urlpatterns = [
    path("", views.index, name="list"),
    path("new/", views.create, name="create"),
    path("supervision/", views.dashboard, name="dashboard"),
    path("export/", views.export, name="export"),
    path("alerts/", views.alerts, name="alerts"),
    path("areas/", views.areas, name="areas"),
    path("policy/", views.policy, name="policy"),
    path("mandates/", views.mandates, name="mandates"),
    path("mandates/<uuid:identifier>/end/", views.mandates, name="end-mandate"),
    path("<uuid:identifier>/", views.detail, name="detail"),
    path("<uuid:identifier>/actions/<slug:action>/", views.action, name="action"),
    path("<uuid:identifier>/evidence/<uuid:attachment_id>/", views.download, name="download"),
]
