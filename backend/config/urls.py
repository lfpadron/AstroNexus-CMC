from apps.core import views
from django.urls import include, path

urlpatterns = [
    path("", views.demo, name="demo"),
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
