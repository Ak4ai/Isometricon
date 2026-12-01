# 🎲 Isometricon

<div align="center">

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![GitHub Wiki](https://img.shields.io/badge/Docs-GitHub%20Wiki-blueviolet?logo=github)](https://github.com/Ak4ai/Isometricon/wiki)
[![OpenGL](https://img.shields.io/badge/OpenGL-3.3%2B%20Core-5586A4?logo=opengl&logoColor=white)](https://www.opengl.org/)
[![GLSL](https://img.shields.io/badge/Shaders-GLSL%20330-orange.svg)](docs/SHADERS.md)
[![Architecture](https://img.shields.io/badge/Architecture-Modular%20Voxel%20Engine-brightgreen)](docs/ARCHITECTURE.md)
[![CEFET-MG](https://img.shields.io/badge/CEFET--MG-Computação%20Gráfica-blue)](https://www.cefetmg.br/)

**Um motor gráfico 3D isométrico baseado em blocos (Voxel-based Virtual Tabletop Engine) para mesas de RPG tático.**

[📖 GitHub Wiki](https://github.com/Ak4ai/Isometricon/wiki) • [🏛️ Arquitetura A](docs/ARCHITECTURE.md) • [🟦 Arquitetura B](docs/EQUIPE_B_ARCHITECTURE.md) • [🎨 Shaders](docs/SHADERS.md) • [🔗 Integração](docs/INTEGRATION_SPEC.md) • [📋 Requisitos](docs/SRS.md) • [📋 Proposta](proposta.md)

</div>

---

## 📖 Visão Geral

O **Isometricon** é uma fundação de **Virtual Tabletop (VTT)** tridimensional com estética voxel (estilo *Minecraft*) renderizada sob uma **perspectiva isométrica ortográfica**.

O projeto foi concebido para atuar como um **auxílio visual gráfico de alto desempenho** para mestres e jogadores de RPG de mesa: o software cuida da renderização de terreno 3D, iluminação direcional, culling e renderização instanciada em OpenGL raiz, enquanto os jogadores aplicam regras e rolam seus dados na mesa física.

> 🎯 **Projeto dividido em dois subprojetos complementares no mesmo repositório:**
>
> - 🟩 **Equipe A — Motor do Mundo:** Pipeline gráfico de baixo nível, geração procedural de terreno (Perlin Noise), Chunks 3D, Face Culling (CPU) e Instanced Rendering (GPU).
> - 🟦 **Equipe B — Motor Interativo:** Raycasting 3D (Mouse Picking), grid overlay, miniaturas de personagens com matrizes de transformação e UI de fichas de RPG.

---

## 👥 Equipes e Divisão de Responsabilidades

| | 🟩 Equipe A — Motor do Mundo | 🟦 Equipe B — Motor Interativo |
|:---:|:---|:---|
| **Foco** | Geração, Otimização e Renderização do Terreno | Interação, Seleção e Interface de VTT |
| **Pasta principal** | `src/world/`, `src/rendering/`, `src/camera/` | `src/interaction/`, `src/integration/` |
| **Shaders** | `world.vert`, `world.frag`, `world_textured.*` | `highlight.vert/.frag`, `grid.vert/.frag`, `ui.vert/.frag` |
| **Milestones** | [Fases 1–4 Motor A](https://github.com/Ak4ai/Isometricon/milestones) | [Fases 1–3 Motor B](https://github.com/Ak4ai/Isometricon/milestones) |
| **Issues** | #5, #6, #7, #8, #9 | #27, #28, #29, #30, #31, #33 |
| **Documentação** | [ARCHITECTURE.md](docs/ARCHITECTURE.md) | [EQUIPE_B_ARCHITECTURE.md](docs/EQUIPE_B_ARCHITECTURE.md) |

---

## 🏛️ Arquitetura & Divisão Modular

```
Isometricon/
├── .github/
│   ├── workflows/             # CI / Automação de testes e linter
│   ├── ISSUE_TEMPLATE/        # Templates para tarefas de CG, bugs e features
│   └── PULL_REQUEST_TEMPLATE.md
├── assets/
│   ├── shaders/               # Shaders GLSL 330 core
│   │   ├── world.vert/frag          # 🟩 Shader de terreno
│   │   ├── world_textured.vert/frag # 🟩 Shader de terreno texturizado
│   │   ├── highlight.vert/frag      # 🟦 Shader de destaque/hover
│   │   ├── grid.vert/frag           # 🟦 Shader de grid overlay
│   │   └── ui.vert/frag             # 🟦 Shader 2D de UI
│   ├── textures/blocks/       # 🟩 1110 texturas PNG 16×16 de blocos
│   └── schematics/            # Schematics de referência
├── docs/
│   ├── ARCHITECTURE.md            # 🟩 Arquitetura do Motor do Mundo
│   ├── EQUIPE_B_ARCHITECTURE.md   # 🟦 Arquitetura do Motor Interativo
│   ├── INTEGRATION_SPEC.md        # 🔗 Contrato de integração A ↔ B
│   └── SHADERS.md                 # 🎨 Guia de iluminação e pipeline GLSL
├── src/
│   ├── camera/                # 🟩 Câmera Isométrica (Matrizes View & Ortho)
│   ├── math/                  # 🟩 Álgebra Linear (Vector3, Matrix4)
│   ├── rendering/             # 🟩 Mesh, TexturedMesh, Shaders, VAO/VBO/EBO
│   ├── world/                 # 🟩 Chunks 3D, VoxelGrid, Face Culling, Noise
│   ├── interaction/           # 🟦 Raycasting, Grid, Tokens, UI (Equipe B)
│   └── integration/           # 🔗 Bridge Equipe A ↔ Equipe B
├── tests/
│   ├── test_camera.py         # 🟩 Testes da câmera
│   ├── test_math.py           # 🟩 Testes de álgebra linear
│   ├── test_rendering.py      # 🟩 Testes de renderização
│   ├── test_version.py        # 🟩 Testes de versão
│   └── test_interaction.py    # 🟦 Testes do motor interativo (Equipe B)
├── docs/wiki/Proposta-do-Projeto.md  # Proposta acadêmica original
├── CONTRIBUTING.md            # Guia de contribuição
├── LICENSE
└── README.md
```

---

## 🔬 Fundamentos de Computação Gráfica

### 🟩 Motor do Mundo (Equipe A)

#### 1. 📐 Câmera Isométrica com Projeção Ortográfica
* **Ângulo de Rotação (Yaw):** $45°$ em torno do eixo Y.
* **Ângulo de Inclinação (Pitch):** $\arcsin(\tan(30°)) \approx 35.264°$ em torno do eixo X.
* **Matriz de Projeção Ortográfica:**

$$\mathbf{P}_{\text{ortho}} = \begin{bmatrix} \frac{2}{r - l} & 0 & 0 & -\frac{r + l}{r - l} \\ 0 & \frac{2}{t - b} & 0 & -\frac{t + b}{t - b} \\ 0 & 0 & \frac{-2}{f - n} & -\frac{f + n}{f - n} \\ 0 & 0 & 0 & 1 \end{bmatrix}$$

#### 2. ⚡ Face Culling na CPU
Para cada bloco em $(x, y, z)$, seus 6 vizinhos são inspecionados. Faces adjacentes a blocos sólidos são descartadas, reduzindo > 75% dos vértices enviados à GPU.

#### 3. 🎨 Shaders GLSL (Pipeline Programável)
* **Vertex Shader:** Aplica $\mathbf{MVP} = \mathbf{P}_{\text{ortho}} \times \mathbf{V} \times \mathbf{M}$ e repassa normais.
* **Fragment Shader:** Iluminação Lambertiana — $I = I_a \cdot k_a + I_d \cdot k_d \cdot \max(\vec{N} \cdot \vec{L}, 0)$.

### 🟦 Motor Interativo (Equipe B)

#### 4. 🎯 Raycasting 3D (Mouse Picking)
Converte o clique 2D do mouse em um raio 3D no espaço do mundo:

$$\vec{o}=\operatorname{unproject}(x_{ndc},y_{ndc},-1),\qquad
\vec{d}=\operatorname{normalize}(\operatorname{unproject}(x_{ndc},y_{ndc},1)-\vec{o})$$

Percorre a grade em ordem com 3D DDA e consulta somente os voxels atravessados;
o Slab Method fica disponível para AABBs de objetos isolados.

#### 5. 🖼️ Shaders de Destaque
Fragment Shader com efeito pulsante via `sin(u_Time)` e blending aditivo para hover e seleção.

#### 6. 🗂️ Matrizes de Transformação de Tokens
Cada miniatura tem sua própria matriz de modelo: $\mathbf{M} = \mathbf{T} \times \mathbf{R} \times \mathbf{S}$ com interpolação linear entre posições da grade.

---

## 🤝 Integração: Equipe A ↔ Equipe B

O **Isometricon** foi planejado com interfaces limpas no módulo `src/integration/` para desacoplar os dois subprojetos:

| Módulo | Equipe A (Motor do Mundo) | Equipe B (Motor Interativo) |
| :--- | :--- | :--- |
| **Responsabilidade** | Chunks, VoxelGrid, Terreno, Shaders, Otimização | Raycasting, Grid, Miniaturas, UI |
| **Fornece** | `VoxelGridProvider` e estado de frame no loop principal | Raycasting, grid, miniaturas e destaques |
| **Consome** | Dados de terreno por `VoxelGridProvider` | View, Projection, Model e viewport passados diretamente |

> Consulte [docs/INTEGRATION_SPEC.md](docs/INTEGRATION_SPEC.md) para a especificação completa do contrato.

---

## 🚀 Roadmap & Cronograma (30 Dias)

### 🟩 Equipe A — Motor do Mundo

```mermaid
gantt
    title Cronograma - Equipe A (Motor do Mundo)
    dateFormat  YYYY-MM-DD
    section Fase 1: Fundação Gráfica
    Pipeline OpenGL & Câmera Ortográfica    :done, a1, 2026-09-01, 7d
    Texturizacao Dinamica de Blocos         :done, a2, after a1, 3d
    section Fase 2: Voxel Engine
    Estrutura de Chunks 3D & Paletas        :b1, 2026-09-08, 7d
    Algoritmo de Face Culling (CPU)         :b2, after b1, 6d
    Geração Procedural (Perlin Noise)       :b3, after b1, 7d
    section Fase 3: Otimizações & Integração
    Iluminação Direcional GLSL              :c1, after b2, 5d
    Frustum Culling & Instancing            :c2, after c1, 5d
    Integração Final com Equipe B           :c3, after c2, 3d
```

### 🟦 Equipe B — Motor Interativo

```mermaid
gantt
    title Cronograma - Equipe B (Motor Interativo)
    dateFormat  YYYY-MM-DD
    section Fase 1: Fundação Interativa
    Raycasting 3D (Mouse Picking)  :b1, 2026-09-01, 7d
    Shaders de Destaque (Hover)    :b2, after b1, 5d
    Grid Overlay                   :b3, after b1, 5d
    section Fase 2: Miniaturas e Transformações
    Sistema de Tokens 3D           :c1, after b2, 7d
    UI Overlay (Fichas de RPG)     :c2, after b2, 7d
    section Fase 3: Integração Final
    Módulo de Integração A<->B     :d1, after c1, 5d
    Testes End-to-End              :d2, after d1, 3d
```

---

## 💻 Como Rodar o Projeto

### Pré-requisitos
* **Python 3.10+** (recomendado 3.12)
* **OpenGL 3.3 Core Profile** ou superior (GPU dedicada recomendada)
* **Git** e **VS Code** (opcional, mas recomendado)

### 🚀 Execução Rápida (3 Passos)

1. **Clone o repositório:**
   ```bash
   git clone https://github.com/Ak4ai/Isometricon.git
   cd Isometricon
   ```

2. **Instale as dependências:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Inicie o motor gráfico:**
   ```bash
   python src/main.py              # demonstração do cubo
   python src/main.py --terrain    # mundo voxel
   python src/main.py --char       # personagem
   python src/main.py --map-editor # editor de mapa/objetos voxel
   ```
   *(Ou abra no VS Code e pressione **F5**!)*

> 💡 **GPU Dedicada:** O programa detecta e usa automaticamente sua GPU NVIDIA/AMD dedicada via driver hints (NVIDIA Optimus / AMD PowerXpress).

O jogo abre no menu de boas-vindas: crie um mundo por nome e seed, continue um mundo salvo, configure controles ou consulte os créditos. Durante a partida, **ESC** abre a pausa. Veja [Menus e mundos](docs/MENUS.md) para os dados salvos e as opções disponíveis.

O menu inicial também tem o botão **Editor de mapa**, além dos modos de diagnóstico
`--terrain` e `--char`.

### 🗺️ Editor de mapa/objetos

O modo `--map-editor` abre uma plataforma com shader próprio para construir
objetos voxel com cor e textura por voxel, exportar/carimbar objetos e salvar o
mapa. Há uma casa de exemplo em `assets/objects/casa_exemplo.json`:

```bash
python src/main.py --map-editor
python src/main.py --map=assets/objects/casa_exemplo.json
python src/main.py --terrain --map=saves/mapa.json   # joga o mapa salvo
```

O mesmo objeto também pode ser colocado **dentro do mundo procedural infinito**:

```bash
python src/main.py --terrain --object=assets/objects/casa_exemplo.json
```

No `--terrain`, as construções entram pelo **painel de construções** do `/schem`
(ou o `--object=...` já abre o painel com o objeto):

```text
/schem
```

Depois: `P` coloca, `F4` abre a lista, `F3` pega a próxima, `R` gira, `N` nomeia,
`V` seleciona, `Delete` remove e `Esc` fecha. O painel mistura os `.schem` de
`assets/schematics/`, a vitrine de formas e os objetos JSON do editor. A lista
tem miniaturas isométricas, filtros **Tudo / Exportados / Schem**, clique na
linha para escolher e clique na prévia para abrir a biblioteca. `E`/`T` também
trocam o filtro. As miniaturas são geradas uma vez e ficam em cache.

As construções são salvas no mundo do menu ou, no `--terrain` direto, em
`saves/mundos/mundo_<seed>.json` (o formato antigo é lido e convertido). Ao
entrar em uma casa, a **revelação de cômodo** do jogo ilumina o espaço fechado e
o corredor da câmera abre onde algo tapa o personagem.

A UI do editor agora é dockada como um editor de imagem: o mundo 3D fica num
canvas próprio, com moldura, e as ferramentas/cores/texturas ocupam uma barra
lateral sólida à direita. O canvas encolhe junto com a janela; os cliques do
mundo são convertidos para o viewport do canvas e não para a janela inteira.

**Modo tutorial:** `python src/main.py --tutorial` (ou `--tutorial=N`) abre a
visita guiada pelo editor — um cartão por tópico de Computação Gráfica
(pipeline, primitivas, cores, translação, escala, rotação, projeções, curvas,
superfícies, iluminação, sombras, emissão e partículas), com o editor se
arrumando sozinho para demonstrar cada feature e com a nossa parte em destaque. `F1` abre a qualquer momento e o botão **Tutorial** da HUD faz o mesmo;
`←/→` navegam, `F1`/`Esc` saem. O detalhe dos passos e da tabela de avaliação
está em [docs/EDITOR.md](docs/EDITOR.md#-modo-tutorial-visita-guiada).

Controles do editor: `Tab` troca a ferramenta (construir/apagar/pintar/carimbar/selecionar),
as abas **Cores**/**Texturas** (ou `K`) trocam o painel; a roda HSV, a paleta e as
cores recentes selecionam a cor; a grade de miniaturas seleciona a textura;
`H` digita cor hexadecimal, `Alt+clique` pega cor/textura de um voxel,
`S` busca textura, `F` favorita a textura atual, `-`/`=` mudam o pincel,
`[`/`]` o passo da grade, clique esquerdo aplica, `R` gira o objeto, setas movem o
selecionado, `Ctrl+D` duplica, `Delete` exclui, `F2` exporta, `F3` carrega objeto,
`F5`/`F9` salvam/carregam o mapa, `F6`/`F7` mudam o volume, `F8` cria um piso
base, `F4` abre a biblioteca, `N` nomeia o objeto e `Ctrl+Z`/`Ctrl+Y`
desfazem/refazem. `F2` ou o botão **Exportar** abre o modal **Salvar objeto**: nome editável,
caminho ao vivo em `saves/objetos/<slug>.json`, aviso de sobrescrita e
confirmação. O mesmo modal abre com `N`; depois de exportar, ele mostra o caminho
e o atalho `Menu → Nova aventura → /schem → Exportados`. O painel tem botões
clicáveis para as ferramentas e ações principais. A biblioteca inclui
**lampiao**, **lanterna**, **tocha**, **lampada_glowstone**, **lampada_marinha**,
**lampada_end_rod**, **fogueira**, **vela** e **cogumelo_luminoso** em
`assets/objects/` (gerados por `scripts/make_light_objects.py`); escolher uma
textura de luz (lanterna, tocha, glowstone...) já liga a emissão do material e
`L` alterna manualmente (0–15). A aba **Itens** (`I`) tem os blocos que não são
cubo cheio — laje, degrau, cerca, muro, alçapão, porta, tocha, lanterna, vaso,
bigorna, bolo, escada de mão e plantas — com a forma do `block_shapes.py` do
mundo; o objeto exportado vira o bloco de verdade no `/schem`. Esses voxels alimentam até 8 luzes pontuais no
shader do editor e no mapa jogável. `F10` (ou o botão
**Menu**) pede confirmação para salvar o mapa e voltar ao menu; `Shift+F10` volta
sem salvar. Assim o fluxo menu → editor → menu → nova aventura funciona na mesma
execução, e o objeto exportado já aparece em `/schem` na aventura seguinte.
Detalhes em
[`docs/EDITOR.md`](docs/EDITOR.md) e
[`docs/SRS-INCREMENTO-MUNDO-PROCEDURAL.md`](docs/SRS-INCREMENTO-MUNDO-PROCEDURAL.md).

### 🍎 macOS e HiDPI

A janela usa o tamanho do framebuffer internamente e mantém o tamanho lógico
separado para as HUDs. Isso corrige a cena que aparecia em apenas um canto da
tela e os cliques desalinhados no Retina.

O driver OpenGL/Metal do macOS não monta a pipeline completa das sombras por
voxels com formas parciais. O jogo detecta Darwin e usa automaticamente uma
variante compatível, que preserva:

- sombra do sol pela máscara e pelo horizonte;
- revelação de cômodo;
- sombra 2D dos personagens;
- terreno, água e construções.

Nessa variante, blocos parciais (laje, planta) fazem sombra como se ocupassem a
célula inteira. Use `--compat-shadows` para forçar o modo em qualquer sistema ou
`--full-shadows` para tentar o caminho completo no macOS (hoje ele cai para
software neste driver).

Para diagnosticar:

```bash
python src/main.py --terrain --seed=777 --gl-log
```

O log mostra contexto, unidades de textura e samplers. Detalhes em
[`docs/MENUS.md`](docs/MENUS.md).

### 🔤 Fontes

A interface usa **Inter** no texto comum e **JetBrains Mono** em coordenadas,
chat e rótulos técnicos. As duas fontes são empacotadas em `assets/fonts/` com
licença OFL e carregadas por `src/core/fonts.py`; o editor e o painel de
construções rasterizam suas HUDs em 2× para manter o texto nítido em telas
Retina. Detalhes em [`assets/fonts/README.md`](assets/fonts/README.md).

### ⚡ Desempenho e zoom

O mundo é **fragment-bound** perto do personagem: quanto mais a tela é coberta por
terreno, maior o custo por pixel. A sombra do sol em qualidade alta chega a 18
raios por pixel, cada um percorrendo até 56 células; é o ajuste mais pesado da
cena. Ao afastar o zoom, o terreno ocupa menos pixels e o FPS sobe.

Em máquinas mais lentas, use **Sombras do sol: Média/Baixa**, **Escala da
resolução: 75%** e **MSAA: 2×**. O plano `far` da câmera em perspectiva agora
acompanha o zoom, então o mundo não desaparece mais no zoom máximo.

### 🕹️ Controles

| Ação | Controle |
|------|----------|
| Rotacionar bloco | `Q` / `E` |
| Zoom | Scroll do mouse |
| Pan (mover câmera) | `Espaço + Arrastar` ou `Botão do Meio` |
| Toggle grid | `G` *(Equipe B)* |
| Selecionar bloco | `Clique esquerdo` *(Equipe B)* |
| Mover miniatura | `Clique no destino` *(Equipe B)* |
| Pausar / retomar | `ESC` |

### 🎞️ Modo apresentação

Os slides da disciplina por cima do terreno ao vivo; a cena de fundo de cada slide ilustra o assunto
(wireframe no face culling, só textura / só luz nos shaders, giros e zoom na câmera, contadores de faces e chunks).
Alguns slides abrem a tela do jogo de que falam, para quem apresenta mexer com o mouse: o painel do /mestre
(iluminação, névoa), a tela de criação do personagem, uma luta de verdade contra dois inimigos e o painel de
construções. Ao trocar de slide a tela fecha; nada é gravado e os inimigos da luta somem.

```bash
python src/main.py --apresentacao            # começa no slide 1, sempre com a mesma seed de fundo
python src/main.py --apresentacao --slide=7  # começa no slide 7 (--seed N troca o terreno)
python src/main.py --apresentacao --janela   # em janela em vez de tela cheia
```

| Ação | Tecla |
|------|-------|
| Próximo slide (ou próximo passo do pipeline) | `→`, `Page Down` |
| Pular no jogo | `Espaço` |
| Slide anterior | `←`, `Page Up` |
| Primeiro / último | `Home` / `End` |
| Esconder / mostrar os cartões | `H` |
| Tela cheia / janela | `F11` |
| Sair da apresentação (o jogo continua) | `ESC` |

Os textos ficam em `src/interactive/presentation_slides.py`.

### 🧪 Executando os Testes Unitários
```bash
pytest -v
```

---

## 📦 Compilação Local de Executáveis (.exe / Linux)

```bash
# Compilar para o seu sistema operacional atual:
python scripts/build.py

# Windows (portátil e OneFile):
python scripts/build.py --windows --onefile

# Linux (via WSL no Windows):
python scripts/build.py --linux

# Limpar arquivos temporários:
python scripts/build.py --clean
```

No Windows, consulte [build, saves e verificação dos executáveis](docs/WINDOWS_DISTRIBUTION.md). Para gerenciar
mundos e construções, veja [persistência e migração de saves](docs/PERSISTENCIA.md). Antes de redistribuir o pacote,
consulte a [procedência dos recursos](docs/PROCEDENCIA-ASSETS.md).

> 💡 **Atalho no VS Code**: Pressione **`Ctrl + Shift + B`** para o menu de compilação!

---

## 🏷️ Versionamento Automático & Releases

* **Arquivo de Versão Central ([`VERSION.txt`](VERSION.txt))**: Controla a versão semântica (ex: `0.1.0`).
* **Sincronização em Tempo Real**: Thread assíncrona compara commit local com `origin/main` e exibe status no console.
* **Esteira de Releases**: O GitHub Actions compila e valida os pacotes ao alterar `VERSION.txt` na `main`. A publicação requer [acionamento manual](CONTRIBUTING.md) depois da confirmação das permissões dos assets.
  - 📦 `Isometricon-v<VER>-Windows-Portable.zip`
  - 💿 `Isometricon-v<VER>-Windows-Installer.exe` (OneFile executável diretamente)
  - 🐧 `Isometricon-v<VER>-Linux-Portable.tar.gz`

---

## 👥 Autores & Contribuições

* **🟩 Equipe A (Motor do Mundo):** Motor central de renderização, geração de terreno, câmera isométrica e otimizações de GPU.
* **🟦 Equipe B (Motor Interativo):** Raycasting 3D, seleção de blocos, miniaturas de personagens e interface de VTT.
* **Instituição:** CEFET-MG — Disciplina de Computação Gráfica.

---

## 📄 Licença

Este projeto está licenciado sob a licença [MIT](LICENSE).
