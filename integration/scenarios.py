import os


def window(iface, *, label: str) -> dict:
    main = iface.mainWindow()
    assert main.isVisible()
    previous = main.property("qgsmith_test_label")
    main.setProperty("qgsmith_test_label", label)
    return {"pid": os.getpid(), "previous": previous}


def fail(iface):
    raise ValueError("scenario sentinel")
