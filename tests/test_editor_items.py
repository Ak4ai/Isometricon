"""Itens do editor: blocos do Minecraft que não são cubo cheio (laje, degrau, tocha, planta)."""

import glfw
import numpy as np

from src.editor.items import ITEMS, label_for
from src.editor.map_editor import MapEditor
from src.editor.material_atlas import MaterialAtlas
from src.editor.object_mesher import build_mesh_data
from src.editor.room_structures import object_schematic
from src.editor.voxel_object import VoxelMaterial, VoxelObject
from src.world.block_shapes import Quad, shape_for


def _atlas():
    return MaterialAtlas()


def _single(material, size=(3, 3, 3), cell=(1, 1, 1)):
    obj = VoxelObject(size)
    obj.set(*cell, obj.add_material(material))
    return build_mesh_data(obj, _atlas())


def test_every_item_has_a_minecraft_shape_and_a_texture():
    atlas = _atlas()
    blocks = set()
    for item in ITEMS:
        assert item.block not in blocks, f"item repetido: {item.block}"
        blocks.add(item.block)
        parts = item.parts()
        assert parts, f"o modelador não conhece {item.block}"
        assert item.texture in atlas.tile_names, f"textura fora do atlas: {item.texture}"


def test_item_light_matches_the_minecraft_block():
    for item in ITEMS:
        if item.block.startswith(("torch", "wall_torch", "lantern", "candle")):
            assert item.light > 0, item.block
        else:
            assert item.light == 0, item.block


def test_slab_uses_a_box_and_plant_uses_two_sided_planes():
    slab = _single(VoxelMaterial((255, 255, 255), "stone", 0, "stone_slab"))
    assert slab.vertex_count == 24, "a laje é uma caixa: seis faces de quatro vértices"
    assert all(shape_for("stone_slab"))

    plant = _single(VoxelMaterial((255, 255, 255), "poppy", 0, "poppy"))
    planes = [part for part in shape_for("poppy") if isinstance(part, Quad)]
    assert planes, "a planta é feita de planos em cruz"
    assert plant.vertex_count == len(planes) * 8, "cada plano sai frente e verso"
    assert plant.face_count == len(planes) * 2


def test_cube_path_is_unchanged_without_items():
    cube = _single(VoxelMaterial((255, 255, 255), "stone"))
    assert (cube.vertex_count, cube.index_count) == (24, 36)


def test_item_material_round_trips_in_the_json():
    obj = VoxelObject((2, 2, 2))
    obj.set(0, 0, 0, obj.add_material(VoxelMaterial((255, 255, 255), "oak_planks", 0, "oak_slab")))
    loaded = VoxelObject.from_dict(obj.to_dict())
    assert loaded.materials[0].item == "oak_slab"
    assert loaded.to_dict()["materials"][0]["item"] == "oak_slab"
    # material sem item continua sem a chave (objetos antigos não ganham campo novo)
    plain = VoxelMaterial((1, 2, 3), "stone")
    assert "item" not in plain.to_dict()


def test_exported_object_uses_the_item_block_name():
    obj = VoxelObject((2, 2, 2))
    obj.set(0, 0, 0, obj.add_material(VoxelMaterial((255, 255, 255), "oak_planks", 0, "oak_slab")))
    obj.set(1, 1, 1, obj.add_material(VoxelMaterial((255, 255, 255), "stone")))
    schematic = object_schematic(obj, "teste")
    assert schematic.grid[0, 0, 0] == "minecraft:oak_slab"
    assert schematic.grid[1, 1, 1] == "minecraft:stone"
    assert shape_for(schematic.grid[0, 0, 0]) is not None


def test_editor_selects_an_item_and_texture_returns_to_cube(tmp_path):
    editor = MapEditor(create_gl=False, map_path=str(tmp_path / "mapa.json"))
    assert editor.select_item(0)
    assert editor.active_tab == "items"
    assert editor.current_item == ITEMS[0].block
    assert editor.current_material().item == ITEMS[0].block
    assert editor.item_name() == ITEMS[0].label

    torch = next(index for index, item in enumerate(ITEMS) if item.block == "torch")
    assert editor.select_item(torch)
    assert editor.current_light == 12
    assert editor.texture == "torch"

    assert editor.select_texture(1)
    assert editor.current_item == ""
    assert editor.current_material().item == ""
    assert editor.current_light == 0


def test_i_opens_the_items_tab_and_k_cycles_three_tabs(tmp_path):
    editor = MapEditor(create_gl=False, map_path=str(tmp_path / "mapa.json"))
    assert editor.handle_key(glfw.KEY_I, glfw.PRESS, 0)
    assert editor.active_tab == "items"
    tabs = []
    for _ in range(3):
        assert editor.handle_key(glfw.KEY_K, glfw.PRESS, 0)
        tabs.append(editor.active_tab)
    assert set(tabs) == {"colors", "textures", "items"}


def test_eyedropper_copies_the_item_and_its_light(tmp_path):
    editor = MapEditor(create_gl=False, map_path=str(tmp_path / "mapa.json"))
    material = editor.map.add_material((255, 255, 255), "torch", 12, "torch")
    editor.map.set(2, 0, 3, material)
    assert editor._pick_material((2, 0, 3))
    assert editor.current_item == "torch"
    assert editor.current_light == 12


def test_items_tab_hitboxes_round_trip():
    from src.editor.editor_hud import EditorHud

    hud = EditorHud.__new__(EditorHud)
    hud._item_boxes = {0: (10, 500, 126, 534), 5: (250, 538, 366, 572)}
    assert hud.hit_item(20, 510) == 0
    assert hud.hit_item(260, 550) == 5
    assert hud.hit_item(200, 505) is None


def test_label_for_unknown_block_is_empty():
    assert label_for("stone") == ""
    assert label_for(ITEMS[0].block) == ITEMS[0].label
