"""Sombras do sol no editor, com o mesmo pipeline do jogo.

O shader do mundo lança raios do sol contra uma janela fixa de blocos
(``WINDOW`` = 48x32x48, a mesma do ``SunShadowRenderer`` do jogo). Aqui essa
janela é montada a partir do ``MapProject`` — base + objetos colocados — e
centrada no volume; as formas parciais entram como célula cheia (a sombra delas
é de cubo). Assim o editor mostra a mesma sombra que o mundo fará depois.
"""

from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import Tuple

import numpy as np

from src.editor.map_project import MapProject
from src.rendering.sun_shadows import DETAIL_CUBES, DETAIL_FULL, WINDOW, SunShadowRenderer
from src.world.block import BlockType
from src.world.shadow_shapes import TABLE

SUN_DIRECTION = (0.5, 1.0, 0.7)   # o u_LightDir do editor


def window_origin(size: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """O canto mínimo da janela de sombra que contém (e centraliza) o volume."""
    return tuple((int(size[axis]) - WINDOW[axis]) // 2 for axis in range(3))  # type: ignore[return-value]


def project_solid(project: MapProject) -> np.ndarray:
    """Máscara ``[x, y, z]`` do que ocupa célula no projeto (base + objetos)."""
    solid = np.zeros(project.size, dtype=bool)
    solid |= np.asarray(project.base.blocks) != -1
    for placed in project.objects:
        rendered = placed.rendered_object()
        x0, y0, z0 = (int(v) for v in placed.position)
        sx, sy, sz = rendered.size
        cells = np.asarray(rendered.blocks) != -1
        # recorta o objeto ao volume do projeto
        lo = [max(0, -x0), max(0, -y0), max(0, -z0)]
        hi = [min(sx, project.size[0] - x0), min(sy, project.size[1] - y0), min(sz, project.size[2] - z0)]
        if any(hi[axis] <= lo[axis] for axis in range(3)):
            continue
        solid[x0 + lo[0]:x0 + hi[0], y0 + lo[1]:y0 + hi[1], z0 + lo[2]:z0 + hi[2]] |= \
            cells[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    return solid


def project_shapes(project: MapProject) -> np.ndarray:
    """O número da forma de sombra de cada célula com item (0 nas células de cubo cheio).

    As formas vêm da mesma tabela do jogo (``SHADOW_BOXES``): a laje, a planta e a
    lanterna deixam de projetar a sombra de um cubo inteiro.
    """
    shapes = np.zeros(project.size, dtype=np.uint16)
    for x, y, z in np.argwhere(np.asarray(project.base.blocks) != -1):
        material = project.base.materials[project.base.get(int(x), int(y), int(z))]
        if material.item:
            shapes[x, y, z] = TABLE.id_for(material.item)
    for placed in project.objects:
        rendered = placed.rendered_object()
        x0, y0, z0 = (int(v) for v in placed.position)
        for x, y, z in np.argwhere(np.asarray(rendered.blocks) != -1):
            material = rendered.materials[rendered.get(int(x), int(y), int(z))]
            if not material.item:
                continue
            px, py, pz = x0 + int(x), y0 + int(y), z0 + int(z)
            if 0 <= px < project.size[0] and 0 <= py < project.size[1] and 0 <= pz < project.size[2]:
                shapes[px, py, pz] = TABLE.id_for(material.item)
    return shapes


def window_cells(project: MapProject):
    """A janela no formato do ``prepare_window`` do jogo, com a origem no espaço do projeto."""
    origin = window_origin(project.size)
    solid = np.zeros(WINDOW, dtype=bool)
    # o pedaço do projeto que cai dentro da janela: célula do projeto p -> janela p - origem
    lo = tuple(max(0, origin[axis]) for axis in range(3))
    hi = tuple(min(project.size[axis], origin[axis] + WINDOW[axis]) for axis in range(3))
    if all(hi[axis] > lo[axis] for axis in range(3)):
        mask = project_solid(project)
        start = tuple(lo[axis] - origin[axis] for axis in range(3))
        solid[start[0]:start[0] + hi[0] - lo[0],
              start[1]:start[1] + hi[1] - lo[1],
              start[2]:start[2] + hi[2] - lo[2]] = \
            mask[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    shapes = np.zeros(WINDOW, dtype=np.uint16)
    project_shape = project_shapes(project)
    if all(hi[axis] > lo[axis] for axis in range(3)):
        start = tuple(lo[axis] - origin[axis] for axis in range(3))
        shapes[start[0]:start[0] + hi[0] - lo[0],
               start[1]:start[1] + hi[1] - lo[1],
               start[2]:start[2] + hi[2] - lo[2]] = \
            project_shape[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    blocks = np.where(solid, int(BlockType.STONE), int(BlockType.AIR)).astype(np.uint8)
    return SimpleNamespace(solid=solid, blocks=blocks, shapes=shapes), origin


class EditorShadows:
    """Mantém a janela de sombra do projeto e aplica os uniforms no shader."""

    def __init__(self, compat: bool | None = None) -> None:
        self.renderer = SunShadowRenderer(sun_direction=SUN_DIRECTION)
        # macOS/Metal: a variante sem as formas; --full-shadows força o caminho
        # completo (o jogo tem a mesma flag) e --compat-shadows força o leve
        self.renderer.compat = (sys.platform == "darwin") if compat is None else bool(compat)
        # sem as formas no compat (macOS); fora dele o caminho completo usa as caixas dos itens
        self.renderer.set_detail(DETAIL_CUBES if self.renderer.compat else DETAIL_FULL)
        self._configured = False
        self._uploaded = None
        self._origin = (0, 0, 0)

    @property
    def active(self) -> bool:
        return self._uploaded is not None

    def configure(self, shader) -> None:
        """Compila/usa a variante certa do shader uma vez (compat no macOS)."""
        if self._configured:
            return
        self.renderer.set_detail(self.renderer.detail, shader)
        self._configured = True

    def update(self, project: MapProject, shader=None) -> None:
        if shader is not None:
            self.configure(shader)
        cells, origin = window_cells(project)
        tracker = SimpleNamespace(mask=SimpleNamespace(window=cells, origin=origin))
        self.renderer.update(tracker)
        self._uploaded = cells
        self._origin = origin

    def apply(self, shader, model) -> None:
        if self._uploaded is None:
            return
        self.renderer.apply(shader, model)

    @staticmethod
    def disable(shader) -> None:
        SunShadowRenderer.disable(shader)

    def delete(self) -> None:
        self.renderer.delete()
