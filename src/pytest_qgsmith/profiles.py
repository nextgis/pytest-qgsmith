import hashlib
import os
import shutil
import stat
from collections.abc import Iterator
from configparser import ConfigParser
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from zipfile import ZipFile


@dataclass(frozen=True)
class Plugin:
    plugin_id: str
    version: str


def unpack(archive: ZipFile, stage: Path) -> Path:
    names = set()
    roots = set()
    for item in archive.infolist():
        name = item.filename.removesuffix("/")
        parts = name.split("/")
        if (
            "\\" in name
            or ":" in name
            or any(p in ("", ".", "..") for p in parts)
            or name.casefold() in names
            or stat.S_ISLNK(item.external_attr >> 16)
        ):
            raise ValueError(f"Invalid archive entry: {item.filename}")
        names.add(name.casefold())
        roots.add(parts[0])
    if len(roots) != 1:
        raise ValueError("Expected one plugin directory")
    archive.extractall(stage)
    return stage / roots.pop()


class Profile:
    """Own one disposable default profile shared by sequential CLI and Desktop runs."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.plugins = self.root / "profiles/default/python/plugins"
        self.plugins.mkdir(parents=True)
        self._lock = Lock()

    @contextmanager
    def use(self) -> Iterator[None]:
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("Profile already in use")
        try:
            yield
        finally:
            self._lock.release()

    def environment(self) -> dict[str, str]:
        env = dict(
            os.environ,
            HOME=str(self.root),
            XDG_CONFIG_HOME=str(self.root / "config"),
            XDG_DATA_HOME=str(self.root / "data"),
            XDG_CACHE_HOME=str(self.root / "cache"),
            QT_QPA_PLATFORM="offscreen",
            PYTHONNOUSERSITE="1",
        )
        for key in (
            "QGIS_CUSTOM_CONFIG_PATH",
            "QGIS_OPTIONS_PATH",
            "QGIS_PLUGINPATH",
            "QGIS_AUTH_DB_DIR_PATH",
            "QGIS_AUTH_DB_URI",
            "QGIS_AUTH_PASSWORD_FILE",
            "PYTHONPATH",
        ):
            env.pop(key, None)
        return env

    @staticmethod
    def _valid_plugin_id(name: str) -> bool:
        """Allow hyphens for QGIS dynamic imports without renaming the module."""
        return not name.startswith("-") and name.replace("-", "_").isidentifier()

    def install_source(self, path: Path) -> Plugin:
        """Copy a prepared plugin tree while the profile is idle."""
        with self.use(), TemporaryDirectory(dir=self.root) as stage:
            if (
                path.is_symlink()
                or not self._valid_plugin_id(path.name)
                or self.root.is_relative_to(path.resolve())
            ):
                raise ValueError("Expected a standalone plugin directory")
            if any(p.is_symlink() for p in path.rglob("*")):
                raise ValueError("Linked sources are not supported")
            source = shutil.copytree(
                path,
                Path(stage) / path.name,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
            return self._replace(source)

    def install_zip(self, path: Path, *, sha256: str) -> Plugin:
        """Stage a trusted, pinned ZIP before replacing the installed code."""
        with self.use(), TemporaryDirectory(dir=self.root) as stage:
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != sha256:
                raise ValueError(f"SHA256 mismatch: {path.name}")
            with ZipFile(BytesIO(data)) as archive:
                source = unpack(archive, Path(stage))
            return self._replace(source)

    def _replace(self, source: Path) -> Plugin:
        if (
            not self._valid_plugin_id(source.name)
            or not (source / "__init__.py").is_file()
        ):
            raise ValueError("Invalid plugin module")
        metadata = ConfigParser(interpolation=None)
        metadata.read(source / "metadata.txt", encoding="utf-8-sig")
        version = metadata.get("general", "version", fallback="").strip()
        if not version or not metadata.get("general", "name", fallback="").strip():
            raise ValueError("Missing plugin name or version")
        target = self.plugins / source.name
        backup = self.root / f".previous-{source.name}"
        if backup.exists() or target.is_symlink():
            raise RuntimeError("Inspect profile before replacing plugin")
        if target.exists():
            target.rename(backup)
        try:
            source.rename(target)
        except OSError:
            if backup.exists():
                backup.rename(target)
            raise
        if backup.exists():
            shutil.rmtree(backup)
        return Plugin(source.name, version)
