import pytest

from src.editor.lighting import MAX_POINT_LIGHTS, collect_lights
from src.editor.map_project import MapProject, PlacedObject
from src.editor.voxel_object import VoxelMaterial, VoxelObject


def test_material_light_round_trip_and_reuse():
    obj = VoxelObject((2, 2, 2))
    dark = obj.add_material(VoxelMaterial((30, 30, 30), "stone", 0))
    glow = obj.add_material(VoxelMaterial((255, 220, 120), "yellow_concrete", 12))
    assert dark != glow
    obj.set(0, 0, 0, glow)
    loaded = VoxelObject.from_dict(obj.to_dict())
    assert loaded.materials[1].light == 12
    assert loaded.get(0, 0, 0) == 1


LIGHT_OBJECTS = ("lampiao", "lanterna", "tocha", "lampada_glowstone", "lampada_marinha",
                 "lampada_end_rod", "fogueira", "vela", "cogumelo_luminoso")


def test_default_lamp_objects_are_emissive():
    for name in LIGHT_OBJECTS:
        obj = VoxelObject.load(f"assets/objects/{name}.json")
        assert any(material.light > 0 for material in obj.materials), name


def test_collect_lights_from_base_and_placed_object():
    base = VoxelObject((4, 2, 4), "mapa", "map")
    glow = base.add_material(VoxelMaterial((255, 200, 90), "yellow_concrete", 15))
    base.set(0, 0, 0, glow)
    lamp = VoxelObject.load("assets/objects/lampiao.json")
    project = MapProject(base, [PlacedObject(lamp, (1, 0, 1))])
    lights = collect_lights(project)
    assert 1 <= len(lights) <= MAX_POINT_LIGHTS
    assert all(light.radius > 0 and light.intensity > 0 for light in lights)
    assert any(light.position[0] == 0.5 and light.position[2] == 0.5 for light in lights)


def test_object_schematic_keeps_lights_and_rotation():
    from src.editor.room_structures import object_schematic
    from src.world.block_rotation import rotate_schematic
    lamp = VoxelObject.load("assets/objects/lampiao.json")
    schematic = object_schematic(lamp, "lampiao")
    assert getattr(schematic, "lights", None) is not None
    assert int(schematic.lights.sum()) > 0
    rotated = rotate_schematic(schematic, 1)
    assert rotated.lights.shape == schematic.lights.shape
    assert int(rotated.lights.sum()) == int(schematic.lights.sum())


def test_structure_lights_find_exported_lamp():
    from src.editor.room_structures import object_schematic
    from src.editor.lighting import collect_structure_lights
    lamp = VoxelObject.load("assets/objects/lampiao.json")

    class Placed:
        schematic = object_schematic(lamp, "lampiao")
        origin = (3, 4, 5)

    lights = collect_structure_lights([Placed()])
    assert lights
    assert all(light.position[0] >= 3 and light.position[2] >= 5 for light in lights)


def test_structure_mesh_marks_luminous_blocks_as_emissive():
    from src.world.schematic import Schematic
    from src.world.structure_mesher import StructureMesher
    schematic = Schematic.load_from_file("assets/schematics/29455.schem")
    vertices, _ = StructureMesher.build_arrays(schematic, lambda name, face: (0.0, 0.0, 1.0, 1.0))
    vertices = vertices.reshape(-1, 11)
    assert (vertices[:, 8:11] > 1.0).any()


def test_object_mesh_marks_lamp_material_as_emissive():
    from src.editor.material_atlas import MaterialAtlas
    from src.editor.object_mesher import build_mesh_data
    lamp = VoxelObject.load("assets/objects/lampiao.json")
    data = build_mesh_data(lamp, MaterialAtlas())
    assert (data.vertices[:, 8:11] > 1.0).any()


def test_each_light_object_is_a_single_point_light():
    """Um lampião tem cinco voxels de chama, mas é UMA luz (senão gasta o orçamento de oito)."""
    for name in LIGHT_OBJECTS:
        lamp = VoxelObject.load(f"assets/objects/{name}.json")
        project = MapProject(VoxelObject((16, 8, 16), "mapa", "map"), [PlacedObject(lamp, (2, 1, 2))])
        lights = collect_lights(project)
        assert len(lights) == 1, name
        assert lights[0].intensity > 0 and lights[0].radius > 5.0


def test_two_lamps_are_two_lights():
    torch = VoxelObject.load("assets/objects/tocha.json")
    project = MapProject(VoxelObject((16, 8, 16), "mapa", "map"),
                         [PlacedObject(torch, (1, 1, 1)), PlacedObject(torch, (10, 1, 10))])
    lights = collect_lights(project)
    assert len(lights) == 2
    xs = sorted(light.position[0] for light in lights)
    assert xs[0] < xs[1]


def test_light_object_materials_match_the_minecraft_light_levels():
    """A luz gravada em cada material é a do bloco do Minecraft — a mesma que o mundo infere."""
    from src.world.light_blocks import light_for_block
    for name in LIGHT_OBJECTS:
        obj = VoxelObject.load(f"assets/objects/{name}.json")
        for material in obj.materials:
            found = light_for_block(material.texture)
            expected = found[0] if found is not None else 0
            assert material.light == expected, (name, material.texture)


def test_editor_atlas_has_the_minecraft_light_textures():
    from src.editor.material_atlas import MaterialAtlas
    atlas = MaterialAtlas()
    assert len(atlas.tile_names) == 52  # construção/luz + itens + texturas por face + variantes _sprite
    for name in ("lantern", "soul_lantern", "torch", "glowstone", "sea_lantern",
                 "campfire_log_lit", "candle_lit", "end_rod", "shroomlight"):
        assert name in atlas.tile_names, name
        assert atlas.tile_rects[name] != atlas.tile_rects["white_concrete"]


def test_light_colour_comes_from_the_glowing_block():
    """A lanterna branca emite luz quente; um bloco pintado pelo usuário mantém a cor dele."""
    from src.editor.items import ITEMS

    base = VoxelObject((6, 3, 6), "mapa", "map")
    item = next(i for i in ITEMS if i.block == "lantern[hanging=false]")
    lantern = base.add_material(VoxelMaterial((255, 255, 255), item.texture, item.light, item.block))
    base.set(0, 1, 0, lantern)
    painted = base.add_material(VoxelMaterial((120, 200, 255), "yellow_concrete", 12))
    base.set(5, 1, 5, painted)
    lights = collect_lights(MapProject(base))
    by_position = {tuple(round(v, 2) for v in light.position): light for light in lights}
    assert by_position[(0.5, 1.5, 0.5)].color == pytest.approx((1.0, 0.78, 0.38), abs=0.02)
    assert by_position[(5.5, 1.5, 5.5)].color == pytest.approx((120 / 255, 200 / 255, 1.0), abs=0.02)


def test_world_structure_light_matches_the_editor_colour():
    """O objeto exportado acende com a mesma cor quente do editor (não com a cor da superfície)."""
    from src.editor.lighting import collect_structure_lights
    from src.editor.room_structures import object_schematic

    lantern = VoxelObject.load("assets/objects/lanterna.json")

    class Placed:
        schematic = object_schematic(lantern, "lanterna")
        origin = (2, 0, 3)

    lights = collect_structure_lights([Placed()])
    assert lights
    assert all(light.color == pytest.approx((1.0, 0.78, 0.38), abs=0.02) for light in lights)
