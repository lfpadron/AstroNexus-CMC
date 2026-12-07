from django.urls import path, register_converter

from . import exchange_views, views


class RegistryKind:
    regex = "persons|legal_entities|ownership|representatives|occupants|committee"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


class ExchangeMode(RegistryKind):
    regex = "offices|persons|legal_entities|ownership|representatives|occupants|integral"


register_converter(RegistryKind, "registry_kind")
register_converter(ExchangeMode, "exchange_mode")
app_name = "registry"
urlpatterns = [
    path("my-offices/", views.my_offices, name="my-offices"),
    path("my-offices/<uuid:identifier>/", views.my_office, name="my-office"),
    path("visibility/", views.visibility, name="visibility"),
    path("exchange/", exchange_views.center, name="exchange"),
    path("exchange/<exchange_mode:mode>/", exchange_views.exchange, name="exchange-mode"),
    path("reviews/<uuid:identifier>/", exchange_views.review, name="review"),
    path("results/<uuid:identifier>/", exchange_views.result, name="result"),
    path("persons/<uuid:identifier>/link/", views.link, name="link"),
    path("persons/<uuid:identifier>/invite/", views.invite, name="invite"),
    path("representatives/<uuid:identifier>/powers/", views.powers, name="powers"),
    path("offices/<uuid:identifier>/", views.office, name="office"),
    path("", views.index, name="home"),
    path("<registry_kind:kind>/", views.listing, name="list"),
    path("<registry_kind:kind>/new/", views.edit, name="new"),
    path("<registry_kind:kind>/<uuid:identifier>/", views.detail, name="detail"),
    path("<registry_kind:kind>/<uuid:identifier>/edit/", views.edit, name="edit"),
    path("<registry_kind:kind>/<uuid:identifier>/revise/", views.revise, name="revise"),
]
