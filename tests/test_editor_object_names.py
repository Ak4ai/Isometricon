import os
from pathlib import Path

from src.editor import object_names
from src.editor.voxel_object import VoxelObject
from src.interactive.construction_panel import ConstructionPanel
from src.interactive.schematic_tool import SchematicTool
from src.world.structure_sources import library


def _save_object(path: Path, name: str) -> None:
    obj = VoxelObject((2, 2, 2), name)
    obj.set(0, 0, 0, obj.material_index((180, 180, 180), "stone"))
    obj.save(path)


def test_latest_export_is_visible_when_opening_construction_library(tmp_path, monkeypatch):
    examples = tmp_path / "assets"
    exports = tmp_path / "saves" / "objetos"
    schematics = tmp_path / "schematics"
    examples.mkdir()
    exports.mkdir(parents=True)
    schematics.mkdir()
    legacy = tmp_path / "saves" / "objeto.json"

    for index in range(9):
        _save_object(examples / f"exemplo_{index}.json", f"exemplo_{index}")
    older_export = exports / "anterior.json"
    latest_export = exports / "objeto.json"
    _save_object(older_export, "anterior")
    _save_object(latest_export, "objeto")
    os.utime(older_export, ns=(1_000_000_000, 1_000_000_000))
    os.utime(latest_export, ns=(2_000_000_000, 2_000_000_000))

    monkeypatch.setattr(object_names, "ASSET_OBJECTS", str(examples))
    monkeypatch.setattr(object_names, "EXPORT_OBJECTS", str(exports))
    monkeypatch.setattr(object_names, "LEGACY_EXPORT", str(legacy))

    tool = SchematicTool(mesh_factory=lambda schematic: None, schematics_dir=str(schematics))
    panel = ConstructionPanel(
        tool,
        lambda: library(str(schematics), object_names.object_library_paths()),
        create_gl=False,
    )
    panel.open()

    assert panel.library()[panel.list_index][0] == "objeto"
    panel.render(1280, 720)
    assert panel.list_index in panel.list_rows

    panel.select_filter("exportados")
    assert panel.library()[0][0] == "objeto"
