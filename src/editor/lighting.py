"""Luzes pontuais pequenas para lâmpadas, lanternas e tochas do editor.

O material carrega ``light`` (0 a 15). Cada voxel emissivo vira uma luz
pontual local; o shader do mundo soma essas luzes à iluminação global. O
limite é pequeno de propósito: são luzes de detalhe, não um sistema de
iluminação global.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence

import numpy as np

from src.editor.map_project import MapProject
from src.editor.voxel_object import EMPTY, VoxelMaterial, VoxelObject
from src.world.light_blocks import light_for_block

MAX_POINT_LIGHTS = 8


@dataclass(frozen=True)
class PointLight:
    position: tuple[float, float, float]
    color: tuple[float, float, float]
    radius: float
    intensity: float

    @property
    def shader_color(self) -> tuple[float, float, float]:
        return tuple(component * self.intensity for component in self.color)  # type: ignore[return-value]


def _emissive_clusters(obj: VoxelObject) -> List[List[tuple[int, int, int]]]:
    """Grupos de voxels luminosos que se tocam (até na diagonal).

    Cada grupo vira **uma** luz: um lampião tem cinco voxels de chama separados
    por uma célula, e sem agrupar ele sozinho gastava cinco das oito luzes do
    shader. O grupo mais forte vem primeiro, para sobreviver ao limite.
    """
    emissive: dict[tuple[int, int, int], VoxelMaterial] = {}
    for x, y, z in np.argwhere(obj.blocks != EMPTY):
        cell = (int(x), int(y), int(z))
        material = obj.materials[obj.get(*cell)]
        if material.light > 0:
            emissive[cell] = material
    clusters: List[List[tuple[int, int, int]]] = []
    seen: set[tuple[int, int, int]] = set()
    for start in sorted(emissive):
        if start in seen:
            continue
        seen.add(start)
        stack = [start]
        group: List[tuple[int, int, int]] = []
        while stack:
            cell = stack.pop()
            group.append(cell)
            x, y, z = cell
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        if not (dx or dy or dz):
                            continue
                        neighbour = (x + dx, y + dy, z + dz)
                        if neighbour in emissive and neighbour not in seen:
                            seen.add(neighbour)
                            stack.append(neighbour)
        clusters.append(group)
    clusters.sort(key=lambda group: (-max(emissive[cell].light for cell in group), group[0]))
    return clusters


def _collect(obj: VoxelObject, offset: tuple[int, int, int] = (0, 0, 0),
             limit: int = MAX_POINT_LIGHTS) -> List[PointLight]:
    """Uma luz por grupo de voxels luminosos: o centro do grupo, o nível mais alto e a cor média."""
    lights: List[PointLight] = []
    for group in _emissive_clusters(obj):
        if len(lights) >= limit:
            break
        materials = [obj.materials[obj.get(*cell)] for cell in group]
        level = max(material.light for material in materials)
        count = len(materials)
        # a cor da LUZ é a do bloco luminoso (a mesma do mundo), não a cor da
        # superfície: a lanterna pode estar branca/pintada e ainda emite luz quente
        source = light_for_block(next(
            (material.item or material.texture for material in materials
             if material.light == level), materials[0].item or materials[0].texture))
        if source is not None:
            colour = tuple(source[1])
        else:
            colour = tuple(  # type: ignore[arg-type]
                sum(material.color[channel] for material in materials) / (255.0 * count)
                for channel in range(3)
            )
        centre = tuple(  # type: ignore[arg-type]
            offset[axis] + sum(cell[axis] for cell in group) / count + 0.5
            for axis in range(3)
        )
        lights.append(PointLight(centre, colour, 5.0 + level * 0.55, level / 15.0))
    return lights


def collect_lights(project: MapProject, limit: int = MAX_POINT_LIGHTS) -> List[PointLight]:
    """Luzes locais do volume base e dos objetos colocados no mapa."""
    lights = _collect(project.base, limit=limit)
    for placed in project.objects:
        if len(lights) >= limit:
            break
        rendered = placed.rendered_object()
        remaining = limit - len(lights)
        lights.extend(_collect(rendered, placed.position, remaining))
    return lights[:limit]


def apply_lights(shader, lights: Sequence[PointLight], model=None) -> None:
    """Envia até ``MAX_POINT_LIGHTS`` luzes para o shader do mundo.

    As posições são locais; ``model`` as leva ao mesmo espaço dos vértices
    (o tabuleiro do editor pode estar girado).
    """
    count = min(len(lights), MAX_POINT_LIGHTS)
    shader.set_int("u_PointLightCount", count)
    for index in range(count):
        light = lights[index]
        position = light.position
        if model is not None:
            transformed = np.asarray(model, dtype=np.float64) @ np.array([*position, 1.0], dtype=np.float64)
            position = tuple(float(v) for v in transformed[:3])
        shader.set_vec3(f"u_PointLightPosition[{index}]", *position)
        shader.set_vec3(f"u_PointLightColor[{index}]", *light.shader_color)
        shader.set_float(f"u_PointLightRadius[{index}]", light.radius)


# Luz aproximada para schematics que não guardam materiais do editor.
def _spread(lights: List[PointLight], limit: int) -> List[PointLight]:
    """Escolhe luzes ao longo de toda a estrutura, em vez das primeiras oito."""
    if len(lights) <= limit:
        return lights
    if limit <= 1:
        return lights[:1]
    return [lights[round(index * (len(lights) - 1) / (limit - 1))] for index in range(limit)]


def collect_structure_lights(structures: Sequence, limit: int = MAX_POINT_LIGHTS,
                             near: Sequence[float] | None = None) -> List[PointLight]:
    """Luzes de construções colocadas no mundo.

    ``near`` (jogador/câmera) escolhe as luzes mais próximas; sem ele, as
    luzes são espalhadas pela estrutura."""

    lights: List[PointLight] = []
    gather_limit = 512
    for placed in structures:
        if len(lights) >= gather_limit:
            break
        schematic = getattr(placed, "schematic", None)
        origin = getattr(placed, "origin", (0, 0, 0))
        if schematic is None:
            continue
        stored = getattr(schematic, "lights", None)
        tints = getattr(schematic, "tints", None)
        grid = schematic.grid
        for y, z, x in np.argwhere(grid != "minecraft:air"):
            light = int(stored[y, z, x]) if stored is not None else 0
            found = light_for_block(grid[y, z, x])
            if light <= 0:
                if found is None:
                    continue
                light, color = found
            elif found is not None:
                # bloco luminoso conhecido: a luz é a do bloco (quente), como no editor;
                # a cor do material é da superfície e não da emissão
                color = tuple(found[1])
            elif tints is not None:
                color = tuple(float(v) for v in tints[y, z, x][:3])
            else:
                color = (1.0, 0.78, 0.38)
            lights.append(PointLight(
                (origin[0] + int(x) + 0.5, origin[1] + int(y) + 0.5, origin[2] + int(z) + 0.5),
                color, 5.0 + light * 0.55, light / 15.0,
            ))
            if len(lights) >= gather_limit:
                break
    if near is not None:
        origin = tuple(float(v) for v in near[:3])
        lights.sort(key=lambda light: sum((light.position[i] - origin[i]) ** 2 for i in range(3)))
        return lights[:limit]
    return _spread(lights, limit)
