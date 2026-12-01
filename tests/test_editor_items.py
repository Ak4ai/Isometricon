"""Itens do editor: blocos do Minecraft que não são cubo cheio (laje, degrau, tocha, planta)."""

import glfw
import numpy as np
import pytest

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
    assert editor.texture == "torch_sprite"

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


def test_item_geometry_stays_inside_its_cell():
    """A forma do item ocupa a própria célula: nada de meia célula de deslocamento."""
    for item in ITEMS:
        obj = VoxelObject((3, 3, 3))
        obj.set(1, 1, 1, obj.add_material(VoxelMaterial((255, 255, 255), item.texture, item.light, item.block)))
        vertices = build_mesh_data(obj, _atlas()).vertices
        for axis in range(3):
            assert vertices[:, axis].min() >= 1.0 - 1e-6, (item.block, axis)
            assert vertices[:, axis].max() <= 2.0 + 1e-6, (item.block, axis)


def test_animated_texture_uses_the_first_frame(tmp_path):
    """Lanterna e lanterna do mar são tiras animadas: o atlas fica com o primeiro quadro."""
    from PIL import Image
    from src.editor.material_atlas import MaterialAtlas, TILE_NAMES

    textures = tmp_path / "blocks"
    textures.mkdir()
    strip = Image.new("RGBA", (16, 48))
    for index, colour in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 255)]):
        strip.paste(Image.new("RGBA", (16, 16), (*colour, 255)), (0, index * 16))
    strip.save(textures / "sea_lantern.png")  # textura animada e não achatada

    atlas = MaterialAtlas(textures_dir=str(textures))
    index = TILE_NAMES.index("sea_lantern")
    column, row = index % atlas.GRID_COLS, index // atlas.GRID_COLS
    tile = atlas.atlas_image.crop((column * 16, row * 16, column * 16 + 16, row * 16 + 16))
    assert tile.getpixel((8, 8)) == (255, 0, 0, 255), "o atlas deve pegar o primeiro quadro da tira"


def test_item_faces_resolve_the_texture_like_the_world():
    """Arenito usa topo/base próprios; bolo idem; a porta usa a textura da peça (oak_door_bottom)."""
    from src.editor.items import texture_for

    assert texture_for("sandstone_slab", "top", "sandstone") == "sandstone_top"
    assert texture_for("sandstone_slab", "bottom", "sandstone") == "sandstone_bottom"
    assert texture_for("sandstone_slab", "north", "sandstone") == "sandstone"
    assert texture_for("cake", "top", "cake_side") == "cake_top"
    assert texture_for("cake", "bottom", "cake_side") == "cake_bottom"
    assert texture_for("cake", "east", "cake_side") == "cake_side"
    assert texture_for("stone_slab", "top", "stone") == "stone"

    door = VoxelObject((3, 3, 3))
    door.set(1, 1, 1, door.add_material(VoxelMaterial((255, 255, 255), "oak_door_bottom", 0,
                                                      "oak_door[facing=north,half=lower,open=false]")))
    vertices = build_mesh_data(door, _atlas()).vertices
    rect = _atlas().uv_for("oak_door_bottom")
    assert np.any(np.isclose(vertices[:, 6], rect[0], atol=1e-5))
    assert np.any(np.isclose(vertices[:, 6], rect[2], atol=1e-5))


def test_cake_side_samples_the_opaque_part_of_the_sprite():
    """Regressão do V invertido: o lado do bolo lia a metade transparente do cake_side.

    O topo do bloco precisa cair na parte branca do sprite e a base na castanha.
    """
    from src.editor.material_atlas import MaterialAtlas

    atlas = MaterialAtlas()
    obj = VoxelObject((3, 3, 3))
    obj.set(1, 1, 1, obj.add_material(VoxelMaterial((255, 255, 255), "cake_side", 0, "cake")))
    vertices = build_mesh_data(obj, atlas).vertices.reshape(-1, 4, 11)
    image = atlas.atlas_image
    side = next(quad for quad in vertices if quad[0, 5] > 0.9)  # face +z (lateral)

    top_edge = side[side[:, 1] > side[:, 1].mean()][:, 6:8].mean(axis=0)
    bottom_edge = side[side[:, 1] < side[:, 1].mean()][:, 6:8].mean(axis=0)

    def sample(point):
        u, v = float(point[0]), float(point[1])
        x = min(image.width - 1, max(0, int(round(u * image.width))))
        y = min(image.height - 1, max(0, int(round((1.0 - v) * image.height))))
        return image.getpixel((x, y))

    # um pouco para dentro da face, longe das bordas do sprite
    near_top = sample(bottom_edge * 0.25 + top_edge * 0.75)
    near_bottom = sample(bottom_edge * 0.75 + top_edge * 0.25)
    assert near_top[3] > 0 and near_bottom[3] > 0, "a lateral do bolo não pode ler o fundo transparente"
    assert near_top[:3] == pytest.approx((254, 254, 254), abs=6), "em cima é o creme branco"
    assert near_bottom[:3] == pytest.approx((184, 93, 39), abs=6), "embaixo é a castanha"


def test_light_tint_only_boosts_cubes_not_items():
    """O item mantém a textura; o cubo luminoso ganha o brilho quente (como no mundo)."""
    from src.editor.object_mesher import _tint

    item = _tint(VoxelMaterial((255, 255, 255), "torch_sprite", 12, "torch"))
    assert tuple(item) == (1.0, 1.0, 1.0)

    cube = _tint(VoxelMaterial((255, 255, 255), "glowstone", 15))
    assert cube[0] > cube[2], "cubo luminoso deve puxar para o quente"
    assert cube[0] <= 2.0

    plain = _tint(VoxelMaterial((255, 255, 255), "stone"))
    assert tuple(plain) == (1.0, 1.0, 1.0)


def test_sprite_texture_variants_also_light_up():
    """Escolher a variante _sprite (a que tem alpha) na aba Texturas também acende o material."""
    editor = MapEditor(create_gl=False)
    for name, level in (("lantern_sprite", 12), ("torch_sprite", 12), ("candle_sprite", 8),
                        ("lantern", 12), ("glowstone", 15), ("stone", 0)):
        editor.select_texture(editor.atlas.tile_names.index(name))
        assert editor.current_light == level, (name, editor.current_light)
