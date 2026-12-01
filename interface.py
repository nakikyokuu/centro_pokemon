# -*- coding: utf-8 -*-
"""
[REQ 6] INTERFACE DE TERMINAL: limpeza de tela, cores, digitação, animações e leitura de entradas.
"""
import getpass
import os
import random
import sys
import time

import dados

# Terminal: força UTF-8 (para os acentos aparecerem no Windows) e liga as cores ANSI
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
os.system("")

# ESCALA multiplica todas as esperas: 1.0 = normal; com --rapido fica 20x menor (bom para ensaiar)
ESCALA = 0.05 if "--rapido" in sys.argv else 1.0

# Cores e animações só aparecem em terminal de verdade (não em arquivos/pipes) e respeitam NO_COLOR
COR_ATIVA = sys.stdout.isatty() and "NO_COLOR" not in os.environ
CODIGOS = {"verde": "92", "amarelo": "93", "vermelho": "91", "ciano": "96", "branco": "97", "cinza": "90"}

# Desenho da pokébola em ASCII (o r antes das aspas deixa o texto "cru": barras invertidas não escapam)
POKEBOLA = r'''
        .--"""""""--.
      .'             '.
     /                 \
    |                   |
    |-------.   .-------|
    |       ( o )       |
    |-------'   '-------|
     \                 /
      '.             .'
        '--.......--'
'''
ARTE = POKEBOLA.strip("\n").split("\n")      # 10 linhas
ALTURA_QUADRO = 12                           # todos os quadros da animação têm a mesma altura


class SessaoExpirada(Exception):
    """O usuário ficou tempo demais sem digitar no menu."""


def cor(nome, texto):
    """Pinta o texto com uma cor ANSI (ou devolve o texto puro se as cores estiverem desligadas)."""
    return f"\033[{CODIGOS[nome]}m{texto}\033[0m" if COR_ATIVA else texto


def limpar():
    """Limpa o terminal ('cls' no Windows, 'clear' no Linux/Mac)."""
    os.system("cls" if os.name == "nt" else "clear")


def tela(txt):
    """Cada passo novo começa com o terminal limpo e um título centralizado entre duas linhas."""
    limpar()
    print("=" * 54 + "\n" + txt.center(54) + "\n" + "=" * 54)


def esperar(seg):
    """Pausa respeitando a ESCALA (no modo --rapido as esperas encurtam)."""
    time.sleep(seg * ESCALA)


def pausar():
    """Espera ENTER para o usuário conseguir ler o resultado antes de a tela ser limpa."""
    input("\nPressione ENTER para continuar...")


def aviso(msg, seg=1.8):
    """Mensagem rápida: aparece, espera 'seg' segundos e a tela seguinte a apaga."""
    print("\n" + msg)
    time.sleep(seg)


def ler_menu(expira=True):
    """Lê a opção do menu e mede quanto o usuário demorou. Passou de INATIVIDADE_MAX, levanta
    SessaoExpirada e quem chamou encerra a sessão."""
    t0 = time.time()
    op = input("> ").strip()
    if expira and time.time() - t0 > dados.CFG["INATIVIDADE_MAX"]:
        raise SessaoExpirada()
    return op


def ler_opcao(msg, n):
    """Lê um número de 1 a n. Devolve None se a entrada for inválida."""
    v = input(msg).strip()
    return int(v) if v.isdigit() and 1 <= int(v) <= n else None


def ler_senha(msg):
    """Lê a senha sem mostrar na tela (getpass). Se o terminal não suportar, usa input()."""
    try:
        return getpass.getpass(msg)
    except Exception:
        return input(msg)


def barra(hp, hp_max, largura=20):
    """Barra de vida: '#' = HP atual (verde/amarelo/vermelho conforme a vida) e '-' = HP que falta."""
    pct = hp / hp_max if hp_max else 0
    cheio = round(largura * pct)
    nome_cor = "verde" if pct >= 0.5 else ("amarelo" if pct >= 0.25 else "vermelho")
    return "[" + cor(nome_cor, "#" * cheio) + "-" * (largura - cheio) + f"] {hp}/{hp_max}"


def cor_status(status):
    """Pinta a palavra do status: Saudável verde, Ferido amarelo, Crítico/Desmaiado vermelho."""
    nome_cor = {"Saudável": "verde", "Ferido": "amarelo", "Crítico": "vermelho", "Desmaiado": "vermelho"}
    return cor(nome_cor.get(status, "branco"), status)


def digitar(texto, atraso=0.02, fim="\n"):
    """Efeito de máquina de escrever (sem efeito quando a saída não é um terminal)."""
    if not sys.stdout.isatty():
        print(texto, end=fim)
        return
    for letra in texto:
        print(letra, end="", flush=True)
        time.sleep(atraso * ESCALA)
    print(end=fim)


def joy(texto):
    """Fala da Enfermeira Joy, digitada letra por letra."""
    print(cor("ciano", "Enfermeira Joy: "), end="")
    digitar(texto)


def animar_quadros(quadros, atraso=0.25):
    """Mostra os quadros um por cima do outro (o cursor sobe para redesenhar no mesmo lugar).
    Fora de um terminal, mostra só o último quadro."""
    if not sys.stdout.isatty():
        print("\n".join(quadros[-1]))
        return
    for i, quadro in enumerate(quadros):
        if i:
            print(f"\033[{len(quadro)}A", end="")        # sobe o cursor para o início do desenho
        for linha in quadro:
            print("\033[2K" + linha)                     # apaga a linha e escreve a nova
        esperar(atraso)


def _quadro(linhas, recuo=4):
    """Prefixa o recuo e completa com linhas vazias até a altura padrão."""
    return [" " * recuo + l for l in linhas] + [""] * (ALTURA_QUADRO - len(linhas))


def quadros_pokebola(abrir=True):
    """Quadros da pokébola: balança (esquerda/direita) e, se 'abrir', abre soltando raios de luz."""
    fechada = _quadro(ARTE)
    esquerda, direita = _quadro(ARTE, 1), _quadro(ARTE, 7)
    quadros = [fechada, esquerda, fechada, direita, fechada, esquerda, fechada]
    if abrir:
        raios = ["        \\    |    /", "      --    * * *    --", "        /    |    \\"]
        abertura = ARTE[:4] + raios + ARTE[7:]            # tampa em cima, raios no meio, base embaixo
        brilho = ARTE[:3] + ["", "   .  *  \\  |  /  *  .", "  -- * ** ***** ** * --", "   .  *  /  |  \\  *  .", ""] + ARTE[8:]
        quadros += [_quadro(abertura), _quadro(brilho)]
    return quadros


def roleta(candidatos, destino, voltas=18):
    """Nomes trocando rápido na mesma linha, desacelerando até parar no Pokémon sorteado."""
    if not sys.stdout.isatty():
        print(f"  >> {destino} <<")
        return
    for i in range(voltas):
        nome = destino if i == voltas - 1 else random.choice(candidatos)
        print("\r\033[2K  >> " + nome.center(14) + " <<", end="", flush=True)
        esperar(0.04 + 0.012 * i)                        # cada volta espera um pouco mais
    print()


def desenhar_pokebola():
    """Pokébola final: topo em vermelho, faixa do meio sem cor e base em branco."""
    for i, linha in enumerate(ARTE):
        print(cor("vermelho", linha) if i < 4 else (linha if i < 7 else cor("branco", linha)))
