"""Modo tutorial do editor: um cartão por tópico de Computação Gráfica.

Espelha o modo apresentação do jogo (``src/interactive/presentation.py``), mas
dentro do editor: o cartão explica o conceito da aula e o editor se arruma
sozinho para mostrar a feature (ferramenta, cor, item, câmera, projeção,
sombra, partículas). As setas/Espaço navegam, ``F1``/``Esc`` saem e as demais
teclas continuam funcionando — dá para mexer no editor no meio da explicação.

Os passos seguem a ordem da matéria: pipeline, primitivas, cores, translação,
escala, rotação, projeções, curvas, superfícies, iluminação, sombras, emissão e
partículas. Não há pesos: cada cartão mostra o conceito, o que o editor faz e,
em destaque, o que é a nossa parte.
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
    topic: str
    lecture: str
    summary: str
    bullets: tuple[str, ...]
    ours: tuple[str, ...]
    demo: str = ""


STEPS: tuple[TutorialStep, ...] = (
    TutorialStep(
        key="intro", title="Um editor de mapa em 3D", topic="Criatividade", lecture="01–02",
        summary="Computação Gráfica é síntese: de dados (vértices, materiais, luz) o computador constrói a imagem; o Isometricon é um mundo de voxels e o editor é a nossa parte.",
        bullets=(
            "CG × visão computacional × processamento de imagens: aqui criamos a imagem, não a analisamos.",
            "O projeto: mundo isométrico em voxels; o editor monta mapas que viram construções no jogo.",
            "Interface, editor e compatibilidade com o jogo: tudo isso é trabalho nosso.",
        ),
        ours=("O editor, a HUD e a ponte com o jogo (mesmo shader, mesmo formato de vértice, /schem).",),
        demo="intro",
    ),
    TutorialStep(
        key="primitivas", title="Primitivas gráficas e rasterização", topic="Primitivas gráficas", lecture="03–05",
        summary="A GPU só desenha pontos, linhas e triângulos; a tela é uma matriz de pixels, e o triângulo é a primitiva que garante um plano perfeito.",
        bullets=(
            "Ponto, linha e triângulo: um cubo são 6 quads = 12 triângulos; com quatro pontos a face poderia dobrar, com três nunca.",
            "Rasterização: a reta/curva vira pixels (Bresenham, aliasing); a imagem final é a grade do framebuffer.",
            "No editor: cubo, caixas parciais (laje, escada) e planos (plantas), cada face com normal e UV.",
        ),
        ours=("O modelador de formas parciais (Box/Quad) e os 32 itens da aba Itens.",),
        demo="primitives",
    ),
    TutorialStep(
        key="cores", title="Cores: RGB, HSV e CMYK", topic="Cores", lecture="06–07",
        summary="RGB é aditivo (o monitor emite luz); CMYK é subtrativo (tinta); HSV/HSL reorganizam o RGB em coordenadas cilíndricas, mais próximas de como o olho percebe.",
        bullets=(
            "Matiz = ângulo (0–360°), saturação = raio, valor = eixo: a roda de cor é essa parametrização.",
            "Cor por vértice e textura por face; a textura multiplica a cor, como no shader.",
            "Hexadecimal é só outra notação para o mesmo RGB.",
        ),
        ours=("A roda HSV, a paleta, os recentes, o hex e a cor por voxel.",),
        demo="colours",
    ),
    TutorialStep(
        key="translacao", title="Translação", topic="Translação", lecture="09",
        summary="P' = P + T: somar um vetor desloca o objeto; em coordenadas homogêneas isso vira uma matriz 4×4, igual às outras transformações.",
        bullets=(
            "No editor, as setas somam (dx, dy, dz) à posição do objeto; PageUp/PageDown mudam o y.",
            "A câmera também translada o alvo (pan), sem mudar o ângulo isométrico.",
        ),
        ours=("A translação por setas do objeto selecionado e o arrasto isométrico da câmera.",),
        demo="translate",
    ),
    TutorialStep(
        key="escala", title="Escala", topic="Escala", lecture="10",
        summary="Escala multiplica as coordenadas por Sx, Sy e Sz; se o objeto não está na origem, ela também o desloca — por isso se translada para a origem antes.",
        bullets=(
            "F6/F7 redimensionam o volume (1 a 64 células por eixo): uma escala não uniforme do domínio.",
            "+/− mudam o pincel de 1 célula ao bloco inteiro.",
            "A HUD se ajusta à janela (de 1280×720 a 4K) sem estourar.",
        ),
        ours=("O volume redimensionável, o pincel e a HUD que se adapta à janela.",),
        demo="scale",
    ),
    TutorialStep(
        key="rotacao", title="Rotação", topic="Rotação", lecture="11–12",
        summary="A matriz de rotação gira em torno da origem; para girar em torno de um ponto, translada-se para a origem, gira e volta. Em 3D, os ângulos de Euler compõem X, Y e Z.",
        bullets=(
            "R gira o carimbo em passos de 90° antes de colocar.",
            "Q/E giram o tabuleiro; a câmera anima até o novo ângulo.",
            "A câmera usa yaw/pitch (Euler) para orbitar e inclinar.",
        ),
        ours=("A rotação do carimbo e a animação do tabuleiro.",),
        demo="rotate",
    ),
    TutorialStep(
        key="projecoes", title="Três vistas para o mapa", topic="Projeções", lecture="14, 18",
        summary="A projeção leva do espaço da câmera ao clip: a ortográfica mantém paralelas; a perspectiva divide por w e converge para o ponto de fuga.",
        bullets=(
            "P cicla isométrica → topo → perspectiva: a topo é ortográfica de cima e serve para desenhar ruas no plano.",
            "A perspectiva (FOV de 18°) confere a rua em primeira pessoa; PageUp/PageDown inclinam.",
            "Só a câmera e a matriz de projeção mudam; a cena e o modelo continuam os mesmos.",
        ),
        ours=("As três vistas do editor (tecla P): isométrica, topo e perspectiva.",),
        demo="projection",
    ),
    TutorialStep(
        key="curvas", title="Curvas: estradas e portais", topic="Curvas", lecture="21",
        summary="A curva matemática é contínua e a tela é discreta: amostramos B(t) = (1−t)²P0 + 2(1−t)tP1 + t²P2 e cada amostra vira uma célula da estrada.",
        bullets=(
            "B: 3 cliques — o início (P0), o controle (P1) e o fim (P2); o traçado aparece antes do último clique.",
            "Shift+B: um portal (pernas + semicírculo) atravessado na direção da estrada.",
            "Na vista de topo (P) se planeja a rua; na isométrica e na perspectiva se confere o resultado.",
        ),
        ours=("A ferramenta de estrada e portal (B / Shift+B) para montar mapas de RPG.",),
        demo="curves",
    ),
    TutorialStep(
        key="superficies", title="Superfícies", topic="Superfícies", lecture="22",
        summary="Superfície paramétrica S(u,v) é uma curva que anda em duas direções; na tela ela é aproximada por uma malha de triângulos, com normal e UV por face.",
        bullets=(
            "Cada face tem normal (define o sombreamento) e UV (define a textura).",
            "Culling: a face entre dois cubos não é gerada; a plataforma é um quad com grade no fragment shader.",
            "Superfícies parciais (laje, planta) são desenhadas dos dois lados quando precisam.",
        ),
        ours=("A plataforma do editor, o descarte de faces e as superfícies parciais dos itens.",),
        demo="surfaces",
    ),
    TutorialStep(
        key="iluminacao", title="Iluminação", topic="Iluminação", lecture="26",
        summary="Modelos de iluminação (Lambert/Phong) simulam a interação entre a luz e a superfície: ambiente, difusa (N·L) e especular; a normal de cada face decide o quanto ela recebe.",
        bullets=(
            "Sol e ambiente chegam em uniforms; a normal de cada face decide o quanto ela recebe.",
            "Material com luz vira uma luz pontual (até 8 por cena), com raio e queda quadrática.",
            "A luz pontual ilumina o chão e as faces vizinhas, como no jogo.",
        ),
        ours=("O sistema de luzes pontuais por material e o agrupamento das lâmpadas.",),
        demo="lighting",
    ),
    TutorialStep(
        key="sombra", title="Sombras", topic="Sombra", lecture="26",
        summary="Sombra é oclusão: de cada ponto lançamos um raio até a luz; se algo barra o caminho, o ponto está na sombra. Sombras suaves usam vários raios (penumbra).",
        bullets=(
            "O editor monta uma janela 48×32×48 do mapa e usa o mesmo SunShadowRenderer do jogo.",
            "O shader testa a oclusão, aplica penumbra e escurece só o que está na sombra.",
            "J liga/desliga; --full-shadows usa as formas dos blocos parciais no macOS.",
        ),
        ours=("As sombras dentro do editor, com o pipeline do mundo.",),
        demo="shadow",
    ),
    TutorialStep(
        key="brilho", title="Brilho", topic="Brilho", lecture="26",
        summary="Brilho é a reflexão especular (o highlight do modelo de Phong) e a emissão (a superfície que é a própria fonte de luz); o shader soma a emissão ao resultado.",
        bullets=(
            "Glowstone, lâmpada do mar, tocha e lanterna têm nível de luz no material.",
            "A emissão não depende do sol: a face brilha mesmo na sombra.",
            "O brilho é somado por cima da iluminação, sem estourar a textura.",
        ),
        ours=("O brilho dos materiais luminosos no editor.",),
        demo="glow",
    ),
    TutorialStep(
        key="particulas", title="Sistema de partículas", topic="Sistema de Partículas", lecture="25",
        summary="Muitos elementos simples com estado próprio (posição, velocidade, vida), integrados quadro a quadro; o conjunto produz o efeito, como no paper de Reeves (1983).",
        bullets=(
            "Brasas sobem serpenteando e somem encolhendo; a poeira cai e desacelera.",
            "Cada partícula é um cubinho com cor e tamanho; a malha dinâmica é refeita por quadro.",
            "Usam o mesmo shader do mundo: a brasa também emite.",
        ),
        ours=("O sistema de partículas do editor.",),
        demo="particles",
    ),
    TutorialStep(
        key="fim", title="O que é nosso, no fim das contas", topic="Conteúdo extra", lecture="—",
        summary="Interface, editor e compatibilidade: o mapa montado aqui é o mesmo /schem que o mundo carrega.",
        bullets=(
            "Rode com --tutorial; F1 abre de novo e o botão Tutorial do menu entra direto.",
            "O mapa salvo vira construção no mundo: o mesmo conteúdo nos dois modos.",
            "A interface também é nossa: HUD, abas, itens e os cartões deste tutorial.",
        ),
        ours=("A ponte com o jogo: shader, formato de vértice, atlas, exportação e HiDPI.",),
        demo="end",
    ),
)


# A sequência preparada pelo grupo permanece intacta; a UI vem depois do editor.
EDITOR_STEPS = STEPS
UI_STEPS = (
    TutorialStep("ui_inicio", "Interface do Isometricon", "Interface gráfica", "—",
                 "Do protótipo no Figma às telas reais do jogo.",
                 ("Pergaminho, molduras, ícones e paisagem voxel compõem a identidade visual.",
                  "Hover, foco e pressão mostram qual botão receberá a ação."),
                 ("Menus em Python, Pillow e OpenGL, integrados à janela do jogo.",), "ui:welcome"),
    TutorialStep("ui_mundos", "Biblioteca de mundos", "Navegação e dados", "—",
                 "Cada mundo tem nome, seed e arquivo próprio. A biblioteca organiza as partidas.",
                 ("Carregar uma partida ou excluir com confirmação.",
                  "Miniaturas mostram o mundo; arquivos inválidos são ignorados."),
                 ("Biblioteca e gravação JSON atômica.",), "ui:worlds"),
    TutorialStep("ui_criacao", "Criação de mundo", "Formulários", "—",
                 "Nome e seed definem a nova aventura, com opções de terreno e uma prévia visual.",
                 ("Seed pode ser numérica ou textual; vazia gera um novo valor.",
                  "O texto de orientação não faz parte do valor."),
                 ("Campos, opções de geração e feedback de validação.",), "ui:create"),
    TutorialStep("ui_controles", "Configurações", "Controles e preferências", "—",
                 "As opções são editadas em um rascunho; Aplicar grava e sair permite descartar.",
                 ("Remapeamento de teclas rejeita conflitos.",
                  "Abas organizam câmera, gráficos, controles e acessibilidade."),
                 ("Cadastro de ações extensível, navegação e persistência. Aqui só gravamos dados temporários.",), "ui:settings"),
    TutorialStep("ui_pausa", "Pausa e retorno", "Estado da interface", "—",
                 "A pausa coloca os menus sobre uma captura da cena e suspende a simulação.",
                 ("Voltar ao jogo, configurações e salvar antes de sair.",
                  "O teclado e o mouse pertencem à tela ativa, evitando ações acidentais no mundo."),
                 ("Integração dos menus com o laço principal do jogo.",), "ui:pause"),
    TutorialStep("ui_render", "Como a UI chega à tela", "Renderização 2D", "03–05",
                 "Eventos do GLFW atualizam o estado; Pillow desenha a imagem e OpenGL a exibe sobre a cena.",
                 ("Textos e botões viram uma imagem RGBA, com transparência.",
                  "HudQuad desenha a textura em dois triângulos com projeção ortográfica."),
                 ("Camada 2D compartilhada com os painéis do editor.",), "ui:welcome"),
    TutorialStep("ui_ferramentas_cpu", "Da entrada à imagem", "Ferramentas da UI: CPU", "—",
                 "Na CPU, a entrada do usuário se transforma em uma imagem da interface.",
                 ("Python controla telas, valores dos campos e ações dos botões.",
                  "GLFW cria a janela e entrega eventos do teclado e mouse.",
                  "Pillow rasteriza fontes, ícones e painéis em pixels RGBA."),
                 ("Texto e formas são desenhados antes de serem enviados à GPU.",), "ui:welcome"),
    TutorialStep("ui_ferramentas_gpu", "Da imagem à tela", "Ferramentas da UI: GPU", "—",
                 "A imagem gerada na CPU é apresentada sobre a cena pela GPU.",
                 ("NumPy organiza os pixels em arrays para a transferência ao OpenGL.",
                  "OpenGL recebe a textura e desenha o quad da interface.",
                  "GLSL executa shaders que posicionam o quad e aplicam cor e transparência."),
                 ("JSON guarda preferências e mundos; não participa do desenho da interface.",), "ui:welcome"),
    TutorialStep("ui_desempenho", "Resposta da interface", "Otimização da UI", "—",
                 "Interagir deve atualizar o necessário sem reconstruir toda a apresentação visual.",
                 ("Cache reutiliza textos, fundos, sombras e miniaturas.",
                  "Hover atualiza regiões da textura; transições usam escala e transparência na GPU."),
                 ("Menos rasterização e transferências à GPU durante a navegação.",), "ui:welcome"),
    TutorialStep("ui_fim", "Interface e editor: conclusão", "Trabalho da equipe", "—",
                 "Os menus organizam a navegação; o editor permite criar o conteúdo usado na partida.",
                 ("Interface, editor voxel e compatibilidade completam o fluxo de criação.",
                  "As telas demonstradas são as do jogo, não capturas estáticas."),
                 ("Jader Oliveira Silva, Rafael Adolfo Silva Ferreira e Samuel Silva Gomes. Obrigado!",), "ui:credits"),
)
STEPS = EDITOR_STEPS + UI_STEPS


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


def render_card(step: TutorialStep, index: int, total: int, auto_advance: float = 0.0) -> Image.Image:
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
    draw.text((150, 14), "COMPUTAÇÃO GRÁFICA — ISOMETRICON", font=small, fill=(150, 165, 185, 255))
    counter = f"{index + 1} / {total}"
    draw.text((width - 24 - draw.textlength(counter, font=small), 14), counter, font=small,
              fill=(150, 165, 185, 255))

    badge_text = f"CRITÉRIO · {step.topic.upper()}"
    badge_w = draw.textlength(badge_text, font=label_font) + 22
    draw.rounded_rectangle((22, 44, 22 + badge_w, 70), radius=6, fill=(196, 150, 45, 255))
    draw.text((33, 50), badge_text, font=label_font, fill=(20, 24, 30, 255))
    if step.lecture and step.lecture != "—":
        draw.text((22 + badge_w + 12, 50), f"AULA {step.lecture}", font=label_font,
                  fill=(150, 165, 185, 255))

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
    draw.text((24, y), "NOSSA PARTE", font=ui_font(14, bold=True), fill=(240, 205, 120, 255))
    y += 22
    for wrapped in ours_lines:
        draw.text((46, y), wrapped, font=body, fill=(247, 220, 160, 255))
        y += 25

    hint = "← → ou Espaço: navegar   ·   F1 ou Esc: sair do tutorial"
    if auto_advance > 0:
        hint += f"   ·   auto: {auto_advance:.0f} s"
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

    def __init__(self, steps: tuple[TutorialStep, ...] = STEPS, start: int = 0,
                 auto_advance: float = 0.0) -> None:
        self.steps = steps
        self.index = min(max(int(start), 0), len(steps) - 1)
        self.auto_advance = max(0.0, float(auto_advance))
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
            self._image = render_card(self.step, self.index, self.total, self.auto_advance)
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
        if self.auto_advance > 0 and self._elapsed >= self.auto_advance:
            if self.index + 1 < self.total:
                self.next()
                self.apply(editor, camera)
                return
            self.auto_advance = 0.0      # parou no último
        demo = self.step.demo
        if camera is not None and demo == "rotate":
            camera.board_rotation = (camera.board_rotation + 18.0 * dt) % 360.0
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
        # o passo é interativo: começa na vista de topo (planta) e a tecla P cicla as três
        editor.set_view("topo")
        editor.status = "Vista: aperte P para ciclar isométrica → topo → perspectiva."

    def _demo_curves(self, editor, camera) -> None:
        editor.tool = "build"
        editor.brush_size = 2          # a estrada fica com 2 células e o portal com 5 de vão
        editor.set_view("isometrica")
        _select_texture(editor, "cobblestone")
        if self._is_demo(editor):
            # estrada em curva (P0, P1, P2) e o portal no fim dela
            editor.build_road((3, 0, 17), (10, 0, 11), (18, 0, 17), width=2)
            editor._build_arch((18, 0, 17))
            editor.status = "Estrada: B (3 cliques) · Portal: Shift+B · Vista de topo: P"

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
        ("stone_brick_wall[up=true,east=true,west=true]", (16, 1, 8)),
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
    # exatamente uma lanterna do Minecraft (item) e um bloco luminoso (cubo)
    lamp = by_block["lantern[hanging=false]"]
    lamp_material = project.base.add_material(
        VoxelMaterial((255, 255, 255), lamp.texture, lamp.light, lamp.block))
    project.base.set(5, 1, 13, lamp_material)
    glow = project.base.add_material(VoxelMaterial((255, 214, 140), "glowstone", 15))
    project.base.set(9, 1, 16, glow)
    # um objeto carimbado, não luminoso, para a translação e a rotação
    bench = VoxelObject((3, 1, 1), "banco", "object")
    wood = bench.add_material(VoxelMaterial((150, 110, 60), "oak_planks", 0))
    for x in range(3):
        bench.set(x, 0, 0, wood)
    project.add_object(bench, (12, 1, 14), 0, "banco")
    return project
