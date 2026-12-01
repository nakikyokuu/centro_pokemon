# -*- coding: utf-8 -*-
"""
REGRAS E TELAS DO JOGO: equipe (lista 1), fila do Centro (lista 2), Pokédex, batalha, captura e cura.
Todos os dados (Pokémon, tipos, poções) vêm dos arquivos txt, carregados pelo módulo 'dados'.
"""
import random
import sys

import algoritmos
import dados
import interface as ui
import seguranca
import som

MAX_RODADAS = 8      # a luta termina em nocaute ou, no máximo, nesta quantidade de rodadas


# ------------------------------------------------ [REQ 2/3] LISTAS E DICIONÁRIOS
def novo_pokemon(info):
    """Cria um Pokémon para a equipe. O HP máximo vem do txt (HP oficial da espécie) e o HP atual
    é sorteado, simulando um Pokémon que já se machucou."""
    hp_max = info["hp_base"]
    return {"num": info["num"], "nome": info["nome"], "tipo": info["tipo"],
            "hp_max": hp_max, "hp": random.randint(0, hp_max)}


def migrar_equipe(equipe):
    """Compatibilidade com contas antigas (que tinham HP máximo aleatório): converte para o HP oficial
    mantendo a mesma proporção de vida. Desmaiado continua desmaiado."""
    for p in equipe:
        base = dados.POKEDEX.get(p["nome"].lower(), {}).get("hp_base")
        if base and p["hp_max"] != base:
            novo = round(p["hp"] * base / p["hp_max"])
            p["hp"] = max(1, novo) if p["hp"] > 0 else 0
            p["hp_max"] = base


def status(p):
    """Classifica pela vida: 0 = Desmaiado, abaixo de 25% = Crítico, abaixo de 100% = Ferido, senão Saudável."""
    if p["hp"] == 0:
        return "Desmaiado"
    pct = p["hp"] / p["hp_max"]
    return "Crítico" if pct < 0.25 else ("Ferido" if pct < 1 else "Saudável")


def categorizar(equipe):
    """LISTA 1: a equipe do treinador (lista de dicionários) separada por status em um dicionário de listas."""
    grupos = {"Desmaiado": [], "Crítico": [], "Ferido": [], "Saudável": []}
    for p in equipe:
        grupos[status(p)].append(p)
    return grupos


def linha_pokemon(p):
    """Linha formatada: número, nome, tipo e barra de HP (os :<11 e :<10 alinham as colunas)."""
    return f"#{p['num']:03d} {p['nome']:<11} {p['tipo']:<10} {ui.barra(p['hp'], p['hp_max'])}"


def mostrar_equipe(equipe):
    """Mostra a equipe agrupada por status (usa categorizar)."""
    if not equipe:
        print("Sua equipe está vazia. Adicione Pokémon!")
        return
    for cat, lista in categorizar(equipe).items():
        if lista:
            print(f"\n-- {ui.cor_status(cat)} ({len(lista)}) --")
            for p in lista:
                print("  " + linha_pokemon(p))


def buscar_pokemon(entrada):
    """Busca em 3 níveis: nº da Pokédex -> nome exato (busca binária, rápida) -> parte do nome
    (busca linear, percorre todos). Sempre devolve uma lista."""
    entrada = entrada.strip().lower()
    if not entrada:
        return []
    if entrada.isdigit():
        return [p for p in dados.POKEDEX.values() if p["num"] == int(entrada)]
    pos = algoritmos.busca_binaria(dados.NOMES_ORDENADOS, entrada)
    if pos != -1:
        return [dados.POKEDEX[dados.NOMES_ORDENADOS[pos]]]
    # busca linear: varre todos os nomes que contêm o texto digitado, em ordem de número
    return algoritmos.ordenar([p for nome, p in dados.POKEDEX.items() if entrada in nome],
                              lambda p: p["num"])


# ------------------------------------------------ TIPOS
def multiplicador(atacante, defensor):
    """Multiplicador de dano do tipo atacante contra o defensor (tipos.txt; ausente = 1.0)."""
    return dados.EFETIVIDADE.get((atacante, defensor), 1.0)


def relacoes_tipo(tipo):
    """(fraquezas, resistências, imunidades) de um tipo, calculadas a partir do tipos.txt."""
    fracos, resiste, imune = [], [], []
    for atacante in dados.tipos_existentes():
        m = multiplicador(atacante, tipo)
        if m == 0:
            imune.append(atacante)
        elif m > 1:
            fracos.append(atacante)
        elif m < 1:
            resiste.append(atacante)
    return fracos, resiste, imune


# ------------------------------------------------ POKÉDEX
def ficha_pokedex(info):
    """Ficha do Pokémon: tipo, HP base (comparado ao maior da Pokédex) e relações de tipo."""
    maior = max(p["hp_base"] for p in dados.POKEDEX.values())
    fracos, resiste, imune = relacoes_tipo(info["tipo"])
    print(f"\n#{info['num']:03d} {info['nome'].upper()}  |  tipo {info['tipo']}")
    print(f"HP base: {info['hp_base']:<4} {ui.barra(info['hp_base'], maior)}")
    print("Fraco contra:  " + (", ".join(fracos) or "-"))
    print("Resiste a:     " + (", ".join(resiste) or "-"))
    print("Imune a:       " + (", ".join(imune) or "-"))


def pokedex_buscar():
    ui.tela("POKÉDEX - BUSCA")
    achados = buscar_pokemon(input("Nome (ou parte do nome) ou nº da Pokédex: "))
    if not achados:
        print("\nNenhum Pokémon encontrado.")
    elif len(achados) == 1:
        ficha_pokedex(achados[0])
    else:
        print()
        for p in achados[:20]:
            print(f"  #{p['num']:03d} {p['nome']:<12} {p['tipo']:<10} HP {p['hp_base']}")
        print(f"\n{len(achados)} resultado(s).")
        extra = input("Digite o nº da Pokédex para ver a ficha (ENTER volta): ").strip()
        escolhidos = [p for p in achados if extra.isdigit() and p["num"] == int(extra)]
        if escolhidos:
            ficha_pokedex(escolhidos[0])
    ui.pausar()


def pokedex_tipos():
    """Filtro por tipo: lista os Pokémon do tipo escolhido em ordem de número (3 colunas)."""
    ui.tela("POKÉDEX - POR TIPO")
    tipos = dados.tipos_existentes()
    for i, t in enumerate(tipos, 1):
        print(f"  {i:>2}) {t}")
    i = ui.ler_opcao("\nTipo (nº): ", len(tipos))
    if i is None:
        return ui.aviso("Opção inválida.")
    ui.tela(f"POKÉDEX - {tipos[i - 1].upper()}")
    lista = algoritmos.ordenar([p for p in dados.POKEDEX.values() if p["tipo"] == tipos[i - 1]],
                               lambda p: p["num"])
    print(f"\n{len(lista)} Pokémon do tipo {tipos[i - 1]}:\n")
    for k in range(0, len(lista), 3):
        print("  " + "".join(f"#{p['num']:03d} {p['nome']:<14}" for p in lista[k:k + 3]))
    ui.pausar()


def menu_pokedex():
    while True:
        ui.tela("POKÉDEX")
        print("1) Buscar por nome ou número (ficha completa)\n2) Listar por tipo\n0) Voltar")
        op = ui.ler_menu()
        if op == "1":
            pokedex_buscar()
        elif op == "2":
            pokedex_tipos()
        elif op == "0":
            return
        else:
            ui.aviso("Opção inválida.")


# ------------------------------------------------ ESCOLHA DE POKÉMON (COM ANIMAÇÃO)
def animacao_escolha(info, aleatorio):
    """Estilo anime: roleta de nomes (se for sorteio), pokébola balançando e abrindo e a frase clássica."""
    ui.tela("ESCOLHA DO POKÉMON")
    if aleatorio:
        ui.digitar("Sorteando um Pokémon da Pokédex...")
        ui.roleta([p["nome"] for p in dados.POKEDEX.values()], info["nome"])
    else:
        ui.digitar(f"Você escolheu {info['nome']}!")
    ui.digitar("\nVai, pokébola!")
    ui.animar_quadros(ui.quadros_pokebola(abrir=True))
    ui.digitar(f"\n{info['nome']}, eu escolho você!")


def animacao_captura(nome, sucesso):
    """Pokébola balançando: se capturou, fica fechada; se escapou, abre soltando luz."""
    ui.digitar("\nVai, pokébola!")
    ui.animar_quadros(ui.quadros_pokebola(abrir=not sucesso), 0.3)
    ui.digitar(f"Gotcha! {nome} foi capturado!" if sucesso else f"Oh, não! {nome} escapou da pokébola!")


def adicionar_pokemon(equipe):
    """Adiciona um Pokémon à equipe (máximo definido no config.txt): escolhido por nome/número ou
    sorteado da Pokédex. Se a busca achar vários, mostra até 15 para a pessoa escolher."""
    ui.tela("ADICIONAR POKÉMON")
    maximo = dados.CFG["MAX_EQUIPE"]
    if len(equipe) >= maximo:
        print(f"Equipe cheia (máximo {maximo}).")
        return
    aleatorio = input("1) Escolher  2) Aleatório: ").strip() == "2"
    if aleatorio:                                  # opção 2: sorteia um dos Pokémon lidos do txt
        info = random.choice(list(dados.POKEDEX.values()))
    else:
        achados = buscar_pokemon(input("Nome (ou parte do nome) ou nº da Pokédex: "))
        if not achados:
            print("Nenhum Pokémon encontrado.")
            return
        if len(achados) == 1:
            info = achados[0]
        else:
            achados = achados[:15]
            for i, p in enumerate(achados, 1):
                print(f"  {i}) #{p['num']:03d} {p['nome']}")
            i = ui.ler_opcao("Escolha o número da lista: ", len(achados))
            if i is None:
                print("Opção inválida.")
                return
            info = achados[i - 1]
    novo = novo_pokemon(info)
    animacao_escolha(info, aleatorio)
    equipe.append(novo)
    print("\n  " + linha_pokemon(novo))


def menu_ordenar(equipe):
    """Pergunta o critério (nome, HP atual ou nº da Pokédex) e a ordem, e reordena a equipe."""
    ui.tela("ORDENAR EQUIPE")
    # dicionário opção -> função (lambda) que extrai o valor usado na comparação
    chaves = {"1": lambda p: p["nome"].lower(), "2": lambda p: p["hp"], "3": lambda p: p["num"]}
    op = input("Ordenar por 1) Nome  2) HP atual  3) Nº Pokédex: ").strip()
    if op not in chaves:
        print("Opção inválida.")
        return
    desc = input("Ordem decrescente? (s/n): ").strip().lower() == "s"
    # equipe[:] troca o conteúdo da MESMA lista, então quem chamou continua enxergando a equipe ordenada
    equipe[:] = algoritmos.ordenar(equipe, chaves[op], desc)
    print()
    for p in equipe:
        print("  " + linha_pokemon(p))


# ------------------------------------------------ BATALHA E CAPTURA
# Regras da luta (balanceadas por simulação: Pikachu x Caterpie fica perto de 55% de vitória)
DANO_MIN, DANO_MAX = 8, 32       # cada golpe tira de 8% a 32% da "base" da luta (média do HP máximo dos dois)
CHANCE_ERRO = 0.10               # 10% dos golpes erram
CHANCE_CRITICO = 0.10            # 10% dos golpes são críticos (dano x1,5)
BONUS_TREINADO = 1.10            # Pokémon de treinador causa 10% a mais que um selvagem
HP_SELVAGEM = (60, 100)          # o selvagem aparece com 60% a 100% do HP máximo


def efeito_na_luta(mult):
    """Efetividade usada no dano. O tipos.txt guarda a tabela oficial (x2, x0,5, x0); na luta, x2 e x0,5
    são suavizados pela raiz quadrada (x1,41 e x0,71) para a vantagem pesar sem decidir sozinha a luta.
    Imunidade (x0) e dano normal (x1) continuam iguais."""
    return mult if mult in (0, 1) else mult ** 0.5


def _golpe(base, mult, bonus, rng):
    """Um golpe: devolve (dano, foi_critico). Dano 0 = errou ou o tipo não afeta o alvo."""
    if mult == 0 or rng.random() < CHANCE_ERRO:
        return 0, False
    dano = base * rng.randint(DANO_MIN, DANO_MAX) / 100 * efeito_na_luta(mult) * bonus
    critico = rng.random() < CHANCE_CRITICO
    if critico:
        dano *= 1.5
    return max(1, int(dano)), critico


def simular_luta(meu, adv, rng=random):
    """Simula a luta rodada a rodada, sem mostrar nada e sem alterar os Pokémon.
    O selvagem começa com HP sorteado, quem ataca primeiro é sorteado e a luta termina em nocaute ou
    após MAX_RODADAS. Sem nocaute, vence quem sofreu MENOS dano (em % do próprio HP máximo); dano igual
    (por exemplo, quando um não consegue atingir o outro) = empate."""
    hp_meu = meu["hp"]
    hp_adv = max(1, round(adv["hp_max"] * rng.randint(*HP_SELVAGEM) / 100))
    hp_adv_inicial = hp_adv
    base = (meu["hp_max"] + adv["hp_max"]) / 2
    m_meu = multiplicador(meu["tipo"], adv["tipo"])
    m_adv = multiplicador(adv["tipo"], meu["tipo"])
    ordem = ("meu", "adv") if rng.random() < 0.5 else ("adv", "meu")
    rodadas = []
    for n in range(1, MAX_RODADAS + 1):
        # None = não atacou nesta rodada (a luta já tinha acabado)
        r = {"n": n, "dano_meu": None, "crit_meu": False, "dano_adv": None, "crit_adv": False}
        for quem in ordem:
            if hp_meu <= 0 or hp_adv <= 0:
                break
            if quem == "meu":
                r["dano_meu"], r["crit_meu"] = _golpe(base, m_meu, BONUS_TREINADO, rng)
                hp_adv = max(0, hp_adv - r["dano_meu"])
            else:
                r["dano_adv"], r["crit_adv"] = _golpe(base, m_adv, 1, rng)
                hp_meu = max(0, hp_meu - r["dano_adv"])
        r["hp_meu"], r["hp_adv"] = hp_meu, hp_adv
        rodadas.append(r)
        if hp_meu <= 0 or hp_adv <= 0:
            break
    empate = False
    if hp_adv <= 0:
        venceu = True
    elif hp_meu <= 0:
        venceu = False
    else:                                           # acabaram as rodadas: decide pelo dano sofrido
        sofreu_meu = (meu["hp"] - hp_meu) / meu["hp_max"]
        sofreu_adv = (hp_adv_inicial - hp_adv) / adv["hp_max"]
        venceu, empate = sofreu_adv > sofreu_meu, sofreu_adv == sofreu_meu
    return {"rodadas": rodadas, "venceu": venceu, "empate": empate, "hp_final": hp_meu,
            "hp_adv_inicial": hp_adv_inicial, "hp_adv_final": hp_adv,
            "hp_perdido": meu["hp"] - hp_meu, "mult_meu": m_meu, "mult_adv": m_adv}


def resultado_texto(res):
    return "empate" if res["empate"] else ("venceu" if res["venceu"] else "perdeu")


def chance_captura(info):
    """Quanto mais HP base a espécie tem, mais difícil capturar (limitada entre 15% e 85%)."""
    return min(0.85, max(0.15, 0.9 - info["hp_base"] / 300))


def tentar_captura(info, rng=random):
    return rng.random() < chance_captura(info)


def _acao(nome, dano, critico):
    """Texto do que um Pokémon fez na rodada."""
    if dano is None:
        return "-"
    if dano == 0:
        return f"{nome} errou!"
    return f"{nome} causou {dano}" + (" (crítico!)" if critico else "")


def executar_batalha(meu, adv_info, rng=random):
    """Mostra a luta (adversário, rodadas, vencedor e HP perdido), atualiza o HP do Pokémon e
    devolve o resultado. É usado pelo menu e pelo modo --demo."""
    adv = {"nome": adv_info["nome"], "tipo": adv_info["tipo"], "hp_max": adv_info["hp_base"]}
    res = simular_luta(meu, adv, rng)
    print(f"\nSeu {meu['nome']} ({meu['tipo']}, HP {meu['hp']}/{meu['hp_max']}) encontrou um "
          f"{adv['nome']} selvagem ({adv['tipo']}, HP {res['hp_adv_inicial']}/{adv['hp_max']})!")
    m = res["mult_meu"]
    if m == 0:
        print(ui.cor("vermelho", f"{meu['tipo']} não afeta {adv['tipo']}: seus golpes não vão causar dano!"))
    elif m > 1:
        print(ui.cor("verde", f"Vantagem de tipo! {meu['tipo']} é super efetivo contra {adv['tipo']}."))
    elif m < 1:
        print(ui.cor("amarelo", f"Desvantagem de tipo... {meu['tipo']} não é muito efetivo contra {adv['tipo']}."))
    else:
        print("Os tipos não têm vantagem: dano normal.")
    print()
    for r in res["rodadas"]:
        ui.esperar(0.7)
        acoes = f"{_acao(meu['nome'], r['dano_meu'], r['crit_meu'])} | {_acao(adv['nome'], r['dano_adv'], r['crit_adv'])}"
        print(f"  Rodada {r['n']}: {acoes:<48} (seu HP: {r['hp_meu']} | HP dele: {r['hp_adv']})")
    ui.esperar(0.7)
    final = res["hp_final"]
    perdido = f"Perdeu {res['hp_perdido']} de HP ({meu['hp']} -> {final})."
    if res["venceu"]:
        fim = "desmaiou" if res["hp_adv_final"] == 0 else "fugiu cansado"
        print("\n" + ui.cor("verde", f"{meu['nome']} venceu!") + f" O {adv['nome']} {fim}. {perdido}")
    elif res["empate"]:
        print("\n" + ui.cor("amarelo", "Empate!") + f" Nenhum dos dois conseguiu vencer. {perdido}")
    elif final == 0:
        print("\n" + ui.cor("vermelho", f"{meu['nome']} perdeu e desmaiou!") + f" {perdido}")
    else:
        print("\n" + ui.cor("vermelho", f"{meu['nome']} perdeu!") + f" O {adv['nome']} resistiu melhor. {perdido}")
    meu["hp"] = final
    return res


def batalhar(usuario, perfil):
    """Escolher quem luta (só quem não está desmaiado) -> adversário sorteado do txt -> luta ->
    captura opcional se venceu -> registro no batalhas.txt."""
    ui.tela("BATALHA")
    equipe = perfil["equipe"]
    vivos = [p for p in equipe if p["hp"] > 0]
    if not vivos:
        print("Nenhum Pokémon em condições de lutar. Visite o Centro Pokémon!")
        return
    print("Quem vai lutar?\n")
    for i, p in enumerate(vivos, 1):
        print(f"  {i}) {linha_pokemon(p)}")
    i = ui.ler_opcao("\nPokémon (nº): ", len(vivos))
    if i is None:
        print("Opção inválida.")
        return
    meu = vivos[i - 1]
    adv_info = random.choice(list(dados.POKEDEX.values()))
    ui.tela("BATALHA")
    res = executar_batalha(meu, adv_info)
    capturou = False
    if res["venceu"] and len(equipe) < dados.CFG["MAX_EQUIPE"]:
        chance = round(chance_captura(adv_info) * 100)
        pergunta = f"\nTentar capturar o {adv_info['nome']}? (chance de {chance}%) (s/n): "
        if input(pergunta).strip().lower() == "s":
            capturou = tentar_captura(adv_info)
            animacao_captura(adv_info["nome"], capturou)
            if capturou:
                equipe.append(novo_pokemon(adv_info))
                print("\n  " + linha_pokemon(equipe[-1]))
    elif res["venceu"]:
        print("\nSua equipe está cheia: não dá para capturar.")
    dados.registrar_batalha(perfil["nome"], meu["nome"], adv_info["nome"],
                            resultado_texto(res), res["hp_perdido"], capturou)


# ------------------------------------------------ CENTRO POKÉMON
def aplicar_pocao(p, nome):
    """Aplica uma poção no Pokémon. Devolve True se fez efeito e False se não fez (poção comum em
    desmaiado ou em Pokémon com vida cheia). Poção 'metade' (Revive) é o contrário: só funciona em
    desmaiado e devolve metade do HP."""
    cura = dados.POCOES[nome]
    if cura == "metade":
        if p["hp"] > 0:
            return False
        p["hp"] = max(1, p["hp_max"] // 2)
        return True
    if p["hp"] == 0 or p["hp"] == p["hp_max"]:
        return False
    p["hp"] = min(p["hp_max"], p["hp"] + cura)
    return True


def calcular_tempos(fila):
    """Tempo de cura de cada Pokémon = 3 s + 0,15 s por ponto de HP que falta. Se a soma passar do
    TEMPO_MAX (no máximo 60 s), todos os tempos encolhem na mesma proporção."""
    tempos = [3 + (p["hp_max"] - p["hp"]) * 0.15 for p in fila]
    fator = min(1, dados.CFG["TEMPO_MAX"] / sum(tempos))
    return [t * fator for t in tempos]


def usar_pocoes(fila, inventario):
    """Tela do Centro: mostra a fila e deixa o treinador usar poções do inventário antes da cura.
    A tela é redesenhada a cada poção usada. Devolve quantas poções foram usadas."""
    usadas = 0
    nomes = list(dados.POCOES)
    while True:
        ui.tela("CENTRO POKÉMON - FILA DE ATENDIMENTO")
        print(ui.cor("ciano", "Enfermeira Joy: ") + "Bem-vindo! Mais urgentes primeiro:\n")
        for i, p in enumerate(fila, 1):
            print(f"  {i}) {linha_pokemon(p)}  [{ui.cor_status(status(p))}]")
        print("\nSuas poções: " + ", ".join(f"{n} x{inventario.get(n, 0)}" for n in nomes))
        # sai se todos já estão com vida cheia ou se não sobrou nenhuma poção
        if not any(p["hp"] < p["hp_max"] for p in fila) or not any(inventario.get(n, 0) for n in nomes):
            break
        if input("\nUsar uma poção? (s/n): ").strip().lower() != "s":
            break
        i = ui.ler_opcao("Em qual Pokémon (nº)? ", len(fila))
        for j, n in enumerate(nomes, 1):
            print(f"  {j}) {n} (x{inventario.get(n, 0)})")
        j = ui.ler_opcao("Qual poção (nº)? ", len(nomes))
        if i is None or j is None:
            ui.aviso("Opção inválida.")
        elif inventario.get(nomes[j - 1], 0) == 0:
            ui.aviso("Você não tem essa poção.")
        elif aplicar_pocao(fila[i - 1], nomes[j - 1]):
            inventario[nomes[j - 1]] -= 1
            usadas += 1
            ui.aviso(f"{nomes[j - 1]} usada em {fila[i - 1]['nome']}!")
        else:
            ui.aviso("Não faz efeito nesse Pokémon.")
    return usadas


def curar(fila, cantar):
    """Animação da cura. O total nunca passa de 1 minuto (ver calcular_tempos). Se 'cantar', toca o
    som da Chansey durante a cura."""
    tempos = calcular_tempos(fila)
    ui.tela("CENTRO POKÉMON - CURANDO")
    print(f"Tempo estimado de cura: {sum(tempos):.0f} segundos.")
    # o som dura o mesmo tempo da cura (a ESCALA também o encurta no modo --rapido)
    player = som.iniciar_canto(sum(tempos) * ui.ESCALA) if cantar else None
    if cantar:
        print("Chansey está cantando... (aumente o volume!)")
    try:                                            # try/finally: o som para mesmo se der Ctrl+C
        for p, t in zip(fila, tempos):
            print(f"\nCurando {p['nome']}...")
            if player and player[0] == "bip":
                print("\a", end="")
            inicio, passos = p["hp"], 20
            # a barra sobe em 20 passos; o '\r' volta o cursor ao começo da linha para redesenhar no mesmo lugar
            for k in range(1, passos + 1):
                p["hp"] = inicio + round((p["hp_max"] - inicio) * k / passos)
                if sys.stdout.isatty() or k == passos:      # fora de um terminal, só o resultado final
                    print("\r  " + ui.barra(p["hp"], p["hp_max"]), end="", flush=True)
                ui.esperar(t / passos)
            print("  OK!")
    finally:
        som.parar_canto(player)
    return sum(tempos)


def visita_centro(usuario, perfil):
    """Fluxo completo: monta a fila (LISTA 2, mais urgentes primeiro) -> poções -> Chansey (opcional)
    -> cura -> tela final com a pokébola -> registro no histórico e na auditoria."""
    fila = algoritmos.ordenar([p for p in perfil["equipe"] if p["hp"] < p["hp_max"]],
                              lambda p: p["hp"] / p["hp_max"])
    if not fila:
        ui.tela("CENTRO POKÉMON")
        ui.joy("Seus Pokémon já estão saudáveis! Pode ir treinar.")
        return
    usadas = usar_pocoes(fila, perfil["pocoes"])          # etapa 1: poções
    fila = [p for p in fila if p["hp"] < p["hp_max"]]     # tira da fila quem já ficou com vida cheia
    segundos = 0
    if fila:
        cantar = input("\nA Chansey canta enquanto você espera? (s/n): ").strip().lower() == "s"
        segundos = curar(fila, cantar)
    ui.tela("ATENDIMENTO CONCLUÍDO")                      # etapa final
    ui.joy("Seus Pokémon estão totalmente curados! Volte sempre!\n")
    ui.desenhar_pokebola()
    dados.registrar_historico(perfil["nome"], len(perfil["equipe"]), usadas, segundos)
    seguranca.auditar("ATENDIMENTO", usuario, f"{len(perfil['equipe'])} Pokémon, {usadas} poção(ões)")
