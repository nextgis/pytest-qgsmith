import pytest


@pytest.mark.qgis_api
def test_crs_round_trip(qgis_app):
    from qgis.core import (
        QgsCoordinateReferenceSystem,
        QgsCoordinateTransform,
        QgsPointXY,
        QgsProject,
    )

    source = QgsCoordinateReferenceSystem("EPSG:4326")
    target = QgsCoordinateReferenceSystem("EPSG:3857")
    project = QgsProject.instance()
    projected = QgsCoordinateTransform(source, target, project).transform(
        QgsPointXY(10, 0)
    )
    assert projected.x() == pytest.approx(1113194.908, abs=0.01)
    restored = QgsCoordinateTransform(target, source, project).transform(projected)
    assert (restored.x(), restored.y()) == pytest.approx((10, 0))


@pytest.mark.qgis_api
@pytest.mark.qgis_processing
def test_native_provider_lifetime(qgis_app):
    from qgis.analysis import QgsNativeAlgorithms
    from qgis.core import QgsProcessingRegistry

    registry = QgsProcessingRegistry()
    provider = QgsNativeAlgorithms()
    assert registry.addProvider(provider)
    assert registry.algorithmById("native:buffer") is not None
    assert registry.removeProvider(provider)
    assert registry.algorithmById("native:buffer") is None
