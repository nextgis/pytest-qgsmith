import sys

import pytest

from pytest_qgsmith import Desktop, ProcessingExecutor, Profile


def test_lazy_initialization(qgis_profile: Profile, qgis_process: ProcessingExecutor):
    assert qgis_process.profile is qgis_profile
    assert "qgis.core" not in sys.modules


@pytest.mark.qgis_desktop
def test_marked_desktop(qgis_desktop: Desktop, qgis_profile: Profile):
    assert qgis_desktop.profile is qgis_profile


def test_unmarked_desktop(qgis_desktop: Desktop, pytestconfig):
    assert pytestconfig.getoption("--run-qgis-desktop")
