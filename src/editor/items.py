"""Itens do editor: blocos do Minecraft que não são um cubo cheio.

A forma vem de ``src/world/block_shapes.shape_for`` — o mesmo modelador que o
mundo usa nas construções e na vitrine ``formas`` —, então o item carimbado no
editor aparece igual (laje, degrau, cerca, tocha, planta em cruz...) quando o
objeto é colocado no jogo.

Cada ``Item`` guarda o nome do bloco com as propriedades (é o que vai para o
JSON e para a construção no mundo), o rótulo curto da aba **Itens** e a textura
do ``MaterialAtlas`` usada para desenhar no editor.
"""

from dataclasses import dataclass
from typing import Optional, Tuple

from src.world.block_shapes import shape_for
from src.world.light_blocks import light_for_block


@dataclass(frozen=True)
class Item:
    """Um bloco parcial: o nome no Minecraft, o rótulo da aba e a textura do editor."""

    block: str      # "oak_slab[type=bottom]", "torch", "short_grass"...
    label: str      # rótulo curto do cartão da aba Itens
    texture: str    # tile do atlas do editor

    @property
    def light(self) -> int:
        """O nível de luz do bloco (tocha 12, lanterna 12, vela 8...); 0 se não é luminoso."""
        found = light_for_block(self.block)
        return int(found[0]) if found is not None else 0

    def parts(self) -> Optional[Tuple]:
        """As caixas/planos da forma, ou ``None`` se o modelador não conhece o bloco."""
        return shape_for(self.block)


# A ordem é a dos cartões (quatro colunas): primeiro as formas de construção, depois
# os enfeites e as luzes, por último as plantas em cruz.
ITEMS: Tuple[Item, ...] = (
    Item("stone_slab", "Laje pedra", "stone"),
    Item("oak_slab", "Laje carvalho", "oak_planks"),
    Item("cobblestone_slab", "Laje pedregulho", "cobblestone"),
    Item("sandstone_slab", "Laje arenito", "sandstone"),
    Item("stone_stairs[facing=east]", "Degrau pedra", "stone"),
    Item("oak_stairs[facing=east]", "Degrau carvalho", "oak_planks"),
    Item("cobblestone_stairs[facing=east]", "Degrau pedregulho", "cobblestone"),
    Item("sandstone_stairs[facing=east]", "Degrau arenito", "sandstone"),
    Item("oak_trapdoor[facing=north,half=bottom,open=false]", "Alçapão", "oak_planks"),
    Item("oak_fence[east=true,west=true]", "Cerca", "oak_planks"),
    Item("oak_fence_gate[facing=north,open=false]", "Portão", "oak_planks"),
    Item("cobblestone_wall[up=true,east=true,west=true]", "Muro pedregulho", "cobblestone"),
    Item("stone_brick_wall[up=true,east=true,west=true]", "Muro tijolo", "stone_bricks"),
    Item("iron_bars[east=true,west=true]", "Barras", "iron_bars"),
    Item("oak_wall_sign[facing=north]", "Placa parede", "oak_planks"),
    Item("oak_door[facing=north,half=lower,open=false]", "Porta", "oak_planks"),
    Item("oak_button[facing=north]", "Botão", "oak_planks"),
    Item("oak_pressure_plate", "Placa pressão", "oak_planks"),
    Item("torch", "Tocha", "torch"),
    Item("wall_torch[facing=north]", "Tocha parede", "torch"),
    Item("lantern[hanging=false]", "Lanterna", "lantern"),
    Item("chain[axis=y]", "Corrente", "chain"),
    Item("candle[lit=true]", "Vela", "candle_lit"),
    Item("white_carpet", "Tapete", "white_wool"),
    Item("flower_pot", "Vaso", "flower_pot"),
    Item("anvil[facing=north]", "Bigorna", "anvil"),
    Item("cake", "Bolo", "cake_side"),
    Item("ladder[facing=north]", "Escada mão", "ladder"),
    Item("short_grass", "Grama", "short_grass"),
    Item("poppy", "Papoula", "poppy"),
    Item("dandelion", "Dente-de-leão", "dandelion"),
    Item("red_mushroom", "Cogumelo", "red_mushroom"),
)


def label_for(block: str) -> str:
    """O rótulo do item de um nome de bloco (vazio se o bloco não está na lista)."""
    for item in ITEMS:
        if item.block == block:
            return item.label
    return ""
