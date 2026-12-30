# pytest-qgsmith

**Test your QGIS plugin with pytest.** Check that QGIS Desktop can load,
unload and reload your plugin in a fresh profile. Use the same pytest plugin
to test PyQGIS code or run Processing algorithms with `qgis_process`.

[Testing guide](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md) · [Report an issue](https://github.com/nextgis/pytest-qgsmith/issues) · [NextGIS community](https://community.nextgis.com)

## Run a smoke test

Use Python 3.10+, Git and a working QGIS Desktop installation with `qgis`
on your PATH. Install this development preview in your test environment:

```bash
python -m pip install git+https://github.com/nextgis/pytest-qgsmith.git
python -m pytest --qgis-smoke --qgis-plugin ./maps --qgis-reload
```

Replace `./maps` with a trusted plugin directory containing `metadata.txt`.
The built-in test checks which module QGIS loaded and exercises activation
and unloading twice in one session. You don't need to write a test first.
An isolated profile protects your settings; the plugin still runs as you.

## What should I test next?

- [Test a release ZIP](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md#test-a-plugin-without-writing-tests) using the SHA-256 from your build job.
- [Choose a fixture](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md#choose-the-smallest-runtime) for a PyQGIS function, a Processing provider or a Desktop interaction.
- [Build and package a plugin](https://github.com/nextgis/qgsmith) with the optional `qgsmith` CLI. You can keep your existing build tools.

## About NextGIS

[NextGIS](https://nextgis.com/) has worked on QGIS plugins for over a decade.
The [QGIS 3.44 plugin catalog](https://plugins.qgis.org/plugins/plugins.xml?qgis=3.44)
lists 26 plugins with NextGIS repositories, with entries dating back to 2012.

[Contributing](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md#testing-this-package) · [GPL-2.0-or-later](https://github.com/nextgis/pytest-qgsmith/blob/main/LICENSE)
