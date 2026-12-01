"""Atlas de materiais do editor: 56 tiles 16x16 em uma textura 8x7.

O terreno usa o atlas fixo de ``src.rendering.atlas``; o editor aceita uma
paleta de texturas por voxel, então tem o seu próprio atlas, montado a partir
dos mesmos PNGs de bloco — inclusive as texturas de luz do Minecraft
(lanterna, tocha, glowstone...), que é o que deixa os objetos carimbados
parecidos com os blocos do jogo.
"""

from __future__ import annotations

import os
from typing import Optional

import numpy as np
from PIL import Image

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_TEXTURES_DIR = os.path.join(PROJECT_ROOT, "assets", "textures", "blocks")

# Os 16 primeiros são materiais de construção (a ordem é a dos objetos já
# exportados e dos testes: não mexer). Os demais vêm das texturas de decoração e
# de luz do Minecraft — o nome é o do bloco, que é o mesmo que o mundo usa ao
# carimbar o objeto exportado (``object_schematic``) e o que ``light_blocks``
# reconhece para acender a luz.
TILE_NAMES = (
    "white_concrete",
    "stone",
    "cobblestone",
    "stone_bricks",
    "oak_planks",
    "spruce_planks",
    "bricks",
    "sandstone",
    "dirt",
    "grass_block_side",
    "oak_log",
    "red_concrete",
    "blue_concrete",
    "yellow_concrete",
    "green_concrete",
    "black_concrete",
    # decoração e luz do Minecraft
    "lantern",
    "soul_lantern",
    "torch",
    "soul_torch",
    "glowstone",
    "sea_lantern",
    "shroomlight",
    "jack_o_lantern",
    "redstone_lamp_on",
    "end_rod",
    "campfire_log_lit",
    "candle_lit",
    "bookshelf",
    "quartz_block_side",
    "deepslate_tiles",
    "hay_block_side",
    # itens (blocos que não são cubo cheio: ver src/editor/items.py)
    "short_grass",
    "poppy",
    "dandelion",
    "red_mushroom",
    "ladder",
    "iron_bars",
    "chain",
    "white_wool",
    "flower_pot",
    "anvil",
    "cake_side",
    # texturas por face (topo/base) e peças que o mundo usa nos itens
    "sandstone_top",
    "sandstone_bottom",
    "cake_top",
    "cake_bottom",
    "oak_trapdoor",
    "oak_door_bottom",
    # as mesmas texturas com o alpha original, usadas pelos ITENS (o shader descarta
    # o transparente). As versões sem sufixo continuam achatadas para os cubos.
    "lantern_sprite",
    "torch_sprite",
    "candle_sprite",
)

# Tile do atlas -> PNG de origem (as variantes "_sprite" usam o PNG do bloco).
SOURCE_TEXTURES = {
    "lantern_sprite": "lantern",
    "torch_sprite": "torch",
    "candle_sprite": "candle_lit",
}


# Texturas de luz que o editor desenha em cubo: o fundo transparente do PNG viraria
# risco branco na face, então ele recebe a cor média do desenho. As demais (plantas,
# barras, escada de mão) mantêm o alpha — o shader descarta o que é transparente.
FLATTEN_TEXTURES = frozenset({"lantern", "soul_lantern", "torch", "soul_torch", "end_rod", "candle_lit"})


class MaterialAtlas:
    """Atlas 8x6 de tiles de 16x16, com consulta de UV por nome de textura."""

    TILE_SIZE = 16
    GRID_COLS = 8
    GRID_ROWS = 7

    def __init__(self, textures_dir: Optional[str] = None, create_gl: bool = False) -> None:
        self.textures_dir = textures_dir or DEFAULT_TEXTURES_DIR
        self.tile_names = list(TILE_NAMES)
        self.tile_rects: dict[str, tuple[float, float, float, float]] = {}
        self._gl_texture_id: Optional[int] = None
        self.atlas_image = self._build_image()
        if create_gl:
            self.load_gl_texture()

    def _build_image(self) -> Image.Image:
        width = self.GRID_COLS * self.TILE_SIZE
        height = self.GRID_ROWS * self.TILE_SIZE
        atlas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        for index, name in enumerate(self.tile_names):
            column, row = index % self.GRID_COLS, index // self.GRID_COLS
            path = os.path.join(self.textures_dir, f"{SOURCE_TEXTURES.get(name, name)}.png")
            if os.path.exists(path):
                tile = Image.open(path).convert("RGBA")
                # Texturas animadas (lanterna, lanterna do mar, fogueira...) são tiras
                # verticais de quadros: fica o primeiro, igual ao atlas do mundo. Sem
                # isso a tira inteira era esmagada num tile e a textura saía borrada.
                if tile.height > tile.width and tile.height % tile.width == 0:
                    tile = tile.crop((0, 0, tile.width, tile.width))
                if tile.size != (self.TILE_SIZE, self.TILE_SIZE):
                    tile = tile.resize((self.TILE_SIZE, self.TILE_SIZE), Image.Resampling.NEAREST)
                tile = self._flatten(name, tile)
            else:
                tile = self._checker()
            atlas.paste(tile, (column * self.TILE_SIZE, row * self.TILE_SIZE))
            # O OpenGL recebe a imagem invertida; a linha lógica vira a linha de V.
            gl_row = self.GRID_ROWS - 1 - row
            self.tile_rects[name] = (
                column / self.GRID_COLS,
                gl_row / self.GRID_ROWS,
                (column + 1) / self.GRID_COLS,
                (gl_row + 1) / self.GRID_ROWS,
            )
        return atlas

    @staticmethod
    def _flatten(name: str, tile: Image.Image) -> Image.Image:
        """Fecha os buracos das texturas que não são cubo cheio (tocha, vareta, vela).

        O editor desenha **um cubo por voxel**, então o fundo transparente da
        tocha aparecia como riscos brancos flutuando na face. O fundo recebe a
        cor média do próprio desenho — o cubo fica sólido e com a cara do bloco.
        """
        if name not in FLATTEN_TEXTURES:
            return tile  # planta, barras, escada: o shader descarta o alpha e a forma aparece
        alpha = tile.getchannel("A")
        if alpha.getextrema()[0] == 255:
            return tile
        pixels = tile.load()
        total = [0, 0, 0]
        count = 0
        for y in range(tile.height):
            for x in range(tile.width):
                red, green, blue, opacity = pixels[x, y]
                if opacity >= 128:
                    total[0] += red
                    total[1] += green
                    total[2] += blue
                    count += 1
        if count:
            base: tuple[int, int, int, int] = (total[0] // count, total[1] // count, total[2] // count, 255)
        else:
            base = (255, 255, 255, 255)
        background = Image.new("RGBA", tile.size, base)
        background.alpha_composite(tile)
        return background

    def _checker(self) -> Image.Image:
        tile = Image.new("RGBA", (self.TILE_SIZE, self.TILE_SIZE), (230, 230, 230, 255))
        pixels = tile.load()
        for y in range(self.TILE_SIZE):
            for x in range(self.TILE_SIZE):
                if (x // 4 + y // 4) % 2:
                    pixels[x, y] = (200, 60, 200, 255)
        return tile

    def uv_for(self, texture: str) -> tuple[float, float, float, float]:
        """Retângulo UV (u0, v0, u1, v1) do tile, com fallback branco."""
        return self.tile_rects.get(str(texture), self.tile_rects["white_concrete"])

    def next_texture(self, current: str, step: int = 1) -> str:
        names = self.tile_names
        try:
            index = names.index(current)
        except ValueError:
            index = 0
        return names[(index + step) % len(names)]

    def load_gl_texture(self) -> int:
        if self._gl_texture_id is not None:
            return self._gl_texture_id
        import OpenGL.GL as gl

        texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
        image = self.atlas_image.transpose(Image.FLIP_TOP_BOTTOM)
        data = np.asarray(image, dtype=np.uint8)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, image.width, image.height, 0,
                        gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data)
        self._gl_texture_id = texture
        return texture

    @property
    def texture_id(self) -> int:
        if self._gl_texture_id is None:
            return self.load_gl_texture()
        return self._gl_texture_id

    def delete(self) -> None:
        if self._gl_texture_id is not None:
            import OpenGL.GL as gl
            gl.glDeleteTextures(1, [self._gl_texture_id])
            self._gl_texture_id = None
