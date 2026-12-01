"""Modo tutorial, curvas, projeções, partículas, sombras e a cena de demonstração."""

from pathlib import Path

import glfw
import numpy as np
import pytest

from src.camera import IsometricCamera
from src.editor.map_editor import MapEditor
from src.editor.map_project import MapProject
from src.editor.particles import MAX_PARTICLES, ParticleSystem
from src.editor.shadows import project_solid, window_cells, window_origin
from src.editor.tutorial import STEPS, EDITOR_STEPS, UI_STEPS, Tutorial, TutorialStep, build_demo_project, render_card
from src.editor.voxel_object import VoxelMaterial, VoxelObject
from src.math import vec3

CRITERIA = (
    "Criatividade", "Primitivas gráficas", "Cores", "Translação", "Escala", "Rotação",
    "Projeções", "Curvas", "Superfícies", "Iluminação", "Sombra", "Brilho",
    "Sistema de Partículas", "Conteúdo extra",
)


def test_tutorial_covers_every_criterion():
    """A tabela de quesitos continua sendo a espinha do tutorial (sem pesos)."""
    topics = [step.topic for step in EDITOR_STEPS]
    assert tuple(topics) == CRITERIA
    for step in EDITOR_STEPS[:-1]:
        assert step.lecture and step.lecture != "—", step.key   # cada card aponta a aula


def test_tutorial_cards_reference_the_lectures():
    lectures = {step.topic: step.lecture for step in STEPS}
    assert lectures["Primitivas gráficas"] == "03–05"
    assert lectures["Cores"] == "06–07"
    assert lectures["Translação"] == "09"
    assert lectures["Escala"] == "10"
    assert lectures["Rotação"] == "11–12"
    assert "18" in lectures["Projeções"]
    assert lectures["Curvas"] == "21"
    assert lectures["Superfícies"] == "22"
    assert lectures["Iluminação"] == "26"
    assert lectures["Sombra"] == "26"
    assert lectures["Brilho"] == "26"
    assert lectures["Sistema de Partículas"] == "25"


def test_tutorial_auto_advance_moves_and_stops_at_the_end():
    editor = _editor()
    editor.load_project(build_demo_project(), "demo")
    tutorial = Tutorial(start=0, auto_advance=0.5)
    tutorial.update(0.6, editor, editor.camera)
    assert tutorial.index == 1
    tutorial.update(0.6, editor, editor.camera)
    assert tutorial.index == 2
    # no último passo o auto-avanço para (o cartão fica na tela)
    tutorial.last()
    tutorial.update(0.6, editor, editor.camera)
    assert tutorial.index == len(STEPS) - 1
    assert tutorial.auto_advance == 0.0


def test_tutorial_has_no_grading_weights():
    from dataclasses import fields

    names = {field.name for field in fields(TutorialStep)}
    assert "weight" not in names and "criterion" not in names


def _editor() -> MapEditor:
    return MapEditor(camera=IsometricCamera(target=vec3(8, 5, 8), ortho_size=12), create_gl=False)


def test_every_step_has_content():
    for step in STEPS:
        assert step.title and step.summary, step.key
        assert step.bullets and step.ours, step.key
        for line in step.bullets + step.ours:
            assert isinstance(line, str) and line.strip()


def test_tutorial_navigation_and_keys():
    tutorial = Tutorial(start=0)
    assert tutorial.step.key == STEPS[0].key
    tutorial.next()
    assert tutorial.index == 1
    tutorial.next()
    tutorial.prev()
    assert tutorial.index == 1
    tutorial.first()
    assert tutorial.index == 0
    tutorial.last()
    assert tutorial.index == len(STEPS) - 1
    tutorial.next()
    assert tutorial.index == len(STEPS) - 1     # não passa do fim

    assert tutorial.key(glfw.KEY_LEFT, glfw.PRESS) is True
    assert tutorial.index == len(STEPS) - 2
    assert tutorial.key(glfw.KEY_RIGHT, glfw.PRESS) is True
    assert tutorial.key(glfw.KEY_HOME, glfw.PRESS) is True
    assert tutorial.index == 0
    assert tutorial.key(glfw.KEY_ESCAPE, glfw.PRESS) is True
    assert tutorial.active is False
    assert tutorial.key(glfw.KEY_RIGHT, glfw.PRESS) is False   # fechado não consome tecla


def test_card_is_rendered_with_the_title_and_the_criterion():
    image = render_card(STEPS[0], 0, len(STEPS))
    assert image.mode == "RGBA" and image.width > 400 and image.height > 200
    filled = np.asarray(image)[:, :, 3] > 0
    assert filled.mean() > 0.7          # o cartão cobre a maior parte da imagem


def test_every_step_applies_without_gl_and_keeps_the_editor_sane():
    editor = _editor()
    editor.load_project(build_demo_project(), "demo")
    camera = editor.camera
    for index, step in enumerate(STEPS):
        tutorial = Tutorial(start=index)
        tutorial.apply(editor, camera)
        assert editor.tool in ("build", "paint", "erase", "select", "stamp"), step.key
        assert 0.0 <= camera.board_rotation < 360.0 or step.key == "intro"
    # o passo das curvas deixa a estrada e o portal na cena
    road = editor.map.get(3, 0, 17)
    assert road >= 0 and editor.map.materials[road].texture == "cobblestone"
    assert editor.map.get(18, 4, 17) >= 0, "o vértice do portal fica acima do fim da estrada"


def test_demo_scene_has_one_luminous_block_and_one_lantern():
    """A cena do tutorial tem exatamente duas fontes: um bloco luminoso e uma lanterna."""
    project = build_demo_project()
    emissive = []
    for x in range(project.size[0]):
        for y in range(project.size[1]):
            for z in range(project.size[2]):
                index = project.base.get(x, y, z)
                if index >= 0 and project.base.materials[index].light > 0:
                    material = project.base.materials[index]
                    emissive.append((material.texture, material.light))
    assert sorted(emissive) == [("glowstone", 15), ("lantern_sprite", 12)]
    assert all(material.light == 0 for placed in project.objects
               for material in placed.rendered_object().materials)


def test_projection_step_is_interactive():
    """No passo das projeções, a tecla P do editor alterna na hora (o tutorial não a consome)."""
    editor = _editor()
    editor.load_project(build_demo_project(), "demo")
    tutorial = Tutorial(start=[step.key for step in STEPS].index("projecoes"))
    tutorial.apply(editor, editor.camera)
    assert editor.camera.perspective is False
    assert editor.handle_key(glfw.KEY_P, glfw.PRESS, 0) is True
    assert editor.camera.perspective is True


def test_demo_scene_has_the_pieces_the_tutorial_talks_about():
    project = build_demo_project()
    assert project.size == (22, 9, 20)
    assert project.voxel_count > 100
    assert project.objects, "o tutorial mostra um objeto carimbado"
    cells = {(x, y, z) for x in range(22) for y in range(9) for z in range(20) if project.occupied(x, y, z)}
    assert (17, 5, 13) in cells        # torre da sombra
    assert (5, 1, 13) in cells         # lâmpada


def test_load_project_switches_aliases_and_fits_the_camera():
    editor = _editor()
    project = build_demo_project()
    editor.load_project(project)
    assert editor.map is project.base and editor.objects is project.objects
    assert editor.grid_size == (22, 9, 20)
    assert editor.camera.ortho_size >= 20.0


def test_arch_is_a_bezier_curve():
    editor = _editor()
    editor.cursor = (8, 0, 8)
    editor.brush_size = 2          # raio 4
    assert editor.stamp_curve()
    cells = [(x, y, z) for x in range(16) for y in range(16) for z in range(16) if editor.map.get(x, y, z) >= 0]
    assert cells
    assert {cell[2] for cell in cells} == {8}, "o arco é desenhado num plano"
    top = max(cells, key=lambda cell: cell[1])
    assert top[1] == 4 and abs(top[0] - 8) <= 1, "o topo do arco fica no meio e na altura do raio"
    assert min(cell[0] for cell in cells) == 4 and max(cell[0] for cell in cells) == 12
    # repetir não duplica nem estoura
    assert editor.stamp_curve() is False


def test_p_key_cycles_the_three_views():
    editor = _editor()
    assert editor.view_mode == "isometrica"
    assert editor.handle_key(glfw.KEY_P, glfw.PRESS, 0) is True
    assert editor.view_mode == "topo" and editor.camera.perspective is False
    editor.handle_key(glfw.KEY_P, glfw.PRESS, 0)
    assert editor.view_mode == "perspectiva" and editor.camera.perspective is True
    editor.handle_key(glfw.KEY_P, glfw.PRESS, 0)
    assert editor.view_mode == "isometrica" and editor.camera.perspective is False


def test_particles_live_shrink_and_build_geometry():
    system = ParticleSystem()
    system.ember((1.0, 2.0, 3.0), (1.0, 0.7, 0.3), 4)
    system.dust((0.0, 0.0, 0.0), (0.5, 0.5, 0.5), 8)
    assert system.count == 12
    system.update(0.05)
    vertices, indices = system.build((0.0, 0.0, 0.125, 0.1))
    assert len(vertices) == system.count * 24 and len(indices) == system.count * 36
    assert vertices[:, 8:11].max() > 1.0          # a brasa emite (canal > 1)
    assert vertices[:, 8:11].min() >= 0.0
    for _ in range(40):
        system.update(0.05)
    assert system.count == 0

    for _ in range(300):
        system.ember((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), 1)
    assert system.count <= MAX_PARTICLES


def test_shadow_window_wraps_the_project():
    project = MapProject(VoxelObject((8, 4, 8), "mapa", "map"))
    stone = project.base.add_material(VoxelMaterial((150, 150, 150), "stone", 0))
    for x in range(8):
        for z in range(8):
            project.base.set(x, 0, z, stone)
    project.base.set(3, 1, 3, stone)
    origin = window_origin(project.size)
    assert origin == (-20, -14, -20)
    cells, returned = window_cells(project)
    assert returned == origin
    assert cells.solid.shape == (48, 32, 48)
    assert int(cells.solid.sum()) == 65
    assert cells.solid[3 - origin[0], 1 - origin[1], 3 - origin[2]]
    assert project_solid(project)[3, 1, 3]
    assert cells.blocks.max() > 0


def test_hud_has_the_tutorial_button():
    from src.editor.editor_hud import ACTIONS

    assert ("tutorial", "Tutorial") in ACTIONS
    source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")
    assert "--tutorial" in source
