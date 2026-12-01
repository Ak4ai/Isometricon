# 🗺️ Editor de mapa e objetos voxel

Modo de autoria do Isometricon: constrói um mapa/objeto voxel em uma plataforma
renderizada por shader e permite exportar o objeto e carimbá-lo em outro mapa.
É um modo **aditivo**: não altera `--terrain`, `--char` nem o editor de personagem.

> **Estado:** implementação na branch `feat/voxel-editor`. Cobre `FR-035` a
> `FR-073` (com biblioteca textual sem miniaturas e base plana em vez de terreno
> procedural). `.vox` (`FR-049`) e geração procedural (`FR-050`) continuam fora
> do escopo.

## ▶️ Como abrir

O editor também pode ser aberto pelo botão **Editor de mapa** no menu inicial.

```bash
# editor vazio (16×16×16)
python src/main.py --map-editor

# abre um mapa/objeto existente no editor
python src/main.py --map=assets/objects/casa_exemplo.json
python src/main.py --map-editor=assets/objects/casa_exemplo.json

# joga um mapa salvo no mundo isométrico (com colisão do token)
python src/main.py --terrain --map=saves/mapa.json
```

O botão **Editor de mapa** do menu abre o editor vazio. `F9` carrega um mapa
salvo. No editor gráfico, `N` e `F2` abrem o mesmo modal de nome/exportação; o
modal mostra o caminho final, avisa quando vai substituir um arquivo e, após
exportar, lembra o caminho `Menu → Nova aventura → /schem → Exportados`. Ao
terminar:

- `F2` exporta o objeto para `saves/objetos/<nome>.json`;
- `F5` salva o mapa em `saves/mapa.json`;
- `F10` ou o botão **Menu** pede confirmação, salva o mapa e volta ao menu;
- `Shift+F10` volta sem salvar;
- `Esc` abre a mesma confirmação.

Depois de voltar, **Nova aventura** cria o mundo e `/schem` já lista o objeto
exportado, sem fechar a aplicação.

O modo também funciona com `--frames`/`--screenshot`, útil para capturas:

```bash
python src/main.py --map-editor=assets/objects/casa_exemplo.json \
  --frames=3 --screenshot=artifacts/editor.png
```

## 🖥️ Layout tipo editor de imagem

O mundo não ocupa mais a janela inteira. Ele é desenhado num canvas delimitado
por uma moldura, à esquerda; ferramentas, ações, cores e texturas ficam numa
barra lateral sólida à direita. O canvas usa um viewport OpenGL próprio, então
a câmera, o raycast, o arrasto e o clique são calculados dentro dele — clicar na
barra lateral não coloca voxels atrás da UI.

A largura da barra e o canvas se ajustam à janela. O painel é rasterizado em 2×
e a moldura/área de desenho acompanham a resolução.

## 🕹️ Controles

| Ação | Controle |
|---|---|
| Apagar voxel apontado (com Construir selecionado) | Clique esquerdo |
| Construir voxel na face apontada | Clique direito |
| Aplicar Pintar, Carimbar ou Selecionar | Clique esquerdo |
| Trocar ferramenta (construir → pintar → carimbar → selecionar) | `Tab` / `Shift+Tab` |
| Escolher cor na roda HSV | clique na roda; barra abaixo ajusta o brilho |
| Escolher cor na paleta/recentes | clique no quadradinho |
| Alternar abas Cores/Texturas/Itens | clique nas abas ou `K` |
| Abrir a aba Itens (blocos que não são cubo cheio) | `I` |
| Escolher um item (laje, degrau, tocha, planta...) | clique no cartão; clique de novo volta ao cubo |
| Escolher textura pela grade | clique na miniatura |
| Filtrar texturas | Todas / Luz / Pedra / Madeira / Concreto / Natureza / Favoritas |
| Buscar textura | `S` ou clique no campo Buscar |
| Favoritar textura atual | `F` |
| Conta-gotas de material | `Alt` + clique no voxel |
| Ligar/desligar luz do material | `L` (escolher uma textura de luz já liga o nível do bloco) |
| Objetos de luz padrão | `lampiao`, `lanterna`, `tocha`, `lampada_glowstone`, `lampada_marinha`, `lampada_end_rod`, `fogueira`, `vela`, `cogumelo_luminoso` (biblioteca `F4`) |
| Próxima cor / anterior | `C` / `Shift+C` |
| Cor hexadecimal livre | `H`, digite 6 dígitos, `Enter` |
| Próxima textura / anterior | `X` / `Shift+X` |
| Pincel (1 a 8) | `-` / `=` |
| Espaçamento da grade | `[` / `]` |
| Girar objeto carimbado ou selecionado | `R` |
| Ligar/desligar grade da plataforma | `G` |
| Aumentar / diminuir o volume | `F7` / `F6` |
| Criar piso base plano | `F8` |
| Nomear/exportar objeto (modal) | `N` ou `F2` |
| Exportar pelo modal | digitar nome, `Enter` ou botão Exportar |
| Exportar objeto atual | `F2`/botão Exportar → modal → `saves/objetos/<nome>.json` |
| Carregar próximo objeto da biblioteca | `F3` |
| Abrir/fechar a lista da biblioteca | `F4` |
| Salvar mapa | `F5` |
| Carregar mapa | `F9` |
| Voltar ao menu (salvando o mapa) | `F10` ou botão **Menu**, confirmar com `F10` |
| Voltar ao menu sem salvar | `Shift+F10` |
| Cancelar a saída | `Esc` |
| Mover objeto selecionado | setas; `PageUp`/`PageDown` no Y |
| Duplicar / excluir objeto | `Ctrl+D` / `Delete` |
| Excluir carimbo apontado | `Delete` ou botão direito sobre o objeto |
| Biblioteca: escolher / carimbar | `↑`/`↓` / `Enter` |
| Biblioteca: duplicar / excluir arquivo | `D` / `Delete` (duas vezes) |
| Desfazer / refazer | `Ctrl+Z` / `Ctrl+Y` |
| Alternar vista: isométrica → topo (planta) → perspectiva | `P` (PageUp/PageDown inclinam na perspectiva) |
| Estrada em curva (3 cliques: início, controle, fim) | `B` (largura do pincel) |
| Portal sobre a estrada (pernas + semicírculo) | `Shift+B` (clique onde fica) |
| Cancelar estrada/portal | `Esc` |
| Ligar/desligar sombra do sol | `J` |
| Abrir/fechar o modo tutorial | `F1` ou botão **Tutorial** |
| Rotacionar câmera | `Q` / `E` |
| Zoom | Scroll |
| Pan | Botão do meio ou `Shift` + arrastar |
| Sair | `Esc` |

Com **Construir** selecionado, o botão direito constrói na célula vizinha à face
apontada; o botão esquerdo apaga o voxel apontado. Para construir em altura,
aponte o botão direito para o topo ou para a lateral de um voxel. As ferramentas
Pintar, Carimbar e Selecionar continuam usando o botão esquerdo.

## 🎓 Modo tutorial (visita guiada)

Espelha o **modo apresentação** do jogo, mas dentro do editor e no vocabulário
da matéria: cada passo mostra um **tópico de Computação Gráfica** (pipeline,
primitivas, cores, transformações, projeções, curvas, superfícies, iluminação,
sombras, emissão, partículas), como o editor implementa e, em destaque, a
**nossa parte**. Sem pesos e sem tabela de nota: é um roteiro didático para a
apresentação. O editor se arruma sozinho para o passo — escolhe a ferramenta, a
cor, o item, a aba, a rotação, a projeção, liga a sombra e solta as partículas —
e a cena de demonstração (`build_demo_project`) já tem piso, itens parciais, torre,
**uma lanterna e um bloco luminoso** (as duas fontes de luz) e um objeto carimbado
para a translação/rotação.

```bash
python src/main.py --tutorial        # começa no primeiro passo, na cena de demonstração
python src/main.py --tutorial=7      # começa no passo 7 (projeções)
```

Também abre pelo botão **Tutorial** da HUD ou por `F1`; `F1`/`Esc` fecham. Fora
os atalhos de navegação, o editor continua funcionando no meio da explicação
(dá para construir, pintar e girar durante a visita).

| Tecla | Ação |
|---|---|
| `→` / `PageDown` / `Espaço` | próximo passo |
| `←` / `PageUp` | passo anterior |
| `Home` / `End` | primeiro / último |
| `F1` / `Esc` | sair do tutorial |
| `--tutorial-auto[=N]` | auto-avanço (45 s por passo; para no último) |

### Os passos e o critério (com a aula)

Os quesitos da avaliação continuam sendo a estrutura do tutorial, **sem pesos**;
cada cartão diz de que aula vem o conceito.

| # | Critério | Aula | O que o passo mostra |
|---|---|---|---|
| 1 | Criatividade | 01–02 | o que é CG (síntese), o projeto e a nossa parte |
| 2 | Primitivas gráficas | 03–05 | ponto/linha/triângulo, rasterização, cubo = 12 triângulos, caixas e planos |
| 3 | Cores | 06–07 | RGB aditivo × CMYK subtrativo × HSV cilíndrico; roda, paleta, textura |
| 4 | Translação | 09 | matriz 4×4, setas movem o objeto, pan da câmera |
| 5 | Escala | 10 | volume, pincel e escala da HUD |
| 6 | Rotação | 11–12 | matriz de rotação, Euler, carimbo (R) e tabuleiro (Q/E) |
| 7 | Projeções | 14, 18 | três vistas (isométrica/topo/perspectiva), topo para ruas |
| 8 | Curvas | 21 | estrada em 3 cliques (B) e portal (Shift+B) |
| 9 | Superfícies | 22 | S(u,v), normais, UV, culling, superfícies parciais |
| 10 | Iluminação | 26 | ambiente + difusa (N·L) + pontuais |
| 11 | Sombra | 26 | raios do sol, janela 48×32×48, penumbra; J |
| 12 | Brilho | 26 | especular e emissão (canal > 1) |
| 13 | Sistema de Partículas | 25 | posição/velocidade/vida integradas por quadro |
| 14 | Conteúdo extra | — | o que é nosso e a exportação `/schem` |

### O que cada passo acrescentou ao editor

| Critério | Como aparece no editor |
|---|---|
| Primitivas | cubo (seis quads), caixas parciais (Box por célula) e planos em cruz (plantas), além das linhas da grade/seleção |
| Cores | roda HSV em coordenadas polares, paleta, recentes, hex, cor por voxel |
| Translação | setas movem o objeto selecionado; pan e zoom da câmera |
| Escala | volume 1..64 por eixo (`F6`/`F7`), pincel 1..8, HUD que se adapta à janela |
| Rotação | `R` gira o carimbo; `Q`/`E` giram o tabuleiro com animação |
| Projeções | `P` alterna ortográfica ↔ perspectiva (matriz de projeção) |
| Curvas | `B` carimba um arco de Bézier (64 amostras viram voxels); roda e pulso da UI são curvas |
| Superfícies | plataforma em um quad, faces com culling, superfícies parciais dos itens |
| Iluminação | sol + ambiente nos uniforms, luzes pontuais por material (até 8) |
| Sombra | `SunShadowRenderer` do jogo sobre uma janela 48×32×48 montada do mapa |
| Brilho | materiais luminosos somam emissão (canal > 1) |
| Partículas | brasas das lâmpadas e poeira ao construir/apagar, em cubinhos com vida |

## 🔁 Fluxo de trabalho

1. **Criar** o objeto/mapa no volume padrão (16×16×16). `F7`/`F6` mudam o volume.
2. **Material**: use a aba **Cores** (roda HSV, paleta de 16 cores, recentes ou
   `C`/`H`) e a aba **Texturas** (grade de miniaturas reais, ou `X`); a combinação
   é o material do voxel. A aba **Itens** (`I`) tem os blocos que não são cubo
   cheio — laje, degrau, cerca, muro, alçapão, porta, tocha, lanterna, vela,
   vaso, bigorna, bolo, escada de mão e plantas em cruz. Cada voxel guarda seu próprio índice de material. A
   cor atual aparece no quadrado do topo e o nome da textura fica no HUD. A grade
   tem filtros por categoria, busca textual (`S`), favoritos (`F`) e o
   conta-gotas (`Alt`+clique) copia cor e textura de um voxel existente.
3. **Nomear** com `N`: o nome interno fica no JSON e vira o nome do arquivo
   (sem acentos/espaços). **Exportar** com `F2`: grava
   `saves/objetos/<nome>.json`.
4. **Carimbar** com `F3`: carrega o próximo JSON de `assets/objects/` ou de
   `saves/objetos/`, ativa a ferramenta de carimbo, e `R` gira em 90°.
5. **Colocar** no mapa com clique esquerdo. Cada carimbo vira uma **construção
   independente** (não é achatado na base).
6. **Selecionar** com `Tab` até `Selecionar`, clicar no objeto: setas movem,
   `R` gira, `Ctrl+D` duplica e `Delete` exclui. A base embaixo é preservada.
7. **Salvar** o mapa com `F5`; reabrir com `F9`, `--map=...` ou jogar com
   `--terrain --map=...`.

Há um exemplo em [`assets/objects/casa_exemplo.json`](../assets/objects/casa_exemplo.json)
(207 voxels, 4 materiais): telhado em duas camadas, paredes de tijolo, janelas,
chaminé e **interior oco com 5×5×4 blocos livres**. As duas faces têm vãos de
porta abertos de 2×3 blocos, então o token consegue entrar e sair.

## 📦 Formato do objeto/mapa

JSON versionado, com identificador de formato:

```json
{
  "format": "isometricon-voxel-object",
  "version": 1,
  "kind": "object",
  "name": "casa_exemplo",
  "size": [7, 7, 7],
  "materials": [
    {"color": [172, 94, 76], "texture": "bricks"}
  ],
  "voxels": [[0, 0, 0, 0], [1, 0, 0, 0]]
}
```

- `blocks` vazio é `-1`; cada voxel referencia `materials[indice]`.
- A gravação é atômica (`.tmp` + `os.replace`).
- Mapas e objetos usam o mesmo formato; `kind` distingue os dois.
- Texturas são nomes de tiles do atlas do editor (`src/editor/material_atlas.py`).

## 🌍 Dois destinos: mapa independente ou mundo procedural

O mesmo objeto pode ser usado de duas formas:

```bash
# A) mapa independente finito
python src/main.py --map-editor
# F5 salva saves/mapa.json
python src/main.py --terrain --map=saves/mapa.json

# B) dentro do mundo procedural infinito
python src/main.py --terrain --object=assets/objects/casa_exemplo.json
```

No mundo procedural os objetos entram pelo **painel de construções**, o mesmo dos
`.schem` (ver `src/interactive/construction_panel.py`). Ele fica escondido até
rodar `/schem` no chat (ou abrir com `--object=...`):

- a lista (`F4` ou o botão **Construção**; `F3` pega a próxima) mistura os `.schem`
  de `assets/schematics/`, a vitrine `formas` e os objetos JSON do editor; os
  objetos exportados mais recentemente aparecem primeiro;
- o holograma segue o mouse no topo do terreno (caixa verde se cabe, vermelha se
  não) e o clique esquerdo fixa; as setas e `Shift`+`↑`/`↓` ajustam bloco a bloco;
- `R` gira (portas, escadas e baús giram junto), `V` ou **Selecionar** escolhe uma
  construção já colocada, `Delete` a remove, `N` dá nome, `Esc` fecha o painel.

Um objeto do editor vira uma construção como um `.schem`: tem colisão, entra na
revelação de cômodo e o terreno da caixa dele é cortado ao fixar. As cores dos
materiais vão junto; a textura de cada material é a do Minecraft com o mesmo nome.

As construções colocadas são salvas: no save do mundo (aberto pelo menu) ou, no
`--terrain` direto, em `saves/mundos/mundo_<seed>.json` (o arquivo antigo dos
objetos é lido e convertido). Uma construção cujo arquivo sumiu é pulada com um
aviso no chat.

Detalhes de requisitos em
[`SRS-INCREMENTO-MUNDO-PROCEDURAL.md`](SRS-INCREMENTO-MUNDO-PROCEDURAL.md).

## 🧱 Objetos independentes e base

A partir desta versão o carimbo **não é mais achatado** na base: ele vira um
`PlacedObject` com posição e rotação próprias. A tecla `F8` cria um piso base
plano; excluir uma construção revela a base que estava embaixo. O mapa salvo
guarda `base` + `objects`, e `--terrain --map=...` reconstrói os dois com
colisão do token.

O painel do editor tem botões clicáveis para ferramentas, salvar/carregar,
exportar, biblioteca, undo/redo, grade e base. A lista da biblioteca (`F4`) ainda
não gera miniaturas voxel; mostra uma janela de seis nomes em volta da seleção,
com a posição (`3/12`) e seleção por teclado.

## 📐 HUD adaptativa

O painel do editor usa uma escala lógica que diminui quando a janela é pequena.
A escala é aplicada à imagem e às hitboxes juntas, então clicar em uma miniatura
ou na roda continua funcionando em qualquer resolução. Em janelas grandes o
tamanho lógico é mantido; em janelas estreitas o painel encolhe para não sair da
tela. O painel de construções do `--terrain` segue a mesma regra para a largura.

## 💡 Elementos luminosos do Minecraft

O atlas do editor tem 32 texturas: as 16 de construção de sempre e mais 16 do
Minecraft, incluindo as de luz (`lantern`, `soul_lantern`, `torch`, `soul_torch`,
`glowstone`, `sea_lantern`, `shroomlight`, `jack_o_lantern`, `redstone_lamp_on`,
`end_rod`, `campfire_log_lit`, `candle_lit`). O filtro **Luz** da aba Texturas
mostra só elas.

Escolher uma textura de luz liga a emissão do material com o mesmo nível do
bloco — `src/world/light_blocks.py`, o mesmo mapa que o mundo usa nas
construções: lanterna e tocha 12, glowstone e lanterna do mar 15, vela 8. O `L`
continua alternando 0/15 à mão, e o conta-gotas copia o nível do voxel.

A biblioteca (`F4`) traz nove objetos prontos:

| Objeto | Textura da luz | Luz |
|---|---|---|
| `lampiao` | `glowstone` | 15 |
| `lanterna` | `lantern` | 12 |
| `tocha` | `torch` | 12 |
| `lampada_glowstone` | `glowstone` | 15 |
| `lampada_marinha` | `sea_lantern` | 15 |
| `lampada_end_rod` | `end_rod` | 14 |
| `fogueira` | `campfire_log_lit` | 12 |
| `vela` | `candle_lit` | 8 |
| `cogumelo_luminoso` | `shroomlight` | 15 |

Eles são gerados por `scripts/make_light_objects.py` (o JSON é o artefato; o
script guarda a especificação curta). Cada objeto carimbado vira **uma** luz
pontual, mesmo quando tem vários voxels de chama (o lampião tem cinco) — antes,
cada voxel gastava uma das oito luzes do shader. Para o editor desenhar cubos,
as texturas com transparência (tocha, vareta, vela) recebem no atlas a cor média
do desenho no fundo, em vez dos riscos brancos do PNG.

## 🧱 Itens: blocos que não são cubo cheio

A aba **Itens** (`I`) carrega os blocos do Minecraft que o mundo já modela em
`src/world/block_shapes.py` — o mesmo modelador da vitrine `formas`:

- lajes, degraus, alçapões, cercas, portões, muros e barras;
- placas de parede, portas, botões e placas de pressão;
- tocha, tocha de parede, lanterna, corrente e vela (as luminosas já vêm com a
  luz do bloco, igual à aba Texturas);
- vaso, bigorna, bolo, escada de mão e plantas em cruz (grama, papoula,
  dente-de-leão e cogumelo).

O cartão escolhe o bloco inteiro: textura do atlas, forma e luz. Clicar de novo
no mesmo cartão volta ao cubo cheio; escolher uma textura na aba Texturas também
volta. Cada item é gravado no material do voxel (`"item"` no JSON) e o objeto
exportado vira o bloco de verdade no mundo (`minecraft:oak_slab`,
`minecraft:torch`...), então a laje carimbada aqui aparece como laje no
`/schem`.

### Sombras e o macOS

O editor usa o mesmo `SunShadowRenderer` do jogo: monta uma janela 48×32×48 a
partir do mapa e deixa o shader lançar os raios do sol. As **formas dos blocos
parciais** (laje, planta, lanterna) entram na janela, então `--full-shadows` faz
a lanterna projetar a sombra da lanterna, e não a de um cubo inteiro.

No macOS o padrão é a variante **compat** (só cubos, a mesma que o jogo usa por
causa do driver Metal). Ela continua funcionando em qualquer Mac; a variante
completa foi testada no M2 com `--full-shadows` e renderiza sem erro. Para
voltar: `--compat-shadows`.

### Luz e rotação do tabuleiro

As luzes pontuais nascem no espaço local do projeto e são transformadas pelo
`model` da câmera antes de ir ao shader — é o que mantém a poça em volta da
lâmpada quando o tabuleiro gira com `Q`/`E`. O mundo faz o mesmo para as luzes
das construções. Para conferir, `python scripts/audit_light_angles.py` gira 12
ângulos e grava a folha de contato em `artifacts/light_angles.png`; o teste
`tests/test_light_space.py` trava a transformação.

### Como o item é desenhado (fidelidade ao mundo)

O editor reaproveita o modelador do mundo, mas com três cuidados de textura:

- **posição**: `box_face_quad`/`quad_vertices` recebem o canto mínimo da célula
  `(x, y, z)` — a forma tem de ocupar a própria célula, sem meia célula de
  deslocamento;
- **V invertido**: o atlas do editor sobe para a GPU espelhado (`FLIP_TOP_BOTTOM`,
  convenção dos cubos), enquanto as funções de forma usam a convenção do mundo
  (V de baixo para cima). Por isso o retângulo do tile é espelhado em V nas
  formas (`_shape_rect`); sem isso a laje lia a metade de cima do sprite (a
  lateral do bolo pegava a parte transparente do `cake_side`);
- **textura por face**: `sandstone_*` e `cake_*` usam topo/base próprios, a porta
  usa a textura que a peça pede (`oak_door_bottom`) e o alçapão usa
  `oak_trapdoor` — a mesma resolução que o `SchematicAtlas` faz por nome de
  bloco;
- **animação**: texturas animadas (lanterna, lanterna do mar, fogueira) são tiras
  verticais; o atlas fica com o primeiro quadro, como no atlas do mundo;
- **alpha**: plantas, barras e escada de mão mantêm o alpha (o shader descarta o
  transparente). Tocha, lanterna e vela têm duas variantes no atlas: a achatada
  (para usar em cubo) e a `_sprite`, com alpha, que os itens usam;
- **luz**: material luminoso recebe a cor quente do bloco (`light_blocks`) como
  no mundo, em vez de estourar para branco em cima da cor do material.

## 🛣️ Estradas e portais (mapas de RPG)

Três vistas (tecla `P`) ajudam a montar o mapa:

- **isométrica**: a vista de trabalho, com volume;
- **topo (planta)**: câmera ortográfica olhando de cima, para desenhar ruas no
  plano sem a distorção do ângulo;
- **perspectiva**: para conferir a rua em primeira pessoa (PageUp/PageDown
  inclinam, como no jogo).

**Estrada (`B`)**: são três cliques — o início (P0), o controle da curva (P1) e
o fim (P2). A curva é `B(t) = (1−t)²P0 + 2(1−t)tP1 + t²P2`, amostrada em 72
pontos e arredondada para células; a largura é a do pincel e a estrada pinta o
chão (ou abre caminho no vazio). Depois do segundo clique o traçado aparece em
fantasma antes de você fechar a estrada; `Esc` cancela.

**Portal (`Shift+B`)**: um clique coloca o arco (duas pernas + semicírculo) de
través na direção da última estrada — é o portal da vila no fim da rua. Ele só
ocupa células vazias, então não come a estrada.

A estrada usa a textura/cor atuais (sempre em cubo cheio) e entra no desfazer
como uma operação só.

## 🏗️ Arquitetura

| Arquivo | Papel |
|---|---|
| `src/editor/voxel_object.py` | grade, paleta de materiais, rotação, colagem, JSON |
| `src/editor/map_project.py` | volume base + `PlacedObject` (posição/rotação), JSON do mapa |
| `src/editor/map_world.py` | mapa estático jogável (`--terrain --map`), colisão |
| `src/editor/material_atlas.py` | atlas 8×6 de texturas de bloco e UVs |
| `src/editor/items.py` | catálogo dos itens (blocos parciais do Minecraft) |
| `src/editor/object_mesher.py` | malha com face culling, cor e textura por voxel |
| `src/editor/platform.py` | plataforma em um draw, com shader próprio |
| `src/editor/selection.py` | caixa delimitadora do objeto selecionado |
| `src/editor/map_editor.py` | ferramentas, picking, histórico, arquivos, render |
| `src/editor/editor_hud.py` | painel 2D (PIL + `HudQuad`) |
| `src/editor/particles.py` | partículas (brasa/poeira) em malha dinâmica |
| `src/editor/shadows.py` | janela de sombra montada do mapa para o `SunShadowRenderer` |
| `src/editor/tutorial.py` | passos, cartões e demonstração do modo tutorial |
| `assets/shaders/platform.vert/.frag` | superfície, grade, borda e célula do cursor |

O objeto é renderizado com o mesmo `world_textured` do terreno, então herda
iluminação ambiente/direcional e o pipeline de textura. A plataforma é desenhada
antes dos voxels, com blending e sem escrita de profundidade; a grade é calculada
no fragment shader em coordenadas locais, para continuar alinhada quando o
tabuleiro gira com `Q/E`.

## 🧪 Testes

```bash
pytest -q tests/test_editor_voxel_object.py tests/test_editor_mesher.py \
         tests/test_editor_map_editor.py tests/test_editor_map_project.py \
         tests/test_editor_map_world.py tests/test_construction_panel.py \
         tests/test_editor_tutorial.py tests/test_editor_items.py \
         tests/test_editor_lighting.py tests/test_light_space.py
```

Cobrem: paleta e materiais, get/set, redimensionamento, rotação, colagem,
serialização e arquivos inválidos; faces expostas, UVs e cores; e o controlador
(construir/pintar/apagar, desfazer/refazer, carimbo da casa, salvar/carregar e
atalhos).

## ⚠️ Limites do MVP

- A biblioteca tem lista textual (`F4`) com escolher/carimbar/duplicar/excluir,
  mas ainda não gera miniaturas voxel, categorias, busca nem importação por
  caminho digitado.
- Não há `.vox` nem geração procedural.
- O objeto colocado é transformado como um todo; não há edição de voxels dentro
  dele depois de carimbado (edite, exporte e carimbe de novo).
- O piso base é plano (`F8`); ainda não há terreno procedural como base do mapa.
- A base e os objetos colidem no `--terrain --map`, mas não há grid tático sobre
  o mapa carregado.
- O teto de materiais é 512 por objeto; o volume máximo é 64³.


## 🧱 Carimbos e construções

No editor, o **Carimbar** coloca um objeto independente. Para remover sem trocar
de ferramenta, aponte para ele e use `Delete` ou **botão direito**. O `Delete`
continua removendo o objeto selecionado quando há um.

No mundo, `/schem` abre a biblioteca primeiro; escolha uma construção na lista
(objetos exportados aparecem no filtro **Exportados**). O painel é modal:
enquanto está aberto, o personagem não anda nem interage com o mundo. Para
selecionar uma construção já fixada use `V` e clique nela; `Del` ou **botão
direito** remove a selecionada/apontada.
