"""Mede o quanto um jogo foge do padrão dos jogos ao acaso.

Cada critério (pares, mesma coluna, seguidas...) tem a distribuição exata do que ocorre em
todos os jogos com a mesma quantidade de dezenas. A nota de um critério é a porcentagem de
jogos ao acaso tão ou mais extremos que o analisado.
"""

import math
import random
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache
from itertools import groupby

from nucleo import MAX_POR_JOGO, POR_JOGO, TOTAL_DEZENAS

INCOMUM, RARO = 0.10, 0.01  # limites das avaliações
COLUNAS, LINHAS = 10, 6  # formato do volante
ULTIMA_DATA = 31
AMOSTRA = 5000
AMBOS, ALTO = "ambos", "alto"  # lado da distribuição que conta como extremo


def _hipergeometrica(grupo, k):
    """Quantas dezenas do jogo caem num grupo de `grupo` dezenas (pares, datas...)."""
    total = math.comb(TOTAL_DEZENAS, k)
    return {v: math.comb(grupo, v) * math.comb(TOTAL_DEZENAS - grupo, k - v) / total
            for v in range(max(0, k - TOTAL_DEZENAS + grupo), min(grupo, k) + 1)}


def _coeficiente(base, expoente, grau):
    """Coeficiente de x^grau em (soma base[i] x^i)^expoente."""
    poli = [1] + [0] * grau
    for _ in range(expoente):
        poli = [sum(base[j] * poli[i - j] for j in range(min(i, len(base) - 1) + 1)) for i in range(grau + 1)]
    return poli[grau]


def _de_acumulada(ate, valores, k):
    """Transforma contagens 'no máximo v' em probabilidades de cada v."""
    total, anterior, pmf = math.comb(TOTAL_DEZENAS, k), 0, {}
    for v in valores:
        atual = ate(v)
        if atual > anterior:
            pmf[v] = (atual - anterior) / total
        anterior = atual
    return pmf


def _maior_grupo(grupos, tamanho, k):
    """Maior quantidade de dezenas numa mesma coluna ou linha."""
    return _de_acumulada(
        lambda v: _coeficiente([math.comb(tamanho, j) for j in range(v + 1)], grupos, k),
        range(1, min(tamanho, k) + 1), k)


def _maior_sequencia(k):
    """Maior sequência de dezenas seguidas: as marcadas se repartem entre 61-k intervalos."""
    return _de_acumulada(lambda v: _coeficiente([1] * (v + 1), TOTAL_DEZENAS - k + 1, k), range(1, k + 1), k)


@lru_cache(maxsize=None)
def _somas():
    """Para cada k, quantos jogos de k dezenas têm cada soma.

    Cada polinômio é um inteiro com 64 bits por coeficiente; C(60,20) cabe com folga.
    """
    polis = [1] + [0] * MAX_POR_JOGO
    for d in range(1, TOTAL_DEZENAS + 1):
        for k in range(MAX_POR_JOGO, 0, -1):
            polis[k] += polis[k - 1] << (64 * d)
    return polis


def _soma(k):
    dados = _somas()[k]
    dados = dados.to_bytes((dados.bit_length() + 63) // 64 * 8, "little")
    total = math.comb(TOTAL_DEZENAS, k)
    contagens = (int.from_bytes(dados[i:i + 8], "little") for i in range(0, len(dados), 8))
    return {s: c / total for s, c in enumerate(contagens) if c}


def _espacamento(k):
    """1 se as dezenas têm sempre a mesma distância entre si (05 10 15 20 25 30)."""
    iguais = sum(max(0, TOTAL_DEZENAS - (k - 1) * d) for d in range(1, TOTAL_DEZENAS)) / math.comb(TOTAL_DEZENAS, k)
    return {0: 1 - iguais, 1: iguais}


def _caudas(pmf, lado):
    """Para cada valor, a chance de um jogo ao acaso ser tão ou mais extremo."""
    if lado == ALTO:
        return {v: sum(p for u, p in pmf.items() if u >= v) for v in pmf}
    centro = sum(v * p for v, p in pmf.items())

    def distancia(v):
        return round(abs(v - centro), 6)  # valores simétricos empatam apesar do arredondamento

    resultado, soma = {}, 0.0
    for _, empatados in groupby(sorted(pmf, key=distancia, reverse=True), key=distancia):
        empatados = list(empatados)
        soma += sum(pmf[v] for v in empatados)
        resultado.update(dict.fromkeys(empatados, soma))
    return resultado


CRITERIOS = {
    "pares": (lambda k: _hipergeometrica(30, k), AMBOS),
    "coluna": (lambda k: _maior_grupo(COLUNAS, LINHAS, k), ALTO),
    "linha": (lambda k: _maior_grupo(LINHAS, COLUNAS, k), ALTO),
    "seguidas": (_maior_sequencia, ALTO),
    "datas": (lambda k: _hipergeometrica(ULTIMA_DATA, k), ALTO),
    "soma": (_soma, AMBOS),
    "espacamento": (_espacamento, ALTO),
}


@lru_cache(maxsize=None)
def distribuicoes(k):
    """{critério: (probabilidade de cada valor, chance de ser tão ou mais extremo)}."""
    resultado = {}
    for nome, (calcular, lado) in CRITERIOS.items():
        pmf = calcular(k)
        resultado[nome] = (pmf, _caudas(pmf, lado))
    return resultado


def _maior(grupos):
    return max(grupos.values(), key=len)


def medir(dezenas):
    """Valor de cada critério e as dezenas que o causaram."""
    dezenas = sorted(dezenas)
    colunas, linhas, seguidas = defaultdict(list), defaultdict(list), defaultdict(list)
    for i, d in enumerate(dezenas):
        colunas[d % COLUNAS].append(d)
        linhas[(d - 1) // COLUNAS].append(d)
        seguidas[d - i].append(d)  # d - i é constante dentro de uma sequência
    pares = [d for d in dezenas if d % 2 == 0]
    datas = [d for d in dezenas if d <= ULTIMA_DATA]
    iguais = len({b - a for a, b in zip(dezenas, dezenas[1:])}) == 1
    grupos = {"pares": pares, "coluna": _maior(colunas), "linha": _maior(linhas), "seguidas": _maior(seguidas),
              "datas": datas}
    valores = {nome: len(g) for nome, g in grupos.items()}
    valores.update(soma=sum(dezenas), espacamento=int(iguais))
    return valores, grupos


def _menor_nota(valores, tabelas):
    return min(tabelas[nome][1][v] for nome, v in valores.items())


@lru_cache(maxsize=None)
def _referencia(k):
    """Notas mais extremas de jogos ao acaso (semente fixa, para o resultado não variar)."""
    rng, tabelas = random.Random(2009), distribuicoes(k)
    return sorted(_menor_nota(medir(rng.sample(range(1, TOTAL_DEZENAS + 1), k))[0], tabelas)
                  for _ in range(AMOSTRA))


def avaliar(chance):
    if chance < RARO:
        return "Muito fora do padrão"
    return "Fora do padrão" if chance < INCOMUM else "Dentro do padrão"


def analisar(dezenas):
    """Analisa um jogo.

    `chance` geral é a fração de jogos ao acaso cujo critério mais extremo é tão raro quanto
    o deste jogo. Ela desconta o fato de que, com 7 critérios, quase todo jogo é um pouco
    incomum em algum deles.
    """
    k = len(dezenas)
    if not POR_JOGO <= k <= MAX_POR_JOGO:
        raise ValueError("O jogo precisa ter de 6 a 20 dezenas.")
    tabelas = distribuicoes(k)
    valores, grupos = medir(dezenas)
    criterios = []
    for nome, valor in valores.items():
        pmf, caudas = tabelas[nome]
        criterios.append({"nome": nome, "valor": valor, "dezenas": grupos.get(nome, []),
                          "comum": max(pmf, key=pmf.get), "chance": caudas[valor],
                          "avaliacao": avaliar(caudas[valor])})
    notas = _referencia(k)
    # Folga relativa: valores iguais calculados por caminhos diferentes contam como empate.
    chance = bisect_right(notas, _menor_nota(valores, tabelas) * (1 + 1e-9)) / len(notas)
    return {"chance": chance, "avaliacao": avaliar(chance), "criterios": criterios}
