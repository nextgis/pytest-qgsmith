import pytest


@pytest.mark.qgis_api
def test_signal(qgis_app, qtbot):
    from qgis.PyQt.QtCore import QTimer
    from qgis.PyQt.QtWidgets import QApplication

    assert QApplication.instance() is qgis_app
    timer = QTimer()
    timer.setSingleShot(True)
    with qtbot.waitSignal(timer.timeout, timeout=1000):
        timer.start(0)
