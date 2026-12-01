# -*- coding: utf-8 -*-
"""
[REQ 5] SEGURANÇA DA INFORMAÇÃO (só biblioteca padrão do Python).

Conceitos aplicados:
  - scrypt (KDF que exige muita memória) para transformar senhas em chaves e hashes
  - criptografia em ENVELOPE: os dados do treinador são cifrados com uma chave aleatória (DEK);
    a DEK é guardada "embrulhada" duas vezes: pela senha e pelo código de recuperação
  - cifra de fluxo SHA-256 em modo contador + HMAC (criptografia autenticada: detecta adulteração)
  - política de senha forte, bloqueio de conta persistente, atraso a cada erro
  - 2FA opcional (TOTP, RFC 6238) para a enfermeira, com o segredo cifrado pela senha dela
  - auditoria em corrente de HMAC (com chave separada) e selos de integridade dos arquivos de dados
  - comparações em tempo constante (hmac.compare_digest)
"""
import base64
import hashlib
import hmac
import json
import math
import os
import secrets
import struct
import time
from datetime import datetime

import dados

if not hasattr(hashlib, "scrypt"):          # Pythons muito antigos ou compilados sem OpenSSL 1.1
    raise SystemExit("Este Python não tem hashlib.scrypt. Instale o Python 3.8+ do python.org.")

# Parâmetros do scrypt: custo de memória/tempo (N = 2**LOG_N), tamanho do bloco (R) e paralelismo (P)
LOG_N, R, P = 14, 8, 1
MAGIA = b"PKM2"                                   # marca no início dos blobs "embrulhados"
ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # sem 0/O/1/I para não confundir ao digitar
PBKDF2_LEGADO = 200_000                           # só para abrir contas criadas nas versões antigas
PBKDF2_LEGADO_V1 = 100_000                        # a primeiríssima versão usava menos iterações


class DadosCorrompidos(Exception):
    """A senha está certa, mas os dados da conta não passaram na verificação de integridade."""


# ------------------------------------------------------------------ BASE CRIPTOGRÁFICA
def _scrypt(segredo, salt, log_n=LOG_N, r=R, p=P, tamanho=32):
    """Deriva bytes a partir de uma senha. Limita os parâmetros lidos de arquivos (evita travar o PC)."""
    if not (10 <= log_n <= 16 and 1 <= r <= 16 and 1 <= p <= 4):
        raise ValueError("parâmetros do scrypt fora do limite")
    return hashlib.scrypt(segredo.encode("utf-8"), salt=salt, n=2 ** log_n, r=r, p=p,
                          maxmem=256 * 1024 * 1024, dklen=tamanho)


def gasto_falso(senha):
    """Gasta o mesmo tempo de uma verificação real: não revela se o usuário existe."""
    _scrypt(senha, bytes(16))


def _fluxo(chave, nonce, tamanho):
    """Sequência pseudoaleatória de bytes (keystream) a partir de chave + nonce + contador."""
    saida, contador = b"", 0
    while len(saida) < tamanho:
        saida += hashlib.sha256(chave + nonce + contador.to_bytes(8, "big")).digest()
        contador += 1
    return saida[:tamanho]


def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def cifrar_com_chave(chave, dados_bytes):
    """Cifra bytes com uma chave de 32 bytes. Saída: nonce(16) + selo HMAC(32) + cifrado.
    O nonce é novo a cada chamada: o mesmo texto nunca gera o mesmo resultado."""
    k_cifra = hmac.new(chave, b"cifra", hashlib.sha256).digest()    # subchave só para cifrar
    k_mac = hmac.new(chave, b"mac", hashlib.sha256).digest()        # subchave só para o selo
    nonce = secrets.token_bytes(16)
    cifrado = _xor(dados_bytes, _fluxo(k_cifra, nonce, len(dados_bytes)))   # XOR com o keystream
    selo = hmac.new(k_mac, nonce + cifrado, hashlib.sha256).digest()        # se 1 byte mudar, o selo falha
    return nonce + selo + cifrado


def decifrar_com_chave(chave, bruto):
    """Inverso de cifrar_com_chave. Devolve None se a chave estiver errada ou os dados foram alterados."""
    if len(bruto) < 48:
        return None
    k_cifra = hmac.new(chave, b"cifra", hashlib.sha256).digest()
    k_mac = hmac.new(chave, b"mac", hashlib.sha256).digest()
    nonce, selo, cifrado = bruto[:16], bruto[16:48], bruto[48:]
    esperado = hmac.new(k_mac, nonce + cifrado, hashlib.sha256).digest()
    if not hmac.compare_digest(selo, esperado):          # comparação em tempo constante
        return None
    return _xor(cifrado, _fluxo(k_cifra, nonce, len(cifrado)))


def proteger(dados_bytes, segredo):
    """'Embrulha' bytes com uma senha: scrypt(senha + salt) gera a chave. Devolve texto base64.
    Formato: MAGIA + parâmetros do scrypt + salt + conteúdo cifrado."""
    salt = secrets.token_bytes(16)
    chave = _scrypt(segredo, salt)
    cabecalho = MAGIA + bytes([LOG_N, R, P])
    return base64.b64encode(cabecalho + salt + cifrar_com_chave(chave, dados_bytes)).decode()


def revelar(blob, segredo):
    """Inverso de proteger. Devolve None se a senha estiver errada ou o blob foi alterado."""
    try:
        bruto = base64.b64decode(blob)
        if bruto[:4] != MAGIA:
            return None
        log_n, r, p = bruto[4], bruto[5], bruto[6]
        chave = _scrypt(segredo, bruto[7:23], log_n, r, p)
        return decifrar_com_chave(chave, bruto[23:])
    except Exception:
        return None


def hash_senha(senha, salt_hex, algo="v2", iteracoes=PBKDF2_LEGADO):
    """Hash de senha (impressão digital). v2 = scrypt; v1 = PBKDF2 das versões antigas."""
    salt = bytes.fromhex(salt_hex)
    if algo == "v2":
        return _scrypt(senha, salt).hex()
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), salt, iteracoes).hex()


# ------------------------------------------------------------------ CONTAS (ENVELOPE)
def _json_bytes(perfil):
    return json.dumps(perfil, ensure_ascii=False).encode("utf-8")


def _normalizar_codigo(codigo):
    """Ignora hífens, espaços e maiúsculas/minúsculas ao digitar o código de recuperação."""
    return "".join(c for c in codigo.upper() if c.isalnum())


def gerar_codigo_recuperacao():
    """Código aleatório de 16 caracteres no formato XXXX-XXXX-XXXX-XXXX (80 bits de entropia)."""
    c = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(16))
    return "-".join(c[i:i + 4] for i in range(0, 16, 4))


def criar_conta(senha, perfil):
    """Cria o registro criptografado de uma conta nova.
    Campos: ["v3", DEK embrulhada pela senha, DEK embrulhada pelo código, dados cifrados com a DEK].
    Devolve (campos, código de recuperação, DEK)."""
    dek = secrets.token_bytes(32)                 # chave aleatória que cifra os dados
    codigo = gerar_codigo_recuperacao()
    campos = ["v3", proteger(dek, senha), proteger(dek, _normalizar_codigo(codigo)),
              base64.b64encode(cifrar_com_chave(dek, _json_bytes(perfil))).decode()]
    return campos, codigo, dek


def abrir_conta(campos, senha):
    """Abre uma conta v3 com a senha. Devolve (DEK, perfil) ou None se a senha estiver errada.
    Levanta DadosCorrompidos se a senha está certa mas os dados foram adulterados."""
    if len(campos) != 4 or campos[0] != "v3":
        return None
    dek = revelar(campos[1], senha)
    if dek is None:
        return None
    texto = decifrar_com_chave(dek, base64.b64decode(campos[3]))
    if texto is None:
        raise DadosCorrompidos()
    return dek, json.loads(texto.decode("utf-8"))


def verificar_senha_conta(campos, senha):
    """True se a senha abre a DEK da conta (usado para confirmar a senha atual)."""
    return revelar(campos[1], senha) is not None


def salvar_dados(campos, dek, perfil):
    """Recifra só os dados com a mesma DEK (não precisa da senha)."""
    return [campos[0], campos[1], campos[2],
            base64.b64encode(cifrar_com_chave(dek, _json_bytes(perfil))).decode()]


def trocar_senha_conta(campos, dek, nova_senha):
    """Troca a senha: só a DEK é re-embrulhada, e os dados continuam os mesmos."""
    return [campos[0], proteger(dek, nova_senha), campos[2], campos[3]]


def regenerar_recuperacao(campos, dek):
    """Gera um novo código de recuperação (o anterior deixa de funcionar). Devolve (campos, código)."""
    codigo = gerar_codigo_recuperacao()
    return [campos[0], campos[1], proteger(dek, _normalizar_codigo(codigo)), campos[3]], codigo


def abrir_com_codigo(campos, codigo):
    """Abre a DEK da conta com o código de recuperação. Devolve a DEK ou None se o código estiver errado."""
    if len(campos) != 4 or campos[0] != "v3":
        return None
    return revelar(campos[2], _normalizar_codigo(codigo))


def recuperar_conta(campos, codigo, nova_senha):
    """Esqueci a senha: o código de recuperação abre a DEK e uma nova senha é definida.
    Devolve (DEK, novos campos) ou None se o código estiver errado."""
    dek = abrir_com_codigo(campos, codigo)
    if dek is None:
        return None
    return dek, trocar_senha_conta(campos, dek, nova_senha)


def descriptografar_legado(blob, senha):
    """Abre o formato das versões antigas (PBKDF2 + HMAC, sem envelope). Devolve texto ou None.
    Tenta as duas quantidades de iterações que as versões antigas usaram."""
    try:
        bruto = base64.b64decode(blob)
        salt, nonce, tag, cifrado = bruto[:16], bruto[16:32], bruto[32:64], bruto[64:]
        for iteracoes in (PBKDF2_LEGADO, PBKDF2_LEGADO_V1):
            bloco = hashlib.pbkdf2_hmac("sha512", senha.encode(), salt, iteracoes, dklen=64)
            k_cifra, k_mac = bloco[:32], bloco[32:]
            esperado = hmac.new(k_mac, nonce + cifrado, hashlib.sha256).digest()
            if hmac.compare_digest(tag, esperado):
                return _xor(cifrado, _fluxo(k_cifra, nonce, len(cifrado))).decode("utf-8")
        return None
    except Exception:
        return None


def migrar_legado(blob, senha):
    """Conta antiga -> conta v3. Devolve (perfil, campos, código de recuperação, DEK) ou None."""
    texto = descriptografar_legado(blob, senha)
    if texto is None:
        return None
    perfil = json.loads(texto)
    campos, codigo, dek = criar_conta(senha, perfil)
    return perfil, campos, codigo, dek


# ------------------------------------------------------------------ POLÍTICA DE SENHA
def validar_senha(senha, usuario):
    """Política de senha forte: devolve a mensagem do problema, ou None se a senha for aceitável."""
    if len(senha) < 8:
        return "mínimo de 8 caracteres"
    # precisa ter minúscula, maiúscula, número e símbolo
    if not (any(c.islower() for c in senha) and any(c.isupper() for c in senha)
            and any(c.isdigit() for c in senha) and any(not c.isalnum() for c in senha)):
        return "use maiúscula, minúscula, número e símbolo"
    if usuario and usuario in senha.lower():      # barra senhas óbvias, como 'ash123' para 'ash'
        return "a senha não pode conter o nome de usuário"
    return None


def usuario_valido(u):
    """Só aceita nomes ASCII de 3 a 20 caracteres com letras, números ou _ (sem | ; : etc.)."""
    return u.isascii() and 3 <= len(u) <= 20 and all(c.isalnum() or c == "_" for c in u)


# ------------------------------------------------------------------ BLOQUEIO DE CONTA
def carregar_bloqueios():
    """bloqueios.txt (chave;falhas;bloqueado_até) -> {chave: [falhas, instante em que o bloqueio termina]}."""
    tabela = {}
    with open(dados.caminho(dados.F_BLOQUEIOS), encoding="utf-8") as f:
        for linha in f:
            if linha.count(";") == 2:
                chave, falhas, ate = linha.strip().split(";")
                tabela[chave] = [int(falhas), float(ate)]
    return tabela


def salvar_bloqueios(tabela):
    dados.gravar_atomico(dados.caminho(dados.F_BLOQUEIOS),
                         [f"{c};{f};{a}\n" for c, (f, a) in tabela.items()])


def segundos_bloqueado(chave):
    """Quantos segundos faltam para a conta ser liberada (0 = livre)."""
    ate = carregar_bloqueios().get(chave, [0, 0])[1]
    return max(0, math.ceil(ate - time.time()))


def registrar_falha(chave):
    """Conta uma senha errada. Ao atingir o limite, bloqueia a conta. Devolve as tentativas restantes."""
    limite, bloqueio = dados.CFG["LIMITE_FALHAS"], dados.CFG["BLOQUEIO_SEG"]
    tabela = carregar_bloqueios()
    falhas = tabela.get(chave, [0, 0])[0] + 1
    if falhas >= limite:
        tabela[chave] = [0, time.time() + bloqueio]
        auditar("BLOQUEIO", chave, f"{bloqueio}s")
    else:
        tabela[chave] = [falhas, 0]
    salvar_bloqueios(tabela)
    return limite - falhas                    # <= 0 significa bloqueado


def limpar_falhas(chave):
    """Login correto: zera o contador de erros daquela conta."""
    tabela = carregar_bloqueios()
    if tabela.pop(chave, None) is not None:
        salvar_bloqueios(tabela)


# ------------------------------------------------------------------ AUDITORIA (HMAC)
def chave_auditoria():
    """Chave secreta da auditoria e do manifesto. Vem da variável de ambiente CENTRO_POKEMON_CHAVE
    (ideal: fora da pasta do projeto) ou do arquivo chave_auditoria.key, criado na 1ª execução."""
    ambiente = os.environ.get("CENTRO_POKEMON_CHAVE")
    if ambiente:
        return hashlib.sha256(ambiente.encode()).digest()
    caminho = dados.caminho(dados.F_CHAVE)
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            return bytes.fromhex(f.read().strip())
    chave = secrets.token_bytes(32)
    dados.gravar_atomico(caminho, [chave.hex() + "\n"])
    return chave


def _selo_linha(chave, anterior, corpo):
    """Selo desta linha = HMAC-SHA256(chave, selo anterior + conteúdo). Forma uma corrente."""
    return hmac.new(chave, (anterior + corpo).encode(), hashlib.sha256).hexdigest()


def auditar(evento, usuario="-", detalhe="-"):
    """Escreve uma linha no auditoria.txt. Cada linha guarda o selo da anterior + o seu conteúdo:
    alterar ou apagar uma linha quebra a corrente. Sem a chave, não dá para recalcular a corrente."""
    limpo = lambda s: str(s).replace(";", ",").replace("\n", " ")   # não bagunça o formato do arquivo
    anterior = "0" * 64                                  # a primeira linha usa só zeros
    with open(dados.caminho(dados.F_AUDITORIA), encoding="utf-8") as f:
        for linha in f:                                  # pega o selo da última linha
            if linha.strip():
                anterior = linha.strip().split(";")[-1]
    corpo = f"{datetime.now():%d/%m/%Y %H:%M:%S};{evento};{limpo(usuario)};{limpo(detalhe)}"
    selo = _selo_linha(chave_auditoria(), anterior, corpo)
    with open(dados.caminho(dados.F_AUDITORIA), "a", encoding="utf-8") as f:   # 'a' = só acrescenta
        f.write(f"{corpo};{selo}\n")


def verificar_auditoria():
    """Refaz a corrente do começo ao fim. Devolve (ok, nº da linha adulterada, total de registros)."""
    chave = chave_auditoria()
    anterior, total = "0" * 64, 0
    with open(dados.caminho(dados.F_AUDITORIA), encoding="utf-8") as f:
        for n, linha in enumerate(f, 1):
            if not linha.strip():
                continue
            *campos, selo = linha.strip().split(";")     # o último campo é o selo gravado
            if not hmac.compare_digest(_selo_linha(chave, anterior, ";".join(campos)), selo):
                return False, n, total
            anterior, total = selo, total + 1
    return True, 0, total


def migrar_auditoria_legada():
    """Versões antigas usavam SHA-256 simples (sem chave). Se o arquivo for uma corrente antiga
    ainda válida, ele é arquivado e uma auditoria nova começa. Devolve True se migrou."""
    caminho = dados.caminho(dados.F_AUDITORIA)
    with open(caminho, encoding="utf-8") as f:
        linhas = [l.strip() for l in f if l.strip()]
    if not linhas:
        return False
    anterior = "0" * 64
    for linha in linhas:
        *campos, h = linha.split(";")
        if hashlib.sha256((anterior + ";".join(campos)).encode()).hexdigest() != h:
            return False                                 # não é uma corrente antiga válida: não mexe
        anterior = h
    os.replace(caminho, dados.caminho(f"auditoria_legado_{datetime.now():%Y%m%d_%H%M%S}.txt"))
    open(caminho, "w", encoding="utf-8").close()
    return True


# ------------------------------------------------------------------ INTEGRIDADE DOS ARQUIVOS DE DADOS
def _selo_arquivo(nome, chave):
    with open(dados.caminho(nome), "rb") as f:
        return hmac.new(chave, nome.encode() + b"\0" + f.read(), hashlib.sha256).hexdigest()


def gerar_manifesto():
    """Grava o integridade.txt com o selo (HMAC) de cada arquivo de dados do jogo."""
    chave = chave_auditoria()
    dados.gravar_atomico(dados.caminho(dados.F_INTEGRIDADE),
                         [f"{n};{_selo_arquivo(n, chave)}\n" for n in dados.DADOS_ESTATICOS])


def verificar_manifesto():
    """Compara os arquivos com os selos gravados.
    Devolve None se o manifesto acabou de ser criado (1ª execução), ou a lista de arquivos alterados
    (lista vazia = tudo íntegro)."""
    caminho = dados.caminho(dados.F_INTEGRIDADE)
    if not os.path.exists(caminho) or os.path.getsize(caminho) == 0:
        gerar_manifesto()
        return None
    registrado = {}
    with open(caminho, encoding="utf-8") as f:
        for linha in f:
            if linha.count(";") == 1:
                nome, selo = linha.strip().split(";")
                registrado[nome] = selo
    chave = chave_auditoria()
    return [n for n in dados.DADOS_ESTATICOS
            if not hmac.compare_digest(registrado.get(n, "x"), _selo_arquivo(n, chave))]


# ------------------------------------------------------------------ ENFERMEIRA (SENHA + 2FA)
def ler_enfermeira():
    """Lê e VALIDA o enfermeira.txt. Formatos:
       v1 (antigo):  salt:hash                      (PBKDF2)
       v2:           v2:salt:hash[:segredo_2fa]     (scrypt; o segredo do 2FA é cifrado pela senha)
    Devolve dicionário ou None se o arquivo estiver ausente, vazio ou com formato inválido."""
    try:
        with open(dados.caminho(dados.F_ENFERMEIRA), encoding="utf-8-sig") as f:
            partes = f.read().strip().split(":")
        if len(partes) == 2:
            algo, salt, h, totp = "v1", partes[0], partes[1], None
        elif len(partes) in (3, 4) and partes[0] == "v2":
            algo, salt, h = "v2", partes[1], partes[2]
            totp = partes[3] if len(partes) == 4 else None
        else:
            return None
        bytes.fromhex(salt)
        bytes.fromhex(h)
        return {"algo": algo, "salt": salt, "hash": h, "totp": totp} if len(h) == 64 else None
    except (OSError, ValueError):
        return None


def gravar_enfermeira(salt, h, totp=None):
    dados.gravar_atomico(dados.caminho(dados.F_ENFERMEIRA),
                         [f"v2:{salt}:{h}" + (f":{totp}" if totp else "") + "\n"])


def definir_senha_enfermeira(senha):
    """Cria/troca a senha da enfermeira. Só grava salt + hash (nunca a senha). Desativa o 2FA."""
    salt = secrets.token_hex(16)
    gravar_enfermeira(salt, hash_senha(senha, salt, "v2"))


def verificar_senha_enfermeira(senha):
    cfg = ler_enfermeira()
    if cfg is None:
        return False
    if cfg["algo"] == "v2":
        return hmac.compare_digest(hash_senha(senha, cfg["salt"]), cfg["hash"])
    # formato antigo: as versões antigas usaram 200 mil ou 100 mil iterações de PBKDF2
    return any(hmac.compare_digest(hash_senha(senha, cfg["salt"], "v1", it), cfg["hash"])
               for it in (PBKDF2_LEGADO, PBKDF2_LEGADO_V1))


def atualizar_hash_se_legado(senha):
    """Se o hash ainda for do formato antigo (PBKDF2), regrava com scrypt (só depois de a senha conferir)."""
    cfg = ler_enfermeira()
    if cfg and cfg["algo"] == "v1":
        definir_senha_enfermeira(senha)


def tem_2fa():
    cfg = ler_enfermeira()
    return bool(cfg and cfg["totp"])


def segredo_2fa(senha):
    """Segredo do TOTP, aberto com a senha da enfermeira (None se não houver 2FA ou a senha não abrir)."""
    cfg = ler_enfermeira()
    if not cfg or not cfg["totp"]:
        return None
    aberto = revelar(cfg["totp"], senha)
    return aberto.decode() if aberto else None


def gerar_segredo_totp():
    """Segredo aleatório de 80 bits em base32 (16 letras/números), como os apps autenticadores usam."""
    return base64.b32encode(secrets.token_bytes(10)).decode()


def ativar_2fa(senha, segredo):
    """Guarda o segredo do 2FA no enfermeira.txt, cifrado pela senha da enfermeira."""
    cfg = ler_enfermeira()
    gravar_enfermeira(cfg["salt"], cfg["hash"], proteger(segredo.encode(), senha))


def uri_totp(segredo):
    return f"otpauth://totp/CentroPokemon:enfermeira?secret={segredo}&issuer=CentroPokemon"


def totp(segredo, instante=None, digitos=6, passo=30):
    """TOTP (RFC 6238): HMAC-SHA1 do contador de tempo, truncado em 'digitos' dígitos."""
    chave = base64.b32decode(segredo.upper() + "=" * (-len(segredo) % 8))
    contador = int((time.time() if instante is None else instante) // passo)
    h = hmac.new(chave, struct.pack(">Q", contador), hashlib.sha1).digest()
    deslocamento = h[-1] & 0x0F                          # truncamento dinâmico
    numero = (struct.unpack(">I", h[deslocamento:deslocamento + 4])[0] & 0x7FFFFFFF) % 10 ** digitos
    return str(numero).zfill(digitos)


def verificar_totp(segredo, codigo, janela=1):
    """Aceita o código do passo atual e dos vizinhos (tolera diferença de relógio de ~30 s)."""
    agora = time.time()
    return any(hmac.compare_digest(totp(segredo, agora + d * 30), codigo.strip())
               for d in range(-janela, janela + 1))
