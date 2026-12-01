"""Partículas do editor: brasas saindo das lâmpadas e poeira ao construir/remover.

Cada partícula é um cubinho (a mesma primitiva do resto do editor) com posição,
velocidade, vida, tamanho e cor. A malha é refeita a cada quadro em um
``TexturedMesh`` dinâmico; o frag shader soma os canais acima de 1 como emissão,
então a brasa também brilha.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

from src.rendering.mesh import TexturedMesh

MAX_PARTICLES = 180
EMBER_RATE = 0.075        # segundos entre brasas de cada lâmpada
DUST_LIFE = 0.55
EMBER_LIFE = (0.8, 1.5)


@dataclass
class _Particle:
    position: list[float]
    velocity: list[float]
    life: float
    total: float
    size: float
    color: tuple[float, float, float]
    sway: float = 0.0
    phase: float = 0.0


@dataclass
class ParticleSystem:
    """Piscina simples de partículas; ``build`` devolve os vértices do quadro."""

    particles: list[_Particle] = field(default_factory=list)

    def clear(self) -> None:
        self.particles.clear()

    @property
    def count(self) -> int:
        return len(self.particles)

    def _add(self, particle: _Particle) -> None:
        if len(self.particles) < MAX_PARTICLES:
            self.particles.append(particle)

    def ember(self, position: Sequence[float], color: Sequence[float], count: int = 1) -> None:
        """Brasas que sobem devagar e serpenteiam (a luz de apoio)."""
        for _ in range(max(1, int(count))):
            life = random.uniform(*EMBER_LIFE)
            self._add(_Particle(
                position=[float(position[0]) + random.uniform(-0.18, 0.18),
                          float(position[1]) + random.uniform(-0.1, 0.1),
                          float(position[2]) + random.uniform(-0.18, 0.18)],
                velocity=[random.uniform(-0.12, 0.12), random.uniform(0.55, 0.95),
                          random.uniform(-0.12, 0.12)],
                life=life, total=life, size=random.uniform(0.11, 0.17),
                color=(min(1.9, float(color[0]) * 1.6), min(1.9, float(color[1]) * 1.4),
                       min(1.9, float(color[2]) * 1.1)),
                sway=random.uniform(0.5, 1.3), phase=random.uniform(0.0, math.tau),
            ))

    def dust(self, position: Sequence[float], color: Sequence[float], count: int = 10) -> None:
        """Poeira no instante em que um voxel entra ou sai."""
        for _ in range(max(1, int(count))):
            life = random.uniform(0.3, DUST_LIFE)
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(0.6, 1.6)
            self._add(_Particle(
                position=[float(position[0]) + random.uniform(-0.2, 0.2),
                          float(position[1]) + random.uniform(-0.2, 0.2),
                          float(position[2]) + random.uniform(-0.2, 0.2)],
                velocity=[math.cos(angle) * speed, random.uniform(0.4, 1.2),
                          math.sin(angle) * speed],
                life=life, total=life, size=random.uniform(0.09, 0.15),
                color=(float(color[0]), float(color[1]), float(color[2])),
            ))

    def update(self, dt: float) -> None:
        dt = max(0.0, min(float(dt), 0.1))
        alive: list[_Particle] = []
        for particle in self.particles:
            particle.life -= dt
            if particle.life <= 0.0:
                continue
            particle.position[0] += particle.velocity[0] * dt
            particle.position[1] += particle.velocity[1] * dt
            particle.position[2] += particle.velocity[2] * dt
            if particle.sway:
                # brasa: sobe perdendo força e serpenteia de um lado para o outro
                particle.velocity[1] = max(0.15, particle.velocity[1] - 0.55 * dt)
                particle.phase += dt * 6.0 * particle.sway
                particle.position[0] += math.sin(particle.phase) * 0.22 * dt
                particle.position[2] += math.cos(particle.phase * 0.8) * 0.18 * dt
            else:
                particle.velocity[1] -= 2.4 * dt
                particle.velocity[0] *= 1.0 - 2.0 * dt
                particle.velocity[2] *= 1.0 - 2.0 * dt
            alive.append(particle)
        self.particles = alive

    def build(self, rect: tuple[float, float, float, float]) -> tuple[np.ndarray, np.ndarray]:
        """Vértices e índices dos cubinhos do quadro (layout de 11 floats do TexturedMesh)."""
        if not self.particles:
            return np.empty((0, 11), np.float32), np.empty(0, np.uint32)
        u0, v0, u1, v1 = rect
        corners = np.array([
            [(1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)],
            [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)],
            [(0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)],
            [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
            [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
            [(1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)],
        ], dtype=np.float32)
        normals = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)],
                           dtype=np.float32)
        uv = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], dtype=np.float32)
        quads = len(self.particles) * 6
        vertices = np.empty((quads * 4, 11), dtype=np.float32)
        indices = np.empty(quads * 6, dtype=np.uint32)
        base = np.arange(quads, dtype=np.uint32) * 4
        pattern = np.tile(np.array([0, 1, 2, 2, 3, 0], dtype=np.uint32), quads).reshape(quads, 6)
        indices[:] = (pattern + base[:, None]).ravel()
        row = 0
        for particle in self.particles:
            fade = particle.life / particle.total
            size = particle.size * math.sqrt(max(fade, 0.0))
            centre = np.asarray(particle.position, dtype=np.float32)
            colour = np.asarray(particle.color, dtype=np.float32) * (0.35 + 0.65 * fade)
            for face in range(6):
                block = vertices[row * 4:(row + 1) * 4]
                block[:, 0:3] = centre + (corners[face] - 0.5) * size
                block[:, 3:6] = normals[face]
                block[:, 6] = u0 + uv[:, 0] * (u1 - u0)
                block[:, 7] = v0 + uv[:, 1] * (v1 - v0)
                block[:, 8:11] = colour
                row += 1
        return vertices, indices


class ParticleRenderer:
    """A malha dinâmica das partículas (criada sob demanda, reutilizada)."""

    def __init__(self) -> None:
        self.mesh: TexturedMesh | None = None

    def upload(self, system: ParticleSystem, rect: tuple[float, float, float, float]) -> None:
        vertices, indices = system.build(rect)
        if self.mesh is None:
            import OpenGL.GL as gl
            self.mesh = TexturedMesh(vertices, indices, usage=gl.GL_DYNAMIC_DRAW)
        else:
            self.mesh.update_buffers(vertices, indices)

    def draw(self) -> None:
        if self.mesh is not None and self.mesh.index_count:
            self.mesh.draw()

    def delete(self) -> None:
        if self.mesh is not None:
            self.mesh.delete()
            self.mesh = None
