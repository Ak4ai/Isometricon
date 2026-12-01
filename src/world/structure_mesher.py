"""Gerador de malha otimizada para estruturas e schematics, com face culling e UVs.

A geração dos vértices é feita só com NumPy (sem OpenGL); `build_mesh` cria o
`TexturedMesh` na hora de enviar à GPU.
"""

from typing import Callable, Dict, Optional, Tuple

import numpy as np

from src.world.block_shapes import Quad, box_face_quad, chest_hinge, is_chest_lid, quad_vertices, shape_for
from src.world.light_blocks import light_for_block
from src.world.schematic import Schematic

# (u0, v0, u1, v1) de um bloco e face
UvLookup = Callable[[str, str], Tuple[float, float, float, float]]

# Cada face: deslocamento do vizinho, normal, grupo de textura e os 4 cantos (relativos ao centro
# do bloco, em múltiplos de 0.5) na ordem anti-horária vista de fora. As UVs de cada canto
# escolhem (0 = u0/v0, 1 = u1/v1): nas laterais e no topo (u0,v1) (u1,v1) (u1,v0) (u0,v0);
# no fundo (u0,v0) (u1,v0) (u1,v1) (u0,v1).
_SIDE_UV = ((0, 1), (1, 1), (1, 0), (0, 0))
_BOTTOM_UV = ((0, 0), (1, 0), (1, 1), (0, 1))
_FACES = (
    # vizinho,      normal,           textura,  cantos,                                                    uv
    ((0, 1, 0), (0.0, 1.0, 0.0), "top", ((-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1)), _SIDE_UV),
    ((0, -1, 0), (0.0, -1.0, 0.0), "bottom", ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), _BOTTOM_UV),
    ((0, 0, 1), (0.0, 0.0, 1.0), "north", ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), _SIDE_UV),
    ((1, 0, 0), (1.0, 0.0, 0.0), "east", ((1, -1, 1), (1, -1, -1), (1, 1, -1), (1, 1, 1)), _SIDE_UV),
    ((0, 0, -1), (0.0, 0.0, -1.0), "south", ((1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1)), _SIDE_UV),
    ((-1, 0, 0), (-1.0, 0.0, 0.0), "west", ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)), _SIDE_UV),
)

# block_shapes.FACES tem a mesma ordem de _FACES; o índice da face vale nas duas tabelas
_FACES_BY_SHAPE_ORDER = _FACES

# Layout por vértice do TexturedMesh: posição(3), normal(3), uv(2), cor(3)
FLOATS_PER_VERTEX = 11
LID_OPEN_RADIANS = np.pi / 2.0 * 1.1   # a tampa aberta: pouco mais de um quarto de volta (a do jogo vai a 90 graus)


def swing_lid(quad: np.ndarray, hinge: np.ndarray, axis, amount: float) -> np.ndarray:
    """Gira uma face (4, 11) da tampa do baú em volta da dobradiça: ``amount`` 0 é fechada, 1 é toda aberta.

    A frente da tampa sobe (a rotação é negativa em volta do eixo da largura). As normais giram junto.
    """
    from src.clothing.rig import rotation_matrix

    rotation = rotation_matrix(axis, -LID_OPEN_RADIANS * float(amount)).astype(np.float32)
    out = quad.copy()
    out[:, :3] = (quad[:, :3] - hinge) @ rotation.T + hinge
    out[:, 3:6] = quad[:, 3:6] @ rotation.T
    return out


class StructureMesher:
    """Gera malhas a partir de Schematics descartando as faces entre blocos vizinhos."""

    @staticmethod
    def build_arrays(
        schematic: Schematic,
        uv_lookup: UvLookup,
        center: bool = True,
        cells: Optional[np.ndarray] = None,
        cull: bool = True,
        chest_open: Optional[Dict[Tuple[int, int, int], float]] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Gera (vértices float32, índices uint32) com as faces expostas ao ar.

        Args:
            schematic: Estrutura carregada.
            uv_lookup: Função (nome do bloco, face) -> (u0, v0, u1, v1) no atlas.
            center: Se True, centraliza a estrutura em torno da origem (0, 0, 0).
            cells: máscara [y, z, x] das células a desenhar (None = todas); o descarte de faces continua
                vendo a construção inteira, então as partes desenhadas à parte se encaixam sem buracos.
            cull: se False, nenhuma face é descartada pelo vizinho (as portas: a parede ao lado pode sumir no
                corte de visão, e a face encostada nela, virada para dentro da parede, nunca aparece com ela lá).
            chest_open: (x, y, z) local de um baú -> quanto a tampa está aberta (0 a 1); as peças da tampa giram em
                volta da dobradiça. Sem entrada, o baú sai fechado.
        """
        w, h, l = schematic.width, schematic.height, schematic.length
        # Os centros dos blocos vão de 0 a dim-1: o meio deles está em (dim-1)/2
        offset = (np.array([w, h, l], dtype=np.float32) - 1.0) / 2.0 if center else np.zeros(3, dtype=np.float32)

        # Só um cubo inteiro esconde a face do vizinho (uma laje ou uma cerca ao lado não esconde).
        # A máscara ganha uma borda de ar: tudo que está fora da estrutura é ar.
        occupied = schematic.occupied_mask
        if cells is not None:
            occupied = occupied & cells
        padded = np.zeros((h + 2, l + 2, w + 2), dtype=bool)
        if cull:
            padded[1:-1, 1:-1, 1:-1] = schematic.full_cube_mask
        shapes = {}

        uv_cache = {}
        vertices = []
        indices = []
        vertex_offset = 0
        quad_limit = schematic.max_mesh_quads

        def check_budget(quads: int) -> None:
            if quad_limit is not None and vertex_offset // 4 + quads > quad_limit:
                raise ValueError(f"A malha do schematic excede o limite de {quad_limit} quadriláteros.")

        tints = getattr(schematic, "tints", None)   # a cor de cada célula (objetos do editor); sem ela, branco
        stored_lights = getattr(schematic, "lights", None)

        # argwhere devolve [y, z, x] na ordem de varredura (y, z, x)
        for y, z, x in np.argwhere(occupied):
            block = schematic.grid[y, z, x]
            tint = (1.0, 1.0, 1.0) if tints is None else tuple(float(c) for c in tints[y, z, x])
            light = int(stored_lights[y, z, x]) if stored_lights is not None else 0
            inferred = light_for_block(block) if light <= 0 else None
            if inferred is not None:
                light, warm = inferred
            elif light > 0:
                warm = (1.0, 0.78, 0.38)
            if light > 0:
                # O shader trata canais > 1 como emissão: o bloco luminoso
                # não fica apenas iluminado pelo sol, ele próprio brilha.
                boost = 1.0 + 0.9 * light / 15.0
                tint = tuple(max(tint[channel], warm[channel] * boost) for channel in range(3))
            block_pos = np.array([x, y, z], dtype=np.float32) - offset
            if block not in shapes:
                shapes[block] = shape_for(block)
            boxes = shapes[block]
            if boxes is not None:
                for box in boxes:
                    if isinstance(box, Quad):
                        # planta, trilho, escada de mão: um plano visto dos dois lados (dois quads)
                        name = box.texture or block
                        key = (name, "north")
                        if key not in uv_cache:
                            uv_cache[key] = uv_lookup(name, "north")
                        check_budget(2)
                        plane = np.array(quad_vertices(box, block_pos - 0.5, uv_cache[key]), dtype=np.float32).reshape(-1, 11)
                        if tints is not None:
                            plane[:, 8:11] = tint
                        vertices.extend(plane.ravel())
                        for first in (vertex_offset, vertex_offset + 4):
                            indices.extend((first, first + 1, first + 2, first + 2, first + 3, first))
                        vertex_offset += 8
                        continue
                    for face, ((dx, dy, dz), _, face_key, _, _) in enumerate(_FACES_BY_SHAPE_ORDER):
                        if box.covers_face(face) and padded[y + 1 + dy, z + 1 + dz, x + 1 + dx]:
                            continue
                        name = box.texture or block
                        key = (name, face_key)
                        if key not in uv_cache:
                            uv_cache[key] = uv_lookup(name, face_key)
                        check_budget(1)
                        quad = box_face_quad(box, face, block_pos - 0.5, uv_cache[key])
                        amount = chest_open.get((int(x), int(y), int(z)), 0.0) if chest_open else 0.0
                        if amount > 0.0 and is_chest_lid(box):
                            point, axis = chest_hinge(block)
                            quad = swing_lid(quad, block_pos - 0.5 + np.asarray(point, dtype=np.float32) / 16.0,
                                             axis, amount)
                        if tints is not None:
                            quad = np.array(quad, dtype=np.float32).reshape(-1, 11)
                            quad[:, 8:11] = tint
                        vertices.extend(quad.ravel())
                        indices.extend((
                            vertex_offset, vertex_offset + 1, vertex_offset + 2,
                            vertex_offset + 2, vertex_offset + 3, vertex_offset,
                        ))
                        vertex_offset += 4
                continue
            for (dx, dy, dz), normal, face_key, corners, uv_order in _FACES:
                if padded[y + 1 + dy, z + 1 + dz, x + 1 + dx]:
                    continue  # há bloco do lado: a face não aparece
                key = (block, face_key)
                if key not in uv_cache:
                    uv_cache[key] = uv_lookup(block, face_key)
                check_budget(1)
                u0, v0, u1, v1 = uv_cache[key]
                us, vs = (u0, u1), (v0, v1)
                for corner, (cu, cv) in zip(corners, uv_order):
                    pos = block_pos + 0.5 * np.array(corner, dtype=np.float32)
                    vertices.extend((*pos, *normal, us[cu], vs[cv], *tint))
                indices.extend((
                    vertex_offset, vertex_offset + 1, vertex_offset + 2,
                    vertex_offset + 2, vertex_offset + 3, vertex_offset,
                ))
                vertex_offset += 4

        return (
            np.array(vertices, dtype=np.float32),
            np.array(indices, dtype=np.uint32),
        )

    @staticmethod
    def build_mesh(schematic: Schematic, atlas, center: bool = True):
        """Gera um TexturedMesh pronto para desenhar (precisa de contexto OpenGL).

        Args:
            schematic: Estrutura carregada.
            atlas: SchematicAtlas (ou qualquer objeto com `get_uv(bloco, face)`).
            center: Se True, centraliza a estrutura em torno da origem.
        """
        from src.rendering.mesh import TexturedMesh

        vertices, indices = StructureMesher.build_arrays(schematic, atlas.get_uv, center)
        return TexturedMesh(vertices, indices)
