import os


def window(iface, *, label: str) -> dict:
    main = iface.mainWindow()
    assert main.isVisible()
    previous = main.property("qgsmith_test_label")
    main.setProperty("qgsmith_test_label", label)
    return {"pid": os.getpid(), "previous": previous}


def fail(iface):
    raise ValueError("scenario sentinel")


def callback(iface):
    from qgis.PyQt.QtCore import QTimer

    QTimer.singleShot(0, lambda: fail(iface))


def exit_early(iface):
    os._exit(17)


def block(iface):
    from threading import Event

    Event().wait(30)


def refuse_shutdown(iface):
    from qgis.PyQt.QtCore import QTimer

    QTimer.singleShot(0, lambda: block(iface))
