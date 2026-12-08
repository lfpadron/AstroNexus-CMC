from django.urls import path

from . import views

app_name = "documents"
urlpatterns = [
    path("", views.index, name="list"),
    path("pending/", views.pending, name="pending"),
    path("drafts/", views.drafts, name="drafts"),
    path("drafts/new/", views.edit, name="create"),
    path("drafts/<uuid:identifier>/", views.draft_detail, name="draft-detail"),
    path("drafts/<uuid:identifier>/edit/", views.edit, name="edit"),
    path("drafts/<uuid:identifier>/upload/", views.upload, name="upload"),
    path("drafts/<uuid:identifier>/files/<uuid:file_id>/rescan/", views.rescan, name="rescan"),
    path(
        "drafts/<uuid:identifier>/files/<uuid:file_id>/preview/",
        views.draft_preview,
        name="draft-preview",
    ),
    path("drafts/<uuid:identifier>/audience/", views.preview, name="preview"),
    path(
        "drafts/<uuid:identifier>/actions/<slug:action>/", views.draft_action, name="draft-action"
    ),
    path("categories/", views.categories, name="categories"),
    path("categories/<uuid:identifier>/", views.categories, name="category-edit"),
    path("reports/export/", views.export, name="export-all"),
    path("<uuid:identifier>/", views.detail, name="detail"),
    path("<uuid:identifier>/acknowledge/", views.acknowledge, name="acknowledge"),
    path("<uuid:identifier>/new-version/", views.new_version, name="new-version"),
    path("<uuid:identifier>/files/<uuid:file_id>/<slug:action>/", views.content, name="content"),
    path("<uuid:identifier>/measure/<slug:action>/", views.restriction, name="restriction"),
    path("<uuid:identifier>/metrics/", views.metrics, name="metrics"),
    path("<uuid:identifier>/export/", views.export, name="export"),
]
