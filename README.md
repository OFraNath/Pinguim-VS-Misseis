# 🐧 Pinguim vs Mísseis

Um jogo platformer feito em **Python + Pygame**. Você é um pinguim na
Antártida que precisa coletar pães enquanto mísseis te perseguem!

![estado](https://img.shields.io/badge/python-3.8%2B-blue) ![estado](https://img.shields.io/badge/pygame-2.x-orange)

## Como executar

1. Instale o Pygame (apenas na primeira vez):

   ```
   pip install pygame
   ```

2. Inicie o jogo:

   ```
   python pinguim_vs_misseis.py
   ```

## Controles

| Tecla                  | Ação                                      |
|------------------------|-------------------------------------------|
| `←` `→` ou `A` `D`     | Mover                                     |
| `ESPAÇO` / `↑` / `W`   | Pular (segure para pular mais alto; aperte 2x no ar = **pulo duplo**, com metade da força) |
| `SHIFT`                | **Dash** em 8 direções (com as teclas de movimento; recarrega em ~0,9 s) |
| `P`                    | Pausar / continuar                        |
| `R`                    | Reiniciar                                 |
| `M`                    | Ligar/desligar o som                      |
| `ESC`                  | Voltar ao menu / sair                     |

## Regras

O jogo tem **3 fases**: a dificuldade aumenta e a quantidade de pães
aumenta a cada fase.

| Fase | Pães para concluir | Dificuldade dos mísseis |
|------|--------------------|-------------------------|
| 1    | 10                 | Normal                  |
| 2    | 20                 | Mais rápidos e frequentes |
| 3    | 30                 | A mais difícil          |

- Cada pão vale **100 pontos**; concluir a Fase 3 vence o jogo (+1000).
- **Mapa grande com câmera**: o mundo tem 1800×1100 px (bem maior que a
  tela) e a câmera segue o pinguim suavemente, mostrando prateleiras de
  gelo em alturas diferentes.
- **Mísseis te perseguem**: disparam das bordas da tela (cuidado com o
  aviso `!` piscando) e explodem por perto — o raio da explosão também
  machuca, então desvie! O dash (`SHIFT`) é sua melhor fuga.
- Você tem **3 vidas** (até 5: ganhe +1 ao concluir cada fase).
- **Se o pinguim morrer, a partida recomeça da Fase 1.**
- Seu recorde fica salvo em `recorde_pinguim.txt`.

## Versão Android (APK)

O arquivo **`Pinguim VS Misseis.apk`** (na mesma pasta) é a versão mobile do
jogo, empacotada como um único jogo HTML5 dentro de um hospedeiro WebView:

- **Tela cheia real**: a viewport acompanha a proporção do aparelho (sem
  barras pretas) e barra de status + barra de navegação ficam ocultas
  (modo imersivo fixo; um swipe revela temporariamente).
- **Leve**: ~33 KB, sem internet, sem permissões, sem arquivos externos —
  arte, efeitos e trilha são procedurais (WebAudio), como no original.
- **Assinatura**: apenas a chave debug padrão do Android (nenhum processo
  manual de assinatura é necessário); instale e pronto.
- **Controles por toque**:
  • **stick analógico** (toque e arraste na metade esquerda) — mover e
    direcionar o dash (apenas direção; o pulo é um botão próprio);
  • **PULO** (botão grande à direita) — pular (segure para pular mais
    alto; 2º toque no ar = **pulo duplo**);
  • **DASH** — dash na direção do stick (ou para a frente, se neutro);
  • botões de **pausa** e **som** no canto superior direito.
  Teclado também funciona (setas/WASD, Espaço, Shift, P, R, M).
- **Áudio**: trilha ambiente + efeitos gerados por código; o botão de som
  liga/desliga tudo.
- O recorde é salvo no armazenamento local do aplicativo.

O jogo é o arquivo **`pinguim_vs_misseis.html`** — pode ser aberto em
qualquer navegador (duplo clique) para jogar no computador.

## Detalhes técnicos

- Tudo é desenhado com primitivas do Pygame — **nenhum arquivo de imagem
  ou som externo** é necessário.
- Os efeitos sonoros são gerados proceduralmente por código (ondas
  senoidais, quadricas, serra e ruído branco).
- Física com *coyote time*, *jump buffer*, pulo de altura variável e
  pulo duplo.
- Dash em 8 direções com cooldown, partículas e som próprio.
- Câmera com seguimento suavizado (lerp) limitada aos limites do mapa.
- Efeitos: neve caindo, aurora boreal, rastro de foguete, explosões com
  partículas e tremor de câmera.