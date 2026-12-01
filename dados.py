# -*- coding: utf-8 -*-
"""
CAMADA DE DADOS: caminhos, configuração e importação dos arquivos .txt.

Nenhum dado de Pokémon, poção, tipo ou configuração fica escrito no código:
tudo é importado dos arquivos txt desta pasta.
"""
import os
import shutil
import sys
from datetime import datetime

# Pasta dos arquivos de dados (por padrão, a pasta do programa).
# Os testes automáticos e o modo --demo trocam esta pasta por uma temporária.
PASTA = os.path.dirname(os.path.abspath(__file__))

# Nomes dos arquivos usados pelo programa
F_POKEMON = "pokemon_gen1.txt"        # Pokédex: nº;nome;tipo;hp
F_TIPOS = "tipos.txt"                 # efetividade entre tipos: atacante;defensor;multiplicador
F_POCOES = "pocoes.txt"               # poções: nome;cura;quantidade inicial
F_CONFIG = "config.txt"               # parâmetros: CHAVE=valor
F_TREINADORES = "treinadores.txt"     # treinadores (criptografados)
F_ENFERMEIRA = "enfermeira.txt"       # hash da senha da enfermeira
F_HISTORICO = "historico.txt"         # atendimentos no Centro Pokémon
F_BATALHAS = "batalhas.txt"           # histórico de batalhas
F_AUDITORIA = "auditoria.txt"         # log de segurança (corrente de HMAC)
F_BLOQUEIOS = "bloqueios.txt"         # contas bloqueadas por excesso de erros
F_CHAVE = "chave_auditoria.key"       # chave secreta da auditoria e do manifesto
F_INTEGRIDADE = "integridade.txt"     # selos (HMAC) dos arquivos de dados do jogo

# Arquivos "estáticos" do jogo: são protegidos pelo manifesto de integridade
DADOS_ESTATICOS = (F_POKEMON, F_TIPOS, F_POCOES, F_CONFIG)

# Configuração: valores padrão e limites aceitos (config.txt não pode burlar os limites)
PADRAO_CFG = {"TEMPO_MAX": 60, "MAX_EQUIPE": 6, "LIMITE_FALHAS": 3,
              "BLOQUEIO_SEG": 30, "INATIVIDADE_MAX": 300}
LIMITES_CFG = {"TEMPO_MAX": (5, 60), "MAX_EQUIPE": (1, 6), "LIMITE_FALHAS": (1, 10),
               "BLOQUEIO_SEG": (5, 3600), "INATIVIDADE_MAX": (30, 3600)}

# Estruturas preenchidas pelos carregadores abaixo (ficam como dicionários/listas globais)
CFG = dict(PADRAO_CFG)      # configuração ativa
POCOES = {}                 # nome da poção -> cura (número de HP ou "metade")
POCOES_INICIAIS = {}        # nome da poção -> quantidade inicial do treinador novo
EFETIVIDADE = {}            # (tipo atacante, tipo defensor) -> multiplicador de dano
POKEDEX = {}                # nome em minúsculas -> {"num", "nome", "tipo", "hp_base"}
NOMES_ORDENADOS = []        # nomes ordenados (preenchida no main; usada na busca binária)


def definir_pasta(nova):
    """Troca a pasta dos arquivos (usado por testes e pelo modo --demo)."""
    global PASTA
    PASTA = nova


def caminho(nome):
    """Caminho completo de um arquivo dentro da pasta de dados."""
    return os.path.join(PASTA, nome)


def gravar_atomico(destino, linhas):
    """Grava num arquivo temporário e só depois troca pelo original (os.replace).
    Se o programa travar no meio, o arquivo original continua intacto."""
    tmp = destino + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(linhas)
    try:
        os.chmod(tmp, 0o600)               # só o dono lê/escreve (Linux/Mac)
    except OSError:
        pass
    os.replace(tmp, destino)


def _linhas_uteis(nome):
    """Devolve (nº da linha, texto) das linhas do arquivo, ignorando vazias e comentários (#)."""
    with open(caminho(nome), encoding="utf-8-sig") as f:
        for n, linha in enumerate(f, 1):
            linha = linha.strip()
            if linha and not linha.startswith("#"):
                yield n, linha


def garantir_arquivos():
    """Encerra com mensagem clara se faltar algum arquivo de dados e cria os que podem começar vazios."""
    faltando = [n for n in DADOS_ESTATICOS if not os.path.exists(caminho(n))]
    if faltando:
        sys.exit("Arquivo(s) não encontrado(s): " + ", ".join(faltando) + "\n"
                 "Mantenha todos os arquivos do projeto na mesma pasta do programa.")
    for nome in (F_TREINADORES, F_HISTORICO, F_BATALHAS, F_AUDITORIA, F_BLOQUEIOS):
        if not os.path.exists(caminho(nome)):
            open(caminho(nome), "w", encoding="utf-8").close()


# ------------------------------------------------------------ IMPORTAÇÃO DOS TXT
def carregar_config():
    """Importa o config.txt (CHAVE=valor), validando cada valor contra os limites."""
    nova = dict(PADRAO_CFG)
    for n, linha in _linhas_uteis(F_CONFIG):
        try:
            chave, valor = [x.strip() for x in linha.split("=", 1)]
            minimo, maximo = LIMITES_CFG[chave]
            valor = int(valor)
            if not minimo <= valor <= maximo:
                raise ValueError
        except (ValueError, KeyError):
            sys.exit(f"{F_CONFIG}: linha {n} inválida ('{linha}'). Use CHAVE=valor dentro dos limites.")
        nova[chave] = valor
    CFG.clear()
    CFG.update(nova)


def carregar_pocoes():
    """Importa o pocoes.txt (nome;cura;quantidade inicial). cura = número de HP ou 'metade' (revive)."""
    novas, iniciais = {}, {}
    for n, linha in _linhas_uteis(F_POCOES):
        try:
            nome, cura, qtd = [x.strip() for x in linha.split(";")]
            novas[nome] = "metade" if cura == "metade" else int(cura)
            iniciais[nome] = int(qtd)
        except ValueError:
            sys.exit(f"{F_POCOES}: linha {n} inválida (use nome;cura;quantidade).")
    if not novas:
        sys.exit(f"{F_POCOES}: nenhuma poção definida.")
    POCOES.clear()
    POCOES.update(novas)
    POCOES_INICIAIS.clear()
    POCOES_INICIAIS.update(iniciais)


def carregar_tipos():
    """Importa o tipos.txt (atacante;defensor;multiplicador). Pares ausentes valem 1.0 (dano normal)."""
    nova = {}
    for n, linha in _linhas_uteis(F_TIPOS):
        try:
            atacante, defensor, mult = [x.strip() for x in linha.split(";")]
            nova[(atacante, defensor)] = float(mult)
        except ValueError:
            sys.exit(f"{F_TIPOS}: linha {n} inválida (use atacante;defensor;multiplicador).")
    EFETIVIDADE.clear()
    EFETIVIDADE.update(nova)


def carregar_pokedex():
    """ÚNICA fonte dos dados dos Pokémon: lê o pokemon_gen1.txt (nº;nome;tipo;hp).
    A chave do dicionário é o nome em minúsculas, para a busca não diferenciar maiúsculas."""
    nova = {}
    for n, linha in _linhas_uteis(F_POKEMON):
        try:
            num, nome, tipo, hp = linha.split(";")
            nova[nome.lower()] = {"num": int(num), "nome": nome, "tipo": tipo, "hp_base": int(hp)}
        except ValueError:
            # linha fora do formato: avisa em qual linha está o erro e encerra
            sys.exit(f"{F_POKEMON}: linha {n} inválida (use nº;nome;tipo;hp).\n"
                     "Use o pokemon_gen1.txt mais recente do projeto.")
    if not nova:
        sys.exit(f"{F_POKEMON}: arquivo vazio.")
    POKEDEX.clear()
    POKEDEX.update(nova)


def carregar_tudo():
    """Importa todos os txt do jogo, na ordem."""
    carregar_config()
    carregar_pocoes()
    carregar_tipos()
    carregar_pokedex()


def tipos_existentes():
    """Tipos que aparecem na Pokédex, em ordem alfabética."""
    return sorted({p["tipo"] for p in POKEDEX.values()})


# ------------------------------------------------------------ TREINADORES E LOGS
def carregar_treinadores():
    """Lê o treinadores.txt. Cada linha: usuário|campo1|campo2|... (conteúdo criptografado).
    Devolve dicionário usuário -> lista de campos."""
    tabela = {}
    with open(caminho(F_TREINADORES), encoding="utf-8") as f:
        for linha in f:
            partes = linha.rstrip("\n").split("|")
            if len(partes) >= 2 and partes[0]:
                tabela[partes[0]] = partes[1:]
    return tabela


def salvar_treinadores(tabela):
    gravar_atomico(caminho(F_TREINADORES),
                   [usuario + "|" + "|".join(campos) + "\n" for usuario, campos in tabela.items()])


def fazer_backup(maximo=5):
    """Copia o treinadores.txt para a pasta backups/ (guarda só os 'maximo' mais recentes)."""
    origem = caminho(F_TREINADORES)
    if not os.path.exists(origem) or os.path.getsize(origem) == 0:
        return None
    pasta = caminho("backups")
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, f"treinadores_{datetime.now():%Y%m%d_%H%M%S}.txt")
    shutil.copy2(origem, destino)
    try:
        os.chmod(destino, 0o600)
    except OSError:
        pass
    antigos = sorted(f for f in os.listdir(pasta) if f.startswith("treinadores_"))
    for f in antigos[:-maximo]:
        os.remove(os.path.join(pasta, f))
    return destino


def anexar_linha(nome, campos):
    """Acrescenta uma linha (campos separados por ;) no fim de um arquivo de registro."""
    with open(caminho(nome), "a", encoding="utf-8") as f:
        f.write(";".join(str(c).replace(";", ",") for c in campos) + "\n")


def ler_registros(nome, filtro=""):
    """Lê um arquivo de registros e devolve as linhas (já separadas por ;) que contêm o filtro."""
    with open(caminho(nome), encoding="utf-8") as f:
        return [l.strip().split(";") for l in f if l.strip() and filtro.lower() in l.lower()]


def registrar_historico(treinador, qtd, pocoes, segundos):
    """Uma linha no historico.txt por atendimento: data;treinador;qtd de Pokémon;poções;segundos."""
    anexar_linha(F_HISTORICO, [f"{datetime.now():%d/%m/%Y %H:%M}", treinador, qtd, pocoes, f"{segundos:.0f}"])


def registrar_batalha(treinador, meu, adversario, resultado, hp_perdido, capturou):
    """Uma linha no batalhas.txt por luta."""
    anexar_linha(F_BATALHAS, [f"{datetime.now():%d/%m/%Y %H:%M}", treinador, meu, adversario,
                              resultado, hp_perdido, "sim" if capturou else "não"])
