# -*- coding: utf-8 -*-
"""
TESTES AUTOMÁTICOS do Centro Pokémon. Rodar:  python -m unittest -v
Cada teste usa uma pasta temporária com cópia dos dados: nada do projeto real é alterado.
Servem também como EXEMPLOS DE ENTRADA E SAÍDA de cada função (para o relatório técnico).
"""
import base64
import hashlib
import hmac
import os
import random
import shutil
import tempfile
import unittest

import algoritmos
import dados
import interface as ui
import jogo
import seguranca

ORIGEM = dados.PASTA        # pasta do projeto, de onde os arquivos de dados são copiados


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def escrever(caminho, texto):
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


class BaseComDados(unittest.TestCase):
    """Cria uma pasta temporária com os arquivos de dados e importa tudo, a cada teste."""

    def setUp(self):
        os.environ.pop("CENTRO_POKEMON_CHAVE", None)
        self.tmp = tempfile.mkdtemp(prefix="teste_centro_pokemon_")
        for nome in dados.DADOS_ESTATICOS:
            shutil.copy(os.path.join(ORIGEM, nome), self.tmp)
        dados.definir_pasta(self.tmp)
        dados.garantir_arquivos()
        dados.carregar_tudo()
        dados.NOMES_ORDENADOS[:] = algoritmos.ordenar(list(dados.POKEDEX), lambda n: n)

    def tearDown(self):
        dados.definir_pasta(ORIGEM)
        shutil.rmtree(self.tmp, ignore_errors=True)


# ------------------------------------------------------------------ [REQ 4] BUSCA E ORDENAÇÃO
class TestAlgoritmos(unittest.TestCase):
    def test_ordenar_crescente_e_decrescente(self):
        self.assertEqual(algoritmos.ordenar([5, 2, 9, 1], lambda x: x), [1, 2, 5, 9])
        self.assertEqual(algoritmos.ordenar([5, 2, 9, 1], lambda x: x, reverso=True), [9, 5, 2, 1])

    def test_ordenar_nao_altera_a_lista_original(self):
        original = [3, 1, 2]
        algoritmos.ordenar(original, lambda x: x)
        self.assertEqual(original, [3, 1, 2])

    def test_ordenar_por_chave(self):
        pokemons = [{"nome": "Mew", "hp": 100}, {"nome": "Abra", "hp": 25}, {"nome": "Onix", "hp": 35}]
        por_hp = algoritmos.ordenar(pokemons, lambda p: p["hp"])
        self.assertEqual([p["nome"] for p in por_hp], ["Abra", "Onix", "Mew"])

    def test_ordenar_lista_vazia_e_unitaria(self):
        self.assertEqual(algoritmos.ordenar([], lambda x: x), [])
        self.assertEqual(algoritmos.ordenar([7], lambda x: x), [7])

    def test_busca_binaria(self):
        nomes = ["abra", "eevee", "mew", "onix", "zubat"]
        self.assertEqual(algoritmos.busca_binaria(nomes, "mew"), 2)
        self.assertEqual(algoritmos.busca_binaria(nomes, "abra"), 0)
        self.assertEqual(algoritmos.busca_binaria(nomes, "zubat"), 4)
        self.assertEqual(algoritmos.busca_binaria(nomes, "pikachu"), -1)
        self.assertEqual(algoritmos.busca_binaria([], "mew"), -1)


# ------------------------------------------------------------------ IMPORTAÇÃO DOS TXT
class TestDados(BaseComDados):
    def test_pokedex_importada_do_txt(self):
        self.assertEqual(len(dados.POKEDEX), 151)
        self.assertEqual(dados.POKEDEX["charmeleon"]["hp_base"], 58)
        self.assertEqual(dados.POKEDEX["chansey"]["hp_base"], 250)
        self.assertEqual(dados.POKEDEX["mew"]["num"], 151)

    def test_pokedex_reflete_mudanca_no_txt(self):
        with open(dados.caminho(dados.F_POKEMON), "a", encoding="utf-8") as f:
            f.write("152;Pokemon Teste;Normal;77\n")
        dados.carregar_pokedex()
        self.assertEqual(dados.POKEDEX["pokemon teste"]["hp_base"], 77)

    def test_pokedex_com_linha_invalida_encerra(self):
        with open(dados.caminho(dados.F_POKEMON), "a", encoding="utf-8") as f:
            f.write("152;Sem;HP\n")
        with self.assertRaises(SystemExit):
            dados.carregar_pokedex()

    def test_config_invalida_encerra(self):
        with open(dados.caminho(dados.F_CONFIG), "a", encoding="utf-8") as f:
            f.write("TEMPO_MAX=9999\n")             # acima do limite de 60
        with self.assertRaises(SystemExit):
            dados.carregar_config()

    def test_config_valores_carregados(self):
        self.assertEqual(dados.CFG["TEMPO_MAX"], 60)
        self.assertEqual(dados.CFG["LIMITE_FALHAS"], 3)

    def test_pocoes_e_tipos_importados(self):
        self.assertEqual(dados.POCOES["Poção"], 20)
        self.assertEqual(dados.POCOES["Revive"], "metade")
        self.assertEqual(dados.POCOES_INICIAIS["Poção"], 3)
        self.assertEqual(dados.EFETIVIDADE[("Fogo", "Planta")], 2.0)

    def test_pocao_invalida_encerra(self):
        with open(dados.caminho(dados.F_POCOES), "a", encoding="utf-8") as f:
            f.write("Quebrada;abc;1\n")
        with self.assertRaises(SystemExit):
            dados.carregar_pocoes()

    def test_backup_mantem_apenas_os_mais_recentes(self):
        escrever(dados.caminho(dados.F_TREINADORES), "ash|abc\n")
        pasta = dados.caminho("backups")
        os.makedirs(pasta, exist_ok=True)
        for i in range(7):                          # 7 backups antigos fictícios
            escrever(os.path.join(pasta, f"treinadores_2020010{i}_000000.txt"), "")
        dados.fazer_backup(maximo=5)
        self.assertEqual(len(os.listdir(pasta)), 5)

    def test_gravar_atomico_nao_deixa_temporario(self):
        destino = dados.caminho("x.txt")
        dados.gravar_atomico(destino, ["a\n", "b\n"])
        self.assertEqual(ler(destino), "a\nb\n")
        self.assertFalse(os.path.exists(destino + ".tmp"))


# ------------------------------------------------------------------ [REQ 5] SEGURANÇA
class TestCriptografia(BaseComDados):
    def test_cifrar_e_decifrar(self):
        chave = os.urandom(32)
        bruto = seguranca.cifrar_com_chave(chave, "Pikachu eu escolho você".encode())
        self.assertEqual(seguranca.decifrar_com_chave(chave, bruto).decode(), "Pikachu eu escolho você")

    def test_mesmo_texto_gera_cifrados_diferentes(self):
        chave = os.urandom(32)
        self.assertNotEqual(seguranca.cifrar_com_chave(chave, b"abc"), seguranca.cifrar_com_chave(chave, b"abc"))

    def test_chave_errada_nao_decifra(self):
        bruto = seguranca.cifrar_com_chave(os.urandom(32), b"segredo")
        self.assertIsNone(seguranca.decifrar_com_chave(os.urandom(32), bruto))

    def test_adulteracao_e_detectada(self):
        chave = os.urandom(32)
        bruto = bytearray(seguranca.cifrar_com_chave(chave, b"segredo"))
        bruto[-1] ^= 1                              # muda 1 bit do conteúdo cifrado
        self.assertIsNone(seguranca.decifrar_com_chave(chave, bytes(bruto)))

    def test_proteger_e_revelar_com_senha(self):
        blob = seguranca.proteger(b"dados", "Senha#123")
        self.assertEqual(seguranca.revelar(blob, "Senha#123"), b"dados")
        self.assertIsNone(seguranca.revelar(blob, "senha#123"))

    def test_revelar_rejeita_parametros_absurdos(self):
        bruto = bytearray(base64.b64decode(seguranca.proteger(b"x", "Senha#123")))
        bruto[4] = 30                               # log_n = 30 pediria memória gigante (ataque de negação)
        self.assertIsNone(seguranca.revelar(base64.b64encode(bytes(bruto)).decode(), "Senha#123"))

    def test_hash_senha_scrypt_e_legado_diferem(self):
        salt = "00" * 16
        self.assertNotEqual(seguranca.hash_senha("abc", salt, "v2"), seguranca.hash_senha("abc", salt, "v1"))
        self.assertEqual(len(seguranca.hash_senha("abc", salt, "v2")), 64)


class TestContas(BaseComDados):
    def setUp(self):
        super().setUp()
        self.perfil = {"nome": "Ash", "equipe": [{"nome": "Pikachu", "hp": 10, "hp_max": 35}], "pocoes": {"Poção": 3}}
        self.campos, self.codigo, self.dek = seguranca.criar_conta("Pikachu#025", self.perfil)

    def test_abrir_com_senha_certa_e_errada(self):
        dek, perfil = seguranca.abrir_conta(self.campos, "Pikachu#025")
        self.assertEqual(perfil, self.perfil)
        self.assertEqual(dek, self.dek)
        self.assertIsNone(seguranca.abrir_conta(self.campos, "Errada#999"))

    def test_dados_adulterados_com_senha_certa_levanta_erro(self):
        bruto = bytearray(base64.b64decode(self.campos[3]))
        bruto[-1] ^= 1
        adulterado = self.campos[:3] + [base64.b64encode(bytes(bruto)).decode()]
        with self.assertRaises(seguranca.DadosCorrompidos):
            seguranca.abrir_conta(adulterado, "Pikachu#025")

    def test_salvar_dados_nao_precisa_da_senha(self):
        self.perfil["equipe"][0]["hp"] = 35
        novos = seguranca.salvar_dados(self.campos, self.dek, self.perfil)
        _, perfil = seguranca.abrir_conta(novos, "Pikachu#025")
        self.assertEqual(perfil["equipe"][0]["hp"], 35)

    def test_trocar_senha_mantem_os_dados(self):
        novos = seguranca.trocar_senha_conta(self.campos, self.dek, "Nova#Senha77")
        self.assertIsNone(seguranca.abrir_conta(novos, "Pikachu#025"))
        self.assertEqual(seguranca.abrir_conta(novos, "Nova#Senha77")[1], self.perfil)

    def test_recuperacao_com_codigo(self):
        self.assertRegex(self.codigo, r"^[A-Z2-9]{4}(-[A-Z2-9]{4}){3}$")
        dek, novos = seguranca.recuperar_conta(self.campos, self.codigo.lower().replace("-", " "), "Outra#Senha8")
        self.assertEqual(dek, self.dek)
        self.assertEqual(seguranca.abrir_conta(novos, "Outra#Senha8")[1], self.perfil)

    def test_codigo_errado_nao_recupera(self):
        self.assertIsNone(seguranca.recuperar_conta(self.campos, "AAAA-BBBB-CCCC-DDDD", "Outra#Senha8"))

    def test_novo_codigo_invalida_o_antigo(self):
        novos, novo_codigo = seguranca.regenerar_recuperacao(self.campos, self.dek)
        self.assertIsNone(seguranca.abrir_com_codigo(novos, self.codigo))
        self.assertEqual(seguranca.abrir_com_codigo(novos, novo_codigo), self.dek)

    def test_migracao_de_conta_antiga(self):
        # monta um registro no formato antigo (PBKDF2 + HMAC, sem envelope)
        senha, texto = "Onix#095", '{"nome": "Brock", "equipe": [], "pocoes": {}}'
        salt, nonce = os.urandom(16), os.urandom(16)
        bloco = hashlib.pbkdf2_hmac("sha512", senha.encode(), salt, seguranca.PBKDF2_LEGADO, dklen=64)
        cifrado = bytes(a ^ b for a, b in zip(texto.encode(), seguranca._fluxo(bloco[:32], nonce, len(texto))))
        tag = hmac.new(bloco[32:], nonce + cifrado, hashlib.sha256).digest()
        blob = base64.b64encode(salt + nonce + tag + cifrado).decode()
        perfil, campos, codigo, dek = seguranca.migrar_legado(blob, senha)
        self.assertEqual(perfil["nome"], "Brock")
        self.assertEqual(campos[0], "v3")
        self.assertIsNotNone(seguranca.abrir_conta(campos, senha))
        self.assertIsNone(seguranca.migrar_legado(blob, "errada"))

    def test_migracao_da_primeira_versao(self):
        # a primeiríssima versão usava 100 mil iterações
        senha, texto = "Gsp#Teste99", '{"nome": "GSP", "equipe": [], "pocoes": {}}'
        salt, nonce = os.urandom(16), os.urandom(16)
        bloco = hashlib.pbkdf2_hmac("sha512", senha.encode(), salt, seguranca.PBKDF2_LEGADO_V1, dklen=64)
        cifrado = bytes(a ^ b for a, b in zip(texto.encode(), seguranca._fluxo(bloco[:32], nonce, len(texto))))
        tag = hmac.new(bloco[32:], nonce + cifrado, hashlib.sha256).digest()
        blob = base64.b64encode(salt + nonce + tag + cifrado).decode()
        self.assertEqual(seguranca.migrar_legado(blob, senha)[0]["nome"], "GSP")


class TestPoliticaDeSenha(unittest.TestCase):
    def test_senhas_fracas(self):
        self.assertEqual(seguranca.validar_senha("Ab#1", "ash"), "mínimo de 8 caracteres")
        self.assertIn("maiúscula", seguranca.validar_senha("abcdefgh1#", "ash"))
        self.assertIn("maiúscula", seguranca.validar_senha("ABCDEFGH1#", "ash"))
        self.assertIn("símbolo", seguranca.validar_senha("Abcdefgh12", "ash"))
        self.assertIn("nome de usuário", seguranca.validar_senha("Ash#12345", "ash"))

    def test_senhas_fortes(self):
        self.assertIsNone(seguranca.validar_senha("Pikachu#025", "ash"))
        self.assertIsNone(seguranca.validar_senha("Chansey#113", "joy"))

    def test_usuario_valido(self):
        for bom in ("ash", "gsp", "treinador_1", "a" * 20):
            self.assertTrue(seguranca.usuario_valido(bom), bom)
        for ruim in ("ab", "a" * 21, "com espaço", "pipe|", "ponto;e;virgula", "@enfermeira", "açaí", ""):
            self.assertFalse(seguranca.usuario_valido(ruim), ruim)


class TestTotp(unittest.TestCase):
    # Vetores de teste oficiais da RFC 6238 (segredo "12345678901234567890", 8 dígitos)
    SEGREDO = base64.b32encode(b"12345678901234567890").decode()

    def test_vetores_da_rfc_6238(self):
        self.assertEqual(seguranca.totp(self.SEGREDO, 59, digitos=8), "94287082")
        self.assertEqual(seguranca.totp(self.SEGREDO, 1111111109, digitos=8), "07081804")
        self.assertEqual(seguranca.totp(self.SEGREDO, 1234567890, digitos=8), "89005924")

    def test_codigo_tem_6_digitos(self):
        self.assertRegex(seguranca.totp(seguranca.gerar_segredo_totp()), r"^\d{6}$")

    def test_janela_de_tolerancia(self):
        import time
        agora = time.time()
        self.assertTrue(seguranca.verificar_totp(self.SEGREDO, seguranca.totp(self.SEGREDO, agora)))
        self.assertTrue(seguranca.verificar_totp(self.SEGREDO, seguranca.totp(self.SEGREDO, agora - 30)))
        self.assertFalse(seguranca.verificar_totp(self.SEGREDO, seguranca.totp(self.SEGREDO, agora - 90)))
        self.assertFalse(seguranca.verificar_totp(self.SEGREDO, "000000x"))


class TestBloqueio(BaseComDados):
    def test_bloqueia_apos_o_limite_de_falhas(self):
        self.assertEqual(seguranca.segundos_bloqueado("ash"), 0)
        self.assertEqual(seguranca.registrar_falha("ash"), 2)
        self.assertEqual(seguranca.registrar_falha("ash"), 1)
        self.assertEqual(seguranca.registrar_falha("ash"), 0)         # 3ª falha: bloqueou
        self.assertGreater(seguranca.segundos_bloqueado("ash"), 0)
        self.assertLessEqual(seguranca.segundos_bloqueado("ash"), dados.CFG["BLOQUEIO_SEG"])

    def test_login_correto_zera_as_falhas(self):
        seguranca.registrar_falha("ash")
        seguranca.limpar_falhas("ash")
        self.assertEqual(seguranca.registrar_falha("ash"), 2)

    def test_contas_sao_independentes(self):
        for _ in range(3):
            seguranca.registrar_falha("ash")
        self.assertEqual(seguranca.segundos_bloqueado("misty"), 0)


class TestAuditoria(BaseComDados):
    def popular(self):
        seguranca.auditar("LOGIN_OK", "ash")
        seguranca.auditar("ATENDIMENTO", "ash", "6 Pokémon, 1 poção(ões)")
        seguranca.auditar("LOGOUT", "ash")

    def test_corrente_integra(self):
        self.popular()
        self.assertEqual(seguranca.verificar_auditoria(), (True, 0, 3))

    def test_detecta_alteracao_de_uma_linha(self):
        self.popular()
        caminho = dados.caminho(dados.F_AUDITORIA)
        escrever(caminho, ler(caminho).replace("ATENDIMENTO", "ATENDIMENTX"))
        ok, linha, _ = seguranca.verificar_auditoria()
        self.assertFalse(ok)
        self.assertEqual(linha, 2)

    def test_detecta_linha_apagada(self):
        self.popular()
        caminho = dados.caminho(dados.F_AUDITORIA)
        linhas = ler(caminho).splitlines(keepends=True)
        escrever(caminho, linhas[0] + linhas[2])
        self.assertFalse(seguranca.verificar_auditoria()[0])

    def test_sem_a_chave_nao_da_para_refazer_a_corrente(self):
        self.popular()
        os.remove(dados.caminho(dados.F_CHAVE))        # o atacante apaga a chave: uma nova será criada
        self.assertFalse(seguranca.verificar_auditoria()[0])

    def test_chave_pode_vir_de_variavel_de_ambiente(self):
        os.environ["CENTRO_POKEMON_CHAVE"] = "segredo-fora-da-pasta"
        try:
            self.popular()
            self.assertTrue(seguranca.verificar_auditoria()[0])
            self.assertFalse(os.path.exists(dados.caminho(dados.F_CHAVE)))
        finally:
            os.environ.pop("CENTRO_POKEMON_CHAVE", None)

    def test_migracao_da_auditoria_antiga(self):
        anterior, linhas = "0" * 64, []
        for corpo in ("01/01/2026 10:00:00;LOGIN_OK;ash;-", "01/01/2026 10:05:00;LOGOUT;ash;-"):
            h = hashlib.sha256((anterior + corpo).encode()).hexdigest()
            linhas.append(f"{corpo};{h}\n")
            anterior = h
        escrever(dados.caminho(dados.F_AUDITORIA), "".join(linhas))
        self.assertTrue(seguranca.migrar_auditoria_legada())
        self.assertEqual(os.path.getsize(dados.caminho(dados.F_AUDITORIA)), 0)
        self.assertTrue(any(f.startswith("auditoria_legado_") for f in os.listdir(self.tmp)))

    def test_auditoria_adulterada_nao_e_confundida_com_antiga(self):
        self.popular()
        self.assertFalse(seguranca.migrar_auditoria_legada())
        self.assertGreater(os.path.getsize(dados.caminho(dados.F_AUDITORIA)), 0)


class TestManifesto(BaseComDados):
    def test_primeira_vez_cria_depois_confere(self):
        self.assertIsNone(seguranca.verificar_manifesto())      # criado agora
        self.assertEqual(seguranca.verificar_manifesto(), [])   # tudo íntegro

    def test_detecta_arquivo_alterado(self):
        seguranca.verificar_manifesto()
        with open(dados.caminho(dados.F_POKEMON), "a", encoding="utf-8") as f:
            f.write("152;Fake;Normal;1\n")
        self.assertEqual(seguranca.verificar_manifesto(), [dados.F_POKEMON])

    def test_atualizar_depois_de_mudanca_legitima(self):
        seguranca.verificar_manifesto()
        with open(dados.caminho(dados.F_CONFIG), "a", encoding="utf-8") as f:
            f.write("MAX_EQUIPE=5\n")
        self.assertEqual(seguranca.verificar_manifesto(), [dados.F_CONFIG])
        seguranca.gerar_manifesto()
        self.assertEqual(seguranca.verificar_manifesto(), [])


class TestEnfermeira(BaseComDados):
    def test_arquivo_ausente_vazio_ou_invalido(self):
        self.assertIsNone(seguranca.ler_enfermeira())          # não existe
        for conteudo in ("", "Chansey#113", "zz:yy", "v2:abc"):
            escrever(dados.caminho(dados.F_ENFERMEIRA), conteudo)
            self.assertIsNone(seguranca.ler_enfermeira(), conteudo)

    def test_senha_e_atualizacao_do_formato_antigo(self):
        salt = "ab" * 8
        antigo = seguranca.hash_senha("Chansey#113", salt, "v1")
        escrever(dados.caminho(dados.F_ENFERMEIRA), f"{salt}:{antigo}\n")
        self.assertEqual(seguranca.ler_enfermeira()["algo"], "v1")
        self.assertTrue(seguranca.verificar_senha_enfermeira("Chansey#113"))
        self.assertFalse(seguranca.verificar_senha_enfermeira("errada"))
        seguranca.atualizar_hash_se_legado("Chansey#113")
        self.assertEqual(seguranca.ler_enfermeira()["algo"], "v2")
        self.assertTrue(seguranca.verificar_senha_enfermeira("Chansey#113"))

    def test_enfermeira_da_primeira_versao(self):
        salt = "cd" * 8
        antigo = seguranca.hash_senha("joy123", salt, "v1", seguranca.PBKDF2_LEGADO_V1)
        escrever(dados.caminho(dados.F_ENFERMEIRA), f"{salt}:{antigo}\n")
        self.assertTrue(seguranca.verificar_senha_enfermeira("joy123"))
        self.assertFalse(seguranca.verificar_senha_enfermeira("joy124"))

    def test_2fa_segredo_cifrado_pela_senha(self):
        seguranca.definir_senha_enfermeira("Chansey#113")
        self.assertFalse(seguranca.tem_2fa())
        segredo = seguranca.gerar_segredo_totp()
        seguranca.ativar_2fa("Chansey#113", segredo)
        self.assertTrue(seguranca.tem_2fa())
        self.assertEqual(seguranca.segredo_2fa("Chansey#113"), segredo)
        self.assertIsNone(seguranca.segredo_2fa("errada"))
        self.assertNotIn(segredo, ler(dados.caminho(dados.F_ENFERMEIRA)))
        seguranca.definir_senha_enfermeira("Outra#Senha8")     # trocar a senha desliga o 2FA
        self.assertFalse(seguranca.tem_2fa())


# ------------------------------------------------------------------ JOGO
class TestJogo(BaseComDados):
    def test_novo_pokemon_usa_o_hp_oficial(self):
        for nome, esperado in (("charmeleon", 58), ("pikachu", 35), ("chansey", 250), ("diglett", 10)):
            p = jogo.novo_pokemon(dados.POKEDEX[nome])
            self.assertEqual(p["hp_max"], esperado)
            self.assertTrue(0 <= p["hp"] <= esperado)

    def test_status_por_faixa_de_vida(self):
        casos = [(0, "Desmaiado"), (1, "Crítico"), (24, "Crítico"), (25, "Ferido"), (99, "Ferido"), (100, "Saudável")]
        for hp, esperado in casos:
            self.assertEqual(jogo.status({"hp": hp, "hp_max": 100}), esperado, hp)

    def test_categorizar_equipe(self):
        equipe = [{"hp": 0, "hp_max": 50}, {"hp": 5, "hp_max": 50}, {"hp": 30, "hp_max": 50}, {"hp": 50, "hp_max": 50}]
        grupos = jogo.categorizar(equipe)
        self.assertEqual([len(grupos[k]) for k in ("Desmaiado", "Crítico", "Ferido", "Saudável")], [1, 1, 1, 1])

    def test_migrar_equipe_mantem_a_proporcao(self):
        equipe = [{"nome": "Charmeleon", "hp": 28, "hp_max": 56}, {"nome": "Gengar", "hp": 0, "hp_max": 117},
                  {"nome": "Mew", "hp": 70, "hp_max": 70}, {"nome": "Desconhecido", "hp": 3, "hp_max": 9}]
        jogo.migrar_equipe(equipe)
        self.assertEqual((equipe[0]["hp"], equipe[0]["hp_max"]), (29, 58))      # metade da vida
        self.assertEqual((equipe[1]["hp"], equipe[1]["hp_max"]), (0, 60))       # desmaiado continua
        self.assertEqual((equipe[2]["hp"], equipe[2]["hp_max"]), (100, 100))    # cheio continua cheio
        self.assertEqual((equipe[3]["hp"], equipe[3]["hp_max"]), (3, 9))        # fora da Pokédex: não mexe

    def test_busca_por_numero_nome_exato_e_parte(self):
        self.assertEqual(jogo.buscar_pokemon("25")[0]["nome"], "Pikachu")
        self.assertEqual(jogo.buscar_pokemon("  MEWTWO ")[0]["nome"], "Mewtwo")
        nomes = [p["nome"] for p in jogo.buscar_pokemon("char")]
        self.assertEqual(nomes, ["Charmander", "Charmeleon", "Charizard"])      # em ordem de número
        self.assertEqual(jogo.buscar_pokemon("xyz"), [])
        self.assertEqual(jogo.buscar_pokemon(""), [])

    def test_efetividade_de_tipos(self):
        self.assertEqual(jogo.multiplicador("Fogo", "Planta"), 2.0)
        self.assertEqual(jogo.multiplicador("Normal", "Fantasma"), 0.0)
        self.assertEqual(jogo.multiplicador("Fogo", "Normal"), 1.0)             # par ausente = normal
        fracos, resiste, imune = jogo.relacoes_tipo("Fogo")
        self.assertIn("Água", fracos)
        self.assertIn("Planta", resiste)
        self.assertEqual(jogo.relacoes_tipo("Fantasma")[2], ["Lutador", "Normal"])

    def test_luta_invariantes(self):
        meu = {"nome": "Pikachu", "tipo": "Elétrico", "hp": 20, "hp_max": 35}
        adv = {"nome": "Caterpie", "tipo": "Inseto", "hp_max": 45}
        for semente in range(200):
            r = jogo.simular_luta(meu, adv, random.Random(semente))
            self.assertTrue(0 <= r["hp_final"] <= 20)
            self.assertEqual(r["hp_perdido"], 20 - r["hp_final"])
            self.assertLessEqual(len(r["rodadas"]), jogo.MAX_RODADAS)
            self.assertIsInstance(r["venceu"], bool)
            if r["venceu"]:
                self.assertTrue(r["hp_final"] > 0)
        self.assertEqual(meu["hp"], 20)                                         # simular não altera o Pokémon

    def test_luta_e_deterministica_com_a_mesma_semente(self):
        meu = {"nome": "Mew", "tipo": "Psíquico", "hp": 60, "hp_max": 100}
        adv = {"nome": "Gengar", "tipo": "Fantasma", "hp_max": 60}
        self.assertEqual(jogo.simular_luta(meu, adv, random.Random(7)), jogo.simular_luta(meu, adv, random.Random(7)))

    def test_vantagem_de_tipo_aumenta_as_vitorias(self):
        fogo = {"nome": "Charmander", "tipo": "Fogo", "hp": 39, "hp_max": 39}
        planta = {"nome": "Bulbasaur", "tipo": "Planta", "hp_max": 45}
        agua = {"nome": "Squirtle", "tipo": "Água", "hp_max": 44}
        vitorias = lambda adv: sum(jogo.simular_luta(fogo, adv, random.Random(s))["venceu"] for s in range(300))
        self.assertGreater(vitorias(planta), vitorias(agua))

    def test_balanceamento(self):
        def taxa(a, b):
            meu = dict(dados.POKEDEX[a])
            meu["hp_max"] = meu["hp"] = meu["hp_base"]
            adv = {"nome": b, "tipo": dados.POKEDEX[b]["tipo"], "hp_max": dados.POKEDEX[b]["hp_base"]}
            return sum(jogo.simular_luta(meu, adv, random.Random(s))["venceu"] for s in range(1000)) / 10
        self.assertTrue(35 <= taxa("pikachu", "caterpie") <= 75)      # luta equilibrada
        self.assertGreater(taxa("charmander", "bulbasaur"), 90)        # vantagem de tipo pesa...
        self.assertTrue(1 <= taxa("charmander", "squirtle") <= 30)     # ...mas não decide sozinha

    def test_imunidade_mutua_vira_empate(self):
        normal = {"nome": "Rattata", "tipo": "Normal", "hp": 30, "hp_max": 30}
        fantasma = {"nome": "Gastly", "tipo": "Fantasma", "hp_max": 30}
        for semente in range(20):
            r = jogo.simular_luta(normal, fantasma, random.Random(semente))
            self.assertFalse(r["venceu"])
            self.assertEqual(r["hp_perdido"], 0)
            self.assertEqual(jogo.resultado_texto(r), "empate" if r["empate"] else "perdeu")

    def test_mais_hp_aguenta_mais(self):
        pikachu = {"nome": "Pikachu", "tipo": "Normal", "hp": 35, "hp_max": 35}
        snorlax = {"nome": "Snorlax", "tipo": "Normal", "hp_max": 160}
        diglett = {"nome": "Diglett", "tipo": "Normal", "hp_max": 10}
        vitorias = lambda adv: sum(jogo.simular_luta(pikachu, adv, random.Random(s))["venceu"] for s in range(300))
        self.assertGreater(vitorias(diglett), vitorias(snorlax))

    def test_tipo_imune_nao_causa_dano(self):
        lutador = {"nome": "Machop", "tipo": "Lutador", "hp": 70, "hp_max": 70}   # Lutador não afeta Fantasma
        fantasma = {"nome": "Gastly", "tipo": "Fantasma", "hp_max": 30}
        r = jogo.simular_luta(lutador, fantasma, random.Random(1))
        self.assertTrue(all(x["dano_meu"] in (0, None) for x in r["rodadas"]))
        self.assertFalse(r["venceu"])

    def test_chance_de_captura_limitada(self):
        self.assertEqual(jogo.chance_captura(dados.POKEDEX["chansey"]), 0.15)
        self.assertEqual(jogo.chance_captura(dados.POKEDEX["diglett"]), 0.85)
        self.assertAlmostEqual(jogo.chance_captura(dados.POKEDEX["snorlax"]), 0.9 - 160 / 300)

    def test_pocoes(self):
        p = {"hp": 10, "hp_max": 35}
        self.assertTrue(jogo.aplicar_pocao(p, "Poção"))
        self.assertEqual(p["hp"], 30)
        self.assertTrue(jogo.aplicar_pocao(p, "Super Poção"))
        self.assertEqual(p["hp"], 35)                                           # não passa do máximo
        self.assertFalse(jogo.aplicar_pocao(p, "Poção"))                        # vida cheia: sem efeito
        desmaiado = {"hp": 0, "hp_max": 35}
        self.assertFalse(jogo.aplicar_pocao(desmaiado, "Poção"))                # poção comum não revive
        self.assertTrue(jogo.aplicar_pocao(desmaiado, "Revive"))
        self.assertEqual(desmaiado["hp"], 17)
        self.assertFalse(jogo.aplicar_pocao({"hp": 5, "hp_max": 35}, "Revive"))

    def test_tempo_total_da_cura_nunca_passa_de_um_minuto(self):
        pior_caso = [{"hp": 0, "hp_max": dados.POKEDEX[n]["hp_base"]}
                     for n in ("chansey", "snorlax", "wigglytuff", "jigglypuff", "lapras", "vaporeon")]
        self.assertLessEqual(sum(jogo.calcular_tempos(pior_caso)), 60.0001)
        leve = [{"hp": 30, "hp_max": 35}]
        self.assertAlmostEqual(sum(jogo.calcular_tempos(leve)), 3 + 5 * 0.15)   # pouca vida faltando: sem corte

    def test_barra_de_vida(self):
        self.assertIn("21/60", ui.barra(21, 60))
        self.assertIn("0/50", ui.barra(0, 50))


if __name__ == "__main__":
    unittest.main(verbosity=2)
