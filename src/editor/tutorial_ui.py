"""Capítulo de UI ao final do tutorial: menus reais, com dados isolados e cartão lateral."""
from __future__ import annotations

from pathlib import Path
import tempfile

import glfw
from PIL import Image, ImageDraw

from src.core.fonts import ui_font
from src.core.game_storage import Preferences, WorldLibrary
from src.interactive.game_menus import GameMenus
from src.rendering.hud_quad import HudQuad


def is_ui_step(tutorial):
    return bool(tutorial and tutorial.active and tutorial.step.demo.startswith("ui:"))


def wrap(text, font, width):
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    lines, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and draw.textlength(candidate, font=font) > width:
            lines.append(line)
            line = ""
        # Também limita palavras isoladas (caminhos, siglas e identificadores).
        while draw.textlength(word, font=font) > width:
            end = 1
            while end < len(word) and draw.textlength(word[:end + 1], font=font) <= width:
                end += 1
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:end])
            word = word[end:]
        line = (line + " " + word).strip()
    if line:
        lines.append(line)
    return lines


def card_layout(step, width, body):
    """Medição compartilhada com o desenho; cada linha inclui sua fonte e avanço."""
    rows = []
    def add(text, font, colour, indent=0, gap=4):
        for line in wrap(text, font, width - 40 - indent):
            rows.append((line, font, colour, indent, font.size + 7))
        rows.append(("", font, colour, 0, gap))
    add(step.title, ui_font(body + 6, heading=True, bold=True), (238, 232, 214), gap=10)
    add(step.summary, ui_font(body), (190, 202, 216), gap=8)
    for bullet in step.bullets:
        add("• " + bullet, ui_font(body), (214, 222, 232), gap=6)
    add("NOSSA PARTE", ui_font(14, bold=True), (240, 205, 120), gap=4)
    for line in step.ours:
        add(line, ui_font(body), (247, 220, 160), gap=4)
    return rows


def render_ui_card(step, index, total, width, max_height):
    body = 19
    while True:
        rows = card_layout(step, width, body)
        height = 52 + sum(row[4] for row in rows) + 74
        if height <= max_height or body <= 13:
            break
        body -= 1
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), 12,
                           fill=(15, 19, 26, 248), outline=(196, 150, 45), width=2)
    draw.text((20, 15), f"INTERFACE · {index + 1} / {total}", font=ui_font(14, bold=True),
              fill=(240, 205, 120))
    y = 52
    for line, font, colour, indent, advance in rows:
        draw.text((20 + indent, y), line, font=font, fill=colour)
        y += advance
    hint_font = ui_font(13)
    for line in wrap("Page Up/Down: navegar · F1/Esc: voltar ao editor", hint_font, width - 40):
        draw.text((20, y + 10), line, font=hint_font, fill=(150, 165, 185))
        y += 19
    return image


class TutorialUI:
    def __init__(self, window, create_gl=True):
        self.window = window
        self.temporary = tempfile.TemporaryDirectory(prefix="isometricon-tutorial-ui-")
        root = Path(self.temporary.name)
        self.menus = GameMenus("Demonstração da UI", Preferences(root / "preferences.json"),
                               WorldLibrary(root / "worlds"), create_gl=create_gl)
        self.menus.library.create("Bosque de demonstração", "329436")
        self.menus.library.create("Outra aventura", "42")
        self.quad = HudQuad() if create_gl else None
        self.index = None
        self.image_key = None
        self.capture = False

    def sync(self, tutorial):
        if self.index == tutorial.index:
            return
        self.index = tutorial.index
        self.menus.result = None
        page = tutorial.step.demo.partition(":")[2]
        if page == "settings":
            self.menus.go("welcome")
            self.menus.settings()
        else:
            self.menus.go(page)
        if page == "pause":
            worlds = self.menus.library.list()
            self.menus.world = worlds[0] if worlds else None
            self.capture = True

    def stage_size(self):
        return max(1, int(self.window.width * .68)), max(1, self.window.height)

    def inside(self):
        x, y = self.window.get_cursor_pos_framebuffer()
        w, h = self.stage_size()
        return 0 <= x < w and 0 <= y < h

    def key(self, key, action, mods, editor):
        self.sync(editor.tutorial)
        # As teclas da tela (setas, espaço e digitação) não avançam a apresentação.
        reserved = (glfw.KEY_PAGE_UP, glfw.KEY_PAGE_DOWN, glfw.KEY_HOME, glfw.KEY_END, glfw.KEY_F1)
        if key in reserved:
            self.menus._pressed = None
            return editor.handle_key(key, action, mods)
        if key == glfw.KEY_ESCAPE and not (self.menus.field or self.menus.capture):
            return editor.handle_key(key, action, mods)
        return self.menus.key(key, action, mods)

    def mouse(self, button, action):
        if action == glfw.RELEASE and not self.inside():
            self.menus._pressed = None
        elif self.inside() and button == glfw.MOUSE_BUTTON_LEFT:
            self.menus.mouse_button(*self.window.get_cursor_pos_framebuffer(), action)

    def cursor(self):
        if self.inside():
            self.menus.hover(*self.window.get_cursor_pos_framebuffer())

    def scroll(self, dy):
        if self.inside():
            self.menus.wheel(dy)

    def render(self, tutorial, wait=False):
        import OpenGL.GL as gl
        self.sync(tutorial)
        w, h = self.stage_size()
        fw, fh = self.window.width, self.window.height
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glViewport(0, 0, fw, fh)
        gl.glClearColor(.055, .070, .095, 1)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glViewport(0, 0, w, h)
        self.menus.prepare_background(wait=wait or self.capture)
        if self.capture:
            self.menus.landscape.draw(w, h, True)
            self.menus.capture_scene(w, h)
            self.capture = False
        if self.menus.result:
            action, world = self.menus.result
            self.menus.result = None
            if action == "play":
                self.menus.world = world
                self.menus.go("worlds")
                self.menus.message = "Mundo criado/aberto apenas para esta demonstração."
            else:
                self.menus.go("welcome")
        if self.menus.active:
            self.menus.render(w, h)
        else:
            self.menus.landscape.draw(w, h, False)
        gl.glViewport(0, 0, fw, fh)
        lw, lh = self.window.get_window_size()
        card_width = max(180, int(lw * .29))
        key = (tutorial.index, card_width, lh)
        if key != self.image_key:
            image = render_ui_card(tutorial.step, tutorial.index, tutorial.total, card_width, max(1, lh - 32))
            # Textura própria ao trocar o tamanho: não reaproveita alocação entre cartões.
            if self.quad.size != (0, 0):
                self.quad.delete()
                self.quad.shader.delete()
                self.quad = HudQuad()
            self.quad.set_image(image)
            self.image_key = key
        sx, sy = fw / max(lw, 1), fh / max(lh, 1)
        self.quad.draw(fw - (card_width + 16) * sx, 16 * sy, fw, fh,
                       size=(card_width * sx, self.quad.size[1] * sy))

    def close(self):
        self.menus.delete()
        if self.quad is not None:
            self.quad.delete()
            self.quad.shader.delete()
        self.temporary.cleanup()
