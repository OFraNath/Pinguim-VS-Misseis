# -*- coding: utf-8 -*-
"""
======================================================================
  PENGUIM vs MISSEIS — um platformer feito em Python + Pygame
======================================================================
  Você é um pinguim faminto na Antártida. Sua missão é coletar
  pães, mas mísseis te perseguem sem descanso. Pule, desvie e
  sobreviva o máximo que puder!

  CONTROLES
    ← → ou A D ..... mover
    ESPAÇO / ↑ / W .. pular (segure p/ mais alto; 2x no ar = double jump)
    SHIFT .......... dash em 8 direções
    P ............... pausar / continuar
    R ............... reiniciar
    M ............... ligar/desligar o som
    ESC ............. voltar ao menu / sair

  COMO EXECUTAR
    pip install pygame
    python pinguim_vs_misseis.py
======================================================================
"""

import math
import os
import random
import sys
from array import array

import pygame

# ----------------------------- CONFIGURAÇÕES ------------------------------

LARGURA, ALTURA = 900, 600          # tela (viewport da câmera)
MUNDO_LARG, MUNDO_ALT = 1800, 1100  # mapa completo: a câmera segue o pinguim
FPS = 60

GRAVIDADE = 1600.0        # px/s²
VEL_MOV = 270.0           # velocidade horizontal máxima
ACEL_MOV = 2000.0         # aceleração horizontal
ATRITO = 2600.0           # desaceleração quando não há input
IMPULSO_PULO = 640.0      # velocidade inicial do pulo
CORTE_PULO = 220.0        # limite de subida ao soltar a tecla cedo
TEMPO_COYOTE = 0.12       # tolerância de pulo ao sair da beirada
TEMPO_BUFFER = 0.14       # pulo apertado antes de pousar ainda funciona
DOUBLE_JUMP_MULT = 0.5    # double jump: metade da força do primeiro pulo
DASH_MIN = 380.0          # velocidade mínima do dash (parado = dash fraco)
DASH_MAX = 620.0          # teto do dash (útil, mas não roubado)
DASH_DUR = 0.16           # duração do dash (s)
DASH_RECARGA = 0.9        # recarga do dash (s)
CAM_SUAVIZEZ = 6.0        # suavização do seguimento da câmera

PAES_ATIVOS = 3           # pães no mapa ao mesmo tempo
FASES = 3                 # total de fases (níveis) do jogo
META_PAES = (10, 20, 30)  # pães necessários em cada fase
VIDAS_INICIAIS = 3
VIDAS_MAX = 5
INVENCIBILIDADE = 2.0     # segundos de invencibilidade após levar dano
RAIO_EXPLOSAO = 58.0      # raio de dano da explosão
ALCANCE_PAO = 30.0        # distância para coletar um pão

JOGADOR_LARG, JOGADOR_ALT = 34, 46

# -------------------------------- CORES -----------------------------------

PRETO = (24, 26, 34)
PRETO_SUAVE = (40, 46, 64)
BRANCO = (245, 248, 252)
LARANJA = (255, 152, 46)
VERMELHO = (222, 62, 52)
VERMELHO_ESCURO = (168, 40, 36)
GELO = (158, 208, 234)
GELO_ESCURO = (88, 138, 172)
GELO_CLARO = (222, 240, 250)
CASCA = (198, 134, 66)
CASCA_ESCURA = (158, 100, 46)
PAO_COR = (240, 214, 160)
PRATA = (202, 208, 218)
AZUL_JANELA = (96, 168, 226)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# --------------------------- SONS PROCEDURAIS -----------------------------
# Todos os efeitos sonoros são gerados por código (nenhum arquivo externo).

TAXA_AMOSTRAGEM = 22050
SONS = {}
AUDIO = False
MUTADO = False


def gerar_tom(freq_inicial, dur_ms, volume=0.3, forma="seno", freq_final=None):
    n = max(1, int(TAXA_AMOSTRAGEM * dur_ms / 1000))
    buf = array("h")
    fase = 0.0
    for i in range(n):
        prog = i / n
        freq = freq_inicial
        if freq_final is not None:
            freq += (freq_final - freq_inicial) * prog
        fase += 2.0 * math.pi * freq / TAXA_AMOSTRAGEM
        if forma == "quadrada":
            amostra = 1.0 if math.sin(fase) >= 0 else -1.0
        elif forma == "serra":
            amostra = 2.0 * ((fase / (2.0 * math.pi)) % 1.0) - 1.0
        else:
            amostra = math.sin(fase)
        envelope = min(1.0, i / (TAXA_AMOSTRAGEM * 0.004)) * (1.0 - prog) ** 1.4
        buf.append(int(amostra * volume * envelope * 32767))
    return buf


def gerar_sequencia(notas):
    """Cada nota: (freq, dur_ms, forma, volume[, freq_final])."""
    buf = array("h")
    for nota in notas:
        freq, dur, forma, vol = nota[0], nota[1], nota[2], nota[3]
        ffinal = nota[4] if len(nota) > 4 else None
        buf.extend(gerar_tom(freq, dur, vol, forma, ffinal))
    return buf


def gerar_ruido(dur_ms, volume=0.5):
    n = max(1, int(TAXA_AMOSTRAGEM * dur_ms / 1000))
    buf = array("h")
    for i in range(n):
        prog = i / n
        buf.append(int(random.uniform(-1.0, 1.0)
                        * (1.0 - prog) ** 2 * volume * 32767))
    return buf


def inicializar_sons():
    global AUDIO
    try:
        pygame.mixer.init()
        AUDIO = True
    except pygame.error:
        AUDIO = False
        return False
    try:
        buf = gerar_ruido(450, 0.55)
        buf.extend(gerar_tom(180, 400, 0.4, "serra", 40))
        SONS["explosao"] = pygame.mixer.Sound(buffer=buf.tobytes())
        SONS["pulo"] = pygame.mixer.Sound(
            buffer=gerar_tom(320, 130, 0.22, "seno", 640).tobytes())
        buf_dash = gerar_ruido(150, 0.26)
        buf_dash.extend(gerar_tom(760, 150, 0.15, "seno", 240))
        SONS["dash"] = pygame.mixer.Sound(buffer=buf_dash.tobytes())
        SONS["coletar"] = pygame.mixer.Sound(buffer=gerar_sequencia([
            (660, 70, "seno", 0.28), (990, 110, "seno", 0.28)]).tobytes())
        SONS["dano"] = pygame.mixer.Sound(
            buffer=gerar_tom(240, 260, 0.32, "quadrada", 70).tobytes())
        SONS["nivel"] = pygame.mixer.Sound(buffer=gerar_sequencia([
            (440, 80, "seno", 0.25), (660, 80, "seno", 0.25),
            (880, 140, "seno", 0.25)]).tobytes())
        SONS["vitoria"] = pygame.mixer.Sound(buffer=gerar_sequencia([
            (523, 130, "seno", 0.3), (659, 130, "seno", 0.3),
            (784, 130, "seno", 0.3), (1046, 320, "seno", 0.3)]).tobytes())
    except pygame.error:
        pass
    return True


def tocar(nome):
    som = SONS.get(nome)
    if som is not None and not MUTADO:
        som.play()


def carregar_fonte(tamanho, negrito=False):
    for nome in ("arial", "verdana", "segoeui", "dejavusans"):
        caminho = pygame.font.match_font(nome, bold=negrito)
        if caminho:
            return pygame.font.Font(caminho, tamanho)
    return pygame.font.Font(None, int(tamanho * 1.35))
# ---------------------------- DESENHO BÁSICO ------------------------------

def desenhar_texto(tela, fonte, texto, cor, x, y,
                   centro_h=True, centro_v=False, sombra=True):
    surf = fonte.render(texto, True, cor)
    rect = surf.get_rect()
    if centro_h:
        rect.centerx = x
    else:
        rect.x = x
    if centro_v:
        rect.centery = y
    else:
        rect.y = y
    if sombra:
        tela.blit(fonte.render(texto, True, (0, 0, 0)), (rect.x + 2, rect.y + 2))
    tela.blit(surf, rect)
    return rect


def desenhar_pinguim(tela, x, y, larg, alt, direcao, anim, no_chao, vx):
    """Desenha o pinguim. (x, y) = canto superior esquerdo."""
    x, y = int(x), int(y)
    cx = x + larg / 2.0
    andando = no_chao and abs(vx) > 30
    passo = math.sin(anim * 12.0) if andando else 0.0

    # pés
    pe_y = y + alt - 5
    if no_chao:
        pygame.draw.ellipse(tela, LARANJA,
                            (int(cx - 9 + passo * 4) - 7, pe_y - 3, 14, 7))
        pygame.draw.ellipse(tela, LARANJA,
                            (int(cx + 9 - passo * 4) - 7, pe_y - 3, 14, 7))
    else:
        pygame.draw.ellipse(tela, LARANJA, (int(cx) - 15, pe_y - 8, 14, 7))
        pygame.draw.ellipse(tela, LARANJA, (int(cx) + 1, pe_y - 10, 14, 7))

    # corpo
    pygame.draw.ellipse(tela, PRETO, (x + 2, y + 3, larg - 4, alt - 8))

    # asa
    ax = cx - direcao * (larg / 2.0 - 5)
    ay = (y + 17) if no_chao else (y + 11)
    asa = pygame.Rect(int(ax) - 5, int(ay), 10, 20)
    pygame.draw.ellipse(tela, PRETO_SUAVE, asa)
    pygame.draw.ellipse(tela, (74, 84, 110), asa, 1)

    # barriga branca
    pygame.draw.ellipse(tela, BRANCO,
                        (x + 7 + direcao * 2, y + 15, larg - 14, alt - 22))

    # olho
    olho_x, olho_y = cx + direcao * 7, y + 12
    pygame.draw.circle(tela, BRANCO, (int(olho_x), int(olho_y)), 5)
    pygame.draw.circle(tela, PRETO, (int(olho_x + direcao * 2), int(olho_y)), 2)

    # bico
    bico_x = cx + direcao * (larg / 2.0 - 4)
    pygame.draw.polygon(tela, LARANJA,
                        [(int(bico_x), y + 11),
                         (int(bico_x + direcao * 9), y + 15),
                         (int(bico_x), y + 19)])


def desenhar_cabeca(tela, cx, cy, r):
    """Mini cabeça de pinguim (usada nas vidas do HUD)."""
    pygame.draw.circle(tela, PRETO, (cx, cy), r)
    pygame.draw.ellipse(tela, BRANCO,
                        (cx - int(r * 0.62), cy - int(r * 0.1),
                         int(r * 1.24), int(r * 0.95)))
    pygame.draw.circle(tela, PRETO, (cx - r // 2, cy - r // 3), 2)
    pygame.draw.circle(tela, PRETO, (cx + r // 2, cy - r // 3), 2)
    pygame.draw.polygon(tela, LARANJA,
                        [(cx - 3, cy + 1), (cx + 3, cy + 1), (cx, cy + 7)])


def desenhar_icone_pao(tela, cx, cy):
    pygame.draw.ellipse(tela, CASCA, (cx - 11, cy - 7, 22, 14))
    pygame.draw.ellipse(tela, PAO_COR, (cx - 8, cy - 5, 16, 9))


# ------------------------------- PARTÍCULAS -------------------------------

class Particula:
    def __init__(self, x, y, vx, vy, vida, cor, raio, gravidade=0.0):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.vida_max = vida
        self.vida = vida
        self.cor = cor
        self.raio = raio
        self.gravidade = gravidade

    @property
    def morreu(self):
        return self.vida <= 0

    def atualizar(self, dt):
        self.vy += self.gravidade * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vida -= dt

    def desenhar(self, tela, ox=0, oy=0):
        prog = max(0.0, self.vida / self.vida_max)
        r = max(1, int(self.raio * prog))
        pygame.draw.circle(tela, self.cor,
                           (int(self.x) - ox, int(self.y) - oy), r)


# ------------------------------- EXPLOSÃO ---------------------------------

class Explosao:
    def __init__(self, x, y, jogo):
        self.x, self.y = x, y
        self.jogo = jogo
        self.t = 0.0
        self.dur = 0.5
        self.raio = RAIO_EXPLOSAO
        self.ja_danificou = False
        cores = [(255, 210, 90), (255, 140, 40), (255, 84, 40), (130, 130, 140)]
        for _ in range(26):
            ang = random.uniform(0, 2 * math.pi)
            vel = random.uniform(80, 300)
            jogo.particulas.append(Particula(
                x, y, math.cos(ang) * vel, math.sin(ang) * vel,
                random.uniform(0.25, 0.6), random.choice(cores),
                random.uniform(2, 5), gravidade=260))

    @property
    def morreu(self):
        return self.t >= self.dur

    def atualizar(self, dt):
        self.t += dt
        if not self.ja_danificou and self.t > 0.06:
            self.ja_danificou = True
            p = self.jogo.jogador
            dist = math.hypot(p.centro[0] - self.x, p.centro[1] - self.y)
            if dist < self.raio * 0.85:
                self.jogo.perder_vida(self.x, self.y)

    def desenhar(self, tela, ox=0, oy=0):
        prog = min(1.0, self.t / self.dur)
        raio = max(2, int(self.raio * (0.35 + 0.65 * math.sqrt(prog))))
        alpha = int(230 * (1.0 - prog))
        tam = raio * 2 + 6
        surf = pygame.Surface((tam, tam), pygame.SRCALPHA)
        c = tam // 2
        pygame.draw.circle(surf, (255, 120, 30, alpha), (c, c), raio)
        pygame.draw.circle(surf, (255, 200, 60, alpha), (c, c), int(raio * 0.66))
        pygame.draw.circle(surf, (255, 255, 235, alpha), (c, c), int(raio * 0.33))
        tela.blit(surf, (int(self.x) - ox - c, int(self.y) - oy - c))
# ------------------------------- PLATAFORMAS -------------------------------

class Plataforma:
    def __init__(self, rect, estilo="gelo"):
        self.rect = pygame.Rect(rect)
        self.estilo = estilo

    def desenhar(self, tela, ox=0, oy=0):
        r = self.rect.move(-ox, -oy)
        if self.estilo == "chao":
            pygame.draw.rect(tela, GELO_ESCURO, r)
            pygame.draw.rect(tela, BRANCO, (r.x, r.y, r.w, 9))      # capa de neve
            pygame.draw.rect(tela, GELO, (r.x, r.y + 9, r.w, 6))
            for dx in range(30, r.w, 90):                            # rachaduras
                pygame.draw.line(tela, (70, 112, 145),
                                 (r.x + dx, r.y + 20),
                                 (r.x + dx + 24, r.y + 34), 2)
        else:
            pygame.draw.rect(tela, GELO, r, border_radius=6)
            pygame.draw.rect(tela, GELO_CLARO, (r.x + 3, r.y + 2, r.w - 6, 5),
                             border_radius=3)
            pygame.draw.rect(tela, GELO_ESCURO, r, width=2, border_radius=6)


# ---------------------------------- PÃO ------------------------------------

class Pao:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.tempo = random.uniform(0, 6.28)

    def atualizar(self, dt):
        self.tempo += dt

    def desenhar(self, tela, ox=0, oy=0):
        x = int(self.x) - ox
        y = int(self.y + math.sin(self.tempo * 2.4) * 3) - oy
        # brilho pulsante
        brilho = pygame.Surface((46, 46), pygame.SRCALPHA)
        raio = int(20 + math.sin(self.tempo * 3.0) * 2)
        pygame.draw.circle(brilho, (255, 222, 120, 42), (23, 23), raio)
        tela.blit(brilho, (x - 23, y - 23))
        # a barra de pão
        pygame.draw.ellipse(tela, CASCA, (x - 15, y - 9, 30, 18))
        pygame.draw.ellipse(tela, PAO_COR, (x - 12, y - 7, 24, 12))
        for dx in (-6, 0, 6):
            pygame.draw.line(tela, CASCA_ESCURA,
                             (x + dx - 3, y - 5), (x + dx + 3, y - 1), 2)


# --------------------------------- MISSIL ----------------------------------

class Missil:
    def __init__(self, x, y, ang, velocidade, giro, jogo):
        self.x, self.y = x, y
        self.ang = ang
        self.velocidade = velocidade
        self.giro = giro            # capacidade de curva (rad/s)
        self.vida = 8.0
        self.jogo = jogo
        self.timer_rastro = 0.0
        self.remover = False

    def atualizar(self, dt):
        self.vida -= dt

        # persegue o jogador com capacidade de curva limitada
        alvo = self.jogo.jogador.centro
        desejado = math.atan2(alvo[1] - self.y, alvo[0] - self.x)
        dif = (desejado - self.ang + math.pi) % (2 * math.pi) - math.pi
        giro_max = self.giro * dt
        self.ang += clamp(dif, -giro_max, giro_max)
        cos_a, sin_a = math.cos(self.ang), math.sin(self.ang)
        self.x += cos_a * self.velocidade * dt
        self.y += sin_a * self.velocidade * dt

        # rastro de fogo e fumaça
        self.timer_rastro -= dt
        if self.timer_rastro <= 0:
            self.timer_rastro = 0.025
            tx, ty = self.x - cos_a * 14, self.y - sin_a * 14
            self.jogo.particulas.append(Particula(
                tx, ty, random.uniform(-24, 24), random.uniform(-24, 24),
                random.uniform(0.12, 0.28),
                (255, random.randint(120, 210), 40), random.uniform(2, 4)))
            if random.random() < 0.5:
                self.jogo.particulas.append(Particula(
                    tx, ty, random.uniform(-14, 14), random.uniform(-30, -6),
                    random.uniform(0.3, 0.55), (120, 124, 134),
                    random.uniform(3, 6)))

        # colisões: jogador, plataformas, tempo limite, fora do mapa
        nx, ny = self.x + cos_a * 16, self.y + sin_a * 16
        p = self.jogo.jogador
        if math.hypot(nx - p.centro[0], ny - p.centro[1]) < 24:
            self.explodir()
            return
        for plat in self.jogo.plataformas:
            if plat.rect.collidepoint(nx, ny):
                self.explodir()
                return
        if (self.vida <= 0 or self.x < -200 or self.x > MUNDO_LARG + 200
                or self.y > MUNDO_ALT + 200 or self.y < -240):
            self.explodir()

    def explodir(self):
        if self.remover:
            return
        self.remover = True
        self.jogo.explodir(self.x, self.y)

    def desenhar(self, tela, ox=0, oy=0):
        cos_a, sin_a = math.cos(self.ang), math.sin(self.ang)
        bx, by = self.x - ox, self.y - oy

        def pt(lx, ly):
            return (int(bx + lx * cos_a - ly * sin_a),
                    int(by + lx * sin_a + ly * cos_a))

        # chama do motor
        flick = random.uniform(5, 13)
        pygame.draw.polygon(tela, (255, 140, 30),
                            [pt(-12, -4), pt(-12, 4), pt(-14 - flick, 0)])
        pygame.draw.polygon(tela, (255, 232, 130),
                            [pt(-12, -2), pt(-12, 2), pt(-13 - flick * 0.5, 0)])
        # corpo
        pygame.draw.polygon(tela, PRATA,
                            [pt(-12, -5), pt(8, -5), pt(8, 5), pt(-12, 5)])
        # nariz
        pygame.draw.polygon(tela, VERMELHO, [pt(8, -5), pt(17, 0), pt(8, 5)])
        # asas
        pygame.draw.polygon(tela, VERMELHO_ESCURO,
                            [pt(-6, -5), pt(-11, -11), pt(-12, -4)])
        pygame.draw.polygon(tela, VERMELHO_ESCURO,
                            [pt(-6, 5), pt(-11, 11), pt(-12, 4)])
        # janela
        pygame.draw.circle(tela, AZUL_JANELA, pt(0, 0), 3)


# --------------------------------- JOGADOR ---------------------------------

class Jogador:
    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.direcao = 1
        self.no_chao = False
        self.coyote = 0.0
        self.buffer = 0.0
        self.pulos_usados = 0
        self.dash_t = 0.0
        self.dash_recarga = 0.0
        self.dash_vx = 0.0
        self.dash_vy = 0.0
        self.invincivel = 0.0
        self.anim = 0.0
        self.morto = False
        self.rect = pygame.Rect(int(x), int(y), JOGADOR_LARG, JOGADOR_ALT)

    @property
    def centro(self):
        return (self.x + JOGADOR_LARG / 2.0, self.y + JOGADOR_ALT / 2.0)

    def registrar_pulo(self):
        self.buffer = TEMPO_BUFFER

    def cortar_pulo(self):
        if self.vy < -CORTE_PULO:
            self.vy = -CORTE_PULO

    def iniciar_dash(self, teclas, jogo=None):
        """Dash em 8 direções (ou para a frente, se nenhuma tecla segurada).

        Velocidade = velocidade atual + metade dela, com piso e teto:
        útil para escapar de mísseis, mas sem virar algo roubado.
        """
        if self.morto or self.dash_t > 0 or self.dash_recarga > 0:
            return False
        dx = dy = 0.0
        if teclas[pygame.K_LEFT] or teclas[pygame.K_a]:
            dx -= 1.0
        if teclas[pygame.K_RIGHT] or teclas[pygame.K_d]:
            dx += 1.0
        if teclas[pygame.K_UP] or teclas[pygame.K_w]:
            dy -= 1.0
        if teclas[pygame.K_DOWN] or teclas[pygame.K_s]:
            dy += 1.0
        if dx == 0.0 and dy == 0.0:
            dx = float(self.direcao)      # sem direção: dash para a frente
        norma = math.hypot(dx, dy)
        dx, dy = dx / norma, dy / norma
        vel_atual = math.hypot(self.vx, self.vy)
        velocidade = clamp(vel_atual + vel_atual / 2.0, DASH_MIN, DASH_MAX)
        self.dash_vx, self.dash_vy = dx * velocidade, dy * velocidade
        self.dash_t = DASH_DUR
        self.dash_recarga = DASH_RECARGA
        if dx != 0.0:
            self.direcao = 1 if dx > 0 else -1
        tocar("dash")
        if jogo is not None:
            for _ in range(8):            # rajada de vento na saída
                ang = random.uniform(0, 2 * math.pi)
                vel = random.uniform(40, 120)
                jogo.particulas.append(Particula(
                    self.centro[0], self.centro[1],
                    math.cos(ang) * vel - self.dash_vx * 0.3,
                    math.sin(ang) * vel - self.dash_vy * 0.3,
                    random.uniform(0.15, 0.3), (170, 226, 250),
                    random.uniform(2, 4)))
        return True

    def atualizar(self, dt, teclas, jogo):
        self.anim += dt
        self.invincivel = max(0.0, self.invincivel - dt)
        self.dash_recarga = max(0.0, self.dash_recarga - dt)
        self.buffer = max(0.0, self.buffer - dt)
        plataformas = jogo.plataformas

        if self.dash_t > 0:
            # --- dash: direção fixa; gravidade e input suspensos ---
            self.dash_t = max(0.0, self.dash_t - dt)
            self.vx, self.vy = self.dash_vx, self.dash_vy
            if self.dash_t <= 0.0:
                self.dash_vx = self.dash_vy = 0.0
            jogo.particulas.append(Particula(
                self.centro[0] + random.uniform(-6, 6),
                self.centro[1] + random.uniform(-6, 6),
                random.uniform(-25, 25), random.uniform(-25, 25),
                random.uniform(0.12, 0.28), (170, 226, 250),
                random.uniform(2, 4)))
        else:
            # --- movimento horizontal ---
            dir_input = 0
            if teclas[pygame.K_LEFT] or teclas[pygame.K_a]:
                dir_input -= 1
            if teclas[pygame.K_RIGHT] or teclas[pygame.K_d]:
                dir_input += 1
            if dir_input != 0:
                self.vx = clamp(self.vx + dir_input * ACEL_MOV * dt,
                                -VEL_MOV, VEL_MOV)
                self.direcao = dir_input
            elif self.vx > 0:
                self.vx = max(0.0, self.vx - ATRITO * dt)
            elif self.vx < 0:
                self.vx = min(0.0, self.vx + ATRITO * dt)

            # --- pulo (com buffer e coyote time) ---
            if self.buffer > 0 and (self.no_chao or self.coyote > 0):
                self.vy = -IMPULSO_PULO
                self.pulos_usados = 1
                self.buffer = 0.0
                self.coyote = 0.0
                self.no_chao = False
                tocar("pulo")
                for _ in range(6):
                    jogo.particulas.append(Particula(
                        self.x + random.uniform(4, JOGADOR_LARG - 4),
                        self.y + JOGADOR_ALT - 2,
                        random.uniform(-60, 60), random.uniform(-30, 10),
                        random.uniform(0.2, 0.4), (226, 236, 244),
                        random.uniform(2, 4), gravidade=300))
            elif self.buffer > 0 and not self.no_chao and self.pulos_usados < 2:
                # double jump: metade da força do primeiro pulo
                self.vy = -IMPULSO_PULO * DOUBLE_JUMP_MULT
                self.pulos_usados = 2
                self.buffer = 0.0
                tocar("pulo")
                for _ in range(8):
                    ang = random.uniform(0, 2 * math.pi)
                    vel = random.uniform(40, 100)
                    jogo.particulas.append(Particula(
                        self.centro[0], self.y + JOGADOR_ALT - 4,
                        math.cos(ang) * vel, math.sin(ang) * vel * 0.6 + 40,
                        random.uniform(0.2, 0.35), (200, 232, 250),
                        random.uniform(2, 4)))

            # --- gravidade ---
            self.vy = min(900.0, self.vy + GRAVIDADE * dt)

        # --- integração e colisão (plataformas só bloqueiam queda) ---
        inferior_antes = self.y + JOGADOR_ALT
        self.x = clamp(self.x + self.vx * dt, 0, MUNDO_LARG - JOGADOR_LARG)
        self.y += self.vy * dt

        self.no_chao = False
        if self.vy >= 0:
            for plat in plataformas:
                pr = plat.rect
                if (self.x + JOGADOR_LARG > pr.x and self.x < pr.right
                        and inferior_antes <= pr.y + 10
                        and self.y + JOGADOR_ALT >= pr.y):
                    if self.vy > 420:
                        for _ in range(5):
                            jogo.particulas.append(Particula(
                                self.x + random.uniform(2, JOGADOR_LARG - 2),
                                pr.y - 2,
                                random.uniform(-50, 50),
                                random.uniform(-20, 0),
                                random.uniform(0.15, 0.3), (226, 236, 244),
                                random.uniform(2, 3), gravidade=250))
                    self.y = pr.y - JOGADOR_ALT
                    self.vy = 0.0
                    self.no_chao = True
                    self.pulos_usados = 0
                    break

        # --- coyote time ---
        if self.no_chao:
            self.coyote = TEMPO_COYOTE
        else:
            self.coyote = max(0.0, self.coyote - dt)

        self.rect.topleft = (round(self.x), round(self.y))
# ---------------------------------- JOGO -----------------------------------

class Jogo:
    def __init__(self):
        pygame.mixer.pre_init(TAXA_AMOSTRAGEM, -16, 1, 512)
        try:
            pygame.init()
        except pygame.error:
            pass
        self.audio_ok = inicializar_sons()
        self.tela = pygame.display.set_mode((LARGURA, ALTURA))
        pygame.display.set_caption("Pinguim vs Mísseis")
        self.relogio = pygame.time.Clock()
        self.fonte_titulo = carregar_fonte(52, True)
        self.fonte_grande = carregar_fonte(30, True)
        self.fonte_media = carregar_fonte(22, True)
        self.fonte_pequena = carregar_fonte(17)
        self.ceu = self._criar_ceu()
        self.neve = [{
            "x": random.uniform(0, LARGURA),
            "y": random.uniform(0, ALTURA),
            "v": random.uniform(28, 85),
            "der": random.uniform(6, 22),
            "fase": random.uniform(0, 6.28),
            "r": random.choice((1, 1, 2)),
        } for _ in range(70)]
        self.arquivo_recorde = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "recorde_pinguim.txt")
        self.recorde = self._carregar_recorde()
        self.mundo = pygame.Surface((LARGURA, ALTURA))
        self.estado = "menu"
        self.tempo = 0.0
        self.tempo_real = 0.0
        self.cam_x = 0.0
        self.cam_y = 0.0
        self.reiniciar()

    # ---------------------------- persistência ----------------------------

    def _carregar_recorde(self):
        try:
            with open(self.arquivo_recorde, "r", encoding="utf-8") as f:
                return int(f.read().strip())
        except (OSError, ValueError):
            return 0

    def _salvar_recorde(self):
        if self.pontos > self.recorde:
            self.recorde = self.pontos
            try:
                with open(self.arquivo_recorde, "w", encoding="utf-8") as f:
                    f.write(str(self.recorde))
            except OSError:
                pass

    # ------------------------------- cenário ------------------------------

    def _criar_ceu(self):
        ceu = pygame.Surface((LARGURA, ALTURA))
        topo, base = (7, 14, 38), (44, 76, 116)
        for y in range(ALTURA):
            t = y / ALTURA
            cor = tuple(int(topo[i] + (base[i] - topo[i]) * t) for i in range(3))
            pygame.draw.line(ceu, cor, (0, y), (LARGURA, y))
        # estrelas
        for _ in range(70):
            x = random.uniform(0, LARGURA)
            y = random.uniform(0, ALTURA * 0.6)
            brilho = random.randint(140, 235)
            pygame.draw.circle(ceu, (brilho, brilho, min(255, brilho + 20)),
                               (int(x), int(y)), random.choice((1, 1, 2)))
        # aurora
        for faixa, cor, alt_base in ((0, (70, 210, 150), 110),
                                     (1, (110, 170, 235), 170)):
            surf = pygame.Surface((LARGURA, 100), pygame.SRCALPHA)
            pontos = [(x, 50 + math.sin(x / 140.0 + faixa * 2.1) * 26)
                      for x in range(0, LARGURA + 1, 24)]
            for i in range(len(pontos) - 1):
                pygame.draw.line(surf, (*cor, 46), pontos[i], pontos[i + 1], 30)
            ceu.blit(surf, (0, alt_base - 50))
        # lua
        glow = pygame.Surface((140, 140), pygame.SRCALPHA)
        pygame.draw.circle(glow, (240, 240, 210, 26), (70, 70), 62)
        ceu.blit(glow, (760, 40))
        pygame.draw.circle(ceu, (238, 238, 214), (830, 110), 34)
        pygame.draw.circle(ceu, (214, 214, 196), (818, 100), 7)
        pygame.draw.circle(ceu, (214, 214, 196), (842, 122), 5)
        # icebergs ao fundo
        pygame.draw.polygon(ceu, (206, 228, 242),
                            [(-40, ALTURA), (150, 420), (340, ALTURA)])
        pygame.draw.polygon(ceu, (186, 212, 232),
                            [(180, ALTURA), (430, 372), (700, ALTURA)])
        pygame.draw.polygon(ceu, (206, 228, 242),
                            [(560, ALTURA), (780, 408), (980, ALTURA)])
        return ceu

    # ------------------------------ reinício ------------------------------

    def reiniciar(self):
        self.plataformas = [
            Plataforma((0, MUNDO_ALT - 44, MUNDO_LARG, 44), "chao"),
            # nível 1 (y = 930)
            Plataforma((60, 930, 200, 18)),
            Plataforma((330, 930, 180, 18)),
            Plataforma((700, 930, 240, 18)),          # plataforma inicial
            Plataforma((1010, 930, 190, 18)),
            Plataforma((1290, 930, 200, 18)),
            Plataforma((1560, 930, 180, 18)),
            # nível 2 (y = 800)
            Plataforma((170, 800, 190, 18)),
            Plataforma((460, 800, 200, 18)),
            Plataforma((760, 800, 180, 18)),
            Plataforma((1050, 800, 200, 18)),
            Plataforma((1350, 800, 190, 18)),
            Plataforma((1620, 800, 150, 18)),
            # nível 3 (y = 670)
            Plataforma((60, 670, 180, 18)),
            Plataforma((350, 670, 200, 18)),
            Plataforma((650, 670, 190, 18)),
            Plataforma((950, 670, 200, 18)),
            Plataforma((1270, 670, 180, 18)),
            Plataforma((1550, 670, 190, 18)),
            # nível 4 (y = 540)
            Plataforma((200, 540, 200, 18)),
            Plataforma((510, 540, 180, 18)),
            Plataforma((810, 540, 200, 18)),
            Plataforma((1130, 540, 190, 18)),
            Plataforma((1430, 540, 200, 18)),
            # nível 5 (y = 410)
            Plataforma((80, 410, 190, 18)),
            Plataforma((390, 410, 200, 18)),
            Plataforma((710, 410, 180, 18)),
            Plataforma((1030, 410, 200, 18)),
            Plataforma((1370, 410, 190, 18)),
            Plataforma((1640, 410, 140, 18)),
            # nível 6 (y = 280)
            Plataforma((250, 280, 200, 18)),
            Plataforma((590, 280, 190, 18)),
            Plataforma((930, 280, 200, 18)),
            Plataforma((1290, 280, 190, 18)),
        ]
        # o pinguim nasce no centro da plataforma inicial
        spawn = self.plataformas[3]
        self.jogador = Jogador(spawn.rect.centerx - JOGADOR_LARG / 2,
                               spawn.rect.y - JOGADOR_ALT)
        self.paes = []
        self.timer_pao = 0.0
        self.misseis = []
        self.avisos = []
        self.explosoes = []
        self.particulas = []
        self.textos_flutuantes = []
        self.anuncios = []
        self.fase = 1
        self.paes_coletados = 0
        self.paes_total = 0
        self.pontos = 0
        self.vidas = VIDAS_INICIAIS
        self.tempo_survivido = 0.0
        self.timer_missil = 1.6
        self.tremor_t = 0.0
        self.tremor_dur = 1.0
        self.tremor_forca = 0
        for _ in range(PAES_ATIVOS):
            self.novo_pao()
        self._centralizar_camera()

    def _centralizar_camera(self):
        """Posiciona a câmera no pinguim sem suavização (corte seco)."""
        cx, cy = self.jogador.centro
        self.cam_x = clamp(cx - LARGURA / 2.0, 0, MUNDO_LARG - LARGURA)
        self.cam_y = clamp(cy - ALTURA / 2.0 - 30, 0, MUNDO_ALT - ALTURA)

    def atualizar_camera(self, dt):
        """A câmera persegue o pinguim com um leve deslocamento para cima."""
        cx, cy = self.jogador.centro
        alvo_x = clamp(cx - LARGURA / 2.0, 0, MUNDO_LARG - LARGURA)
        alvo_y = clamp(cy - ALTURA / 2.0 - 30, 0, MUNDO_ALT - ALTURA)
        k = min(1.0, CAM_SUAVIZEZ * dt)
        self.cam_x += (alvo_x - self.cam_x) * k
        self.cam_y += (alvo_y - self.cam_y) * k

    def novo_pao(self):
        cx, cy = self.jogador.centro
        for _ in range(40):
            plat = random.choice(self.plataformas)
            x = random.uniform(plat.rect.x + 24, plat.rect.right - 24)
            y = plat.rect.y - 16
            if math.hypot(x - cx, y - cy) > 120:
                self.paes.append(Pao(x, y))
                return
        self.paes.append(Pao(MUNDO_LARG / 2, MUNDO_ALT - 200))

    # ---------------------------- dificuldade -----------------------------

    def meta_paes(self):
        """Quantidade de pães necessários na fase atual (aumenta a cada fase)."""
        return META_PAES[self.fase - 1]

    def intervalo_missil(self):
        return 2.6 - 0.65 * (self.fase - 1)

    def velocidade_missil(self):
        return 150.0 + 58.0 * (self.fase - 1)

    def giro_missil(self):
        return 1.5 + 0.7 * (self.fase - 1)

    def max_misseis(self):
        return 3 + self.fase

    def agendar_missil(self):
        """Agenda um míssil para entrar pela borda da câmera, perto do pinguim."""
        px, py = self.jogador.centro
        lado = random.choice(("esquerda", "direita", "topo"))
        if lado == "esquerda":
            x = self.cam_x - 26.0
            y = clamp(py + random.uniform(-130, 130),
                      self.cam_y + 50, self.cam_y + ALTURA - 70)
        elif lado == "direita":
            x = self.cam_x + LARGURA + 26.0
            y = clamp(py + random.uniform(-130, 130),
                      self.cam_y + 50, self.cam_y + ALTURA - 70)
        else:
            x = clamp(px + random.uniform(-180, 180),
                      self.cam_x + 60, self.cam_x + LARGURA - 60)
            y = self.cam_y - 26.0
        self.avisos.append({"x": x, "y": y, "t": 0.6})

    # ------------------------------ utilidades ----------------------------

    def anunciar(self, texto):
        self.anuncios.append({"texto": texto, "t": 0.0, "dur": 1.6})

    def texto_flutuante(self, x, y, texto, cor):
        self.textos_flutuantes.append(
            {"x": x, "y": y, "texto": texto, "cor": cor, "t": 0.0, "dur": 0.9})

    def tremor(self, dur, forca):
        if dur > self.tremor_t:
            self.tremor_t = dur
            self.tremor_dur = dur
            self.tremor_forca = forca

    def explodir(self, x, y):
        self.explosoes.append(Explosao(x, y, self))
        self.tremor(0.3, 8)
        tocar("explosao")

    def perder_vida(self, origem_x, origem_y):
        p = self.jogador
        if p.invincivel > 0 or p.morto or self.estado != "jogando":
            return
        self.vidas -= 1
        p.invincivel = INVENCIBILIDADE
        direcao = 1 if p.centro[0] >= origem_x else -1
        p.vx = 280 * direcao
        p.vy = -330
        tocar("dano")
        self.tremor(0.4, 12)
        for _ in range(14):  # penas voando!
            ang = random.uniform(0, 2 * math.pi)
            vel = random.uniform(60, 220)
            self.particulas.append(Particula(
                p.centro[0], p.centro[1], math.cos(ang) * vel,
                math.sin(ang) * vel - 60, random.uniform(0.4, 0.9),
                (238, 240, 246), random.uniform(2, 4), gravidade=140))
        if self.vidas <= 0:
            p.morto = True
            self.estado = "fim"
            self._salvar_recorde()

    def proxima_fase(self):
        """Avança para a próxima fase: dificuldade e meta de pães aumentam."""
        self.fase += 1
        self.paes_coletados = 0
        self.paes = []
        self.timer_pao = 0.0
        self.misseis = []
        self.avisos = []
        self.timer_missil = 1.4          # pequena trégua ao trocar de fase
        if self.vidas < VIDAS_MAX:
            self.vidas += 1              # recompensa por concluir a fase
        for _ in range(PAES_ATIVOS):
            self.novo_pao()
        self.anunciar("FASE %d!" % self.fase)
        tocar("nivel")

    # ------------------------------- update -------------------------------

    def atualizar_neve(self, dt):
        for f in self.neve:
            f["y"] += f["v"] * dt
            f["x"] += math.sin(self.tempo * 0.9 + f["fase"]) * f["der"] * dt
            if f["y"] > ALTURA + 4:
                f["y"] = -4
                f["x"] = random.uniform(0, LARGURA)
            if f["x"] < -4:
                f["x"] = LARGURA + 4
            elif f["x"] > LARGURA + 4:
                f["x"] = -4

    def atualizar_efeitos(self, dt):
        self.tremor_t = max(0.0, self.tremor_t - dt)
        for part in self.particulas:
            part.atualizar(dt)
        self.particulas = [p for p in self.particulas if not p.morreu]
        for exp in self.explosoes:
            exp.atualizar(dt)
        self.explosoes = [e for e in self.explosoes if not e.morreu]
        for a in self.anuncios:
            a["t"] += dt
        self.anuncios = [a for a in self.anuncios if a["t"] < a["dur"]]
        for t in self.textos_flutuantes:
            t["t"] += dt
            t["y"] -= 34 * dt
        self.textos_flutuantes = [t for t in self.textos_flutuantes
                                  if t["t"] < t["dur"]]

    def atualizar(self, dt):
        self.tempo += dt
        self.atualizar_neve(dt)
        self.atualizar_efeitos(dt)
        for pao in self.paes:
            pao.atualizar(dt)
        if self.estado != "jogando":
            return

        self.tempo_survivido += dt
        teclas = pygame.key.get_pressed()
        self.jogador.atualizar(dt, teclas, self)
        self.atualizar_camera(dt)

        # pães: coleta
        cx, cy = self.jogador.centro
        for pao in list(self.paes):
            if math.hypot(pao.x - cx, pao.y - cy) < ALCANCE_PAO:
                self.paes.remove(pao)
                self.paes_coletados += 1
                self.paes_total += 1
                self.pontos += 100
                tocar("coletar")
                self.texto_flutuante(pao.x, pao.y - 10, "+100", (255, 230, 140))
                for _ in range(10):  # migalhas
                    ang = random.uniform(0, 2 * math.pi)
                    vel = random.uniform(40, 160)
                    self.particulas.append(Particula(
                        pao.x, pao.y, math.cos(ang) * vel,
                        math.sin(ang) * vel - 40, random.uniform(0.25, 0.55),
                        random.choice((PAO_COR, CASCA, CASCA_ESCURA)),
                        random.uniform(2, 4), gravidade=420))
                if self.paes_coletados >= self.meta_paes():
                    if self.fase < FASES:
                        self.proxima_fase()
                        break
                    self.estado = "vitoria"
                    self.pontos += 1000
                    self._salvar_recorde()
                    tocar("vitoria")
                    return
        # repõe pães
        if len(self.paes) < PAES_ATIVOS:
            self.timer_pao -= dt
            if self.timer_pao <= 0:
                self.novo_pao()
                self.timer_pao = 1.0

        # mísseis: agendar -> avisar -> lançar
        self.timer_missil -= dt
        if (self.timer_missil <= 0
                and len(self.misseis) < self.max_misseis()):
            self.agendar_missil()
            self.timer_missil = self.intervalo_missil()
        for aviso in list(self.avisos):
            aviso["t"] -= dt
            if aviso["t"] <= 0:
                self.avisos.remove(aviso)
                self.misseis.append(Missil(
                    aviso["x"], aviso["y"],
                    math.atan2(self.jogador.centro[1] - aviso["y"],
                               self.jogador.centro[0] - aviso["x"]),
                    self.velocidade_missil(), self.giro_missil(), self))
        for mis in list(self.misseis):
            mis.atualizar(dt)
        self.misseis = [m for m in self.misseis if not m.remover]
    # ------------------------------- desenho ------------------------------

    def desenhar(self):
        mundo = self.mundo
        mundo.blit(self.ceu, (0, 0))
        for f in self.neve:  # neve ao fundo
            pygame.draw.circle(mundo, (235, 240, 248),
                               (int(f["x"]), int(f["y"])), f["r"])
        ox, oy = self.cam_x, self.cam_y
        for plat in self.plataformas:
            plat.desenhar(mundo, ox, oy)
        for pao in self.paes:
            pao.desenhar(mundo, ox, oy)
        for part in self.particulas:
            part.desenhar(mundo, ox, oy)
        piscando = (self.jogador.invincivel > 0
                    and int(self.tempo * 12) % 2 == 0)
        if not self.jogador.morto and not piscando:
            desenhar_pinguim(mundo, self.jogador.x - ox, self.jogador.y - oy,
                             JOGADOR_LARG, JOGADOR_ALT, self.jogador.direcao,
                             self.jogador.anim, self.jogador.no_chao,
                             self.jogador.vx)
        for mis in self.misseis:
            mis.desenhar(mundo, ox, oy)
        for exp in self.explosoes:
            exp.desenhar(mundo, ox, oy)
        self._desenhar_avisos(mundo)
        for t in self.textos_flutuantes:
            surf = self.fonte_media.render(t["texto"], True, t["cor"])
            surf.set_alpha(int(255 * (1 - t["t"] / t["dur"])))
            mundo.blit(surf, (int(t["x"]) - int(ox) - surf.get_width() // 2,
                              int(t["y"]) - int(oy) - surf.get_height() // 2))
        for a in self.anuncios:
            prog = a["t"] / a["dur"]
            surf = self.fonte_grande.render(a["texto"], True, (255, 235, 130))
            surf.set_alpha(int(255 * min(1.0, (1 - prog) * 2)))
            mundo.blit(surf, (LARGURA // 2 - surf.get_width() // 2,
                              int(150 - prog * 24)))

        # tremor de câmera
        offx = offy = 0
        if self.tremor_t > 0:
            fator = self.tremor_t / max(0.001, self.tremor_dur)
            offx = int(random.uniform(-1, 1) * self.tremor_forca * fator)
            offy = int(random.uniform(-1, 1) * self.tremor_forca * fator)

        self.tela.fill(PRETO)
        self.tela.blit(mundo, (offx, offy))
        self.desenhar_hud()
        if self.estado == "menu":
            self.desenhar_menu()
        elif self.estado == "pausa":
            self.desenhar_pausa()
        elif self.estado == "fim":
            self.desenhar_fim()
        elif self.estado == "vitoria":
            self.desenhar_vitoria()
        pygame.display.flip()

    def _desenhar_avisos(self, tela):
        pulso = 0.55 + 0.45 * math.sin(self.tempo * 16)
        texto = self.fonte_grande.render("!", True, (255, 70, 60))
        texto.set_alpha(int(255 * pulso))
        for aviso in self.avisos:
            # aviso em coordenadas do mundo: desenha na tela, preso à borda
            bx = clamp(aviso["x"] - self.cam_x, 16, LARGURA - 16)
            by = clamp(aviso["y"] - self.cam_y, 16, ALTURA - 16)
            tela.blit(texto, (int(bx) - texto.get_width() // 2,
                              int(by) - texto.get_height() // 2))

    def desenhar_hud(self):
        desenhar_icone_pao(self.tela, 26, 26)
        desenhar_texto(self.tela, self.fonte_media,
                       "%d/%d" % (self.paes_coletados, self.meta_paes()),
                       BRANCO, 44, 26, centro_h=False, centro_v=True)
        desenhar_texto(self.tela, self.fonte_pequena,
                       "Pontos: %d    Recorde: %d" % (self.pontos, self.recorde),
                       (188, 204, 220), 16, 48, centro_h=False)
        desenhar_texto(self.tela, self.fonte_pequena,
                       "FASE %d/%d" % (self.fase, FASES),
                       (188, 204, 220), LARGURA // 2, 14)
        for i in range(self.vidas):
            desenhar_cabeca(self.tela, LARGURA - 26 - i * 32, 26, 12)
        # indicador de dash
        if self.jogador.dash_recarga <= 0.0:
            desenhar_texto(self.tela, self.fonte_pequena, "DASH PRONTO (SHIFT)",
                           (120, 235, 255), 16, ALTURA - 48, centro_h=False)
        else:
            desenhar_texto(self.tela, self.fonte_pequena, "dash recarregando…",
                           (140, 150, 168), 16, ALTURA - 48, centro_h=False)
        if MUTADO:
            desenhar_texto(self.tela, self.fonte_pequena, "som desligado (M)",
                           (150, 160, 175), 16, ALTURA - 26, centro_h=False)

    def desenhar_menu(self):
        overlay = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA)
        overlay.fill((6, 10, 26, 168))
        self.tela.blit(overlay, (0, 0))
        desenhar_texto(self.tela, self.fonte_titulo, "PINGUIM vs MÍSSEIS",
                       (140, 220, 255), LARGURA // 2, 92, centro_v=True)
        desenhar_texto(self.tela, self.fonte_media,
                       "Complete as %d fases e desvie dos mísseis!" % FASES,
                       BRANCO, LARGURA // 2, 140, centro_v=True)

        # pinguim grande e animado
        surf = pygame.Surface((JOGADOR_LARG, JOGADOR_ALT), pygame.SRCALPHA)
        desenhar_pinguim(surf, 0, 0, JOGADOR_LARG, JOGADOR_ALT, 1,
                         self.tempo, True, 0)
        gigante = pygame.transform.scale_by(surf, 3.4)
        bob = math.sin(self.tempo * 2.2) * 6
        self.tela.blit(gigante, (LARGURA // 2 - gigante.get_width() // 2,
                                 int(185 + bob)))

        linha = 360
        for texto in ("← →  ou  A D   —  mover",
                      "ESPAÇO / ↑ / W   —  pular (no ar, 2x = pulo duplo)",
                      "SHIFT   —  dash para qualquer direção",
                      "P — pausar     R — reiniciar     M — som"):
            desenhar_texto(self.tela, self.fonte_media, texto,
                           (206, 218, 232), LARGURA // 2, linha, centro_v=True)
            linha += 30

        pulso = 0.5 + 0.5 * math.sin(self.tempo * 4)
        aviso = self.fonte_grande.render("PRESSIONE ENTER PARA COMEÇAR",
                                         True, (255, 235, 130))
        aviso.set_alpha(int(120 + 135 * pulso))
        self.tela.blit(aviso, (LARGURA // 2 - aviso.get_width() // 2, 520))

    def desenhar_pausa(self):
        overlay = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA)
        overlay.fill((6, 10, 26, 140))
        self.tela.blit(overlay, (0, 0))
        desenhar_texto(self.tela, self.fonte_titulo, "PAUSADO",
                       BRANCO, LARGURA // 2, ALTURA // 2 - 30, centro_v=True)
        desenhar_texto(self.tela, self.fonte_media,
                       "P ou ESC para continuar  ·  R para reiniciar",
                       (206, 218, 232), LARGURA // 2, ALTURA // 2 + 24,
                       centro_v=True)

    def _desenhar_estatisticas(self):
        y = 236
        for texto in ("Pães coletados: %d" % self.paes_total,
                      "Fase alcançada: %d/%d" % (self.fase, FASES),
                      "Pontos: %d      Recorde: %d" % (self.pontos,
                                                       self.recorde),
                      "Tempo sobrevivido: %.1f s" % self.tempo_survivido):
            desenhar_texto(self.tela, self.fonte_media, texto, BRANCO,
                           LARGURA // 2, y, centro_v=True)
            y += 36

    def desenhar_fim(self):
        overlay = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA)
        overlay.fill((30, 6, 6, 165))
        self.tela.blit(overlay, (0, 0))
        desenhar_texto(self.tela, self.fonte_titulo, "FIM DE JOGO",
                       (255, 120, 100), LARGURA // 2, 160, centro_v=True)
        self._desenhar_estatisticas()
        desenhar_texto(self.tela, self.fonte_media,
                       "Você recomeça da Fase 1!",
                       (255, 190, 170), LARGURA // 2, 396, centro_v=True)
        desenhar_texto(self.tela, self.fonte_media,
                       "ENTER — jogar de novo     ESC — menu",
                       (206, 218, 232), LARGURA // 2, 430, centro_v=True)

    def desenhar_vitoria(self):
        overlay = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA)
        overlay.fill((8, 26, 14, 165))
        self.tela.blit(overlay, (0, 0))
        desenhar_texto(self.tela, self.fonte_titulo, "VOCÊ VENCEU!",
                       (150, 240, 160), LARGURA // 2, 170, centro_v=True)
        self._desenhar_estatisticas()
        desenhar_texto(self.tela, self.fonte_media,
                       "ENTER — jogar de novo     ESC — menu",
                       (206, 218, 232), LARGURA // 2, 420, centro_v=True)

    # ---------------------------- laço principal ---------------------------

    def _tecla_pressionada(self, tecla):
        """Processa um KEYDOWN. Retorna False se o jogo deve encerrar."""
        global MUTADO
        if self.estado == "menu":
            if tecla in (pygame.K_RETURN, pygame.K_SPACE,
                         pygame.K_UP, pygame.K_w):
                self.reiniciar()
                self.estado = "jogando"
            elif tecla == pygame.K_ESCAPE:
                return False
        elif self.estado == "jogando":
            if tecla in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                self.jogador.registrar_pulo()
            elif tecla in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.jogador.iniciar_dash(pygame.key.get_pressed(), self)
            elif tecla in (pygame.K_p, pygame.K_ESCAPE):
                self.estado = "pausa"
            elif tecla == pygame.K_r:
                self.reiniciar()
                self.estado = "jogando"
        elif self.estado == "pausa":
            if tecla in (pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN):
                self.estado = "jogando"
            elif tecla == pygame.K_r:
                self.reiniciar()
                self.estado = "jogando"
        elif self.estado in ("fim", "vitoria"):
            if tecla in (pygame.K_RETURN, pygame.K_r, pygame.K_SPACE):
                self.reiniciar()
                self.estado = "jogando"
            elif tecla == pygame.K_ESCAPE:
                self.reiniciar()
                self.estado = "menu"
        if tecla == pygame.K_m:
            MUTADO = not MUTADO
        return True

    def executar(self):
        auto_sair = os.environ.get("PINGUIM_AUTO_SAIR")
        limite_auto = float(auto_sair) if auto_sair else None
        rodando = True
        while rodando:
            dt_bruto = self.relogio.tick(FPS) / 1000.0
            self.tempo_real += dt_bruto
            dt = min(dt_bruto, 1.0 / 30.0)

            for evento in pygame.event.get():
                if evento.type == pygame.QUIT:
                    rodando = False
                elif evento.type == pygame.KEYDOWN:
                    rodando = self._tecla_pressionada(evento.key)
                elif evento.type == pygame.KEYUP:
                    if evento.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        self.jogador.cortar_pulo()
                if not rodando:
                    break

            self.atualizar(dt)
            self.desenhar()

            if limite_auto is not None and self.tempo_real >= limite_auto:
                break

        pygame.quit()


def main():
    Jogo().executar()


if __name__ == "__main__":
    main()
