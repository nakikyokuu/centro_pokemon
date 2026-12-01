# -*- coding: utf-8 -*-
"""
[REQ 4] BUSCA E ORDENAÇÃO, implementadas à mão (sem usar sorted/list.sort/bisect).
"""


def ordenar(lista, chave, reverso=False):
    """ORDENAÇÃO: Insertion Sort. Pega cada elemento e o encaixa na posição certa entre os anteriores.
    'chave' é a função que diz por qual valor comparar e 'reverso' inverte para ordem decrescente.
    Não altera a lista original (devolve uma nova)."""
    v = lista[:]                      # copia para não alterar a original
    for i in range(1, len(v)):
        x, j = v[i], i - 1
        # empurra para a direita os elementos maiores que x (ou menores, se for decrescente)
        while j >= 0 and ((chave(v[j]) < chave(x)) if reverso else (chave(v[j]) > chave(x))):
            v[j + 1] = v[j]
            j -= 1
        v[j + 1] = x                  # encaixa x na posição certa
    return v


def busca_binaria(ordenada, alvo):
    """BUSCA BINÁRIA: exige lista ORDENADA. A cada passo olha o elemento do meio e descarta
    metade da lista. Devolve a posição do alvo ou -1 se não achar."""
    ini, fim = 0, len(ordenada) - 1
    while ini <= fim:
        meio = (ini + fim) // 2
        if ordenada[meio] == alvo:
            return meio
        if ordenada[meio] < alvo:
            ini = meio + 1
        else:
            fim = meio - 1
    return -1
