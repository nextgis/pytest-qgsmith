"""Explicit pytest collection target for --qgis-smoke."""

import pytest


@pytest.mark.qgis_package
@pytest.mark.qgis_desktop
def test_qgis_plugin_lifecycle(qgis_plugin, qgis_desktop, pytestconfig):
    qgis_desktop.check_plugin(
        qgis_plugin, reload=pytestconfig.getoption("--qgis-reload")
    )
