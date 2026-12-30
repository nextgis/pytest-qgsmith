# pytest-qgsmith

[PyPI](https://pypi.org/project/pytest-qgsmith/) · [Testing guide](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md) · [Report an issue](https://github.com/nextgis/pytest-qgsmith/issues)

**Test your plugin in QGIS with pytest.** A missing module can stop a
release from loading. A missing cleanup step can leave two copies of the
same menu item after a reload.

`pytest-qgsmith` gives you a fresh QGIS profile for each test. Start with
the built-in check for loading and unloading your plugin. Then use pytest
fixtures to check your own menu actions, PyQGIS code and Processing results.

**Built by [NextGIS](https://nextgis.com/), the team behind [QuickMapServices](https://plugins.qgis.org/plugins/quick_map_services/) — the [most downloaded plugin in the QGIS Plugin Repository](https://plugins.qgis.org/plugins/most_downloaded/).**

## Try your plugin in a fresh QGIS profile

Use Python 3.10+ and a working QGIS Desktop installation with `qgis`
on your PATH. Install the plugin in your test environment:

```bash
python -m pip install pytest-qgsmith
python -m pytest --qgis-smoke --qgis-plugin ./maps --qgis-reload
```

Replace `./maps` with a trusted plugin directory containing `metadata.txt`.
The test checks that QGIS loaded the copy you supplied. `--qgis-reload`
repeats activation and unloading in the same session, so you can catch
errors that only appear the second time. The plugin runs with your account's
permissions even though its profile is isolated.

## What should I test next?

- [Test the plugin your users will install](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md#test-a-plugin-without-writing-tests) using the release archive and SHA-256 from your build job.
- [Choose a fixture](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md#choose-the-smallest-runtime) for a PyQGIS function, a Processing provider or a Desktop interaction.
- [Build and package a plugin](https://github.com/nextgis/qgsmith) with the optional `qgsmith` CLI. You can keep your existing build tools.
- [Debug your plugin with QGIS DevTools](https://github.com/nextgis/qgis_devtools) by attaching VS Code to a running QGIS Desktop session.

## Why we built pytest-qgsmith

Since 2012, we've shared [more than 25 plugins](https://plugins.qgis.org/plugins/author/NextGIS/)
with the QGIS community. QuickMapServices alone has been downloaded over
**13 million times**.

Maintaining that many plugins means repeating the same checks across QGIS
versions. We built `pytest-qgsmith` to automate the routine work of creating
profiles, installing plugins and starting QGIS. That leaves each plugin's
tests free to focus on what its users actually do.

## Community

💬 [Community forum](https://community.nextgis.com)

## Commercial support

Professional support, enterprise GIS solutions, and consulting services are available from the NextGIS team.

🌍 [NextGIS Website](https://nextgis.com)

✉️ [Contact us](https://nextgis.com/contact/)

## Contributing and license

[Contributing](https://github.com/nextgis/pytest-qgsmith/blob/main/GUIDE.md#testing-this-package) · [GPL-2.0-or-later](https://github.com/nextgis/pytest-qgsmith/blob/main/LICENSE)
