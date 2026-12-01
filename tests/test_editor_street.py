"""Estrada (B), portal (Shift+B) e as três vistas (P) para montar mapas de RPG."""

import glfw
import pytest

from src.camera import IsometricCamera
from src.editor.map_editor import MapEditor
from src.editor.map_project import MapProject
from src.editor.voxel_object import VoxelMaterial, VoxelObject
from src.math import vec3


def _editor() -> MapEditor:
    project = MapProject(VoxelObject((14, 6, 14), "mapa", "map"))
    stone = project.base.add_material(VoxelMaterial((150, 150, 150), "stone", 0))
    for x in range(14):
        for z in range(14):
            project.base.set(x, 0, z, stone)
    camera = IsometricCamera(target=vec3(7, 2, 7), ortho_size=10)
    editor = MapEditor(camera=camera, create_gl=False)
    editor.load_project(project)
    editor.select_texture(editor.atlas.tile_names.index("cobblestone"))
    return editor


def _painted(editor, texture: str, minimum_y: int = 0) -> list[tuple[int, int, int]]:
    cells = []
    for x in range(14):
        for y in range(6):
            for z in range(14):
                index = editor.map.get(x, y, z)
                if index >= 0 and editor.map.materials[index].texture == texture and y >= minimum_y:
                    cells.append((x, y, z))
    return cells


def test_p_cycles_isometric_top_and_perspective():
    editor = _editor()
    assert editor.view_mode == "isometrica"
    assert editor.cycle_view() == "topo"
    assert editor.camera.perspective is False and editor.camera.pitch_degrees == pytest.approx(89.0)
    assert editor.cycle_view() == "perspectiva"
    assert editor.camera.perspective is True
    assert editor.cycle_view() == "isometrica"
    assert editor.camera.perspective is False


def test_road_follows_the_bezier_and_paints_the_ground():
    editor = _editor()
    assert editor.build_road((2, 0, 11), (6, 0, 4), (12, 0, 11), width=2)
    painted = _painted(editor, "cobblestone")
    assert painted, "a estrada pinta o chão"
    assert all(cell[1] == 0 for cell in painted), "a estrada fica no nível do início"
    assert (2, 0, 11) in painted and (12, 0, 11) in painted
    # o controle puxa a curva para o meio (a reta ficaria em z=11)
    middle = [cell for cell in painted if 6 <= cell[0] <= 8]
    assert middle and min(cell[2] for cell in middle) <= 8


def test_road_width_and_undo():
    editor = _editor()
    editor.build_road((2, 0, 7), (7, 0, 7), (12, 0, 7), width=1)
    narrow = len(_painted(editor, "cobblestone"))
    editor.undo()
    editor.build_road((2, 0, 7), (7, 0, 7), (12, 0, 7), width=3)
    wide = len(_painted(editor, "cobblestone"))
    assert wide > narrow


def test_arch_spans_perpendicular_to_the_street():
    editor = _editor()
    editor.road_direction = (1, 0)          # estrada no eixo x → portal atravessa z
    cells = editor.arch_cells((7, 0, 7), (1, 0), 5)
    assert cells and all(cell[0] == 7 for cell in cells)
    assert {cell[2] for cell in cells} == {5, 6, 7, 8, 9}
    assert max(cell[1] for cell in cells) == 2 + 2   # perna + raio
    assert (7, 2 + 2, 7) in cells                    # o vértice do arco, no centro

    cells = editor.arch_cells((7, 0, 7), (0, 1), 5)  # estrada no eixo z → portal atravessa x
    assert cells and all(cell[2] == 7 for cell in cells)
    assert {cell[0] for cell in cells} == {5, 6, 7, 8, 9}


def test_b_starts_the_road_shift_b_the_arch_and_escape_cancels():
    editor = _editor()
    editor.cursor = (4, 0, 4)
    assert editor.handle_key(glfw.KEY_B, glfw.PRESS, 0) is True
    assert editor.curve_mode == "estrada"
    editor.cursor = (6, 0, 4)
    editor._curve_click()                            # P0
    editor.cursor = (8, 0, 4)
    editor._curve_click()                            # P1 (controle)
    editor.cursor = (8, 0, 6)
    editor._curve_click()                            # P2: fecha a estrada
    assert editor.curve_mode is None, "três cliques fecham a estrada"
    assert _painted(editor, "cobblestone")

    editor.cursor = (8, 0, 8)
    assert editor.handle_key(glfw.KEY_B, glfw.PRESS, glfw.MOD_SHIFT) is True
    assert editor.curve_mode == "arco"
    assert editor.handle_key(glfw.KEY_ESCAPE, glfw.PRESS, 0) is True
    assert editor.curve_mode is None


def test_arch_builds_only_in_empty_cells():
    editor = _editor()
    assert editor.build_road((2, 0, 7), (7, 0, 7), (12, 0, 7), width=1)
    editor.road_direction = (1, 0)
    assert editor._build_arch((7, 0, 7))
    arch = _painted(editor, "cobblestone", minimum_y=1)
    assert arch, "as pernas e o arco ficam acima do chão"
    assert all(cell[1] >= 1 for cell in arch)
