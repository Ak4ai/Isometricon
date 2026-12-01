"""Controlador do editor de mapa/objetos voxel (modo ``--map-editor``).

O editor é aditivo ao motor: usa a mesma câmera, o mesmo shader iluminado e o
mesmo ``TexturedMesh``. A plataforma tem shader próprio; o mapa tem um volume
base editável e uma lista de construções independentes (mover/rotacionar/
duplicar/excluir).
"""

from __future__ import annotations

import colorsys
import math
import os
import time
from pathlib import Path
from typing import Optional

import glfw
import numpy as np
import OpenGL.GL as gl
from PIL import Image

from src.camera import IsometricCamera
from src.editor.editor_hud import TABS, EditorHud
from src.editor.export_dialog import ExportDialog
from src.editor.lighting import apply_lights, collect_lights
from src.editor.map_project import MapProject, PlacedObject
from src.editor.material_atlas import MaterialAtlas
from src.editor.object_mesher import ObjectMeshData, build_mesh_data
from src.editor.items import ITEMS, label_for
from src.editor.object_names import EXPORT_OBJECTS, object_library_paths, slugify
from src.editor.particles import MAX_PARTICLES, ParticleRenderer, ParticleSystem
from src.editor.shadows import EditorShadows
from src.editor.tutorial import Tutorial, build_demo_project
from src.editor.platform import PlatformRenderer
from src.editor.selection import SelectionBoxRenderer
from src.editor.voxel_object import MAX_DIM, VoxelMaterial, VoxelObject
from src.interaction import raycast_voxels, screen_to_world_ray
from src.interactive.highlight import BlockHighlightRenderer
from src.math import mat4_translate, vec3
from src.rendering.mesh import TexturedMesh
from src.world import BlockType
from src.world.light_blocks import light_for_block

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = ("build", "paint", "stamp", "select")
TOOL_LABELS = {"build": "Construir", "erase": "Apagar", "paint": "Pintar",
               "stamp": "Carimbar", "select": "Selecionar"}
PALETTE = (
    ("Branco", (245, 245, 245)),
    ("Cinza", (150, 150, 150)),
    ("Preto", (35, 35, 35)),
    ("Vermelho", (205, 55, 55)),
    ("Laranja", (235, 135, 45)),
    ("Amarelo", (235, 205, 65)),
    ("Verde", (65, 165, 80)),
    ("Ciano", (55, 180, 190)),
    ("Azul", (55, 95, 205)),
    ("Roxo", (135, 70, 190)),
    ("Rosa", (225, 110, 165)),
    ("Marrom", (125, 85, 55)),
    ("Azul-claro", (120, 180, 240)),
    ("Verde-claro", (150, 220, 130)),
    ("Bege", (215, 195, 160)),
    ("Vinho", (120, 35, 60)),
)
MAX_UNDO = 50
MAX_BRUSH = 8
CLICK_COOLDOWN = 0.20
DRAG_ARM_DELAY = 0.14
DRAG_DISTANCE = 6.0
MAX_GRID_SPACING = 8
ARCH_SEGMENTS = 64          # amostras da curva de Bézier do arco (tecla B)
ROAD_SAMPLES = 72           # amostras da curva da estrada (B, 3 cliques)
ARCH_LEG = 2                # altura das pernas do portal antes do semicírculo
TEXTURE_FILTERS = ("Todas", "Luz", "Pedra", "Madeira", "Concreto", "Natureza", "Favoritas")
TEXTURE_CATEGORY = {
    # luz: o mesmo nome de bloco que `src/world/light_blocks.py` reconhece, então
    # a textura já liga a emissão (ver _sync_light_with_texture)
    "lantern": "Luz", "soul_lantern": "Luz", "torch": "Luz", "soul_torch": "Luz",
    "glowstone": "Luz", "sea_lantern": "Luz", "shroomlight": "Luz", "jack_o_lantern": "Luz",
    "redstone_lamp_on": "Luz", "end_rod": "Luz", "campfire_log_lit": "Luz", "candle_lit": "Luz",
    # construção
    "stone": "Pedra", "cobblestone": "Pedra", "stone_bricks": "Pedra", "sandstone": "Pedra",
    "quartz_block_side": "Pedra", "deepslate_tiles": "Pedra",
    "oak_planks": "Madeira", "spruce_planks": "Madeira", "oak_log": "Madeira", "bookshelf": "Madeira",
    "white_concrete": "Concreto", "red_concrete": "Concreto", "blue_concrete": "Concreto",
    "yellow_concrete": "Concreto", "green_concrete": "Concreto", "black_concrete": "Concreto",
    "dirt": "Natureza", "grass_block_side": "Natureza", "hay_block_side": "Natureza",
}


def _display_path(path: str) -> str:
    """Caminho curto e legível para o HUD, relativo à raiz do projeto."""
    try:
        relative = os.path.relpath(os.path.abspath(path), PROJECT_ROOT)
    except ValueError:
        relative = os.path.abspath(path)
    return relative.replace(os.sep, "/")


class _ObjectProvider:
    """VoxelLookup do projeto inteiro (base + objetos colocados)."""

    def __init__(
        self, project: MapProject) -> None:
        self.project = project

    def get_block_at(self, x: int, y: int, z: int) -> BlockType:
        return BlockType.STONE if self.project.occupied(x, y, z) else BlockType.AIR


class MapEditor:
    def __init__(
        self,
        camera: IsometricCamera | None = None,
        map_path: str | None = None,
        create_gl: bool = True,
        library_dir: str | None = None,
        shadows_compat: bool | None = None,
    ) -> None:
        self.create_gl = bool(create_gl)
        self.particles = ParticleSystem()
        self.particle_renderer = ParticleRenderer() if self.create_gl else None
        self.particles_enabled = True
        self._ember_timer = 0.0
        # sombra do sol: o mesmo SunShadowRenderer do jogo sobre uma janela montada do projeto
        self.shadows = EditorShadows(shadows_compat) if self.create_gl else None
        self.shadows_enabled = True
        self._shadows_dirty = True
        self._shadows_cooldown = 0.0
        # vistas (P): isométrica, topo (planta) e perspectiva
        self.view_mode = "isometrica"
        # estrada/portal (B): 3 cliques (P0, P1, P2) desenham a curva; Shift+B é o portal
        self.curve_mode: str | None = None
        self.curve_points: list[tuple[int, int, int]] = []
        self.road_direction = (1, 0)       # último sentido da estrada (orienta o portal)
        self.curve_preview_mesh = None
        self._curve_preview_key = None
        # modo tutorial: cartão sobre o canvas, dicas por critério e demonstração ao vivo
        self.tutorial: Tutorial | None = None
        self.tutorial_quad = None
        self._tutorial_image = None
        self.camera = camera
        self.save_path = os.path.abspath(map_path or os.path.join(PROJECT_ROOT, "saves", "mapa.json"))
        self.export_dir = EXPORT_OBJECTS
        self.export_path = os.path.join(EXPORT_OBJECTS, "objeto.json")
        self.library_dir = os.path.abspath(library_dir or os.path.join(PROJECT_ROOT, "assets", "objects"))
        self.project = MapProject(VoxelObject((16, 16, 16), "mapa", "map"), name="mapa")
        self._sync_aliases()
        self.atlas = MaterialAtlas(create_gl=self.create_gl)
        self.platform = PlatformRenderer() if self.create_gl else None
        self.highlight = BlockHighlightRenderer() if self.create_gl else None
        self.selection_box = SelectionBoxRenderer() if self.create_gl else None
        self.hud = EditorHud() if self.create_gl else None
        self.export_dialog = ExportDialog() if self.create_gl else None
        self.mesh: TexturedMesh | None = None
        self.object_meshes: list[tuple[PlacedObject, TexturedMesh | None, ObjectMeshData]] = []
        self.mesh_data: ObjectMeshData = ObjectMeshData(np.empty((0, 11), np.float32), np.empty(0, np.uint32), 0)
        self.preview_mesh: TexturedMesh | None = None
        self.preview_data: ObjectMeshData = self.mesh_data
        self.cursor_preview_mesh: TexturedMesh | None = None
        self.cursor_preview_data: ObjectMeshData = self.mesh_data
        self.tool = "build"
        self.object_name = "objeto"
        self.name_mode = False
        self.name_buffer = ""
        self.name_replace = False
        self.colour_index = 0
        self.custom_colour: tuple[int, int, int] | None = None
        self.current_light = 0
        self.hsv = (0.0, 0.0, 1.0)
        self.recent_colours: list[tuple[int, int, int]] = []
        self.active_tab = "colors"
        self.texture_index = 0
        self.item_index = 0
        self.current_item = ""        # bloco parcial do Minecraft (laje, tocha, planta); vazio = cubo
        self.texture_filter = "Todas"
        self.texture_search = ""
        self.search_mode = False
        self.search_buffer = ""
        self.search_replace = False
        self.favourite_textures: set[str] = set()
        self.hover_texture = ""
        self.texture_thumbs: list[tuple[str, Image.Image]] = []
        for index, name in enumerate(self.atlas.tile_names):
            column, row = index % self.atlas.GRID_COLS, index // self.atlas.GRID_COLS
            tile = self.atlas.atlas_image.crop((
                column * self.atlas.TILE_SIZE, row * self.atlas.TILE_SIZE,
                (column + 1) * self.atlas.TILE_SIZE, (row + 1) * self.atlas.TILE_SIZE,
            )).resize((38, 38), Image.Resampling.NEAREST).convert("RGBA")
            self.texture_thumbs.append((name, tile))
        thumbs = dict(self.texture_thumbs)
        self.item_thumbs: list[tuple[int, str, Image.Image]] = [
            (index, item.label,
             thumbs.get(item.texture) or thumbs.get("white_concrete") or self.texture_thumbs[0][1])
            for index, item in enumerate(ITEMS)
        ]
        self.brush_size = 1
        self.grid_spacing = 1
        self.cursor: tuple[int, int, int] | None = None
        self.cursor_normal: tuple[int, int, int] = (0, 1, 0)
        self.stamp: VoxelObject | None = None
        self.stamp_name = ""
        self.stamp_rotation = 0
        self.selected_index: int | None = None
        self.stamp_valid: bool | None = None
        self.library_index = -1
        self.library_open = False
        self.library_cursor = 0
        self.library_pending_delete: str | None = None
        self.status = "Clique na plataforma para construir. Tab troca a ferramenta."
        self.show_grid = True
        self.click_pending = False
        self.dragging = False
        self._last_drag_cell: tuple[int, int, int] | None = None
        self._press_mouse: tuple[float, float] | None = None
        self._press_time = 0.0
        self._drag_armed = False
        self._last_drag_mouse: tuple[float, float] | None = None
        self._last_click_time = 0.0
        self.hit_block: tuple[int, int, int] | None = None
        self.hud_drag = False
        self.last_mouse: tuple[float, float] | None = None
        self.last_mouse_window: tuple[float, float] | None = None
        self.hex_mode = False
        self.hex_buffer = ""
        self.pending_shrink: tuple[tuple[int, int, int], int] | None = None
        self.exit_pending = False
        self.exit_requested = False
        self.dirty = False
        self.undo_stack: list[MapProject] = []
        self.redo_stack: list[MapProject] = []
        self._lights_cache = None
        self._mesh_dirty = True
        self._preview_dirty = True
        self._cursor_preview_dirty = True
        if map_path and os.path.exists(map_path):
            try:
                self.project = MapProject.load(map_path)
                self._sync_aliases()
                self.status = f"Mapa carregado: {os.path.basename(map_path)}"
            except Exception as exc:
                self.status = f"Falha ao carregar mapa: {exc}"
        if camera is not None:
            self.bind_camera(camera)
        self._rebuild_meshes()
        self._rebuild_preview()
        self._rebuild_cursor_preview()
        self._update_hud()

    # ------------------------------------------------------------------
    # Aliases e estado
    # ------------------------------------------------------------------
    def load_project(self, project: MapProject, message: str = "Projeto carregado.") -> None:
        """Troca o mapa inteiro (o tutorial usa para abrir a cena de demonstração)."""
        self.project = project
        self._sync_aliases()
        self.selected_index = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._lights_cache = None
        self._shadows_dirty = True
        self.cursor = None
        self.curve_mode = None
        self.curve_points = []
        self._clear_curve_preview()
        if self.camera is not None:
            self.bind_camera(self.camera)   # enquadra o volume novo
        self._after_change(message)

    def _sync_aliases(self) -> None:
        self.map = self.project.base
        self.objects = self.project.objects

    @property
    def grid_size(self) -> tuple[int, int, int]:
        return self.project.size

    @property
    def selected(self) -> PlacedObject | None:
        if self.selected_index is None or not 0 <= self.selected_index < len(self.objects):
            return None
        return self.objects[self.selected_index]

    @property
    def colour(self) -> tuple[int, int, int]:
        return self.custom_colour if self.custom_colour is not None else PALETTE[self.colour_index][1]

    @property
    def colour_name(self) -> str:
        return "Personalizada" if self.custom_colour is not None else PALETTE[self.colour_index][0]

    @property
    def texture(self) -> str:
        return self.atlas.tile_names[self.texture_index]

    def bind_camera(self, camera: IsometricCamera) -> None:
        self.camera = camera
        width, height, depth = self.project.size
        camera.target = vec3(width / 2.0, height * 0.35, depth / 2.0)
        camera.ortho_size = max(width, depth, height * 1.1) * 0.95

    def current_material(self) -> VoxelMaterial:
        return VoxelMaterial(self.colour, self.texture, self.current_light, self.current_item)

    # ------------------------------------------------------------------
    # Histórico
    # ------------------------------------------------------------------
    def _push_undo(self) -> None:
        self.undo_stack.append(self.project.copy())
        if len(self.undo_stack) > MAX_UNDO:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _restore(self, project: MapProject) -> None:
        before = self.project.size
        self.project = project
        self._sync_aliases()
        self.selected_index = min(self.selected_index, len(self.objects) - 1) if self.selected_index is not None and self.objects else None
        self._after_change("")
        if self.camera is not None and self.project.size != before:
            self.bind_camera(self.camera)
        self._mesh_dirty = True

    def undo(self) -> bool:
        if not self.undo_stack:
            self.status = "Nada para desfazer."
            return False
        self.redo_stack.append(self.project.copy())
        self._restore(self.undo_stack.pop())
        self.status = "Desfeito."
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            self.status = "Nada para refazer."
            return False
        self.undo_stack.append(self.project.copy())
        self._restore(self.redo_stack.pop())
        self.status = "Refeito."
        return True

    def _after_change(self, message: str) -> None:
        self._shadows_dirty = True
        if message:
            self.status = message
        self.dirty = True
        self._mesh_dirty = True
        self._cursor_preview_dirty = True
        self._lights_cache = None
        self._update_hud()

    # ------------------------------------------------------------------
    # Malhas
    # ------------------------------------------------------------------
    def _make_mesh(self, data: ObjectMeshData) -> TexturedMesh | None:
        if not self.create_gl or not data.vertex_count:
            return None
        return TexturedMesh(data.vertices.flatten(), data.indices)

    def _rebuild_meshes(self) -> None:
        self.mesh_data = build_mesh_data(self.map, self.atlas)
        if self.mesh is not None:
            self.mesh.delete()
        self.mesh = self._make_mesh(self.mesh_data)
        for _, mesh, _ in self.object_meshes:
            if mesh is not None:
                mesh.delete()
        self.object_meshes = []
        for placed in self.objects:
            data = build_mesh_data(placed.rendered_object(), self.atlas)
            self.object_meshes.append((placed, self._make_mesh(data), data))
        self._mesh_dirty = False

    def _rebuild_preview(self) -> None:
        if self.preview_mesh is not None:
            self.preview_mesh.delete()
            self.preview_mesh = None
        if self.stamp is None:
            self.preview_data = ObjectMeshData(np.empty((0, 11), np.float32), np.empty(0, np.uint32), 0)
            self._preview_dirty = False
            return
        rotated = self.stamp.rotated_y(self.stamp_rotation)
        self.preview_data = build_mesh_data(rotated, self.atlas)
        self.preview_mesh = self._make_mesh(self.preview_data)
        self._preview_dirty = False

    def _rebuild_cursor_preview(self) -> None:
        if self.cursor_preview_mesh is not None:
            self.cursor_preview_mesh.delete()
            self.cursor_preview_mesh = None
        tiny = VoxelObject((1, 1, 1), "preview", "object")
        tiny.set(0, 0, 0, tiny.add_material(self.current_material()))
        self.cursor_preview_data = build_mesh_data(tiny, self.atlas)
        self.cursor_preview_mesh = self._make_mesh(self.cursor_preview_data)
        self._cursor_preview_dirty = False

    def update(self, dt: float = 0.0) -> None:
        if self._mesh_dirty:
            self._rebuild_meshes()
        if self._preview_dirty:
            self._rebuild_preview()
        if self._cursor_preview_dirty:
            self._rebuild_cursor_preview()
        self._update_curve_preview()
        self._update_particles(float(dt))
        if self.tutorial is not None and self.tutorial.active:
            self.tutorial.update(float(dt), self, self.camera)
        self._update_hud()

    def _refresh_shadows(self, shader, model) -> None:
        """Refaz a janela de sombra quando o projeto muda (com folga entre reconstruções)."""
        if self.shadows is None:
            return
        if not self.shadows_enabled:
            EditorShadows.disable(shader)
            return
        self._shadows_cooldown = max(0.0, self._shadows_cooldown - 0.016)
        if self._shadows_dirty and self._shadows_cooldown <= 0.0:
            self.shadows.update(self.project, shader)
            self._shadows_dirty = False
            self._shadows_cooldown = 0.2
        self.shadows.apply(shader, model)

    def toggle_shadows(self) -> bool:
        self.shadows_enabled = not self.shadows_enabled
        self._shadows_dirty = True
        self.status = "Sombra do sol: " + ("ligada." if self.shadows_enabled else "desligada.")
        self._update_hud()
        return self.shadows_enabled

    def _update_particles(self, dt: float) -> None:
        """Atualiza e solta brasas das lâmpadas (a luz pontual é o emissor)."""
        if not self.particles_enabled:
            return
        self.particles.update(dt)
        if dt <= 0.0 or not self._lights_cache:
            return
        self._ember_timer -= dt
        if self._ember_timer > 0.0:
            return
        self._ember_timer = 0.075
        if len(self.particles.particles) >= MAX_PARTICLES:
            return
        import random
        light = random.choice(list(self._lights_cache))
        self.particles.ember(light.position, light.color, 1)

    def emit_dust(self, cell: tuple[int, int, int], colour: tuple[int, int, int] | None = None) -> None:
        """Poeira de um voxel que acabou de entrar ou sair (chamada pela construção)."""
        if not self.particles_enabled:
            return
        base = colour or self.colour
        self.particles.dust((cell[0] + 0.5, cell[1] + 0.5, cell[2] + 0.5),
                            (base[0] / 255.0, base[1] / 255.0, base[2] / 255.0), 8)

    # ------------------------------------------------------------------
    # Picking
    # ------------------------------------------------------------------
    def update_cursor(self, mouse_x: float, mouse_y: float, width: int, height: int,
                      view: np.ndarray, projection: np.ndarray, model: np.ndarray,
                      mouse_window: tuple[float, float] | None = None,
                      viewport: tuple[int, int, int, int] | None = None) -> None:
        self.last_mouse = (float(mouse_x), float(mouse_y))
        if mouse_window is not None:
            self.last_mouse_window = (float(mouse_window[0]), float(mouse_window[1]))
        else:
            try:
                context = glfw.get_current_context()
                self.last_mouse_window = glfw.get_cursor_pos(context) if context is not None else None
            except Exception:
                self.last_mouse_window = None
        if viewport is not None:
            vx, vy, vw, vh = viewport
            if not (vx <= mouse_x < vx + vw and vy <= mouse_y < vy + vh):
                self.hit_block = None
                self.cursor = None
                self.stamp_valid = None
                return
            mouse_x -= vx
            mouse_y -= vy
            width, height = vw, vh
        ray = screen_to_world_ray(mouse_x, mouse_y, width, height, view, projection, model)
        hit = raycast_voxels(ray, _ObjectProvider(self.project), max_distance=512.0)
        self.hit_block = hit.block if hit is not None else None
        active_tool = self._mouse_button_tool()
        if active_tool == "select":
            self.cursor = hit.block if hit is not None else None
            self.cursor_normal = hit.normal if hit is not None else (0, 1, 0)
            return
        target: tuple[int, int, int] | None = None
        if hit is not None:
            self.cursor_normal = hit.normal
            if active_tool in ("erase", "paint"):
                target = hit.block
            else:
                target = (hit.block[0] + hit.normal[0], hit.block[1] + hit.normal[1],
                          hit.block[2] + hit.normal[2])
        else:
            self.cursor_normal = (0, 1, 0)
            if abs(float(ray.direction[1])) > 1e-6:
                distance = -float(ray.origin[1]) / float(ray.direction[1])
                if distance >= 0.0:
                    point = ray.origin + ray.direction * distance
                    x, z = math.floor(float(point[0])), math.floor(float(point[2]))
                    if 0 <= x < self.project.size[0] and 0 <= z < self.project.size[2]:
                        target = (x, 0, z)
        if target is not None and not self.map.in_bounds(*target):
            target = None
        self.cursor = target
        self.stamp_valid = None
        if self.tool == "stamp" and self.stamp is not None and target is not None:
            bounds = PlacedObject(self.stamp, target, self.stamp_rotation).bounds()
            if bounds is None:
                self.stamp_valid = False
            else:
                low, high = bounds
                self.stamp_valid = not (
                    high[0] < 0 or high[1] < 0 or high[2] < 0
                    or low[0] >= self.project.size[0]
                    or low[1] >= self.project.size[1]
                    or low[2] >= self.project.size[2]
                )

    # ------------------------------------------------------------------
    # Células / edição
    # ------------------------------------------------------------------
    def _brush_cells(self) -> list[tuple[int, int, int]]:
        if self.cursor is None:
            return []
        half = self.brush_size // 2
        start = -half
        end = start + self.brush_size
        cells = []
        for dx in range(start, end):
            for dy in range(start, end):
                for dz in range(start, end):
                    cell = (self.cursor[0] + dx, self.cursor[1] + dy, self.cursor[2] + dz)
                    if self.map.in_bounds(*cell):
                        cells.append(cell)
        return cells

    def _place_blocks(self) -> bool:
        cells = [cell for cell in self._brush_cells() if not self.project.occupied(*cell)]
        if not cells:
            self.status = "As células já estão ocupadas."
            return False
        self._push_undo()
        material = self.map.add_material(self.current_material())
        for cell in cells:
            self.map.set(*cell, material)
        self.emit_dust(cells[0])
        self._after_change(f"{len(cells)} voxel(is) criado(s).")
        return True

    def _destroy_blocks(self) -> bool:
        cells = [cell for cell in self._brush_cells()
                 if self.map.in_bounds(*cell) and self.map.get(*cell) >= 0]
        if not cells:
            self.status = "Não há voxel da base para apagar."
            return False
        self._push_undo()
        for cell in cells:
            self.map.clear(*cell)
        self.emit_dust(cells[0])
        self._after_change(f"{len(cells)} voxel(is) removido(s).")
        return True

    def stamp_curve(self) -> bool:
        """Carimba um arco de voxels a partir de uma curva de Bézier quadrática.

        Os três pontos de controle ficam na base: extremos a ``raio`` do cursor e
        o de cima duas vezes mais alto. É a demonstração de curva do editor (as
        amostras viram voxels); ``B`` repete no cursor atual.
        """
        if self.cursor is None:
            self.status = "Nenhuma célula sob o cursor."
            return False
        x0, y0, z0 = self.cursor
        radius = max(2, min(6, self.brush_size * 2))
        controls = ((x0 - radius, y0), (x0, y0 + radius * 2), (x0 + radius, y0))
        cells: list[tuple[int, int, int]] = []
        for step in range(ARCH_SEGMENTS + 1):
            t = step / ARCH_SEGMENTS
            px = ((1 - t) ** 2 * controls[0][0] + 2 * (1 - t) * t * controls[1][0]
                  + t * t * controls[2][0])
            py = ((1 - t) ** 2 * controls[0][1] + 2 * (1 - t) * t * controls[1][1]
                  + t * t * controls[2][1])
            cell = (int(round(px)), int(round(py)), z0)
            if self.map.in_bounds(*cell) and not self.project.occupied(*cell):
                cells.append(cell)
        cells = list(dict.fromkeys(cells))
        if not cells:
            self.status = "O arco não cabe aqui."
            return False
        self._push_undo()
        material = self.map.add_material(self.current_material())
        for cell in cells:
            self.map.set(*cell, material)
        self._after_change(f"Arco de Bézier: {len(cells)} voxels.")
        return True

    def apply_current_tool(self, tool_override: str | None = None) -> bool:
        if self.cursor is None:
            self.status = "Nenhuma célula sob o cursor."
            return False
        active = tool_override or self.tool
        if active == "select":
            index = self.project.object_at(*self.cursor)
            self.selected_index = index
            self.status = "Objeto selecionado." if index is not None else "Nenhum objeto aqui."
            return index is not None
        if active == "build":
            return self._place_blocks()
        if active == "erase":
            return self._destroy_blocks()
        if active == "paint":
            cells = [cell for cell in self._brush_cells()
                     if self.map.in_bounds(*cell) and self.map.get(*cell) >= 0]
            if not cells:
                self.status = "Não há voxel da base para pintar."
                return False
            self._push_undo()
            material = self.map.add_material(self.current_material())
            for cell in cells:
                self.map.set(*cell, material)
            self._after_change(f"{len(cells)} voxel(is) pintado(s).")
            return True
        if active == "stamp":
            if self.stamp is None:
                self._load_next_library()
            if self.stamp is None:
                self.status = "Nenhum objeto na biblioteca. Use F2 para exportar um."
                return False
            bounds = PlacedObject(self.stamp, self.cursor, self.stamp_rotation).bounds()
            if bounds is None:
                self.status = "Objeto vazio."
                return False
            (low, high) = bounds
            if high[0] < 0 or high[1] < 0 or high[2] < 0 or low[0] >= self.project.size[0] or low[1] >= self.project.size[1] or low[2] >= self.project.size[2]:
                self.status = "O objeto começa fora da grade."
                return False
            self._push_undo()
            placed = self.project.add_object(self.stamp, self.cursor, self.stamp_rotation, Path(self.stamp_name).stem)
            self.selected_index = len(self.objects) - 1
            self._after_change(
                f"{placed.object.voxel_count} voxels de {placed.name} colocados. "
                "Botão direito ou Delete remove.")
            return True
        return False

    # ------------------------------------------------------------------
    # Objeto selecionado
    # ------------------------------------------------------------------
    def _move_selected(self, dx: int, dy: int, dz: int) -> bool:
        placed = self.selected
        if placed is None:
            self.status = "Selecione um objeto primeiro."
            return False
        self._push_undo()
        placed.position = (placed.position[0] + dx, placed.position[1] + dy, placed.position[2] + dz)
        self._after_change("Objeto movido.")
        return True

    def _rotate_selected(self) -> bool:
        placed = self.selected
        if placed is None:
            return False
        self._push_undo()
        placed.rotation = (placed.rotation + 1) % 4
        self._after_change("Objeto rotacionado.")
        return True

    def _duplicate_selected(self) -> bool:
        placed = self.selected
        if placed is None:
            return False
        self._push_undo()
        copy = placed.copy()
        copy.position = (copy.position[0] + 1, copy.position[1], copy.position[2] + 1)
        self.objects.append(copy)
        self.selected_index = len(self.objects) - 1
        self._after_change("Objeto duplicado.")
        return True

    def _delete_object_at_cursor(self, position: tuple[int, int, int] | None = None) -> bool:
        """Remove o objeto carimbado sob o cursor, sem trocar de ferramenta."""
        target = position if position is not None else self.cursor
        if target is None:
            self.status = "Aponte para um objeto carimbado para remover."
            return False
        index = self.project.object_at(*target)
        if index is None:
            self.status = "Não há objeto carimbado neste ponto."
            return False
        self._push_undo()
        self.project.remove_object(index)
        self.selected_index = None
        self._after_change("Objeto carimbado removido.")
        return True

    def _delete_selected(self) -> bool:
        if self.selected_index is None:
            return self._delete_object_at_cursor()
        self._push_undo()
        self.project.remove_object(self.selected_index)
        self.selected_index = None
        self._after_change("Objeto excluído.")
        return True

    # ------------------------------------------------------------------
    # Mouse / teclado
    # ------------------------------------------------------------------
    def _remember_colour(self, colour: tuple[int, int, int]) -> None:
        colour = tuple(int(max(0, min(255, channel))) for channel in colour)
        self.recent_colours = [colour] + [item for item in self.recent_colours if item != colour]
        del self.recent_colours[8:]

    def _set_custom_rgb(self, colour: tuple[int, int, int], remember: bool = True) -> None:
        self.custom_colour = tuple(int(channel) for channel in colour)
        self.hsv = colorsys.rgb_to_hsv(*(channel / 255.0 for channel in self.custom_colour))
        self.active_tab = "colors"
        if remember:
            self._remember_colour(self.custom_colour)
        self._cursor_preview_dirty = True

    def select_colour(self, index: int) -> bool:
        if not 0 <= int(index) < len(PALETTE):
            return False
        self.colour_index = int(index)
        self.custom_colour = None
        rgb = PALETTE[self.colour_index][1]
        self.hsv = colorsys.rgb_to_hsv(*(channel / 255.0 for channel in rgb))
        self._remember_colour(rgb)
        self.active_tab = "colors"
        self._cursor_preview_dirty = True
        self.status = f"Cor: {PALETTE[self.colour_index][0]}."
        self._update_hud()
        return True

    def _texture_light(self, texture: str) -> int:
        """O nível de luz que a textura emite (0 se ela não é de um bloco luminoso).

        O nome da textura é o nome do bloco do Minecraft, então ``light_blocks``
        (o mesmo mapa que o mundo usa nas construções) resolve lanterna, tocha,
        glowstone, vela etc.
        """
        # as variantes "_sprite" do atlas (lanterna/tocha/vela com alpha) são o mesmo
        # bloco luminoso para efeito de luz: escolher a textura também acende
        base = texture[:-7] if texture.endswith("_sprite") else texture
        found = light_for_block(base)
        return int(found[0]) if found is not None else 0

    def _sync_light_with_texture(self) -> None:
        """Ao escolher a textura, o material já nasce emissivo se ela for de luz.

        ``L`` continua alternando manualmente (0/15) depois da escolha.
        """
        level = self._texture_light(self.texture)
        self.current_light = level
        return level

    def select_texture(self, index: int) -> bool:
        if not 0 <= int(index) < len(self.atlas.tile_names):
            return False
        self.texture_index = int(index)
        self.current_item = ""       # escolher textura na aba Texturas volta ao cubo cheio
        self.active_tab = "textures"
        self._cursor_preview_dirty = True
        level = self._sync_light_with_texture()
        self.status = f"Textura: {self.texture}." + (f" Luz: {level}." if level else "")
        self._update_hud()
        return True

    def select_item(self, index: int) -> bool:
        """Escolhe um item da aba Itens: a forma vem do bloco do Minecraft do catálogo."""
        if not 0 <= int(index) < len(ITEMS):
            return False
        item = ITEMS[int(index)]
        if self.current_item == item.block:
            # clicar no item já escolhido desfaz: volta ao cubo cheio com a textura atual
            return self.select_texture(self.texture_index)
        self.item_index = int(index)
        self.current_item = item.block
        self.current_light = item.light
        if item.texture in self.atlas.tile_names:
            self.texture_index = self.atlas.tile_names.index(item.texture)
        self.active_tab = "items"
        self._cursor_preview_dirty = True
        self.status = f"Item: {item.label}." + (f" Luz: {self.current_light}." if self.current_light else "")
        self._update_hud()
        return True

    def item_entries(self) -> list[tuple[int, str, Image.Image]]:
        """Os cartões da aba Itens: (índice, rótulo, miniatura da textura)."""
        return list(self.item_thumbs)

    def item_name(self) -> str:
        return label_for(self.current_item) or "cubo cheio"

    def texture_entries(self) -> list[tuple[int, str, Image.Image]]:
        entries = []
        query = self.texture_search.strip().lower()
        for index, (name, thumb) in enumerate(self.texture_thumbs):
            category_ok = (self.texture_filter == "Todas"
                           or (self.texture_filter == "Favoritas" and name in self.favourite_textures)
                           or TEXTURE_CATEGORY.get(name) == self.texture_filter)
            if category_ok and (not query or query in name.lower()):
                entries.append((index, name, thumb))
        return entries

    def select_texture_filter(self, name: str) -> None:
        if name in TEXTURE_FILTERS:
            self.texture_filter = name
            self.active_tab = "textures"
            self.status = f"Filtro de texturas: {name}."
            self._update_hud()

    def open_texture_search(self) -> None:
        self.active_tab = "textures"
        self.search_mode = True
        self.search_replace = True
        self.search_buffer = self.texture_search
        self.status = "Buscar textura: digite e Enter; Esc limpa."
        self._update_hud()

    def update_texture_search(self, text: str) -> None:
        self.texture_search = text
        self.active_tab = "textures"
        self._update_hud()

    def toggle_favourite_texture(self) -> None:
        name = self.texture
        if name in self.favourite_textures:
            self.favourite_textures.remove(name)
            self.status = f"Textura removida dos favoritos: {name}."
        else:
            self.favourite_textures.add(name)
            self.status = f"Textura favoritada: {name}."
        self.active_tab = "textures"
        self._update_hud()

    def _pick_material(self, block: tuple[int, int, int]) -> bool:
        x, y, z = block
        index = self.project.object_at(x, y, z)
        material = None
        if index is not None:
            placed = self.objects[index]
            local = placed.local_cell(x, y, z)
            if local is not None:
                material_index = placed.object.get(*local)
                if material_index >= 0:
                    material = placed.object.materials[material_index]
        elif self.map.in_bounds(x, y, z):
            material_index = self.map.get(x, y, z)
            if material_index >= 0:
                material = self.map.materials[material_index]
        if material is None:
            self.status = "Nenhum material nesse voxel."
            return False
        self._set_custom_rgb(material.color)
        self.current_light = material.light
        self.current_item = material.item
        if material.texture in self.atlas.tile_names:
            self.texture_index = self.atlas.tile_names.index(material.texture)
        for index, item in enumerate(ITEMS):
            if item.block == material.item:
                self.item_index = index
                break
        self.active_tab = "colors"
        self.status = f"Conta-gotas: {material.texture} + #{material.color[0]:02x}{material.color[1]:02x}{material.color[2]:02x}."
        self._update_hud()
        return True

    def _wheel_click(self, kind: str, first: float, second: float) -> None:
        if kind == "wheel":
            hue, saturation = first, second
            value = self.hsv[2]
        else:
            hue, saturation = self.hsv[0], self.hsv[1]
            value = first
        rgb = colorsys.hsv_to_rgb(hue % 1.0, max(0.0, min(1.0, saturation)),
                                  max(0.0, min(1.0, value)))
        self._set_custom_rgb(tuple(round(channel * 255) for channel in rgb))
        self.status = f"Cor personalizada: #{self.custom_colour[0]:02x}{self.custom_colour[1]:02x}{self.custom_colour[2]:02x}."
        self._update_hud()

    def select_recent(self, index: int) -> bool:
        if not 0 <= int(index) < len(self.recent_colours):
            return False
        self._set_custom_rgb(self.recent_colours[index])
        self.status = "Cor recente selecionada."
        self._update_hud()
        return True

    def fill_base(self) -> bool:
        """Cria um piso base no nível y=0 para o mapa atual."""
        cells = [(x, z) for x in range(self.project.size[0]) for z in range(self.project.size[2])
                 if self.map.get(x, 0, z) < 0]
        if not cells:
            self.status = "A base já está preenchida."
            return False
        self._push_undo()
        material = self.map.add_material(self.current_material())
        for x, z in cells:
            self.map.set(x, 0, z, material)
        self._after_change(f"Base plana criada com {len(cells)} voxels.")
        return True

    def handle_mouse_button(self, button: int, action: int, shift: bool = False, alt: bool = False) -> bool:
        if button not in (glfw.MOUSE_BUTTON_LEFT, glfw.MOUSE_BUTTON_RIGHT):
            return False
        if action == glfw.PRESS and not shift:
            if self.export_dialog is not None and self.export_dialog.is_open:
                if button == glfw.MOUSE_BUTTON_LEFT and self.last_mouse_window is not None:
                    local = self.export_dialog.local_point(*self.last_mouse_window)
                    if local is not None:
                        target = self.export_dialog.hit(*local)
                        if target == "name":
                            self.export_dialog.focus_name()
                        elif target == "export":
                            self._export_from_dialog()
                        elif target in ("cancel", "continue"):
                            self.export_dialog.close()
                return True
            if self.last_mouse_window is not None and self.hud is not None:
                x, y = self.last_mouse_window
                local = self.hud.local_point(x, y)
                if local is not None:
                    if button == glfw.MOUSE_BUTTON_LEFT:
                        local_x, local_y = local
                        hud_btn = self.hud.hit(local_x, local_y)
                        if hud_btn is not None:
                            self._hud_action(hud_btn)
                            return True
                        wheel = self.hud.hit_wheel(local_x, local_y)
                        if wheel is not None:
                            self.hud_drag = True
                            self._wheel_click(*wheel)
                            return True
                        if self.active_tab == "colors":
                            colour = self.hud.hit_colour(local_x, local_y)
                            if colour is not None:
                                self.select_colour(colour)
                                return True
                            recent = self.hud.hit_recent(local_x, local_y)
                            if recent is not None:
                                self.select_recent(recent)
                                return True
                        else:
                            if self.hud.hit_search(local_x, local_y):
                                self.open_texture_search()
                                return True
                            texture_filter = self.hud.hit_filter(local_x, local_y)
                            if texture_filter is not None:
                                self.select_texture_filter(texture_filter)
                                return True
                            if self.active_tab == "items":
                                item = self.hud.hit_item(local_x, local_y)
                                if item is not None:
                                    self.select_item(item)
                                    return True
                            else:
                                texture = self.hud.hit_texture(local_x, local_y)
                                if texture is not None:
                                    self.select_texture(texture)
                                    return True
                    return True
            if button == glfw.MOUSE_BUTTON_RIGHT:
                for target in (self.hit_block, self.cursor):
                    if target is not None and self.project.object_at(*target) is not None:
                        return self._delete_object_at_cursor(target)
            if button == glfw.MOUSE_BUTTON_LEFT and alt and self.hit_block is not None:
                return self._pick_material(self.hit_block)
            now = time.monotonic()
            if now - self._last_click_time < CLICK_COOLDOWN:
                return True
            self._last_click_time = now
            self._press_mouse = self.last_mouse
            self._press_time = now
            self._drag_armed = False
            self._last_drag_mouse = self.last_mouse
            self._active_mouse_button = button
            self.dragging = True
            self.click_pending = True
            return True
        if action == glfw.RELEASE:
            if button == getattr(self, "_active_mouse_button", button):
                self.hud_drag = False
                self.dragging = False
                self._drag_armed = False
                self._press_mouse = None
                self._last_drag_mouse = None
                self._last_drag_cell = None
                self._active_mouse_button = None
        return False

    def _mouse_button_tool(self) -> str:
        if getattr(self, "_active_mouse_button", None) == glfw.MOUSE_BUTTON_RIGHT:
            return "build"
        if (getattr(self, "_active_mouse_button", None) == glfw.MOUSE_BUTTON_LEFT
                and self.tool == "build"):
            return "erase"
        return self.tool

    def process_click(self) -> bool:
        if not self.click_pending:
            return False
        self.click_pending = False
        if self.curve_mode is not None:
            self._curve_click()
            return True
        result = self.apply_current_tool(tool_override=self._mouse_button_tool())
        self._last_drag_cell = self.cursor
        self._last_drag_mouse = self.last_mouse
        return result

    def update_drag(self) -> None:
        if not self.dragging or self.click_pending or self.cursor is None:
            return
        now = time.monotonic()
        if not self._drag_armed:
            if now - self._press_time < DRAG_ARM_DELAY:
                return
            if self._press_mouse is None or self.last_mouse is None:
                return
            dx = self.last_mouse[0] - self._press_mouse[0]
            dy = self.last_mouse[1] - self._press_mouse[1]
            if dx * dx + dy * dy < DRAG_DISTANCE * DRAG_DISTANCE:
                return
            self._drag_armed = True
        if self.last_mouse is not None and self._last_drag_mouse is not None:
            dx = self.last_mouse[0] - self._last_drag_mouse[0]
            dy = self.last_mouse[1] - self._last_drag_mouse[1]
            if dx * dx + dy * dy < DRAG_DISTANCE * DRAG_DISTANCE:
                return
        if self.cursor != self._last_drag_cell:
            self._last_drag_cell = self.cursor
            self._last_drag_mouse = self.last_mouse
            self.apply_current_tool(tool_override=self._mouse_button_tool())

    def update_hud_drag(self) -> None:
        if not self.hud_drag or self.hud is None or self.last_mouse_window is None:
            return
        x, y = self.last_mouse_window
        local = self.hud.local_point(x, y)
        if local is None:
            return
        wheel = self.hud.hit_wheel(*local)
        if wheel is not None:
            self._wheel_click(*wheel)

    def start_tutorial(self, index: int = 0, force_demo: bool = False,
                       auto_advance: float = 0.0) -> None:
        """Abre a visita guiada; carrega a cena de demonstração se o mapa estiver vazio."""
        if self.tutorial_quad is None and self.create_gl:
            from src.rendering.hud_quad import HudQuad
            self.tutorial_quad = HudQuad()
        if force_demo or self.project.voxel_count <= 16:
            self.load_project(build_demo_project(), "Cena do tutorial montada.")
        self.tutorial = Tutorial(start=index, auto_advance=auto_advance)
        self.tutorial.apply(self, self.camera)
        self.status = "Tutorial: ← → navegam, F1/Esc saem."
        self._update_hud()

    def stop_tutorial(self) -> None:
        self.tutorial = None
        self.status = "Tutorial encerrado."
        self._update_hud()

    def toggle_tutorial(self) -> None:
        if self.tutorial is not None and self.tutorial.active:
            self.stop_tutorial()
        else:
            self.start_tutorial()

    def _hud_action(self, action: str | None) -> None:
        if action is None:
            return
        if action in TOOLS:
            self.tool = action
            if action == "stamp" and self.stamp is None:
                self._load_next_library()
            self.status = f"Ferramenta: {TOOL_LABELS[action]}."
        elif action == "save":
            self.save_map()
        elif action == "load":
            self.load_map()
        elif action == "export":
            self.open_export_dialog()
        elif action == "library":
            self.open_library()
        elif action == "undo":
            self.undo()
        elif action == "redo":
            self.redo()
        elif action == "grid":
            self.show_grid = not self.show_grid
            self.status = f"Grade: {'ligada' if self.show_grid else 'desligada'}."
        elif action == "base":
            self.fill_base()
        elif action == "tutorial":
            self.toggle_tutorial()
        elif action == "menu":
            if self.exit_pending:
                if self.save_map() is not None:
                    self.exit_requested = True
            else:
                self.exit_pending = True
                self.status = "F10/Enter salva e volta; Shift+F10 sai sem salvar; Esc cancela."
        elif action == "tab:colors":
            self.active_tab = "colors"
        elif action == "tab:textures":
            self.active_tab = "textures"
        elif action == "tab:items":
            self.active_tab = "items"
        self._update_hud()

    def handle_char(self, codepoint: int) -> bool:
        if self.search_mode:
            character = chr(codepoint)
            if character.isprintable() and len(self.search_buffer) < 32:
                if self.search_replace:
                    self.search_buffer = character
                    self.search_replace = False
                else:
                    self.search_buffer += character
                self.texture_search = self.search_buffer
                self.status = f"Busca: {self.texture_search}"
                self._update_hud()
                return True
            return False
        if self.name_mode:
            character = chr(codepoint)
            if character.isprintable() and character not in "/\\" and len(self.name_buffer) < 40:
                if self.name_replace:
                    self.name_buffer = character
                    self.name_replace = False
                else:
                    self.name_buffer += character
                self.status = f"Nome: {self.name_buffer}"
                return True
            return False
        if not self.hex_mode:
            return False
        character = chr(codepoint)
        if character in "0123456789abcdefABCDEF" and len(self.hex_buffer) < 6:
            self.hex_buffer += character
            self.status = f"Hexadecimal: #{self.hex_buffer}"
            return True
        return False

    def _apply_name(self) -> bool:
        name = self.name_buffer.strip() or "objeto"
        self.object_name = name
        if self.selected is not None:
            self.selected.name = name
        self.name_mode = False
        self.name_replace = False
        self.name_buffer = ""
        self.status = f"Nome do objeto: {name}."
        self._update_hud()
        return True

    def _apply_hex(self) -> bool:
        if len(self.hex_buffer) != 6:
            self.status = "Digite exatamente 6 dígitos hexadecimais."
            return False
        try:
            value = int(self.hex_buffer, 16)
        except ValueError:
            self.status = "Cor hexadecimal inválida."
            return False
        self._set_custom_rgb(((value >> 16) & 255, (value >> 8) & 255, value & 255))
        self.hex_mode = False
        self.hex_buffer = ""
        self.active_tab = "colors"
        self.status = f"Cor personalizada: #{value:06x}"
        return True

    def handle_key(self, key: int, action: int, mods: int) -> bool:
        if action not in (glfw.PRESS, glfw.REPEAT):
            return False
        control = bool(mods & (glfw.MOD_CONTROL | getattr(glfw, "MOD_SUPER", 0)))
        shift = bool(mods & glfw.MOD_SHIFT)
        if key == glfw.KEY_F1 and not control:
            self.toggle_tutorial()
            return True
        if self.tutorial is not None and self.tutorial.active:
            if self.tutorial.key(key, action):
                if not self.tutorial.active:
                    self.stop_tutorial()
                return True
        if self.export_dialog is not None and self.export_dialog.is_open:
            dialog_action = self.export_dialog.handle_key(key, mods)
            if dialog_action == "export":
                self._export_from_dialog()
            elif dialog_action in ("cancel", "continue"):
                self.export_dialog.close()
            return True
        if self.hex_mode:
            if key == glfw.KEY_ENTER or key == glfw.KEY_KP_ENTER:
                self._apply_hex()
                return True
            if key == glfw.KEY_ESCAPE:
                self.hex_mode = False
                self.hex_buffer = ""
                self.status = "Cor hexadecimal cancelada."
                return True
            if key == glfw.KEY_BACKSPACE and self.hex_buffer:
                self.hex_buffer = self.hex_buffer[:-1]
                self.status = f"Hexadecimal: #{self.hex_buffer}"
                return True
            return False
        if key == glfw.KEY_F10:
            if self.exit_pending:
                if shift:
                    self.exit_requested = True
                elif self.save_map() is not None:
                    self.exit_requested = True
            else:
                self.exit_pending = True
                self.status = "F10/Enter salva e volta; Shift+F10 sai sem salvar; Esc cancela."
            return True
        if self.library_open:
            paths = self._library_paths()
            if key == glfw.KEY_F4 or key == glfw.KEY_ESCAPE:
                self.library_open = False
                self.library_pending_delete = None
                self.status = "Biblioteca fechada."
                return True
            if key == glfw.KEY_UP and paths:
                self.library_cursor = (self.library_cursor - 1) % len(paths)
                self.library_pending_delete = None
                return True
            if key == glfw.KEY_DOWN and paths:
                self.library_cursor = (self.library_cursor + 1) % len(paths)
                self.library_pending_delete = None
                return True
            if key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER) and paths:
                return self._load_library_path(paths[self.library_cursor % len(paths)])
            if key == glfw.KEY_D and not control:
                return self._library_duplicate()
            if key in (glfw.KEY_DELETE, glfw.KEY_BACKSPACE):
                self._library_delete()
                return True
        if self.search_mode:
            if key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER):
                self.search_mode = False
                self.texture_search = self.search_buffer
                self.status = f"Busca: {self.texture_search or 'tudo'}."
                self._update_hud()
                return True
            if key == glfw.KEY_ESCAPE:
                self.search_mode = False
                self.search_buffer = ""
                self.texture_search = ""
                self.status = "Busca limpa."
                self._update_hud()
                return True
            if key == glfw.KEY_BACKSPACE:
                if self.search_replace:
                    self.search_buffer = ""
                    self.search_replace = False
                else:
                    self.search_buffer = self.search_buffer[:-1]
                self.texture_search = self.search_buffer
                self._update_hud()
                return True
            return True
        if self.name_mode:
            if key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER):
                self._apply_name()
                return True
            if key == glfw.KEY_ESCAPE:
                self.name_mode = False
                self.name_buffer = ""
                self.status = "Nomeação cancelada."
                return True
            if key == glfw.KEY_BACKSPACE:
                if self.name_replace:
                    self.name_buffer = ""
                    self.name_replace = False
                elif self.name_buffer:
                    self.name_buffer = self.name_buffer[:-1]
                return True
            return True
        if self.exit_pending and key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER):
            if self.save_map() is not None:
                self.exit_requested = True
            return True
        if key == glfw.KEY_ESCAPE and self.curve_mode is not None:
            self._cancel_curve()
            return True
        if key == glfw.KEY_ESCAPE:
            if self.exit_pending:
                self.exit_pending = False
                self.status = "Saída cancelada."
            else:
                self.exit_pending = True
                self.status = "F10/Enter salva e volta; Shift+F10 sai sem salvar; Esc cancela."
            return True
        if control and key == glfw.KEY_Z:
            self.undo()
            return True
        if control and key == glfw.KEY_Y:
            self.redo()
            return True
        if control and key == glfw.KEY_D:
            return self._duplicate_selected()
        if key == glfw.KEY_S and not control:
            self.open_texture_search()
            return True
        if key == glfw.KEY_L and not control:
            self.current_light = 15 if self.current_light == 0 else 0
            self.status = f"Luz do material: {'ligada' if self.current_light else 'desligada'}."
            self._update_hud()
            return True
        if key == glfw.KEY_F and not control:
            self.toggle_favourite_texture()
            return True
        if key == glfw.KEY_N and not control:
            if self.export_dialog is not None:
                self.open_export_dialog()
                return True
            self.name_mode = True
            self.name_replace = True
            self.name_buffer = (self.selected.name if self.selected is not None else self.object_name)
            self.status = "Digite o nome do objeto e Enter."
            return True
        if key == glfw.KEY_H and not control:
            self.hex_mode = True
            self.hex_buffer = ""
            self.status = "Digite 6 dígitos hexadecimais e Enter."
            return True
        if key == glfw.KEY_F4 and not control:
            self.open_library()
            return True
        if key == glfw.KEY_TAB:
            current_tool = self.tool if self.tool in TOOLS else "build"
            self.tool = TOOLS[(TOOLS.index(current_tool) + (-1 if shift else 1)) % len(TOOLS)]
            if self.tool == "stamp" and self.stamp is None:
                self._load_next_library()
            self.status = f"Ferramenta: {TOOL_LABELS[self.tool]}."
            return True
        if key in (glfw.KEY_DELETE, glfw.KEY_BACKSPACE):
            return self._delete_selected()
        if key == glfw.KEY_LEFT and self.selected is not None:
            return self._move_selected(-1, 0, 0)
        if key == glfw.KEY_RIGHT and self.selected is not None:
            return self._move_selected(1, 0, 0)
        if key == glfw.KEY_UP and self.selected is not None:
            return self._move_selected(0, 0, -1)
        if key == glfw.KEY_DOWN and self.selected is not None:
            return self._move_selected(0, 0, 1)
        if key == glfw.KEY_PAGE_UP and self.selected is not None:
            return self._move_selected(0, 1, 0)
        if key == glfw.KEY_PAGE_DOWN and self.selected is not None:
            return self._move_selected(0, -1, 0)
        if key == glfw.KEY_C and not control:
            self.custom_colour = None
            self.colour_index = (self.colour_index + (-1 if shift else 1)) % len(PALETTE)
            self.hsv = colorsys.rgb_to_hsv(*(channel / 255.0 for channel in PALETTE[self.colour_index][1]))
            self._remember_colour(PALETTE[self.colour_index][1])
            self.active_tab = "colors"
            self._cursor_preview_dirty = True
            self.status = f"Cor: {PALETTE[self.colour_index][0]}."
            return True
        if key == glfw.KEY_X and not control:
            self.texture_filter = "Todas"
            step = -1 if shift else 1
            return self.select_texture((self.texture_index + step) % len(self.atlas.tile_names))
        if key == glfw.KEY_P and not control:
            self.cycle_view()
            return True
        if key == glfw.KEY_B and not control:
            return self._start_curve("arco" if shift else "estrada")
        if key == glfw.KEY_J and not control:
            self.toggle_shadows()
            return True
        if key == glfw.KEY_K and not control:
            tabs = [tab for tab, _ in TABS]
            step = -1 if shift else 1
            self.active_tab = tabs[(tabs.index(self.active_tab) + step) % len(tabs)] if self.active_tab in tabs else tabs[0]
            self.status = f"Aba: {dict(TABS).get(self.active_tab, 'Cores').capitalize()}."
            self._update_hud()
            return True
        if key == glfw.KEY_I and not control:
            self.active_tab = "items"
            self.status = f"Aba: Itens ({len(ITEMS)} blocos que não são cubo cheio)."
            self._update_hud()
            return True
        if key == glfw.KEY_R and not control:
            if self.selected is not None:
                return self._rotate_selected()
            self.stamp_rotation = (self.stamp_rotation + 1) % 4
            self._preview_dirty = True
            self.status = f"Rotação do carimbo: {self.stamp_rotation * 90}°."
            return True
        if key == glfw.KEY_G and not control:
            self.show_grid = not self.show_grid
            self.status = f"Grade: {'ligada' if self.show_grid else 'desligada'}."
            return True
        if key == glfw.KEY_LEFT_BRACKET and not control:
            self.grid_spacing = max(1, self.grid_spacing - 1)
            self.status = f"Espaçamento da grade: {self.grid_spacing}."
            return True
        if key == glfw.KEY_RIGHT_BRACKET and not control:
            self.grid_spacing = min(MAX_GRID_SPACING, self.grid_spacing + 1)
            self.status = f"Espaçamento da grade: {self.grid_spacing}."
            return True
        if key == glfw.KEY_MINUS and not control:
            self.brush_size = max(1, self.brush_size - 1)
            self.status = f"Pincel: {self.brush_size}."
            return True
        if key == glfw.KEY_EQUAL and not control:
            self.brush_size = min(MAX_BRUSH, self.brush_size + 1)
            self.status = f"Pincel: {self.brush_size}."
            return True
        if key == glfw.KEY_F2 and not control:
            if self.export_dialog is not None:
                self.open_export_dialog()
            else:
                self.export_object()
            return True
        if key == glfw.KEY_F3 and not control:
            self._load_next_library()
            return True
        if key == glfw.KEY_F5 and not control:
            self.save_map()
            return True
        if key == glfw.KEY_F9 and not control:
            self.load_map()
            return True
        if key == glfw.KEY_F8 and not control:
            self.fill_base()
            return True
        if key == glfw.KEY_F6 and not control:
            self.resize_grid(-2)
            return True
        if key == glfw.KEY_F7 and not control:
            self.resize_grid(2)
            return True
        return False

    # ------------------------------------------------------------------
    # Arquivos
    # ------------------------------------------------------------------
    def open_export_dialog(self) -> None:
        """Abre o modal de nome/exportação; no modo sem GL, exporta direto."""
        name = self.selected.name if self.selected is not None else self.object_name
        if self.export_dialog is None:
            self.export_object()
            return
        materials = len(self.project.base.materials) + sum(
            len(item.object.materials) for item in self.project.objects)
        self.export_dialog.open(name, self.project.size, self.project.voxel_count, materials)

    def _export_from_dialog(self) -> None:
        if self.export_dialog is None:
            return
        name = self.export_dialog.name.strip()
        if not name:
            self.export_dialog.set_error("Digite um nome para o objeto.")
            return
        self.object_name = name
        if self.selected is not None:
            self.selected.name = name
        path = self.export_object()
        if path is None:
            self.export_dialog.set_error(self.status)
            return
        self.export_dialog.mark_done(path)
        self._update_hud()

    def export_object(self) -> str | None:
        try:
            if self.selected is not None:
                obj = self.selected.object.copy()
                obj.name = self.selected.name
            else:
                obj = self.map.copy()
                obj.name = self.object_name
            obj.kind = "object"
            name = obj.name.strip() or "objeto"
            path = obj.save(os.path.join(self.export_dir, f"{slugify(name)}.json"))
            self.export_path = path
            self.status = f"Objeto exportado: {_display_path(path)}."
            return path
        except Exception as exc:
            self.status = f"Falha ao exportar: {exc}"
            return None

    def save_map(self) -> str | None:
        try:
            path = self.project.save(self.save_path)
            self.dirty = False
            self.status = f"Mapa salvo: {_display_path(path)} ({len(self.objects)} objetos)."
            return path
        except Exception as exc:
            self.status = f"Falha ao salvar: {exc}"
            return None

    def load_map(self) -> bool:
        try:
            self.project = MapProject.load(self.save_path)
            self._sync_aliases()
            self.selected_index = None
            self.undo_stack.clear()
            self.redo_stack.clear()
            self._mesh_dirty = True
            self._after_change(f"Mapa carregado: {_display_path(self.save_path)}.")
            self.dirty = False
            if self.camera is not None:
                self.bind_camera(self.camera)
            return True
        except Exception as exc:
            self.status = f"Falha ao carregar mapa: {exc}"
            return False

    def open_library(self) -> bool:
        paths = self._library_paths()
        if not paths:
            self.status = "Biblioteca vazia: exporte um objeto com F2."
            return False
        self.library_open = True
        self.library_cursor = 0
        self.library_pending_delete = None
        self.status = "Biblioteca: ↑/↓ escolhe, Enter carimba, D duplica, Delete exclui."
        self._update_hud()
        return True

    def _library_paths(self) -> list[str]:
        paths = sorted(str(path) for path in Path(self.library_dir).glob("*.json"))
        for path in object_library_paths():
            if path not in paths:
                paths.append(path)
        if os.path.exists(self.export_path) and self.export_path not in paths:
            paths.append(self.export_path)
        return paths

    def _load_next_library(self) -> bool:
        paths = self._library_paths()
        if not paths:
            self.status = "Biblioteca vazia: exporte um objeto com F2."
            return False
        self.library_index = (self.library_index + 1) % len(paths)
        path = paths[self.library_index]
        try:
            self.stamp = VoxelObject.load(path)
            self.stamp_name = os.path.basename(path)
            self.tool = "stamp"
            self.stamp_rotation = 0
            self.library_open = False
            self._preview_dirty = True
            self._update_hud()
            self.status = f"Objeto carregado: {self.stamp_name} (clique para carimbar)."
            return True
        except Exception as exc:
            self.status = f"Falha ao carregar objeto: {exc}"
            return False

    def _load_library_path(self, path: str) -> bool:
        try:
            self.stamp = VoxelObject.load(path)
            self.stamp_name = os.path.basename(path)
            self.tool = "stamp"
            self.stamp_rotation = 0
            self._preview_dirty = True
            self.library_open = False
            self.status = f"Objeto carregado: {self.stamp_name} (clique para carimbar)."
            self._update_hud()
            return True
        except Exception as exc:
            self.status = f"Falha ao carregar objeto: {exc}"
            return False

    def _library_duplicate(self) -> bool:
        paths = self._library_paths()
        if not paths:
            return False
        source = paths[self.library_cursor % len(paths)]
        stem, suffix = os.path.splitext(source)
        target = f"{stem}_copia{suffix}"
        index = 2
        while os.path.exists(target):
            target = f"{stem}_copia{index}{suffix}"
            index += 1
        try:
            import shutil
            shutil.copyfile(source, target)
            self.status = f"Objeto duplicado: {os.path.basename(target)}."
            return True
        except Exception as exc:
            self.status = f"Falha ao duplicar: {exc}"
            return False

    def _library_delete(self) -> bool:
        paths = self._library_paths()
        if not paths:
            return False
        target = paths[self.library_cursor % len(paths)]
        if self.library_pending_delete != target:
            self.library_pending_delete = target
            self.status = f"Delete novamente para excluir {os.path.basename(target)}."
            return False
        try:
            os.remove(target)
            self.library_pending_delete = None
            self.library_cursor = min(self.library_cursor, max(0, len(self._library_paths()) - 1))
            self.status = f"Objeto excluído: {os.path.basename(target)}."
            return True
        except Exception as exc:
            self.status = f"Falha ao excluir: {exc}"
            return False

    def _dropped_by_shrink(self, new_size: tuple[int, int, int]) -> int:
        blocks = self.map.blocks
        inside = np.zeros(blocks.shape, dtype=bool)
        common = tuple(min(old, new) for old, new in zip(blocks.shape, new_size))
        inside[: common[0], : common[1], : common[2]] = True
        return int(np.count_nonzero((blocks != -1) & ~inside))

    def resize_grid(self, delta: int) -> bool:
        old = self.project.size
        new = tuple(max(1, min(MAX_DIM, value + int(delta))) for value in old)
        if new == old:
            self.status = "A grade não mudou."
            return False
        dropped = self._dropped_by_shrink(new) if any(n < o for n, o in zip(new, old)) else 0
        if dropped and self.pending_shrink != (new, dropped):
            self.pending_shrink = (new, dropped)
            self.status = f"{dropped} voxel(is) ficarão fora. Pressione F6 novamente para confirmar."
            return False
        self.pending_shrink = None
        self._push_undo()
        self.project.resize(new)
        self._after_change(f"Grade: {new[0]}x{new[1]}x{new[2]}.")
        if self.camera is not None:
            self.bind_camera(self.camera)
        return True

    # ------------------------------------------------------------------
    # HUD / render
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Vistas (P) e estrada/portal (B)
    # ------------------------------------------------------------------
    VIEW_MODES = ("isometrica", "topo", "perspectiva")
    VIEW_LABELS = {"isometrica": "isométrica", "topo": "topo (planta)", "perspectiva": "perspectiva"}

    def set_view(self, mode: str) -> bool:
        """Troca a vista da câmera: isométrica, topo (planta) ou perspectiva."""
        if mode not in self.VIEW_MODES:
            return False
        self.view_mode = mode
        self._apply_view()
        self.status = f"Vista: {self.VIEW_LABELS[mode]}."
        self._update_hud()
        return True

    def cycle_view(self) -> str:
        """P cicla isométrica → topo → perspectiva; a topo serve para desenhar ruas no plano."""
        index = (self.VIEW_MODES.index(self.view_mode) + 1) % len(self.VIEW_MODES)
        self.set_view(self.VIEW_MODES[index])
        return self.view_mode

    def _apply_view(self) -> None:
        camera = self.camera
        if camera is None:
            return
        if self.view_mode == "topo":
            camera.perspective = False
            camera.yaw = 0.0
            camera.pitch = math.radians(89.0)   # de cima, sem virar o look_at
        elif self.view_mode == "perspectiva":
            camera.perspective = True
            camera.yaw = math.radians(camera.DEFAULT_YAW_DEGREES)
            camera.pitch = math.radians(camera.DEFAULT_PITCH_DEGREES)
        else:
            camera.perspective = False
            camera.yaw = math.radians(camera.DEFAULT_YAW_DEGREES)
            camera.pitch = math.radians(camera.DEFAULT_PITCH_DEGREES)

    def _start_curve(self, mode: str) -> bool:
        """B: estrada (3 cliques) ou Shift+B: portal (1 clique)."""
        if self.curve_mode == mode:
            self._cancel_curve()
            return True
        self.curve_mode = mode
        self.curve_points = []
        self._clear_curve_preview()
        if mode == "estrada":
            self.status = ("Estrada: clique o início (P0). O 2º clique é o controle da curva; "
                           "o 3º é o fim. Esc cancela.")
        else:
            self.status = "Portal: clique onde ele fica. Esc cancela."
        self._update_hud()
        return True

    def _cancel_curve(self) -> None:
        self.curve_mode = None
        self.curve_points = []
        self._clear_curve_preview()
        self.status = "Curva cancelada."
        self._update_hud()

    def _curve_click(self) -> None:
        if self.cursor is None:
            return
        if self.curve_mode == "arco":
            self._build_arch(tuple(self.cursor))
            self.curve_mode = None
            self._clear_curve_preview()
            return
        self.curve_points.append(tuple(self.cursor))
        if len(self.curve_points) >= 3:
            self.build_road(self.curve_points[0], self.curve_points[1], self.curve_points[2])
            self.curve_mode = None
            self.curve_points = []
            self._clear_curve_preview()
        else:
            self.status = ("Estrada: clique o controle (P1) — a curva encosta nele."
                           if len(self.curve_points) == 1 else
                           "Estrada: clique o fim (P2).")
            self._update_hud()

    def road_cells(self, p0, p1, p2, width: int = 1) -> list[tuple[int, int, int]]:
        """Células da estrada: Bézier quadrática P0→P1→P2, com largura perpendicular."""
        width = max(1, int(width))
        half = (width - 1) // 2
        offsets = range(-half, width - half)
        cells: list[tuple[int, int, int]] = []
        for index in range(ROAD_SAMPLES + 1):
            t = index / ROAD_SAMPLES
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            z = (1 - t) ** 2 * p0[2] + 2 * (1 - t) * t * p1[2] + t * t * p2[2]
            dx = 2 * (1 - t) * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0])
            dz = 2 * (1 - t) * (p1[2] - p0[2]) + 2 * t * (p2[2] - p1[2])
            base_x, base_z = int(round(x)), int(round(z))
            for offset in offsets:
                if abs(dx) >= abs(dz):
                    cells.append((base_x, p0[1], base_z + offset))
                else:
                    cells.append((base_x + offset, p0[1], base_z))
        return list(dict.fromkeys(cells))

    def _road_material(self) -> VoxelMaterial:
        """A estrada é sempre cubo cheio (a textura/cor/luz atuais, sem o item)."""
        material = self.current_material()
        return VoxelMaterial(material.color, material.texture, material.light, "")

    def build_road(self, p0, p1, p2, width: int | None = None) -> bool:
        width = max(1, int(width if width is not None else self.brush_size))
        cells = [cell for cell in self.road_cells(p0, p1, p2, width) if self.map.in_bounds(*cell)]
        if not cells:
            self.status = "A estrada não cai dentro do volume."
            return False
        self._push_undo()
        material = self.map.add_material(self._road_material())
        painted = placed = 0
        for x, y, z in cells:
            if self.map.get(x, y, z) >= 0:
                self.map.set(x, y, z, material)          # pinta o chão
                painted += 1
            elif not self.project.occupied(x, y, z):
                self.map.set(x, y, z, material)          # abre caminho no vazio
                placed += 1
        dx = abs(p2[0] - p0[0])
        dz = abs(p2[2] - p0[2])
        self.road_direction = (1, 0) if dx >= dz else (0, 1)
        self._after_change(f"Estrada: {painted} células pintadas, {placed} criadas.")
        return True

    def arch_cells(self, cell, direction: tuple[int, int] | None = None,
                   span: int | None = None) -> list[tuple[int, int, int]]:
        """Portal: pernas + semicírculo, atravessado na direção perpendicular à estrada."""
        x0, y0, z0 = cell
        direction = direction or self.road_direction
        radius = max(2, (span if span is not None else (2 * max(2, self.brush_size) + 1)) // 2)
        along_x = direction[0] != 0            # estrada em x → portal atravessa z
        cells: list[tuple[int, int, int]] = []

        def put(offset: int, height: int) -> None:
            if along_x:
                cells.append((x0, y0 + height, z0 + offset))
            else:
                cells.append((x0 + offset, y0 + height, z0))

        for side in (-radius, radius):
            for height in range(ARCH_LEG + 1):
                put(side, height)
        for step in range(25):
            theta = math.pi * step / 24
            put(int(round(radius * math.cos(theta))),
                ARCH_LEG + int(round(radius * math.sin(theta))))
        return list(dict.fromkeys(cells))

    def _build_arch(self, cell) -> bool:
        cells = [c for c in self.arch_cells(cell) if self.map.in_bounds(*c)]
        cells = [c for c in cells if not self.project.occupied(*c)]
        if not cells:
            self.status = "O portal não cabe aqui."
            return False
        self._push_undo()
        material = self.map.add_material(self._road_material())
        for x, y, z in cells:
            self.map.set(x, y, z, material)
        self._after_change(f"Portal: {len(cells)} voxels.")
        return True

    def _update_curve_preview(self) -> None:
        """Enquanto a estrada tem P0 e P1, o cursor é o P2: mostra o traçado antes do 3º clique."""
        if self.curve_mode != "estrada" or len(self.curve_points) < 2 or self.cursor is None:
            self._clear_curve_preview()
            return
        points = (self.curve_points[0], self.curve_points[1], tuple(self.cursor))
        if points == self._curve_preview_key:
            return
        self._curve_preview_key = points
        self._clear_curve_preview(keep_key=True)
        preview = VoxelObject(self.map.size, "preview", "object")
        material = preview.add_material(self._road_material())
        for x, y, z in self.road_cells(*points, max(1, self.brush_size)):
            if 0 <= x < self.map.size[0] and 0 <= z < self.map.size[2] and y + 1 < self.map.size[1]:
                preview.set(x, y + 1, z, material)     # um bloco acima: não briga com o piso
        data = build_mesh_data(preview, self.atlas)
        self.curve_preview_mesh = self._make_mesh(data)

    def _clear_curve_preview(self, keep_key: bool = False) -> None:
        if self.curve_preview_mesh is not None:
            self.curve_preview_mesh.delete()
            self.curve_preview_mesh = None
        if not keep_key:
            self._curve_preview_key = None

    def _update_hud(self) -> None:
        if self.hud is None:
            return
        self.hover_texture = ""
        if self.active_tab == "textures" and self.last_mouse_window is not None:
            local = self.hud.local_point(*self.last_mouse_window)
            if local is not None:
                self.hover_texture = self.hud.texture_at(*local) or ""
        cursor = "—" if self.cursor is None else f"({self.cursor[0]}, {self.cursor[1]}, {self.cursor[2]})"
        selected = self.selected.name if self.selected is not None else "nenhum"
        if self.library_open:
            paths = self._library_paths()
            total = max(1, len(paths))
            current = self.library_cursor % total
            # Uma janela em volta do cursor: com mais de seis objetos a lista rolava fora da tela.
            window = 6
            start = max(0, min(current - window // 2, max(0, len(paths) - window)))
            entries = []
            for index in range(start, min(start + window, len(paths))):
                marker = ">" if index == current else " "
                entries.append((f"{marker} {index + 1}. {os.path.basename(paths[index])}", (200, 210, 220)))
            if not entries:
                entries = [("(biblioteca vazia)", (200, 210, 220))]
            hint = f"{current + 1}/{len(paths)}  ↑/↓ escolhe  Enter carimba  D duplica  Del exclui  F4 fecha"
            entries.append((hint, (245, 210, 120)))
            self.hud.set_state("BIBLIOTECA DE OBJETOS", entries, swatch=self.colour,
                               active_tool=self.tool, palette=PALETTE,
                               colour_index=self.colour_index, custom_colour=self.custom_colour,
                               textures=self.texture_entries(), texture_index=self.texture_index,
                               active_tab=self.active_tab, recent_colours=self.recent_colours,
                               hsv=self.hsv, filters=TEXTURE_FILTERS, active_filter=self.texture_filter,
                               texture_search=self.texture_search, search_mode=self.search_mode,
                               favourites=self.favourite_textures, hover_texture=self.hover_texture,
                               texture_name=self.texture, grid_size=self.grid_size,
                               grid_spacing=self.grid_spacing,
                               items=self.item_entries(),
                               item_index=self.item_index if self.current_item else -1,
                               item_name=self.item_name(),
                               light_enabled=bool(self.current_light), library_mode=True)
            return
        display_name = self.selected.name if self.selected is not None else self.object_name
        lines = [
            (f"Ferramenta: {TOOL_LABELS[self.tool]} [Tab]  Pincel: {self.brush_size} [-/+]", (225, 230, 238)),
            (f"Cor: {self.colour_name} [C]  Textura: {self.texture} [X]  Luz [L]", (200, 210, 220)),
            (f"Objetos: {len(self.objects)}  Nome: {display_name} [N]  Sel: {selected}", (200, 210, 220)),
            (f"Cursor: {cursor}  Voxels: {self.project.voxel_count}", (200, 210, 220)),
            (self.status, (245, 210, 120)),
        ]
        if self.name_mode:
            lines[-1] = (f"Nome: {self.name_buffer}_  (Enter aplica, Esc cancela)", (245, 210, 120))
        elif self.tool == "stamp" and self.stamp is not None and self.stamp_valid is False:
            lines[-1] = ("Carimbo fora da grade — escolha outra célula.", (245, 120, 100))
        elif self.hex_mode:
            lines[-1] = (f"Hexadecimal: #{self.hex_buffer}_  (Enter aplica, Esc cancela)", (245, 210, 120))
        self.hud.set_state("EDITOR DE MAPA — ISOMETRICON", lines, swatch=self.colour,
                           active_tool=self.tool, palette=PALETTE,
                           colour_index=self.colour_index, custom_colour=self.custom_colour,
                           textures=self.texture_entries(), texture_index=self.texture_index,
                           active_tab=self.active_tab, recent_colours=self.recent_colours,
                           hsv=self.hsv, filters=TEXTURE_FILTERS, active_filter=self.texture_filter,
                           texture_search=self.texture_search, search_mode=self.search_mode,
                           favourites=self.favourite_textures, hover_texture=self.hover_texture,
                           texture_name=self.texture, grid_size=self.grid_size,
                           grid_spacing=self.grid_spacing,
                           items=self.item_entries(),
                           item_index=self.item_index if self.current_item else -1,
                           item_name=self.item_name(),
                           light_enabled=bool(self.current_light))

    def _common_shader(self, shader, projection: np.ndarray, view: np.ndarray, model: np.ndarray) -> None:
        shader.use()
        shader.set_mat4("u_Projection", projection)
        shader.set_mat4("u_View", view)
        shader.set_mat4("u_Model", model)
        shader.set_bool("u_Skinned", False)
        shader.set_bool("u_UndergroundMode", False)
        shader.set_bool("u_WaterMode", False)
        # o estilo do mundo (meia-lambert + sombra do sol + oclusão de contato):
        # é o que faz o editor mostrar o mesmo resultado que o /schem verá.
        shader.set_bool("u_WorldStyle", True)
        shader.set_int("u_CutawayPass", 0)
        shader.set_float("u_Vitiligo", 0.0)
        shader.set_int("u_Underwear", 0)
        shader.set_float("u_Alpha", 1.0)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.atlas.texture_id)
        shader.set_int("u_TextureAtlas", 0)
        if self._lights_cache is None:
            self._lights_cache = collect_lights(self.project)
        apply_lights(shader, self._lights_cache, model)
        self._refresh_shadows(shader, model)

    def _draw_alpha_mesh(self, shader, projection, view, model, mesh, origin, alpha: float) -> None:
        if mesh is None:
            return
        shader.use()
        shader.set_mat4("u_Projection", projection)
        shader.set_mat4("u_View", view)
        shader.set_mat4("u_Model", model @ mat4_translate(*origin))
        shader.set_float("u_Alpha", alpha)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glDepthMask(gl.GL_FALSE)
        mesh.draw()
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_BLEND)
        shader.set_float("u_Alpha", 1.0)

    def render_world(self, shader, projection: np.ndarray, view: np.ndarray, model: np.ndarray,
                     time: float) -> None:
        """Desenha só a cena do editor; a HUD é chamada depois, em outro viewport."""
        if not self.create_gl:
            return
        self.update()
        if self._lights_cache is None:
            self._lights_cache = collect_lights(self.project)
        if self.platform is not None:
            self.platform.render(projection, view, model, (self.project.size[0], self.project.size[2]),
                                 None if self.cursor is None else (self.cursor[0], self.cursor[2]),
                                 time, self.show_grid, self.grid_spacing, lights=self._lights_cache)
        self._common_shader(shader, projection, view, model)
        if self.mesh is not None and self.mesh_data.vertex_count:
            shader.set_mat4("u_Model", model)
            self.mesh.draw()
        for placed, mesh, _ in self.object_meshes:
            if mesh is not None:
                shader.set_mat4("u_Model", model @ mat4_translate(*placed.position))
                mesh.draw()

        if self.particle_renderer is not None and self.particles.particles:
            shader.set_mat4("u_Model", model)
            self.particle_renderer.upload(self.particles, self.atlas.uv_for("white_concrete"))
            self.particle_renderer.draw()

        if self.curve_preview_mesh is not None:
            self._draw_alpha_mesh(shader, projection, view, model, self.curve_preview_mesh, (0.0, 0.0, 0.0), 0.5)

        active_tool = self._mouse_button_tool()
        if active_tool == "stamp" and self.preview_mesh is not None and self.cursor is not None:
            self._draw_alpha_mesh(shader, projection, view, model, self.preview_mesh, self.cursor, 0.42)
        elif active_tool in ("build", "paint") and self.cursor_preview_mesh is not None and self.cursor is not None:
            self._draw_alpha_mesh(shader, projection, view, model, self.cursor_preview_mesh, self.cursor, 0.55)

        if self.selected is not None and self.selection_box is not None:
            bounds = self.selected.bounds()
            if bounds is not None:
                self.selection_box.render(projection, view, model, bounds[0], bounds[1])

        if self.cursor is not None and self.highlight is not None:
            x, y, z = self.cursor
            if active_tool == "erase" or (active_tool == "stamp" and self.stamp_valid is False):
                colour = (1.0, 0.35, 0.30)
            elif active_tool == "stamp" and self.stamp_valid:
                colour = (0.45, 1.0, 0.55)
            else:
                colour = (1.0, 0.85, 0.30)
            self.highlight.render(view, projection, model, x, y, z, time=time, base_color=colour)

    def render_hud(self, window_width: int, window_height: int) -> None:
        if self.hud is not None:
            self._update_hud()
            self.hud.render(window_width, window_height)
        if self.export_dialog is not None and self.export_dialog.is_open:
            self.export_dialog.render(window_width, window_height)
        self._render_tutorial(window_width, window_height)

    def _render_tutorial(self, window_width: int, window_height: int) -> None:
        if self.tutorial is None or not self.tutorial.active or self.tutorial_quad is None:
            return
        image = self.tutorial.image()
        canvas = self.hud.canvas_rect(window_width, window_height) if self.hud is not None else (0, 0, window_width, window_height)
        card_w = min(760.0, max(320.0, canvas[2] - 48.0))
        card_h = card_w * (image.height / image.width)
        x = canvas[0] + 24.0
        y = max(12.0, canvas[3] - card_h - 24.0)
        if self._tutorial_image is not image:
            self.tutorial_quad.set_image(image)
            self._tutorial_image = image
        self.tutorial_quad.draw(x, y, window_width, window_height, size=(card_w, card_h))

    def render(self, shader, projection: np.ndarray, view: np.ndarray, model: np.ndarray,
               time: float, window_width: int, window_height: int) -> None:
        self.render_world(shader, projection, view, model, time)
        self.render_hud(window_width, window_height)

    def delete(self) -> None:
        if self.particle_renderer is not None:
            self.particle_renderer.delete()
            self.particle_renderer = None
        if self.shadows is not None:
            self.shadows.delete()
            self.shadows = None
        if self.curve_preview_mesh is not None:
            self.curve_preview_mesh.delete()
            self.curve_preview_mesh = None
        if self.tutorial_quad is not None:
            self.tutorial_quad.delete()
            self.tutorial_quad = None
        for mesh in [self.mesh, self.preview_mesh, self.cursor_preview_mesh] + [item[1] for item in self.object_meshes]:
            if mesh is not None:
                mesh.delete()
        self.mesh = None
        self.preview_mesh = None
        self.cursor_preview_mesh = None
        self.object_meshes = []
        if self.platform is not None:
            self.platform.delete()
            self.platform = None
        if self.selection_box is not None:
            self.selection_box.delete()
            self.selection_box = None
        if self.highlight is not None:
            self.highlight.delete()
            self.highlight = None
        if self.hud is not None:
            self.hud.delete()
            self.hud = None
        if self.export_dialog is not None:
            self.export_dialog.delete()
            self.export_dialog = None
        self.atlas.delete()
