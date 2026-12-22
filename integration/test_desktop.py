import pytest
from scenarios import fail, window

pytestmark = pytest.mark.qgis_desktop


def test_restart_and_session(qgis_desktop, qgis_profile):
    with qgis_desktop.session() as session:
        first = session.run(window, label="first")
        assert first["previous"] is None
        with pytest.raises(RuntimeError, match="already in use"):
            with qgis_profile.use():
                pytest.fail("profile lock missing")
        assert session.run(window, label="second") == {
            "pid": first["pid"],
            "previous": "first",
        }
    assert qgis_desktop.run(window, label="restart")["previous"] is None


def test_traceback(qgis_desktop):
    with pytest.raises(AssertionError, match="ValueError: scenario sentinel") as error:
        qgis_desktop.run(fail)
    assert "scenarios.py" in str(error.value)
