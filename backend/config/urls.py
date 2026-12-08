from apps.core import views
from apps.real_estate.demo import catalog_demo
from django.urls import include, path

urlpatterns = [
    path("portal/documents/", include("apps.documents.urls")),
    path("portal/tickets/", include("apps.tickets.urls")),
    path("portal/registry/", include("apps.real_estate_relationships.urls")),
    path("portal/", include("apps.identity.urls")),
    path("", views.demo, name="demo"),
    path("demo/real-estate/", catalog_demo, name="catalog-demo"),
    path("api/v1/real-estate/", include("apps.real_estate.api")),
    path("api/v1/registry/", include("apps.real_estate_relationships.api")),
    path("api/v1/tickets/", include("apps.tickets.api")),
    path("api/v1/documents/", include("apps.documents.api")),
    path(
        "api/v1/",
        include(
            (
                [
                    path("health/live/", views.live, name="live"),
                    path("health/ready/", views.ready, name="ready"),
                ],
                "api",
            ),
            namespace="v1",
        ),
    ),
]
handler400 = "apps.core.views.bad_request"
handler403 = "apps.core.views.forbidden"
handler404 = "apps.core.views.not_found"
handler500 = "apps.core.views.server_error"
