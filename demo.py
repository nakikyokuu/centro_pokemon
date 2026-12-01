# -*- coding: utf-8 -*-
"""
MODO DEMONSTRAÇÃO (python centro_pokemon.py --demo): roteiro de uns 2 minutos que mostra os pontos
principais do trabalho. Usa uma PASTA TEMPORÁRIA com cópia dos dados: nada do projeto real é alterado.
Cada passo espera ENTER, para o apresentador controlar o ritmo da fala.
"""
import os
import random
import shutil
import tempfile

import algoritmos
import dados
import interface as ui
import jogo
import seguranca

TOTAL = 6
SEMENTE_BATALHA = 60      # escolhida porque mostra um golpe que erra, dois críticos, vitória e captura


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def escrever(caminho, texto):
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


def passo(n, titulo):
    ui.tela(f"DEMONSTRAÇÃO {n}/{TOTAL} - {titulo}")
    print()


def fala(texto):
    """Narração do roteiro, em ciano e com efeito de digitação."""
    print(ui.cor("ciano", "» "), end="")
    ui.digitar(texto)


def preparar_pasta_temporaria():
    """Copia os arquivos de dados para uma pasta temporária e cria a senha da enfermeira de demonstração."""
    origem = dados.PASTA
    tmp = tempfile.mkdtemp(prefix="demo_centro_pokemon_")
    for nome in dados.DADOS_ESTATICOS:
        shutil.copy(os.path.join(origem, nome), tmp)
    dados.definir_pasta(tmp)
    dados.garantir_arquivos()
    seguranca.definir_senha_enfermeira("Chansey#113")
    seguranca.chave_auditoria()
    seguranca.verificar_manifesto()                      # cria os selos dos arquivos copiados
    dados.carregar_tudo()
    dados.NOMES_ORDENADOS[:] = algoritmos.ordenar(list(dados.POKEDEX), lambda n: n)
    return origem, tmp


def executar():
    ui.ESCALA = 0.4                                      # esperas mais curtas na demonstração
    origem, tmp = preparar_pasta_temporaria()
    try:
        ui.tela("MODO DEMONSTRAÇÃO")
        print("\nDados temporários: nada do seu projeto será alterado.")
        print("Pressione ENTER a cada passo para avançar.")
        ui.pausar()

        # ---- 1) segurança do cadastro
        passo(1, "SEGURANÇA DA CONTA")
        perfil = {"nome": "Ash Demo", "equipe": [], "pocoes": dict(dados.POCOES_INICIAIS)}
        fala("Política de senha forte: 'abc' é aceita? -> " + str(seguranca.validar_senha("abc", "demo")))
        fala("Criando a conta com a senha 'Demo#Senha77'...")
        campos, codigo, dek = seguranca.criar_conta("Demo#Senha77", perfil)
        fala("Isto é o que vai para o treinadores.txt (criptografado, cortado):")
        print("   demo|" + "|".join(campos)[:84] + "...")
        fala("Senha errada abre os dados? -> " + str(seguranca.revelar(campos[1], "Errada#123") is not None))
        fala("Senha certa abre os dados? -> " + str(seguranca.revelar(campos[1], "Demo#Senha77") is not None))
        fala("Código de recuperação (mostrado uma única vez): " + ui.cor("amarelo", codigo))
        ui.pausar()

        # ---- 2) escolha animada
        passo(2, "ESCOLHA DO POKÉMON")
        equipe = perfil["equipe"]
        escolhido = dados.POKEDEX["pikachu"]
        jogo.animacao_escolha(escolhido, aleatorio=False)
        equipe.append({"num": escolhido["num"], "nome": escolhido["nome"], "tipo": escolhido["tipo"],
                       "hp_max": escolhido["hp_base"], "hp": escolhido["hp_base"]})
        ui.pausar()
        sorteado = random.choice(list(dados.POKEDEX.values()))
        jogo.animacao_escolha(sorteado, aleatorio=True)
        equipe.append(jogo.novo_pokemon(sorteado))
        ui.pausar()

        # ---- 3) batalha e captura
        passo(3, "BATALHA E CAPTURA")
        meu = equipe[0]
        adversario = dados.POKEDEX["caterpie"]
        # semente fixa: a luta da demonstração é sempre a mesma (com erro, críticos e vitória), para ensaiar
        rng = random.Random(SEMENTE_BATALHA)
        res = jogo.executar_batalha(meu, adversario, rng)
        capturou = False
        if res["venceu"]:
            fala(f"Chance de capturar o {adversario['nome']}: {round(jogo.chance_captura(adversario) * 100)}%")
            capturou = jogo.tentar_captura(adversario, rng)
            jogo.animacao_captura(adversario["nome"], capturou)
        dados.registrar_batalha("Ash Demo", meu["nome"], adversario["nome"],
                                jogo.resultado_texto(res), res["hp_perdido"], capturou)
        ui.pausar()

        # ---- 4) centro pokémon com a Chansey cantando
        passo(4, "CENTRO POKÉMON (COM O CANTO DA CHANSEY)")
        fila = []
        for nome in ("charmeleon", "gengar", "chansey"):
            p = jogo.novo_pokemon(dados.POKEDEX[nome])
            p["hp"] = max(1, p["hp_max"] // 4)           # bem machucados, para a cura ser visível
            fila.append(p)
        fila = algoritmos.ordenar(fila, lambda p: p["hp"] / p["hp_max"])
        fala("Fila de atendimento (lista 2), mais urgentes primeiro. Aumente o volume!")
        ui.pausar()
        jogo.curar(fila, cantar=True)
        ui.tela("ATENDIMENTO CONCLUÍDO")
        ui.joy("Seus Pokémon estão totalmente curados! Volte sempre!\n")
        ui.desenhar_pokebola()
        ui.pausar()

        # ---- 5) auditoria e detecção de adulteração
        passo(5, "AUDITORIA E INTEGRIDADE")
        seguranca.auditar("LOGIN_OK", "demo")
        seguranca.auditar("ATENDIMENTO", "demo", "3 Pokémon, 0 poção(ões)")
        ok, linha, total = seguranca.verificar_auditoria()
        fala(f"Corrente de HMAC da auditoria íntegra? -> {ok} ({total} registros)")
        caminho = dados.caminho(dados.F_AUDITORIA)
        original = ler(caminho)
        fala("Agora um atacante troca uma palavra no auditoria.txt...")
        escrever(caminho, original.replace("LOGIN_OK", "LOGIN_XX", 1))
        ok, linha, total = seguranca.verificar_auditoria()
        fala(ui.cor("vermelho", f"Detectado! Linha {linha} adulterada. -> íntegra? {ok}"))
        escrever(caminho, original)
        caminho_pokedex = dados.caminho(dados.F_POKEMON)
        original_pokedex = ler(caminho_pokedex)
        fala("E se alguém mudar o HP do Charmeleon no pokemon_gen1.txt?")
        escrever(caminho_pokedex, original_pokedex.replace(";Charmeleon;Fogo;58", ";Charmeleon;Fogo;999"))
        fala(ui.cor("vermelho", "Arquivos alterados detectados: " + ", ".join(seguranca.verificar_manifesto())))
        escrever(caminho_pokedex, original_pokedex)
        ui.pausar()

        # ---- 6) encerramento
        passo(6, "FIM")
        ui.joy("Obrigada por visitar o Centro Pokémon!\n")
        ui.desenhar_pokebola()
        print("\nFim da demonstração. Os dados temporários serão apagados.")
        input()
    finally:
        dados.definir_pasta(origem)
        shutil.rmtree(tmp, ignore_errors=True)
