"""Cena mínima de luz: um bloco luminoso e uma lanterna item — e a sombra da lanterna."""

import numpy as np

from src.editor.items import ITEMS
from src.editor.lighting import collect_lights
from src.editor.map_project import MapProject
from src.editor.shadows import EditorShadows, project_shapes, project_solid, window_cells
from src.editor.voxel_object import VoxelMaterial, VoxelObject
from src.rendering.sun_shadows import (DETAIL_CUBES, DETAIL_FULL, PARTIAL_VALUE, SOLID_VALUE,
                                       mask_values)


def _minimal_project() -> MapProject:
    """Piso, UM bloco luminoso (glowstone) e UMA lanterna item, como no teste pedido."""
    project = MapProject(VoxelObject((10, 5, 10), "mapa", "map"), name="minimo")
    stone = project.base.add_material(VoxelMaterial((170, 165, 155), "stone", 0))
    for x in range(10):
        for z in range(10):
            project.base.set(x, 0, z, stone)
    item = next(item for item in ITEMS if item.block == "lantern[hanging=false]")
    lantern = project.base.add_material(
        VoxelMaterial((255, 255, 255), item.texture, item.light, item.block))
    project.base.set(4, 1, 5, lantern)
    glow = project.base.add_material(VoxelMaterial((255, 214, 140), "glowstone", 15))
    project.base.set(7, 1, 7, glow)
    return project


def test_minimal_scene_has_two_warm_lights():
    lights = collect_lights(_minimal_project())
    assert len(lights) == 2
    assert all(light.color == (1.0, 0.78, 0.38) or abs(light.color[0] - 1.0) < 0.02
               for light in lights)
    positions = sorted(tuple(round(v, 1) for v in light.position) for light in lights)
    assert positions == [(4.5, 1.5, 5.5), (7.5, 1.5, 7.5)]


def test_lantern_item_casts_a_shadow():
    """A lanterna ocupa a célula na máscara de sombra, então ela barra o sol."""
    project = _minimal_project()
    solid = project_solid(project)
    assert solid[4, 1, 5], "a lanterna precisa estar na máscara de sombra"
    cells, origin = window_cells(project)
    window_cell = (4 - origin[0], 1 - origin[1], 5 - origin[2])
    assert cells.solid[window_cell]
    # e o valor que o shader lê naquela célula é o de bloqueio (sólido)
    values = mask_values(cells, 0)
    assert int(values[window_cell]) == SOLID_VALUE


def test_shadow_mask_covers_only_what_exists():
    """Fora o piso (y=0) e as duas peças, não há nada sólido na janela."""
    project = _minimal_project()
    solid = project_solid(project)
    assert int(solid.sum()) == 10 * 10 + 2
    assert solid[4, 1, 5] and solid[7, 1, 7]
    assert not solid[4, 2, 5]


def test_item_shapes_are_in_the_shadow_window():
    """A lanterna leva a forma dela (não um cubo); o glowstone continua cubo (0)."""
    project = _minimal_project()
    shapes = project_shapes(project)
    assert int(shapes[4, 1, 5]) > 0, "a lanterna tem forma de sombra própria"
    assert int(shapes[7, 1, 7]) == 0, "o bloco luminoso é cubo cheio"
    cells, origin = window_cells(project)
    assert int(cells.shapes[4 - origin[0], 1 - origin[1], 5 - origin[2]]) == int(shapes[4, 1, 5])


def test_full_detail_uses_the_shapes_and_compat_uses_cubes():
    project = _minimal_project()
    cells, origin = window_cells(project)
    cell = (4 - origin[0], 1 - origin[1], 5 - origin[2])
    assert int(mask_values(cells, DETAIL_CUBES)[cell]) == SOLID_VALUE   # compat: cubo
    assert int(mask_values(cells, DETAIL_FULL)[cell]) == PARTIAL_VALUE  # completo: caixas do item


def test_shadow_detail_follows_the_platform_flag():
    """O editor aceita o mesmo par de flags do jogo (--full-shadows / --compat-shadows)."""
    compat = EditorShadows(compat=True)
    full = EditorShadows(compat=False)
    try:
        assert compat.renderer.detail == DETAIL_CUBES
        assert full.renderer.detail == DETAIL_FULL
    finally:
        compat.delete()
        full.delete()
