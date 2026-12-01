"""Auditoria de ângulos e luz do editor.

Gira o tabuleiro em ``--angles`` ângulos, desenha a cena pelo mesmo caminho do
editor (``MapEditor.render_world``, com plataforma, malhas, luzes pontuais e
destaque) e salva uma folha de contato em ``artifacts/`` para conferência
visual: nenhuma face pode sumir, nenhuma textura pode trocar de lugar e as
poças de luz têm de acompanhar as lâmpadas em todos os ângulos.

A garantia de que a luz acompanha o tabuleiro é um teste de unidade
(``tests/test_light_space.py``): ``apply_lights`` recebe o ``model`` da rotação,
e o ``main.py`` do mundo também passa o dele.

Uso::

    python scripts/audit_light_angles.py                          # demo
    python scripts/audit_light_angles.py --map saves/mapa.json    # um mapa salvo
    python scripts/audit_light_angles.py --angles 24 --out artifacts/luz.png
"""

import argparse
import math
import os
import sys

# Garante acesso aos módulos de 'src'
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PIL import Image, ImageDraw

from src.camera import IsometricCamera
from src.editor.map_editor import MapEditor
from src.editor.map_project import MapProject
from src.editor.voxel_object import VoxelMaterial, VoxelObject
from src.math import vec3

# A lâmpada da demo (uma só, num canto livre) para ver a poça de luz girar junto.
LAMP_CELL = (15, 1, 9)


def demo_map(path: str) -> str:
    """Um mapa pequeno com pisos, itens variados e lâmpadas para a varredura."""
    from src.editor.items import ITEMS

    project = MapProject(VoxelObject((24, 6, 18), "mapa", "map"), name="mapa")
    stone = project.base.add_material(VoxelMaterial((150, 150, 150), "stone", 0))
    for x in range(24):
        for z in range(18):
            project.base.set(x, 0, z, stone)
    by_block = {item.block: item for item in ITEMS}
    sample = ("stone_slab", "oak_stairs[facing=east]", "oak_fence[east=true,west=true]",
              "stone_brick_wall[up=true,east=true,west=true]", "cake", "poppy",
              "oak_door[facing=north,half=lower,open=false]",
              "cobblestone_wall[up=true,east=true,west=true]")
    for index, block in enumerate(sample):
        item = by_block[block]
        material = project.base.add_material(
            VoxelMaterial((255, 255, 255), item.texture, item.light, item.block))
        project.base.set(3 + (index % 4) * 3, 1, 3 + (index // 4) * 4, material)
    # uma única lâmpada, num canto livre: é ela que a checagem de luz procura
    item = by_block["lantern[hanging=false]"]
    material = project.base.add_material(
        VoxelMaterial((255, 255, 255), item.texture, item.light, item.block))
    project.base.set(*LAMP_CELL, material)
    return project.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Varredura de ângulos e luz do editor.")
    parser.add_argument("--map", default=None, help="mapa salvo; sem ele, monta uma demo")
    parser.add_argument("--angles", type=int, default=12, help="quantos ângulos (passo 360/N)")
    parser.add_argument("--out", default=os.path.join(PROJECT_ROOT, "artifacts", "light_angles.png"))
    parser.add_argument("--side", type=int, default=340, help="lado de cada quadro da folha")
    args = parser.parse_args()

    # imports com contexto OpenGL só depois do parse (o --help não abre janela)
    import OpenGL.GL as gl
    from src.core.window import Window
    from src.rendering.shader import Shader

    map_path = args.map or demo_map(os.path.join(PROJECT_ROOT, "artifacts", "angle_demo.json"))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)

    window = Window(900, 700, "Isometricon — ângulos e luz", vsync=False)
    gl.glViewport(0, 0, window.width, window.height)
    gl.glEnable(gl.GL_DEPTH_TEST)
    gl.glEnable(gl.GL_CULL_FACE)
    gl.glCullFace(gl.GL_BACK)
    gl.glFrontFace(gl.GL_CCW)
    gl.glClearColor(0.055, 0.07, 0.095, 1.0)

    shader = Shader(os.path.join(PROJECT_ROOT, "assets", "shaders", "world_textured.vert"),
                    os.path.join(PROJECT_ROOT, "assets", "shaders", "world_textured.frag"))
    # o que a sessão do editor define antes do laço
    shader.use()
    shader.set_vec3("u_LightDir", 0.5, 1.0, 0.7)
    shader.set_vec3("u_LightColor", 0.95, 0.95, 0.95)
    shader.set_vec3("u_AmbientColor", 0.38, 0.38, 0.40)

    camera = IsometricCamera(target=vec3(11.0, 2.6, 8.0), ortho_size=13.0, near=0.1, far=500.0)
    editor = MapEditor(camera=camera, map_path=map_path, create_gl=True)

    def readback():
        gl.glFinish()
        data = gl.glReadPixels(0, 0, window.width, window.height, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
        image = Image.frombytes("RGBA", (window.width, window.height), data)
        return image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")

    frames = []
    step = 360.0 / max(1, args.angles)
    for index in range(max(1, args.angles)):
        angle = index * step
        camera.board_rotation = angle
        camera.current_rotation = float(angle)
        projection = camera.get_projection_matrix(window.width, window.height)
        view = camera.get_view_matrix()
        model = camera.get_animated_model_matrix()

        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glViewport(0, 0, window.width, window.height)
        editor._lights_cache = None
        editor.render_world(shader, projection, view, model, time=angle * 0.05)
        image = readback()
        frames.append((angle, image.resize((args.side, args.side), Image.Resampling.LANCZOS)))

    columns = min(4, len(frames))
    rows = int(math.ceil(len(frames) / columns))
    sheet = Image.new("RGB", (args.side * columns, (args.side + 18) * rows), (14, 18, 26))
    draw = ImageDraw.Draw(sheet)
    for index, (angle, frame) in enumerate(frames):
        column, row = index % columns, index // columns
        x, y = column * args.side, row * (args.side + 18)
        sheet.paste(frame, (x, y + 18))
        draw.text((x + 6, y + 3), f"{angle:.0f}°", fill=(235, 225, 200))
    sheet.save(args.out)

    print(f"{len(frames)} ângulos em {args.out} ({sheet.size[0]}x{sheet.size[1]})")

    editor.delete()
    shader.delete()
    window.close()


if __name__ == "__main__":
    main()
