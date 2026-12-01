# Plano da apresentação — modo tutorial

Roteiro da visita guiada do editor para a apresentação de **Computação Gráfica**.
Os **quesitos da avaliação continuam sendo a espinha do tutorial** (a tabela que
a disciplina pediu), sem pesos: cada cartão mostra o critério, a **aula** de onde
vem o conceito, o que o editor faz e o bloco **NOSSA PARTE**. A matéria serve
para enriquecer o texto de cada cartão, não para trocar os critérios.

## Narrativa

1. **Abertura** (critério *Criatividade*, aulas 01–02): o que é CG (síntese,
   não análise), o projeto Isometricon e a nossa parte — interface, editor e
   compatibilidade com o jogo.
2. **O pipeline nos critérios** (Primitivas, Cores, Translação, Escala,
   Rotação, Projeções, Curvas, Superfícies, Iluminação, Sombra, Brilho,
   Partículas): cada cartão liga o conceito da aula à feature viva do editor.
3. **Fechamento** (*Conteúdo extra*): o que é nosso, como exportar o mapa para
   o mundo e como rodar de novo.

## Formato

- Abre com `python src/main.py --tutorial` (ou pelo botão **Tutorial do
  editor** no menu); `←/→/Espaço` navegam, `F1`/`Esc` saem.
- **24 passos**: as 14 etapas originais do editor, seguidas de 10 etapas da UI.
  O auto-avanço continua opcional; reserve tempo adicional para o novo capítulo.
- **Auto-avanço opcional** para o palco: `--tutorial-auto` (45 s por passo) ou
  `--tutorial-auto=30`. As setas continuam funcionando e o último cartão para.
- Cada cartão traz **CRITÉRIO · …**, **AULA …**, o conceito, 2–3 bullets e
  **NOSSA PARTE**.

## Roteiro passo a passo

| # | Critério | Aula | Demonstração | O que dizer |
|---|---|---|---|---|
| 1 | Criatividade | 01–02 | abre o editor, gira o tabuleiro | “CG é síntese: dados → imagem. O Isometricon é o mundo; o editor é a nossa parte.” |
| 2 | Primitivas gráficas | 03–05 | aba Itens, mostra o grid | “A GPU só desenha ponto, linha e triângulo; o cubo são 12 triângulos e a tela é a matriz de pixels.” |
| 3 | Cores | 06–07 | roda HSV, paleta, textura | “RGB é aditivo, CMYK subtrativo; HSV é o mesmo RGB em coordenadas cilíndricas — matiz = ângulo.” |
| 4 | Translação | 09 | setas movem o banco | “P' = P + T; com w=1 vira matriz 4×4, igual às outras transformações.” |
| 5 | Escala | 10 | `F7`/`F6`, `+`/`-` | “Escala multiplica coordenadas; fora da origem ela também desloca.” |
| 6 | Rotação | 11–12 | `R` no carimbo, `Q`/`E` no tabuleiro | “Girar em torno de um ponto = translação + rotação + translação inversa; em 3D, Euler.” |
| 7 | Projeções | 14, 18 | `P` cicla isométrica → topo → perspectiva | “A topo é a planta para desenhar as ruas; a perspectiva conferir em primeira pessoa.” |
| 8 | Curvas | 21 | `B` desenha a estrada (P0, controle, P2); `Shift+B` o portal | “Bézier amostrada em células: a rua curva e o portal no fim dela.” |
| 9 | Superfícies | 22 | aba Texturas, plataforma | “S(u,v) aproximada por triângulos; cada face tem normal e UV.” |
| 10 | Iluminação | 26 | lâmpada acesa, luzes pontuais | “Ambiente + difusa (N·L) + especular; a normal decide o quanto cada face recebe.” |
| 11 | Sombra | 26 | `J` liga/desliga, torre | “Sombra é oclusão: raio do ponto até o sol; penumbra com vários raios.” |
| 12 | Brilho | 26 | glowstone e lanterna | “Brilho especular e emissão: o shader soma o canal acima de 1.” |
| 13 | Sistema de Partículas | 25 | brasas da lâmpada, construir/apagar | “Posição, velocidade e vida, integradas por quadro; o conjunto faz o efeito.” |
| 14 | Conteúdo extra | — | menu → tutorial → editor | “Interface, editor e compatibilidade: o mapa vira o `/schem` que o mundo carrega.” |

## Nossa parte (marcar em toda a apresentação)

| Frente | O que é nosso |
|---|---|
| Interface | HUD dockada, canvas com moldura, abas Cores/Texturas/Itens, roda HSV, biblioteca, modais, cartões do tutorial, escala em Retina/4K |
| Editor | ferramentas (construir, pintar, apagar, carimbar, selecionar), 32 itens de bloco parcial, volume, pincel, undo/redo, save/load, exportação |
| Extras | luzes pontuais por material, sombras (janela + `SunShadowRenderer`), partículas, arco de Bézier, projeção interativa |
| Compatibilidade | mesmo shader `world_textured`, mesmo layout de vértice (11 floats), mesmo atlas/`SchematicAtlas`, exportação `/schem` que o mundo lê, mapa estático jogável, variante `COMPAT_SUN_SHADOWS` no macOS, HiDPI (janela lógica × framebuffer) |

## Estado e pendências

- [x] Cartões por critério, sem pesos, com a aula e o bloco **NOSSA PARTE**.
- [x] Texto dos cartões enriquecido com a matéria (definições das aulas 01–26).
- [x] `--tutorial-auto[=N]` para o palco (para no último cartão).
- [x] Cena do tutorial com uma lanterna e um bloco luminoso.
- [ ] Ensaiar o tempo: 14 etapas do editor + 10 da UI; ajustar --tutorial-auto conforme o tempo disponível.
- [ ] Decidir a sombra da apresentação: padrão compat (cubo) ou
      `--full-shadows` (formas dos blocos, testado no macOS).
- [ ] Reserva: mapa salvo em `saves/mapa.json` caso o tutorial não abra.


## Capítulo da UI (depois do editor)

As 14 etapas acima permanecem na mesma ordem, incluindo o fechamento do editor.
A partir da etapa 15, os menus reais do jogo são mostrados com cartões laterais no mesmo estilo escuro/dourado.
O cartão fica fora do viewport dos menus. A janela lógica e o framebuffer são tratados separadamente para HiDPI.

| # | Tema | Tela demonstrada |
|---|---|---|
| 15 | Interface, protótipo Figma e identidade visual | Menu inicial |
| 16 | Biblioteca, saves e exclusão com confirmação | Mundos |
| 17 | Nome, seed, prévia e opções de terreno | Criação |
| 18 | Rascunho, aplicação e remapeamento | Configurações |
| 19 | Captura da cena e suspensão da simulação | Pausa |
| 20 | GLFW → estado Python → imagem RGBA Pillow → quad OpenGL | Menu inicial |
| 21 | Papel de Python, GLFW e Pillow na geração da imagem | Menu inicial |
| 22 | Papel de NumPy, OpenGL, GLSL e JSON | Menu inicial |
| 23 | Cache, atualização parcial e transições na GPU | Menu inicial |
| 24 | Conclusão: navegação, autoria e integração | Sobre |

Abra diretamente com `python src/main.py --tutorial=15`. `--tutorial` continua iniciando no editor.
Neste capítulo, **Page Up/Down** navegam; as setas e Espaço pertencem aos menus e aos campos.
Home/End vão ao primeiro/último cartão; F1/Esc encerram o tutorial e retornam ao editor.
Quando há um campo ou captura de tecla em edição, Esc é tratado primeiro pelo menu.
O auto-avanço continua pelas novas etapas e para ao chegar à última.

Preferências e mundos da demonstração são criados em uma pasta temporária, removida ao fechar a sessão.
Criar/carregar um mundo volta à biblioteca de demonstração; não abre nem sobrescreve partidas pessoais.
Aplicar configurações grava apenas o JSON temporário. Ao voltar ao editor, o mapa e a câmera existentes são preservados.

Implementação: `src/editor/tutorial.py` (roteiro), `src/editor/tutorial_ui.py` (menus e cartões),
`run_editor_session` em `src/main.py` (entrada, renderização e retorno).
