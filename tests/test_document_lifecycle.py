import pytest
from apps.documents.queries import visible_versions
from apps.documents.reading import acknowledge, deliver, pending_versions
from apps.documents.services import revoke_or_restrict
from django.core.exceptions import PermissionDenied, ValidationError

from tests.document_helpers import document_world, published_version

pytestmark = pytest.mark.django_db


def test_F3_DOC_001_publication_delivery_and_explicit_acknowledgement(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    assert list(visible_versions(world.owner)) == [version]
    assert pending_versions(world.owner) == [version]
    with pytest.raises(ValidationError):
        acknowledge(world.owner, version.id, confirmed=True)
    item = version.files.get().file
    content, media_type, name = deliver(world.owner, version.id, item.id, download=False)
    assert content.startswith(b"%PDF-") and media_type == "application/pdf"
    assert name == "reglamento-sintetico.pdf"
    assert version.acknowledgements.count() == 0
    first = acknowledge(world.owner, version.id, confirmed=True)
    assert acknowledge(world.owner, version.id, confirmed=True).id == first.id
    assert version.access_events.count() == 1
    assert pending_versions(world.owner) == []
    with pytest.raises(PermissionDenied):
        visible_versions(world.technical)


def test_F3_DOC_002_restriction_denies_all_ordinary_paths(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    item = version.files.get().file
    revoke_or_restrict(
        world.custodian, version.id, restriction=True, reason="Restricción sintética"
    )
    assert not visible_versions(world.owner).exists()
    assert not visible_versions(world.custodian, history=True).exists()
    with pytest.raises(PermissionDenied):
        deliver(world.owner, version.id, item.id, download=True)
    with pytest.raises(PermissionDenied):
        acknowledge(world.owner, version.id, confirmed=True)
