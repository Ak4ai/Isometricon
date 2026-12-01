"""Nomes de objetos, nomes de arquivo e biblioteca compartilhada."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

from src.core.paths import RESOURCE_ROOT, saves_path

ASSET_OBJECTS = os.fspath(RESOURCE_ROOT / "assets" / "objects")
EXPORT_OBJECTS = os.fspath(saves_path("objetos"))
LEGACY_EXPORT = os.fspath(saves_path("objeto.json"))


def slugify(name: str, default: str = "objeto") -> str:
    """Converte um nome legível em um nome de arquivo seguro e estável."""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_-").lower()
    slug = slug[:48].strip("_-")
    return slug or default


def object_library_paths() -> list[str]:
    """Exportados mais recentes primeiro, depois os objetos de exemplo; sem mapas."""
    exported = []
    if os.path.isdir(EXPORT_OBJECTS):
        exported.extend(Path(EXPORT_OBJECTS).glob("*.json"))
    if os.path.exists(LEGACY_EXPORT):
        exported.append(Path(LEGACY_EXPORT))
    exported.sort(key=lambda path: (-path.stat().st_mtime_ns, path.name.casefold()))

    examples = sorted(Path(ASSET_OBJECTS).glob("*.json"), key=lambda path: path.name.casefold()) \
        if os.path.isdir(ASSET_OBJECTS) else []
    return list(dict.fromkeys(str(path) for path in (*exported, *examples)))
