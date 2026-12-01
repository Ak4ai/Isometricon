"""Continuidade do tutorial e legibilidade das telas de UI acrescentadas."""
from types import SimpleNamespace
from pathlib import Path

import glfw
import pytest
from PIL import Image, ImageDraw

from src.editor.tutorial import EDITOR_STEPS, UI_STEPS, STEPS, Tutorial
from src.editor.tutorial_ui import TutorialUI, is_ui_step, render_ui_card, card_layout


def test_ui_follows_the_original_editor_sequence():
    assert len(EDITOR_STEPS) == 14
    assert tuple(s.key for s in EDITOR_STEPS) == (
        "intro", "primitivas", "cores", "translacao", "escala", "rotacao", "projecoes",
        "curvas", "superficies", "iluminacao", "sombra", "brilho", "particulas", "fim")
    assert STEPS[:14] == EDITOR_STEPS
    assert STEPS[14:] == UI_STEPS
    tutorial = Tutorial(start=13)
    assert not is_ui_step(tutorial)
    tutorial.next()
    assert is_ui_step(tutorial)
    tutorial.prev()
    assert not is_ui_step(tutorial)
    tutorial.close()
    assert not is_ui_step(tutorial)


@pytest.mark.parametrize("size", [(1024, 640), (1280, 720), (1920, 1080)])
def test_ui_cards_fit_and_have_readable_lines(size):
    width, height = size
    card_width = int(width * .29)
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for index, step in enumerate(UI_STEPS, 14):
        image = render_ui_card(step, index, len(STEPS), card_width, height - 32)
        assert image.height <= height - 32, (size, step.key, image.height)
        body = 19
        while 52 + sum(r[4] for r in card_layout(step, card_width, body)) + 74 > height - 32 and body > 13:
            body -= 1
        assert body >= 16, (step.key, size, body)
        for text, font, _, indent, _ in card_layout(step, card_width, body):
            assert draw.textlength(text, font=font) <= card_width - 40 - indent


def test_demo_data_and_menu_keys_are_separate_from_editor():
    demo = TutorialUI(SimpleNamespace(width=1280, height=720), create_gl=False)
    root = Path(demo.temporary.name)
    try:
        tutorial = Tutorial(start=16)  # criação de mundo
        demo.sync(tutorial)
        assert demo.menus.page == "create"
        assert demo.menus.preferences.path.is_relative_to(root)
        assert demo.menus.library.directory.is_relative_to(root)
        assert len(demo.menus.library.list()) == 2
        demo.menus.activate("field:name")
        for char in "Mundo da UI":
            demo.menus.char(ord(char))
        editor = SimpleNamespace(tutorial=tutorial, handle_key=lambda k, a, m: tutorial.key(k, a))
        demo.key(glfw.KEY_SPACE, glfw.PRESS, 0, editor)
        assert tutorial.index == 16  # espaço no campo não avança o roteiro
        demo.key(glfw.KEY_PAGE_DOWN, glfw.PRESS, 0, editor)
        assert tutorial.index == 17
        demo.sync(tutorial)
        assert demo.menus.page == "settings"
        demo.menus.activate("apply")
        assert demo.menus.preferences.path.exists()
    finally:
        demo.close()
    assert not root.exists()
