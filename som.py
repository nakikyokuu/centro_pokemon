# -*- coding: utf-8 -*-
"""
SOM DO CANTO DA CHANSEY: gera uma melodia própria (arquivo WAV) e toca no player do sistema.
Só biblioteca padrão: math/struct/wave para gerar o som; winsound (Windows) ou um player instalado
(afplay, paplay, aplay, play ou ffplay) para tocar.
"""
import math
import os
import shutil
import struct
import subprocess
import tempfile
import wave

# NOTAS: nota -> frequência em Hz. MELODIA: (nota, duração em segundos); None = pausa
NOTAS = {"C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23,
         "G4": 392.00, "A4": 440.00, "C5": 523.25}
MELODIA = [("E4", .45), ("G4", .45), ("C5", .45), ("G4", .45), ("A4", .45), ("F4", .45),
           ("A4", .45), ("G4", .45), ("E4", .45), ("D4", .45), ("E4", .45), ("G4", .45),
           ("D4", .45), ("E4", .45), ("C4", 1.0), (None, .4)]     # canção de ninar original


def gerar_wav(caminho, duracao, taxa=22050):
    """Sintetiza a melodia do zero: para cada nota calcula 22050 amostras por segundo de uma onda
    senoidal (mais um harmônico, para soar como caixinha de música), com entrada e saída suaves para
    não estalar. A melodia se repete até cobrir 'duracao' segundos."""
    pcm = bytearray()
    for nota, dur in MELODIA:
        n = int(taxa * dur)
        for i in range(n):
            v = 0.0
            if nota:
                # env = volume da nota: sobe rápido no início e cai até zero no fim (evita estalos)
                f, env = NOTAS[nota], min(1, i / (0.02 * taxa)) * (1 - i / n) ** 0.7
                t = i / taxa
                # onda senoidal na frequência da nota + onda de frequência dupla (harmônico) mais fraca
                v = 0.35 * env * (math.sin(2 * math.pi * f * t) + 0.3 * math.sin(4 * math.pi * f * t))
            pcm += struct.pack("<h", int(v * 32767))      # amostra (-1..1) -> inteiro de 16 bits
    # total de bytes necessários (2 por amostra): a melodia é repetida e cortada nesse tamanho
    total = int(taxa * max(1, duracao)) * 2
    dados_wav = (bytes(pcm) * (total // len(pcm) + 1))[:total]
    with wave.open(caminho, "wb") as w:                   # 1 canal (mono), 2 bytes/amostra, 22050 amostras/s
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(dados_wav)


def iniciar_canto(duracao):
    """Cria o WAV e toca em segundo plano (a animação continua rodando). Windows: winsound.
    Mac/Linux: o primeiro player encontrado. Sem player, usa o bip do terminal.
    Devolve (tipo, caminho do arquivo, processo) para parar depois."""
    caminho = os.path.join(tempfile.gettempdir(), "canto_chansey.wav")
    try:
        gerar_wav(caminho, duracao)
        if os.name == "nt":
            import winsound
            winsound.PlaySound(caminho, winsound.SND_FILENAME | winsound.SND_ASYNC)
            return ("win", caminho, None)
        # procura um player de áudio instalado, na ordem de preferência
        for cmd in (["afplay"], ["paplay"], ["aplay", "-q"], ["play", "-q"],
                    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
            if shutil.which(cmd[0]):
                proc = subprocess.Popen(cmd + [caminho], stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
                return ("proc", caminho, proc)
    except Exception:
        pass
    print("(sem player de áudio neste computador: usando o bip do terminal)")
    return ("bip", caminho, None)


def parar_canto(player):
    """Interrompe o som (se ainda estiver tocando) e apaga o arquivo temporário."""
    if not player:
        return
    try:
        if player[0] == "win":
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        elif player[0] == "proc" and player[2].poll() is None:
            player[2].terminate()
        os.remove(player[1])
    except Exception:
        pass
