"""Espaço das luzes pontuais: as posições seguem o modelo quando o tabuleiro gira."""

from pathlib import Path

import pytest

from src.editor.lighting import PointLight, apply_lights, collect_lights
from src.editor.map_project import MapProject
from src.editor.voxel_object import VoxelMaterial, VoxelObject
from src.math import mat4_translate, vec3

ROOT = Path(__file__).resolve().parents[1]


class _Shader:
    """Shader de mentira: guarda o valor de cada uniform enviado."""

    def __init__(self) -> None:
        self.values: dict[str, object] = {}

    def set_int(self, name: str, value: int) -> None:
        self.values[name] = int(value)

    def set_float(self, name: str, value: float) -> None:
        self.values[name] = float(value)

    def set_vec3(self, name: str, x: float, y: float, z: float) -> None:
        self.values[name] = (float(x), float(y), float(z))


def test_apply_lights_transforms_positions_by_the_model():
    """A posição da lâmpada vai para o espaço dos vértices (tabuleiro girado)."""
    light = PointLight((1.0, 2.0, 3.0), (1.0, 0.5, 0.25), 5.0, 0.5)
    shader = _Shader()
    apply_lights(shader, [light], mat4_translate(10.0, 0.0, -2.0))
    assert shader.values["u_PointLightPosition[0]"] == pytest.approx((11.0, 2.0, 1.0))
    assert shader.values["u_PointLightColor[0]"] == pytest.approx((0.5, 0.25, 0.125))
    assert shader.values["u_PointLightRadius[0]"] == pytest.approx(5.0)
    assert shader.values["u_PointLightCount"] == 1


def test_apply_lights_without_model_keeps_local_positions():
    light = PointLight((1.0, 2.0, 3.0), (1.0, 0.5, 0.25), 5.0, 0.5)
    shader = _Shader()
    apply_lights(shader, [light])
    assert shader.values["u_PointLightPosition[0]"] == pytest.approx((1.0, 2.0, 3.0))


def test_apply_lights_sends_the_rotation_to_the_vertex_space():
    """Uma rotação de 90° em torno de Y leva (x, z) em (-z, x); a luz tem de acompanhar."""
    import numpy as np
    from src.math import mat4_rotate_y

    light = PointLight((3.0, 1.0, 0.0), (1.0, 1.0, 1.0), 8.0, 1.0)
    shader = _Shader()
    apply_lights(shader, [light], mat4_rotate_y(np.radians(90.0)))
    x, y, z = shader.values["u_PointLightPosition[0]"]
    assert (x, y, z) == pytest.approx((0.0, 1.0, -3.0), abs=1e-5)


def test_world_passes_the_board_model_to_the_structure_lights():
    """Regressão: no mundo, a luz da construção era enviada sem o `model` da rotação."""
    source = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
    assert 'apply_lights(shader, structure_light_cache["lights"], model)' in source


def test_editor_and_static_map_pass_the_model():
    for name in ("map_editor.py", "map_world.py"):
        source = (ROOT / "src" / "editor" / name).read_text(encoding="utf-8")
        assert "apply_lights(shader, self._lights_cache, model)" in source, name


def test_collect_lights_returns_local_project_positions():
    base = VoxelObject((4, 2, 4), "mapa", "map")
    glow = base.add_material(VoxelMaterial((255, 200, 90), "yellow_concrete", 15))
    base.set(2, 0, 3, glow)
    lights = collect_lights(MapProject(base))
    assert len(lights) == 1
    assert lights[0].position == pytest.approx((2.5, 0.5, 3.5))
