import pytest

pytestmark = pytest.mark.qgis_api


@pytest.fixture
def seeded_settings(_qgsmith_application):
    from qgis.core import QgsSettings
    from qgis.PyQt.QtCore import QByteArray

    settings = QgsSettings()
    values = {
        "enabled": False,
        "count": 7,
        "names": ["a", "b"],
        "data": QByteArray(b"abc"),
    }
    for key, value in values.items():
        settings.setValue(f"pilot/group/{key}", value)
    try:
        yield settings
        for key, value in values.items():
            restored = settings.value(f"pilot/group/{key}")
            assert type(restored) is type(value) and restored == value, key
        assert not settings.contains("pilot/added")
    finally:
        settings.remove("pilot")


def test_settings_rollback(seeded_settings, qgis_app):
    seeded_settings.remove("pilot/group")
    seeded_settings.setValue("pilot/group/enabled", True)
    seeded_settings.setValue("pilot/group/count", 7.0)
    seeded_settings.setValue("pilot/added", 123)


@pytest.mark.parametrize("iteration", [1, 2])
def test_project_isolation(qgis_app, iteration):
    from qgis.core import QgsProject, QgsVectorLayer

    project = QgsProject.instance()
    assert not project.mapLayers()
    assert project.addMapLayer(
        QgsVectorLayer("Point?crs=EPSG:4326", str(iteration), "memory")
    )
