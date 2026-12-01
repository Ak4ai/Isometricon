"""Malha de um objeto voxel, com cor e textura por voxel.

O layout de vértice é o mesmo do ``TexturedMesh``: posição3, normal3, UV2,
cor3 (11 floats). Cada face recebe a UV do tile do material e a cor do material;
a textura é modulada pela cor no fragment shader.

Materiais com ``item`` (laje, degrau, cerca, tocha, planta...) usam as formas de
``src/world/block_shapes.py`` — as mesmas caixas e planos que o mundo desenha nas
construções —, com a textura do atlas do editor.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.editor.material_atlas import MaterialAtlas
from src.editor.voxel_object import EMPTY, VoxelMaterial, VoxelObject
from src.world.block_shapes import FACES as _SHAPE_FACES, Quad, box_face_quad, quad_vertices, shape_for

# Mesma convenção do ChunkMesher: CCW visto de fora, em [0, 1]^3.
_NORMALS = (
    (1, 0, 0), (-1, 0, 0), (0, 1, 0),
    (0, -1, 0), (0, 0, 1), (0, 0, -1),
)
_CORNERS = np.array([
    [(1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)],  # +X
    [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)],  # -X
    [(0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)],  # +Y
    [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],  # -Y
    [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],  # +Z
    [(1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)],  # -Z
], dtype=np.float32)
_UVS = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], dtype=np.float32)
_TOP_UVS = np.array([(0, 1), (1, 1), (1, 0), (0, 0)], dtype=np.float32)
_QUAD_INDICES = np.array([0, 1, 2, 2, 3, 0], dtype=np.uint32)
# Um plano da forma (``quad_vertices``) sai com os dois lados: 8 vértices, dois quads.
_PLANE_INDICES = np.array([0, 1, 2, 2, 3, 0, 4, 5, 6, 6, 7, 4], dtype=np.uint32)
# Deslocamento do vizinho de cada face da forma, na ordem de ``block_shapes.FACES``.
_SHAPE_NEIGHBOURS = tuple(entry[0] for entry in _SHAPE_FACES)


@dataclass
class ObjectMeshData:
    vertices: np.ndarray
    indices: np.ndarray
    face_count: int

    @property
    def vertex_count(self) -> int:
        return len(self.vertices)

    @property
    def index_count(self) -> int:
        return len(self.indices)


def _tint(material: VoxelMaterial) -> np.ndarray:
    return (np.asarray(material.color, dtype=np.float32) / 255.0
            * (1.0 + 0.9 * material.light / 15.0))


def _cube_uv(face: int, rect: tuple[float, float, float, float]) -> np.ndarray:
    u0, v0, u1, v1 = rect
    du, dv = u1 - u0, v1 - v0
    base = _TOP_UVS if face == 2 else _UVS
    return np.stack((u0 + base[:, 0] * du, v0 + base[:, 1] * dv), axis=-1)


def _empty() -> ObjectMeshData:
    return ObjectMeshData(np.empty((0, 11), np.float32), np.empty(0, np.uint32), 0)


def build_mesh_data(obj: VoxelObject, atlas: MaterialAtlas) -> ObjectMeshData:
    """Constrói a malha do objeto (sem contexto OpenGL): cubos ou as formas dos itens."""
    if obj.voxel_count == 0:
        return _empty()
    if any(material.item for material in obj.materials):
        return _build_with_items(obj, atlas)
    return _build_cubes(obj, atlas)


def _build_cubes(obj: VoxelObject, atlas: MaterialAtlas) -> ObjectMeshData:
    """Caminho rápido: só cubos, uma face por vizinho vazio (como sempre foi)."""
    blocks = np.asarray(obj.blocks, dtype=np.int32)
    padded = np.full(tuple(size + 2 for size in obj.size), EMPTY, dtype=np.int32)
    padded[1:-1, 1:-1, 1:-1] = blocks
    occupied = blocks != EMPTY

    visible = [
        occupied & (padded[2:, 1:-1, 1:-1] == EMPTY),   # +X
        occupied & (padded[:-2, 1:-1, 1:-1] == EMPTY),  # -X
        occupied & (padded[1:-1, 2:, 1:-1] == EMPTY),   # +Y
        occupied & (padded[1:-1, :-2, 1:-1] == EMPTY),  # -Y
        occupied & (padded[1:-1, 1:-1, 2:] == EMPTY),   # +Z
        occupied & (padded[1:-1, 1:-1, :-2] == EMPTY),  # -Z
    ]
    total_faces = sum(int(mask.sum()) for mask in visible)
    if total_faces == 0:
        return _empty()

    vertices = np.empty((total_faces * 4, 11), dtype=np.float32)
    indices = np.empty(total_faces * 6, dtype=np.uint32)
    base_index = np.arange(total_faces, dtype=np.uint32) * 4
    quad_offsets = np.tile(_QUAD_INDICES, total_faces).reshape(total_faces, 6)
    indices[:] = (quad_offsets + base_index[:, None]).ravel()

    # Tabelas por material, consultadas por face.
    uv_table = np.zeros((len(obj.materials), 6, 4, 2), dtype=np.float32)
    colour_table = np.ones((len(obj.materials), 3), dtype=np.float32)
    for material_index, material in enumerate(obj.materials):
        u0, v0, u1, v1 = atlas.uv_for(material.texture)
        du, dv = u1 - u0, v1 - v0
        for face in range(6):
            base = _TOP_UVS if face == 2 else _UVS
            uv_table[material_index, face, :, 0] = u0 + base[:, 0] * du
            uv_table[material_index, face, :, 1] = v0 + base[:, 1] * dv
        colour_table[material_index] = _tint(material)

    current = 0
    for face in range(6):
        mask = visible[face]
        count = int(mask.sum())
        if not count:
            continue
        xs, ys, zs = np.where(mask)
        materials = blocks[xs, ys, zs]
        start = current * 4
        current += count
        rows = vertices[start:start + count * 4].reshape(count, 4, 11)
        offsets = np.stack((xs, ys, zs), axis=-1)[:, None, :]
        rows[:, :, 0:3] = _CORNERS[face] + offsets
        rows[:, :, 3:6] = _NORMALS[face]
        rows[:, :, 6:8] = uv_table[materials, face]
        rows[:, :, 8:11] = colour_table[materials][:, None, :]

    return ObjectMeshData(vertices, indices, total_faces)


def _build_with_items(obj: VoxelObject, atlas: MaterialAtlas) -> ObjectMeshData:
    """Caminho geral: cubos e as formas dos itens, na mesma malha.

    Um cubo só esconde a face contra outro cubo cheio — atrás de uma laje a
    metade de cima da face continua aparecendo. As formas usam as caixas do
    mundo (``covers_face``) para descartar o que encosta no vizinho.
    """
    blocks = np.asarray(obj.blocks, dtype=np.int32)
    occupied = blocks != EMPTY
    padded = np.full(tuple(size + 2 for size in obj.size), EMPTY, dtype=np.int32)
    padded[1:-1, 1:-1, 1:-1] = blocks
    is_cube = np.array([not material.item or shape_for(material.item) is None
                        for material in obj.materials], dtype=bool)
    full = np.zeros(padded.shape, dtype=bool)
    full[1:-1, 1:-1, 1:-1] = occupied & is_cube[blocks]

    vertex_arrays: list[np.ndarray] = []
    index_arrays: list[np.ndarray] = []
    offset = 0
    quad_count = 0

    for x, y, z in np.argwhere(occupied):
        x, y, z = int(x), int(y), int(z)
        material = obj.materials[int(blocks[x, y, z])]
        rect = atlas.uv_for(material.texture)
        tint = _tint(material)
        corner = np.array([x, y, z], dtype=np.float32) - 0.5
        parts = shape_for(material.item) if material.item else None
        if parts is None:
            for face in range(6):
                dx, dy, dz = _NORMALS[face]
                if full[x + 1 + dx, y + 1 + dy, z + 1 + dz]:
                    continue
                rows = np.empty((4, 11), dtype=np.float32)
                rows[:, 0:3] = _CORNERS[face] + (x, y, z)
                rows[:, 3:6] = _NORMALS[face]
                rows[:, 6:8] = _cube_uv(face, rect)
                rows[:, 8:11] = tint
                vertex_arrays.append(rows)
                index_arrays.append(_QUAD_INDICES + offset)
                offset += 4
                quad_count += 1
            continue
        for part in parts:
            if isinstance(part, Quad):
                plane = quad_vertices(part, corner, rect, color=tuple(float(c) for c in tint))
                vertex_arrays.append(plane)
                index_arrays.append(_PLANE_INDICES + offset)
                offset += 8
                quad_count += 2          # o plano sai frente e verso
                continue
            for face in range(6):
                dx, dy, dz = _SHAPE_NEIGHBOURS[face]
                if part.covers_face(face) and full[x + 1 + dx, y + 1 + dy, z + 1 + dz]:
                    continue
                quad = box_face_quad(part, face, corner, rect)
                quad[:, 8:11] = tint
                vertex_arrays.append(quad)
                index_arrays.append(_QUAD_INDICES + offset)
                offset += 4
                quad_count += 1

    if not vertex_arrays:
        return _empty()
    vertices = np.concatenate(vertex_arrays, axis=0)
    indices = np.concatenate(index_arrays).astype(np.uint32)
    return ObjectMeshData(vertices, indices, quad_count)
