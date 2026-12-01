"""Modo tutorial do editor: um cartão por critério, com demonstração ao vivo.

Espelha o modo apresentação do jogo (``src/interactive/presentation.py``), mas
dentro do editor: o cartão explica o critério e o editor se arruma sozinho para
mostrar a feature (ferramenta, cor, item, câmera, projeção, sombra, partículas).
As setas/Espaço navegam, ``F1``/``Esc`` saem e as demais teclas continuam
funcionando — dá para mexer no editor no meio da explicação.

A lista ``STEPS`` cobre a tabela de avaliação: os critérios objetivos somam
32,5 e os dois subjetivos (criatividade 4,5 e conteúdo extra 3) fecham 40,0.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import glfw
from PIL import Image, ImageDraw

from src.core.fonts import ui_font
from src.editor.items import ITEMS
from src.editor.map_project import MapProject
from src.editor.voxel_object import VoxelObject, VoxelMaterial

CARD_WIDTH = 940
CARD_HEIGHT = 366


@dataclass(frozen=True)
class TutorialStep:
    key: str
    title: str
    criterion: str
    weight: float
    summary: str
    bullets: tuple[str, ...]
    ours: tuple[str, ...]
    demo: str = ""


STEPS: tuple[TutorialStep, ...] = (
    TutorialStep(
        key="intro", title="O editor de mapa é nosso", criterion="Criatividade", weight=4.5,
        summary="Um editor 3D isométrico vivo, dentro do mesmo motor do jogo, para montar mapas e objetos.",
        bullets=(
            "O canvas mostra o volume em 3D; a lateral tem as ferramentas, a cor, a textura e os itens.",
            "O que você monta vira um .json e o /schem exporta para o mundo como construção.",
            "A câmera é a isométrica do jogo: as mesmas matrizes de projeção e visão.",
        ),
        ours=("Todo o editor: plataforma, HUD, ferramentas, biblioteca, desfazer, importação/exportação.",),
        demo="intro",
    ),
    TutorialStep(
        key="primitivas", title="Primitivas gráficas", criterion="Primitivas gráficas", weight=2.5,
        summary="O que o editor sabe desenhar, do cubo cheio às formas parciais de um bloco do Minecraft.",
        bullets=(
            "Cubo: um voxel inteiro, seis faces (quads) com cor e textura por célula.",
            "Caixa: laje, escada, cerca, muro, barras, alçapão, bolo — uma ou mais caixas por célula.",
            "Plano: plantas e flores são dois quads em cruz, com alpha; linhas desenham grade e seleção.",
        ),
        ours=("O modelo de formas parciais (Box/Quad) e os 32 itens da aba Itens.",),
        demo="primitives",
    ),
    TutorialStep(
        key="cores", title="Cores", criterion="Cores", weight=2.5,
        summary="Cada voxel tem cor própria, e a cor pode vir da paleta, da roda HSV ou da textura.",
        bullets=(
            "Roda de cor: matiz pelo ângulo e saturação pelo raio (coordenadas polares).",
            "Paleta e recentes para repetir a cor; o valor (claro/escuro) fica na barra de baixo.",
            "A mesma célula pode trocar de cor sem trocar de forma; a textura multiplica a cor.",
        ),
        ours=("A roda HSV, a paleta, os recentes e a cor por voxel.",),
        demo="colours",
    ),
    TutorialStep(
        key="translacao", title="Translação", criterion="Translação", weight=2.5,
        summary="Mover no espaço: o objeto selecionado, a câmera e o cursor.",
        bullets=(
            "Fora do tutorial, as setas transladam o objeto selecionado (aqui ele anda sozinho); Page Up/Down mudam o y.",
            "A câmera anda com Shift + arrastar (ou o botão do meio), e a roda aproxima.",
            "O cursor fica na célula sob o mouse; a moldura amarela marca a célula atual.",
        ),
        ours=("A translação por setas do objeto selecionado e o arrasto isométrico da câmera.",),
        demo="translate",
    ),
    TutorialStep(
        key="escala", title="Escala", criterion="Escala", weight=2.5,
        summary="Escalas do volume, do pincel e da interface.",
        bullets=(
            "F6/F7 redimensionam o volume de edição (1 a 64 células por eixo).",
            "+/- mudam o pincel: de 1 célula a um bloco inteiro de uma vez.",
            "A interface se ajusta sozinha ao tamanho da janela (de 1280x720 a 4K) sem estourar.",
        ),
        ours=("O volume redimensionável, o pincel e a HUD que se adapta à janela.",),
        demo="scale",
    ),
    TutorialStep(
        key="rotacao", title="Rotação", criterion="Rotação", weight=2.5,
        summary="Girar o carimbo, o tabuleiro e a câmera.",
        bullets=(
            "R gira o objeto carimbado em passos de 90° antes de colocar.",
            "Q/E giram o tabuleiro inteiro em 90°; a câmera anima até o novo ângulo.",
            "As matrizes são as mesmas do jogo (model, view, projeção).",
        ),
        ours=("A rotação do carimbo e a animação do tabuleiro.",),
        demo="rotate",
    ),
    TutorialStep(
        key="projecoes", title="Projeções", criterion="Projeções", weight=2.5,
        summary="Ortográfica por padrão, perspectiva quando você quer olhar como no jogo.",
        bullets=(
            "Ortográfica: paralelas continuam paralelas — a isométrica clássica, sem distorção.",
            "P: alterna para perspectiva (FOV de 18°); Page Up/Down inclinam a câmera nesse modo.",
            "A troca é só a matriz de projeção; a cena e o modelo não mudam.",
        ),
        ours=("O interruptor de projeção no editor (tecla P) com a matriz de perspectiva do jogo.",),
        demo="projection",
    ),
    TutorialStep(
        key="curvas", title="Curvas", criterion="Curvas", weight=2.5,
        summary="Curvas aparecem na geração de geometria e na própria interface.",
        bullets=(
            "B carimba um arco a partir de uma curva de Bézier quadrática: 64 amostras viram voxels.",
            "A roda de cor é um círculo em coordenadas polares; o pulso do cursor é um seno no tempo.",
            "Os cantos arredondados da interface também são curvas (arcos de raio fixo).",
        ),
        ours=("A ferramenta de arco (B) — a curva vira geometria no mapa.",),
        demo="curves",
    ),
    TutorialStep(
        key="superficies", title="Superfícies", criterion="Superfícies", weight=3.0,
        summary="A superfície é onde a luz e a textura acontecem: plataforma, faces e planos.",
        bullets=(
            "A plataforma é um quad (dois triângulos) com grade e borda desenhadas no fragment shader.",
            "As faces dos voxels são quads com normal, cor e UV; as faces escondidas são descartadas.",
            "Superfícies parciais (laje, planta) são desenhadas duas vezes quando precisam aparecer dos dois lados.",
        ),
        ours=("A plataforma do editor, o descarte de faces e as superfícies parciais dos itens.",),
        demo="surfaces",
    ),
    TutorialStep(
        key="iluminacao", title="Iluminação", criterion="Iluminação", weight=3.0,
        summary="Luz direcional do sol, luz ambiente e as luzes pontuais dos materiais luminosos.",
        bullets=(
            "O sol e o ambiente vêm em uniforms; a normal de cada face decide o quanto ela recebe.",
            "Material com luz (> 0) vira uma luz pontual, agrupada por objeto e limitada a 8 por cena.",
            "A luz pontual ilumina o chão da plataforma e as faces vizinhas, com queda quadrática.",
        ),
        ours=("O sistema de luzes pontuais por material e o agrupamento das lâmpadas.",),
        demo="lighting",
    ),
    TutorialStep(
        key="sombra", title="Sombra", criterion="Sombra", weight=3.0,
        summary="A sombra do sol é a mesma do jogo: raios contra a janela de blocos.",
        bullets=(
            "O editor monta uma janela de 48x32x48 células a partir do mapa e usa o SunShadowRenderer do jogo.",
            "O shader lança raios do sol contra a grade e escurece só o que está na sombra, com penumbra.",
            "J liga/desliga; a mesma sombra aparece no /schem depois de exportar.",
        ),
        ours=("As sombras dentro do editor, com o pipeline do mundo (não havia sombra antes).",),
        demo="shadow",
    ),
    TutorialStep(
        key="brilho", title="Brilho", criterion="Brilho", weight=3.0,
        summary="Blocos luminosos emitem: a cor do vértice passa de 1 e o shader soma a emissão.",
        bullets=(
            "Glowstone, lâmpada do mar, tocha e lanterna têm nível de luz no material.",
            "O editor multiplica a cor do material pela cor quente do bloco: o objeto brilha sem estourar.",
            "O brilho é somado por cima da iluminação — a face não depende do sol para ser vista.",
        ),
        ours=("O brilho dos materiais luminosos no editor e a cor quente por tipo de bloco.",),
        demo="glow",
    ),
    TutorialStep(
        key="particulas", title="Sistema de partículas", criterion="Sistema de partículas", weight=3.0,
        summary="Brasas saem das lâmpadas e poeira levanta quando um voxel entra ou sai.",
        bullets=(
            "Cada partícula é um cubinho com posição, velocidade, vida, tamanho e cor.",
            "Brasas sobem serpenteando e somem encolhendo; a poeira cai e desacelera.",
            "As partículas usam a mesma malha dinâmica e o mesmo shader do mundo.",
        ),
        ours=("O sistema de partículas do editor (não existia partícula nenhuma).",),
        demo="particles",
    ),
    TutorialStep(
        key="fim", title="O que é nosso, no fim das contas", criterion="Conteúdo extra", weight=3.0,
        summary="O editor inteiro é a nossa parte do trabalho — a interface também conta.",
        bullets=(
            "Editor, HUD, itens, luzes, sombras e partículas: tudo foi feito para este projeto.",
            "Rode com --tutorial para a visita guiada; F1 abre de novo a qualquer momento.",
            "O mapa salvo vira objeto no mundo: o mesmo conteúdo nos dois modos.",
        ),
        ours=("A integração com o jogo: o mapa do editor é o /schem que o mundo carrega.",),
        demo="end",
    ),
)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=font) <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def render_card(step: TutorialStep, index: int, total: int) -> Image.Image:
    """O cartão do passo, no mesmo estilo escuro/dourado da HUD (altura conforme o texto)."""
    width = CARD_WIDTH
    small = ui_font(15)
    body = ui_font(19)
    title_font = ui_font(33, heading=True, bold=True)
    label_font = ui_font(14, bold=True)

    scratch = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    summary_lines = _wrap(scratch, step.summary, body, width - 48)
    bullet_lines = [(_wrap(scratch, bullet, body, width - 64), bullet) for bullet in step.bullets]
    ours_lines = [line for ours in step.ours for line in _wrap(scratch, ours, body, width - 64)]

    height = 86 + 48 + len(summary_lines) * 26 + 10
    height += sum(len(lines) * 25 + 3 for lines, _ in bullet_lines)
    height += 18 + 22 + len(ours_lines) * 25 + 16 + 34
    height = max(height, 320)

    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=12,
                           fill=(15, 19, 26, 240), outline=(196, 150, 45, 255), width=2)

    draw.text((24, 14), "MODO TUTORIAL", font=ui_font(14, bold=True), fill=(240, 205, 120, 255))
    draw.text((150, 14), "EDITOR DE MAPA — ISOMETRICON", font=small, fill=(150, 165, 185, 255))
    counter = f"{index + 1} / {total}"
    draw.text((width - 24 - draw.textlength(counter, font=small), 14), counter, font=small,
              fill=(150, 165, 185, 255))

    badge_text = (f"CRITÉRIO: {step.criterion.upper()}  ·  PESO {step.weight:.1f}"
                  if step.weight else f"CRITÉRIO: {step.criterion.upper()}  ·  SUBJETIVO")
    badge_w = draw.textlength(badge_text, font=label_font) + 22
    draw.rounded_rectangle((22, 44, 22 + badge_w, 70), radius=6, fill=(196, 150, 45, 255))
    draw.text((33, 50), badge_text, font=label_font, fill=(20, 24, 30, 255))

    y = 86
    draw.text((24, y), step.title, font=title_font, fill=(238, 232, 214, 255))
    y += 48
    for line in summary_lines:
        draw.text((24, y), line, font=body, fill=(190, 202, 216, 255))
        y += 26
    y += 10
    for lines, _ in bullet_lines:
        draw.text((26, y), "•", font=body, fill=(240, 205, 120, 255))
        for line in lines:
            draw.text((46, y), line, font=body, fill=(214, 222, 232, 255))
            y += 25
        y += 3

    y += 12
    draw.line((24, y, width - 24, y), fill=(80, 95, 115, 180), width=1)
    y += 10
    draw.text((24, y), "NOSSO INCREMENTO", font=ui_font(14, bold=True), fill=(240, 205, 120, 255))
    y += 22
    for wrapped in ours_lines:
        draw.text((46, y), wrapped, font=body, fill=(247, 220, 160, 255))
        y += 25

    hint = "← → ou Espaço: navegar   ·   F1 ou Esc: sair do tutorial"
    draw.text((24, height - 28), hint, font=small, fill=(130, 145, 165, 255))
    return image


def _texture_index(editor, name: str):
    try:
        return editor.atlas.tile_names.index(name)
    except ValueError:
        return None


def _select_texture(editor, name: str) -> None:
    """Escolhe a textura sem passar pela HUD (o ``editor.texture`` é só leitura)."""
    index = _texture_index(editor, name)
    if index is not None and editor.texture != name:
        editor.select_texture(index)


def _select_item(editor, block: str) -> None:
    """Escolhe o item do catálogo (``select_item`` alterna; evita desfazer ao reentrar)."""
    index = next((index for index, item in enumerate(ITEMS) if item.block == block), None)
    if index is not None and editor.current_item != block:
        editor.select_item(index)


class Tutorial:
    """Passo atual, navegação e o que cada passo faz com o editor."""

    def __init__(self, steps: tuple[TutorialStep, ...] = STEPS, start: int = 0) -> None:
        self.steps = steps
        self.index = min(max(int(start), 0), len(steps) - 1)
        self.active = True
        self._image: Optional[Image.Image] = None
        self._image_index = -1
        self._elapsed = 0.0

    @property
    def step(self) -> TutorialStep:
        return self.steps[self.index]

    @property
    def total(self) -> int:
        return len(self.steps)

    def image(self) -> Image.Image:
        if self._image is None or self._image_index != self.index:
            self._image = render_card(self.step, self.index, self.total)
            self._image_index = self.index
        return self._image

    def _go(self, index: int) -> None:
        self.index = min(max(int(index), 0), self.total - 1)
        self._elapsed = 0.0

    def next(self) -> None:
        self._go(self.index + 1)

    def prev(self) -> None:
        self._go(self.index - 1)

    def first(self) -> None:
        self._go(0)

    def last(self) -> None:
        self._go(self.total - 1)

    def close(self) -> None:
        self.active = False

    def key(self, key: int, action: int) -> bool:
        """Consome só as teclas de navegação; o resto continua indo para o editor."""
        if not self.active or action not in (glfw.PRESS, glfw.REPEAT):
            return False
        if key in (glfw.KEY_RIGHT, glfw.KEY_PAGE_DOWN, glfw.KEY_SPACE):
            self.next()
            return True
        if key in (glfw.KEY_LEFT, glfw.KEY_PAGE_UP):
            self.prev()
            return True
        if key == glfw.KEY_HOME:
            self.first()
            return True
        if key == glfw.KEY_END:
            self.last()
            return True
        if key in (glfw.KEY_ESCAPE, glfw.KEY_F1):
            self.close()
            return True
        return False

    # ------------------------------------------------------------------
    # Demonstração
    # ------------------------------------------------------------------
    def update(self, dt: float, editor, camera) -> None:
        """Anima o passo atual (o tabuleiro girando, a projeção alternando, brasas saindo)."""
        if not self.active:
            return
        self._elapsed += max(0.0, float(dt))
        demo = self.step.demo
        if camera is not None and demo == "rotate":
            camera.board_rotation = (camera.board_rotation + 18.0 * dt) % 360.0
        elif camera is not None and demo == "projection":
            camera.perspective = int(self._elapsed / 3.0) % 2 == 1
        elif demo == "translate" and editor.objects and self._is_demo(editor):
            self._translate_timer = getattr(self, "_translate_timer", 0.0) + dt
            if self._translate_timer >= 1.2:
                self._translate_timer = 0.0
                direction = getattr(self, "_translate_dir", 1)
                if not editor._move_selected(direction, 0, 0):
                    direction = -direction
                    self._translate_dir = direction
                    editor._move_selected(direction, 0, 0)
                else:
                    self._translate_dir = -direction
        elif demo == "particles" and self._elapsed % 0.4 < dt:
            lights = getattr(editor, "_lights_cache", None) or ()
            if lights:
                import random
                light = random.choice(list(lights))
                editor.particles.ember(light.position, light.color, 3)

    @staticmethod
    def _is_demo(editor) -> bool:
        """Só mexe no conteúdo quando é a cena de demonstração (mapa do usuário fica intacto)."""
        return getattr(editor.project, "name", "") == "tutorial"

    def apply(self, editor, camera=None) -> None:
        """Arruma o editor para o passo atual (idempotente)."""
        camera = camera if camera is not None else getattr(editor, "camera", None)
        handler = getattr(self, "_demo_" + (self.step.demo or ""), None)
        if handler is not None:
            handler(editor, camera)

    def start(self, editor, camera=None) -> None:
        self.active = True
        self.apply(editor, camera)

    # cada demo mexe só no que precisa; o conteúdo do mapa é do build_demo_project
    def _demo_intro(self, editor, camera) -> None:
        editor.tool = "build"
        if camera is not None:
            camera.perspective = False
            camera.board_rotation = 0.0

    def _demo_primitives(self, editor, camera) -> None:
        _select_item(editor, "stone_slab")
        editor.active_tab = "items"

    def _demo_colours(self, editor, camera) -> None:
        editor.active_tab = "colors"
        editor.custom_colour = (232, 118, 38)
        editor.current_light = 0

    def _demo_translate(self, editor, camera) -> None:
        editor.tool = "select"
        editor.selected_index = 0 if editor.objects else None

    def _demo_scale(self, editor, camera) -> None:
        editor.brush_size = 3
        editor.show_grid = True

    def _demo_rotate(self, editor, camera) -> None:
        editor.tool = "stamp"
        editor.stamp_rotation = 90

    def _demo_projection(self, editor, camera) -> None:
        if camera is not None:
            camera.perspective = True

    def _demo_curves(self, editor, camera) -> None:
        editor.tool = "build"
        editor.custom_colour = (90, 170, 235)
        if self._is_demo(editor):
            editor.cursor = (6, 0, 15)
            editor.stamp_curve()   # idempotente: as células já ocupadas são puladas

    def _demo_surfaces(self, editor, camera) -> None:
        editor.active_tab = "textures"
        if camera is not None:
            camera.board_rotation = 315.0

    def _demo_lighting(self, editor, camera) -> None:
        _select_item(editor, "lantern[hanging=false]")
        editor.active_tab = "items"

    def _demo_shadow(self, editor, camera) -> None:
        editor.shadows_enabled = True
        editor._shadows_dirty = True
        editor.show_grid = False
        if camera is not None:
            camera.board_rotation = 0.0
            camera.perspective = False

    def _demo_glow(self, editor, camera) -> None:
        _select_texture(editor, "glowstone")
        editor.custom_colour = (255, 214, 140)

    def _demo_particles(self, editor, camera) -> None:
        editor.particles_enabled = True
        lights = getattr(editor, "_lights_cache", None) or ()
        for light in lights:
            editor.particles.ember(light.position, light.color, 4)
        editor.emit_dust((7, 1, 9), (200, 190, 160))

    def _demo_end(self, editor, camera) -> None:
        editor.show_grid = True
        if camera is not None:
            camera.perspective = False
            camera.board_rotation = 0.0


def build_demo_project() -> MapProject:
    """A cena do tutorial: piso, itens variados, torre para a sombra, lâmpadas e um carimbo."""
    project = MapProject(VoxelObject((22, 9, 20), "tutorial", "map"), name="tutorial")
    stone = project.base.add_material(VoxelMaterial((150, 148, 142), "stone", 0))
    light_stone = project.base.add_material(VoxelMaterial((210, 200, 180), "smooth_stone", 0))
    for x in range(22):
        for z in range(20):
            project.base.set(x, 0, z, stone)
    # corredor de primitivas: laje, escada, cerca, muro, barras, alçapão, planta, bolo
    primitives = (
        ("stone_slab", (4, 1, 4)), ("oak_stairs[facing=east]", (7, 1, 4)),
        ("oak_fence[east=true,west=true]", (10, 1, 4)),
        ("cobblestone_wall[up=true,east=true,west=true]", (13, 1, 4)),
        ("iron_bars[east=true,west=true]", (16, 1, 4)),
        ("oak_trapdoor[facing=north,half=top,open=false]", (4, 1, 8)),
        ("poppy", (7, 1, 8)), ("cake", (10, 1, 8)),
        ("oak_door[facing=north,half=lower,open=false]", (13, 1, 8)),
        ("lantern[hanging=false]", (16, 1, 8)),
    )
    from src.editor.items import ITEMS
    by_block = {item.block: item for item in ITEMS}
    for block, (x, y, z) in primitives:
        item = by_block.get(block)
        if item is None:
            continue
        material = project.base.add_material(
            VoxelMaterial((255, 255, 255), item.texture, item.light, item.block))
        project.base.set(x, y, z, material)
    # torre para a sombra do sol
    for y in range(1, 6):
        project.base.set(17, y, 13, light_stone)
    project.base.set(16, 1, 13, light_stone)
    # lâmpadas: duas de item e um objeto de biblioteca
    lamp = by_block["lantern[hanging=false]"]
    lamp_material = project.base.add_material(
        VoxelMaterial((255, 255, 255), lamp.texture, lamp.light, lamp.block))
    project.base.set(5, 1, 13, lamp_material)
    project.base.set(9, 1, 16, lamp_material)
    import os
    lampiao = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                           "assets", "objects", "lampiao.json")
    if os.path.exists(lampiao):
        project.add_object(VoxelObject.load(lampiao), (12, 1, 14), 0, "lampiao")
    return project
