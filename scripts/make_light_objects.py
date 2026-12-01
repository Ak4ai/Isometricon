"""Gera os objetos luminosos do editor em ``assets/objects/``.

Cada objeto nasce de uma especificação curta: o tamanho, e para cada material a
cor de tinta, a **textura** (o nome do bloco do Minecraft), o nível de luz e as
células ocupadas. A textura é o que o ``src/world/light_blocks.py`` reconhece
para acender a luz quando o objeto é carimbado no mundo, e é a mesma que o
``MaterialAtlas`` do editor desenha.

Uso::

    python scripts/make_light_objects.py            # regrava todos
    python scripts/make_light_objects.py vela tocha # só os escolhidos

Os três originais (``lampiao``, ``lanterna``, ``tocha``) mantêm o formato e as
células que já existiam; o que mudou foi a textura (lanterna, tocha e glowstone
de verdade) e a luz, coerente com o ``light_blocks``.
"""

import argparse
import os
import sys

# Garante acesso aos módulos de 'src'
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.editor.voxel_object import VoxelMaterial, VoxelObject

DESTINATION = os.path.join(PROJECT_ROOT, "assets", "objects")

# nome: (tamanho, [(cor, textura, luz, células)])
LIGHT_OBJECTS = {
    "lampiao": ((3, 5, 3), [
        ((255, 255, 255), "oak_planks", 0,
         tuple((x, 0, z) for x in range(3) for z in range(3))),
        ((255, 255, 255), "deepslate_tiles", 0,
         ((1, 1, 1), (1, 2, 1), (1, 3, 1), (0, 4, 1), (1, 4, 0), (1, 4, 2), (2, 4, 1))),
        ((255, 236, 190), "glowstone", 15,
         ((0, 4, 0), (0, 4, 2), (1, 4, 1), (2, 4, 0), (2, 4, 2))),
    ]),
    "lanterna": ((2, 3, 2), [
        ((255, 255, 255), "deepslate_tiles", 0,
         ((0, 0, 0), (0, 0, 1), (0, 2, 0), (0, 2, 1), (1, 0, 0), (1, 0, 1), (1, 2, 0), (1, 2, 1))),
        ((255, 226, 170), "lantern", 12,
         ((0, 1, 0), (0, 1, 1), (1, 1, 0), (1, 1, 1))),
    ]),
    "tocha": ((1, 4, 1), [
        ((255, 255, 255), "oak_log", 0, ((0, 0, 0), (0, 1, 0))),
        ((255, 196, 120), "torch", 12, ((0, 2, 0), (0, 3, 0))),
    ]),
    "lampada_glowstone": ((1, 4, 1), [
        ((255, 255, 255), "stone_bricks", 0, ((0, 0, 0),)),
        ((255, 255, 255), "deepslate_tiles", 0, ((0, 1, 0), (0, 2, 0))),
        ((255, 236, 190), "glowstone", 15, ((0, 3, 0),)),
    ]),
    "lampada_marinha": ((1, 4, 1), [
        ((255, 255, 255), "stone_bricks", 0, ((0, 0, 0),)),
        ((255, 255, 255), "quartz_block_side", 0, ((0, 1, 0), (0, 2, 0))),
        ((205, 245, 255), "sea_lantern", 15, ((0, 3, 0),)),
    ]),
    "lampada_end_rod": ((1, 3, 1), [
        ((255, 255, 255), "stone_bricks", 0, ((0, 0, 0),)),
        ((255, 255, 255), "quartz_block_side", 0, ((0, 1, 0),)),
        ((230, 225, 255), "end_rod", 14, ((0, 2, 0),)),
    ]),
    "fogueira": ((3, 1, 3), [
        ((255, 255, 255), "cobblestone", 0, ((0, 0, 0), (0, 0, 2), (2, 0, 0), (2, 0, 2))),
        ((255, 180, 110), "campfire_log_lit", 12,
         ((0, 0, 1), (1, 0, 0), (1, 0, 1), (1, 0, 2), (2, 0, 1))),
    ]),
    "vela": ((1, 2, 1), [
        ((255, 255, 255), "quartz_block_side", 0, ((0, 0, 0),)),
        ((255, 225, 170), "candle_lit", 8, ((0, 1, 0),)),
    ]),
    "cogumelo_luminoso": ((3, 3, 3), [
        ((255, 255, 255), "oak_log", 0, ((1, 0, 1), (1, 1, 1))),
        ((255, 190, 120), "shroomlight", 15,
         tuple((x, 2, z) for x in range(3) for z in range(3))),
    ]),
}


def build(name: str) -> VoxelObject:
    """Monta o ``VoxelObject`` da especificação: materiais na ordem e as células de cada um."""
    size, layers = LIGHT_OBJECTS[name]
    obj = VoxelObject(size, name, "object")
    for colour, texture, light, cells in layers:
        index = obj.add_material(VoxelMaterial(colour, texture, light))
        for x, y, z in cells:
            obj.set(x, y, z, index)
    return obj


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera os objetos luminosos do editor.")
    parser.add_argument("names", nargs="*", help="nomes a regravar (padrão: todos)")
    args = parser.parse_args()
    names = args.names or sorted(LIGHT_OBJECTS)
    for name in names:
        if name not in LIGHT_OBJECTS:
            raise SystemExit(f"objeto desconhecido: {name} (opções: {', '.join(sorted(LIGHT_OBJECTS))})")
        path = build(name).save(os.path.join(DESTINATION, f"{name}.json"))
        print(f"[objetos] {os.path.relpath(path, PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
