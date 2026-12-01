"""Compilador e gerenciador de Shaders GLSL 330 core para PyOpenGL."""

import os
from typing import Dict, Sequence, Tuple, Union
import OpenGL.GL as gl
import numpy as np

from src.rendering.diagnostics import log_samplers, sampler_type_name


class Shader:
    """Carrega, compila e gerencia programas de shaders GLSL."""

    # Unidades fixas dos samplers do shader do mundo. Qualquer sampler novo é
    # atribuído automaticamente a uma unidade livre; misturar sampler2D e
    # sampler3D/sampler2DArray na mesma unidade é inválido no OpenGL (e derrubava
    # o pipeline no driver Metal do macOS).
    #
    # A sombra acumulada do main (ver ``shadow_accum.py``) usa as unidades 15 e
    # 16; o GL 3.3 só garante 16 unidades (0-15), então ``_assign_sampler_units``
    # confere ``GL_MAX_TEXTURE_IMAGE_UNITS`` e, se a unidade preferida não
    # existir, o sampler cai numa livre e o dono da textura lê ``sampler_units``.
    EXTRA_SAMPLER_UNITS = {
        "u_TextureAtlas": 0,
        "u_ShadowShapeIds": 1,
        "u_RoomMask": 2,
        "u_ShadowMask": 3,
        "u_ShadowHorizon": 4,
        "u_CharShadowMap": 5,
        "u_FogWarMap": 6,
        "u_Distance": 8,
        "u_Boxes": 9,
        "u_ShadowShapes": 10,
        "u_ShadowPlants": 11,
        "u_MistMap": 13,
        "u_ShadowEmpty": 14,
        "u_AccumPrev": 15,
        "u_AccumPrevPos": 16,
    }
    # Unidades de imagem: namespace separado do de texturas. A sombra acumulada
    # escreve nelas com ``imageStore`` (as texturas de entrada ficam em 15/16).
    IMAGE_UNITS = {"u_AccumOut": 0, "u_AccumPosOut": 1}
    SAMPLER_TYPES = {
        gl.GL_SAMPLER_1D, gl.GL_SAMPLER_2D, gl.GL_SAMPLER_3D,
        gl.GL_SAMPLER_CUBE, gl.GL_SAMPLER_2D_ARRAY,
    }

    def __init__(self, vertex_path: str, fragment_path: str):
        """Inicializa e compila o programa de shader a partir de arquivos no disco.

        Args:
            vertex_path: Caminho para o arquivo de vertex shader (.vert).
            fragment_path: Caminho para o arquivo de fragment shader (.frag).
        """
        self.vertex_path = vertex_path
        self.fragment_path = fragment_path
        self._uniform_cache: dict[str, int] = {}
        self.defines: Tuple[str, ...] = ()
        self._variants: Dict[Tuple[str, ...], Tuple[int, dict]] = {}
        # O mapa nome -> unidade dos samplers da variante atual (o atlas é a 0).
        self.sampler_units: dict[str, int] = {}
        # O último valor de cada uniform (o setter e os argumentos) e quando foi dado: ao trocar de variante, a nova
        # recebe só o que mudou desde a última vez em que ela era a atual (trocar duas vezes por quadro sai barato)
        self._values: Dict[str, tuple] = {}
        self._stamps: Dict[str, int] = {}
        self._clock = 0
        self._synced: Dict[Tuple[str, ...], int] = {(): 0}
        self.program_id = self._build(())
        self._variants[()] = (self.program_id, self._uniform_cache)

    @staticmethod
    def _with_defines(source: str, defines: Tuple[str, ...]) -> str:
        """O código com ``#define`` de cada nome logo depois do ``#version`` (a primeira linha)."""
        if not defines:
            return source
        head, _, rest = source.partition("\n")
        return head + "\n" + "".join(f"#define {name}\n" for name in defines) + rest

    def set_defines(self, defines: Sequence[str]) -> None:
        """Troca para a variante do programa compilada com estes ``#define`` (compila na primeira vez). Os valores
        dos uniforms da variante atual passam para a nova: quem desenha não percebe a troca."""
        key = tuple(sorted(defines))
        if key == self.defines:
            return
        # O programa ativo é lido antes de compilar: _build termina com
        # glUseProgram(0) e, sem isso, a variante recém-compilada deixava a
        # pipeline sem programa nenhum ativo.
        bound = int(gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM))
        if key not in self._variants:
            self._variants[key] = (self._build(key), {})
        old = self.program_id
        self._synced[self.defines] = self._clock
        self.program_id, self._uniform_cache = self._variants[key]
        self.defines = key
        # _assign_sampler_units envia glUniform1i e precisa do programa novo
        # ativo; sem isso, no macOS o glUniform ia para o programa antigo e
        # deixava a variante com o sampler na unidade 0 (draw inválido).
        gl.glUseProgram(self.program_id)
        self.sampler_units = self._assign_sampler_units(self.program_id)
        since = self._synced.get(key, -1)
        for name, stamp in self._stamps.items():
            if stamp > since:
                setter, args = self._values[name]
                setter(self, name, *args, record=False)
        self._synced[key] = self._clock
        if bound != old:
            gl.glUseProgram(bound)     # quem estava em uso era outro programa: fica ele

    def set_define(self, name: str, on: bool) -> None:
        """Liga ou desliga um ``#define`` sem mexer nos outros (troca de variante; ver ``set_defines``)."""
        current = set(self.defines)
        if (name in current) == bool(on):
            return
        if on:
            current.add(name)
        else:
            current.discard(name)
        self.set_defines(tuple(current))

    def _build(self, defines: Tuple[str, ...]) -> int:
        vertex_source = self._with_defines(self._read_source(self.vertex_path), defines)
        fragment_source = self._with_defines(self._read_source(self.fragment_path), defines)

        vert_shader = self._compile_shader(gl.GL_VERTEX_SHADER, vertex_source)
        frag_shader = self._compile_shader(gl.GL_FRAGMENT_SHADER, fragment_source)

        program_id = gl.glCreateProgram()
        gl.glAttachShader(program_id, vert_shader)
        gl.glAttachShader(program_id, frag_shader)
        gl.glLinkProgram(program_id)

        if not gl.glGetProgramiv(program_id, gl.GL_LINK_STATUS):
            error_log = gl.glGetProgramInfoLog(program_id).decode("utf-8")
            gl.glDeleteProgram(program_id)
            gl.glDeleteShader(vert_shader)
            gl.glDeleteShader(frag_shader)
            raise RuntimeError(f"Erro ao linkar Shader Program:\n{error_log}")

        # Shaders individuais podem ser liberados após a linkagem bem-sucedida
        gl.glDeleteShader(vert_shader)
        gl.glDeleteShader(frag_shader)

        # Todo sampler precisa de uma unidade própria e estável. Em especial,
        # um sampler de array com unidade padrão 0 colide com o sampler2D do
        # atlas e o driver recusa o draw (GL_INVALID_OPERATION) no macOS.
        # compilar a variante não pode desligar o programa que já estava em uso:
        # o desenho corrente continua no shader dele (e os uniforms seguintes valem)
        previous = int(gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM))
        gl.glUseProgram(program_id)
        self.sampler_units = self._assign_sampler_units(program_id)
        self._assign_image_units(program_id)
        gl.glUseProgram(previous if previous and gl.glIsProgram(previous) else 0)
        log_samplers(program_id, self.sampler_units, os.path.basename(self.fragment_path))
        return program_id

    @staticmethod
    def _max_units(name: int, fallback: int) -> int:
        """O limite do driver para este tipo de unidade (o GL garante pelo menos o ``fallback``)."""
        try:
            return max(int(gl.glGetIntegerv(name)), fallback)
        except Exception:
            return fallback

    def _assign_image_units(self, program_id: int) -> dict[str, int]:
        """Atribui as unidades de imagem (a sombra acumulada escreve nelas com ``imageStore``).

        As imagens têm um namespace próprio: não entram no mapa de samplers. A consulta ao limite do
        driver só é feita quando a variante tem imagens de verdade — no OpenGL 3.3 sem image load/store
        o ``GL_MAX_IMAGE_UNITS`` nem existe.
        """
        result: dict[str, int] = {}
        locations = {name: gl.glGetUniformLocation(program_id, name) for name in self.IMAGE_UNITS}
        if not any(location >= 0 for location in locations.values()):
            return result
        limit = self._max_units(gl.GL_MAX_IMAGE_UNITS, 8)
        for name, unit in self.IMAGE_UNITS.items():
            if unit >= limit:
                continue
            location = locations[name]
            if location < 0:
                continue
            gl.glUniform1i(location, int(unit))
            result[name] = int(unit)
        return result

    def _assign_sampler_units(self, program_id: int) -> dict[str, int]:
        """Atribui uma unidade única a cada sampler ativo e devolve o mapa."""
        count = gl.glGetProgramiv(program_id, gl.GL_ACTIVE_UNIFORMS)
        active: list[tuple[str, int, int]] = []
        for index in range(int(count)):
            name, _size, kind = gl.glGetActiveUniform(program_id, index)
            if kind not in self.SAMPLER_TYPES:
                continue
            if isinstance(name, bytes):
                name = name.decode("utf-8", "replace")
            name = name.split("[", 1)[0]
            location = gl.glGetUniformLocation(program_id, name)
            if location >= 0:
                active.append((name, kind, location))
        used: dict[int, str] = {}
        result: dict[str, int] = {}
        # A unidade 0 é do atlas; a faixa útil depende da placa (o GL garante 16).
        limit = self._max_units(gl.GL_MAX_TEXTURE_IMAGE_UNITS, 16)
        for name, kind, location in active:
            preferred = self.EXTRA_SAMPLER_UNITS.get(name)
            if preferred is not None and 0 <= preferred < limit and preferred not in used:
                unit = preferred
            else:
                unit = next((candidate for candidate in range(1, limit) if candidate not in used), -1)
                if unit < 0:
                    raise RuntimeError(f"Sem unidade de textura livre para {name}")
            used[unit] = name
            result[name] = unit
            gl.glUniform1i(location, unit)
        # Variantes futuras (SHADOW_SHAPES etc.) reutilizam o mesmo mapa.
        self.sampler_units = result
        return result

    def _read_source(self, path: str) -> str:
        """Lê o conteúdo de um arquivo de shader."""
        if not os.path.exists(path):
            raise FileNotFoundError(f"Arquivo de shader não encontrado: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def _compile_shader(self, shader_type: int, source: str) -> int:
        """Compila um shader GLSL individual e verifica erros."""
        shader = gl.glCreateShader(shader_type)
        gl.glShaderSource(shader, source)
        gl.glCompileShader(shader)

        if not gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
            error_log = gl.glGetShaderInfoLog(shader).decode("utf-8")
            gl.glDeleteShader(shader)
            tipo = "Vertex" if shader_type == gl.GL_VERTEX_SHADER else "Fragment"
            raise RuntimeError(f"Erro ao compilar {tipo} Shader ({self.vertex_path if shader_type == gl.GL_VERTEX_SHADER else self.fragment_path}):\n{error_log}")
        return shader

    def use(self) -> None:
        """Ativa este programa de shader para renderização."""
        gl.glUseProgram(self.program_id)

    def unbind(self) -> None:
        """Desativa o programa de shader."""
        gl.glUseProgram(0)

    def __enter__(self) -> "Shader":
        self.use()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.unbind()

    def get_uniform_location(self, name: str) -> int:
        """Busca e armazena em cache o local da variável uniform pelo nome."""
        if name not in self._uniform_cache:
            loc = gl.glGetUniformLocation(self.program_id, name)
            self._uniform_cache[name] = loc
        return self._uniform_cache[name]

    def _record(self, name: str, setter, args) -> None:
        self._clock += 1
        self._values[name] = (setter, args)
        self._stamps[name] = self._clock

    def set_mat4(self, name: str, matrix: np.ndarray, record: bool = True) -> None:
        """Envia uma matriz 4x4 float32 para o shader."""
        if record:
            self._record(name, Shader.set_mat4, (np.array(matrix, dtype=np.float32),))
        loc = self.get_uniform_location(name)
        if loc != -1:
            gl.glUniformMatrix4fv(loc, 1, gl.GL_TRUE, np.ascontiguousarray(matrix, dtype=np.float32))

    def set_mat4_array(self, name: str, matrices: np.ndarray, record: bool = True) -> None:
        """Envia um vetor de matrizes 4x4 float32 (N, 4, 4) para o shader."""
        if record:
            self._record(name, Shader.set_mat4_array, (np.array(matrices, dtype=np.float32),))
        loc = self.get_uniform_location(name)
        if loc != -1:
            data = np.ascontiguousarray(matrices, dtype=np.float32)
            gl.glUniformMatrix4fv(loc, len(data), gl.GL_TRUE, data)

    def set_mat3(self, name: str, matrix: np.ndarray, record: bool = True) -> None:
        """Envia uma matriz 3x3 float32 para o shader."""
        if record:
            self._record(name, Shader.set_mat3, (np.array(matrix, dtype=np.float32),))
        loc = self.get_uniform_location(name)
        if loc != -1:
            gl.glUniformMatrix3fv(loc, 1, gl.GL_TRUE, np.ascontiguousarray(matrix, dtype=np.float32))

    def set_vec4(
        self,
        name: str,
        x: Union[float, Sequence[float], np.ndarray],
        y: float = 0.0,
        z: float = 0.0,
        w: float = 1.0,
        record: bool = True,
    ) -> None:
        """Envia um vetor 4D para o shader."""
        if isinstance(x, (np.ndarray, list, tuple)):
            x, y, z, w = (float(v) for v in x[:4])
        if record:
            self._record(name, Shader.set_vec4, (x, y, z, w))
        loc = self.get_uniform_location(name)
        if loc != -1:
            if isinstance(x, (np.ndarray, list, tuple)):
                gl.glUniform4f(loc, float(x[0]), float(x[1]), float(x[2]), float(x[3]))
            else:
                gl.glUniform4f(loc, float(x), float(y), float(z), float(w))

    def set_vec3(
        self,
        name: str,
        x: Union[float, Sequence[float], np.ndarray],
        y: float = 0.0,
        z: float = 0.0,
        record: bool = True,
    ) -> None:
        """Envia um vetor 3D para o shader."""
        if isinstance(x, (np.ndarray, list, tuple)):
            x, y, z = (float(v) for v in x[:3])
        if record:
            self._record(name, Shader.set_vec3, (x, y, z))
        loc = self.get_uniform_location(name)
        if loc != -1:
            if isinstance(x, (np.ndarray, list, tuple)):
                gl.glUniform3f(loc, float(x[0]), float(x[1]), float(x[2]))
            else:
                gl.glUniform3f(loc, float(x), float(y), float(z))

    def set_vec2(
        self,
        name: str,
        x: Union[float, Sequence[float], np.ndarray],
        y: float = 0.0,
        record: bool = True,
    ) -> None:
        """Envia um vetor 2D para o shader."""
        if isinstance(x, (np.ndarray, list, tuple)):
            x, y = (float(v) for v in x[:2])
        if record:
            self._record(name, Shader.set_vec2, (x, y))
        loc = self.get_uniform_location(name)
        if loc != -1:
            if isinstance(x, (np.ndarray, list, tuple)):
                gl.glUniform2f(loc, float(x[0]), float(x[1]))
            else:
                gl.glUniform2f(loc, float(x), float(y))

    def set_float(self, name: str, value: float, record: bool = True) -> None:
        """Envia um valor float para o shader."""
        if record:
            self._record(name, Shader.set_float, (value,))
        loc = self.get_uniform_location(name)
        if loc != -1:
            gl.glUniform1f(loc, float(value))

    def set_int(self, name: str, value: int, record: bool = True) -> None:
        """Envia um valor inteiro para o shader."""
        if record:
            self._record(name, Shader.set_int, (value,))
        loc = self.get_uniform_location(name)
        if loc != -1:
            gl.glUniform1i(loc, int(value))

    def set_bool(self, name: str, value: bool, record: bool = True) -> None:
        """Envia um valor booleano para o shader."""
        if record:
            self._record(name, Shader.set_bool, (value,))
        loc = self.get_uniform_location(name)
        if loc != -1:
            gl.glUniform1i(loc, 1 if value else 0)

    def delete(self) -> None:
        """Libera a memória da GPU de todas as variantes compiladas deste shader."""
        programs = {int(program) for program, _ in self._variants.values() if program}
        programs.add(int(getattr(self, "program_id", 0) or 0))
        programs.discard(0)
        if programs:
            try:
                if int(gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM)) in programs:
                    gl.glUseProgram(0)     # não dá para apagar o programa em uso
            except Exception:
                pass       # sem contexto (shader que nem chegou a compilar): nada a desligar
        for program in programs:
            try:
                gl.glDeleteProgram(program)
            except Exception:
                pass
        self._variants.clear()
        self.program_id = 0
        self._uniform_cache.clear()
        self.sampler_units.clear()

    def __del__(self) -> None:
        # Tenta liberar recursos com segurança se o contexto ainda existir
        try:
            self.delete()
        except Exception:
            pass
