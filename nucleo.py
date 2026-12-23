"""Lógica do gerador: estatística do histórico, sorteio ponderado e arquivo de jogos."""

import json
import math
import os
import random
import sys
from collections import Counter
from datetime import datetime
from functools import cached_property
from itertools import permutations
from pathlib import Path

TOTAL_DEZENAS = 60
POR_JOGO = 6
COMBINACOES = math.comb(TOTAL_DEZENAS, POR_JOGO)  # 50.063.860
SUAVIZACAO = 1  # somado a cada frequência para que nenhuma dezena tenha peso zero
QUI2_CRITICO = 77.93  # qui-quadrado com 59 graus de liberdade, nível de 5%

HISTORICO, ALEATORIO = "historico", "aleatorio"  # tipos de jogo

_rng = random.SystemRandom()


def caminho_historico():
    # No executável, o PyInstaller extrai os dados para sys._MEIPASS.
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "mega_da_virada.json"


def caminho_jogos():
    return Path.home() / "MegaDaVirada" / "jogos_salvos.json"


class Historico:
    def __init__(self, caminho=None):
        with open(caminho or caminho_historico(), encoding="utf-8") as f:
            self.concursos = json.load(f)["concursos"]
        self.frequencia = Counter({d: 0 for d in range(1, TOTAL_DEZENAS + 1)})
        for concurso in self.concursos:
            self.frequencia.update(concurso["dezenas"])
        self.pesos = {d: f + SUAVIZACAO for d, f in self.frequencia.items()}
        self.soma_pesos = sum(self.pesos.values())
        self.ja_sorteados = {frozenset(c["dezenas"]) for c in self.concursos}

    def sortear(self, rng=_rng):
        """Sorteia 6 dezenas sem reposição; devolve-as na ordem em que saíram."""
        restantes = dict(self.pesos)
        ordem = []
        for _ in range(POR_JOGO):
            dezena = rng.choices(list(restantes), weights=restantes.values())[0]
            del restantes[dezena]
            ordem.append(dezena)
        return ordem

    def gerar(self, quantidade, rng=_rng):
        """Gera jogos ponderados, diferentes entre si e de todos os já sorteados."""
        jogos, vistos = [], set(self.ja_sorteados)
        while len(jogos) < quantidade:
            ordem = self.sortear(rng)
            chave = frozenset(ordem)
            if chave not in vistos:
                vistos.add(chave)
                jogos.append(ordem)
        return jogos

    def gerar_aleatorio(self, quantidade, rng=_rng):
        """Gera jogos diferentes entre si, sem usar o histórico: toda dezena tem a mesma chance."""
        jogos, vistos = [], set()
        while len(jogos) < quantidade:
            ordem = rng.sample(range(1, TOTAL_DEZENAS + 1), POR_JOGO)
            chave = frozenset(ordem)
            if chave not in vistos:
                vistos.add(chave)
                jogos.append(ordem)
        return jogos

    def comparar(self, dezenas):
        """Compara um jogo com todos os sorteios do histórico.

        A discrepância é a porcentagem das dezenas do jogo que não aparecem no sorteio
        mais parecido: 0% é igual a um jogo já sorteado, 100% não repete nada.
        """
        jogo = set(dezenas)
        comuns = {c["edicao"]: sorted(jogo & set(c["dezenas"])) for c in self.concursos}
        maior = max(map(len, comuns.values()))
        return {
            "maior": maior,
            "discrepancia": 100 * (POR_JOGO - maior) / POR_JOGO,
            "parecidos": {e: d for e, d in comuns.items() if len(d) == maior} if maior else {},
            "media_comuns": sum(map(len, comuns.values())) / len(comuns),
            "media_frequencia": sum(self.frequencia[d] for d in jogo) / POR_JOGO,
        }

    @cached_property
    def referencia(self):
        """Porcentagem de jogos ao acaso por maior coincidência (simulação de semente fixa)."""
        rng, n = random.Random(2009), 20000
        contagem = Counter()
        for _ in range(n):
            jogo = set(rng.sample(range(1, TOTAL_DEZENAS + 1), POR_JOGO))
            contagem[max(len(jogo & s) for s in self.ja_sorteados)] += 1
        return {k: 100 * contagem[k] / n for k in sorted(contagem)}

    def passos(self, ordem):
        """Para cada dezena: (dezena, frequência, peso, soma dos pesos restantes, prob.)."""
        soma = self.soma_pesos
        linhas = []
        for d in ordem:
            peso = self.pesos[d]
            linhas.append((d, self.frequencia[d], peso, soma, peso / soma))
            soma -= peso
        return linhas

    def prob_no_gerador(self, dezenas):
        """Chance de o gerador produzir este conjunto, somando as 720 ordens possíveis."""
        total = 0.0
        for ordem in permutations(self.pesos[d] for d in dezenas):
            soma, p = self.soma_pesos, 1.0
            for peso in ordem:
                p *= peso / soma
                soma -= peso
            total += p
        return total

    @cached_property
    def prob_repetido(self):
        """Chance de o sorteio ponderado cair num jogo já sorteado."""
        return sum(map(self.prob_no_gerador, self.ja_sorteados))

    def qui_quadrado(self):
        """Compara as frequências com um sorteio uniforme.

        O fator (N-1)/(N-n) corrige o fato de as 6 bolas saírem sem reposição.
        """
        esperado = len(self.concursos) * POR_JOGO / TOTAL_DEZENAS
        soma = sum((f - esperado) ** 2 / esperado for f in self.frequencia.values())
        return soma * (TOTAL_DEZENAS - 1) / (TOTAL_DEZENAS - POR_JOGO)


class JogosSalvos:
    def __init__(self, caminho=None):
        self.caminho = Path(caminho or caminho_jogos())
        self.jogos = []
        if self.caminho.exists():
            try:
                jogos = json.loads(self.caminho.read_text(encoding="utf-8"))["jogos"]
                for j in jogos:
                    validar_dezenas(j["ordem"])
                    j["id"], j["gerado_em"], j["dezenas"]
                    j.setdefault("tipo", HISTORICO)  # arquivos da versão 1.0
                self.jogos = jogos
            except (ValueError, KeyError, TypeError):
                # Arquivo ilegível: guarda uma cópia em vez de sobrescrever.
                carimbo = datetime.now().strftime("%Y%m%d%H%M%S")
                self.caminho.replace(self.caminho.with_suffix(f".{carimbo}.corrompido"))

    def _gravar(self, jogos):
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.caminho.with_suffix(".tmp")
        temporario.write_text(
            json.dumps({"jogos": jogos}, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        os.replace(temporario, self.caminho)
        self.jogos = jogos

    def adicionar(self, ordens, tipo=HISTORICO):
        agora = datetime.now().isoformat(timespec="seconds")
        proximo = max((j["id"] for j in self.jogos), default=0) + 1
        novos = [
            {"id": proximo + i, "gerado_em": agora, "tipo": tipo, "dezenas": sorted(o), "ordem": o}
            for i, o in enumerate(ordens)
        ]
        self._gravar(self.jogos + novos)
        return novos

    def excluir(self, ids):
        ids = set(ids)
        self._gravar([j for j in self.jogos if j["id"] not in ids])


def validar_dezenas(dezenas):
    if len(dezenas) != POR_JOGO or len(set(dezenas)) != POR_JOGO:
        raise ValueError("Informe 6 dezenas diferentes.")
    if not all(isinstance(d, int) and 1 <= d <= TOTAL_DEZENAS for d in dezenas):
        raise ValueError("As dezenas vão de 01 a 60.")


def ler_dezenas(texto):
    """Converte '03 10 21-32, 33 59' em lista ordenada; ValueError se for inválido."""
    for separador in ",;-":
        texto = texto.replace(separador, " ")
    try:
        dezenas = [int(p) for p in texto.split()]
    except ValueError:
        raise ValueError("Digite apenas números.") from None
    validar_dezenas(dezenas)
    return sorted(dezenas)


def numero(valor, casas=0):
    """Formata no padrão brasileiro: 50.063.860 / 1,23."""
    return f"{valor:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def _explicar_ponderado(h, jogo):
    t = [("tabela", "ordem  dezena  já saiu  peso   conta      chance")]
    for i, (d, f, p, soma, prob) in enumerate(h.passos(jogo["ordem"]), 1):
        conta = f"{p} ÷ {soma}"
        t.append(("tabela", f"  {i}ª     {d:02d}      {f}x      {p}    {conta:<9}  {numero(prob * 100, 2)}%"))
    if frozenset(jogo["dezenas"]) in h.ja_sorteados:
        t.append(("texto", "Este jogo é igual a um já sorteado, então hoje o gerador o descartaria."))
        return t
    # O gerador refaz os jogos já sorteados; a chance deles se divide entre os demais.
    p_gerador = h.prob_no_gerador(jogo["dezenas"]) / (1 - h.prob_repetido)
    t.append(("texto", "Essas 6 dezenas poderiam ter saído em 6! = 720 ordens diferentes. Somando a chance "
              f"de todas elas, o gerador tinha 1 chance em {numero(1 / p_gerador)} de montar este jogo, "
              f"{numero(p_gerador * COMBINACOES, 2)} vezes a chance dele numa escolha sem pesos."))
    t.append(("texto", f"Se o resultado for igual a um dos {len(h.ja_sorteados)} jogos já sorteados, o programa "
              "descarta e gera outro."))
    return t


def _explicar_aleatorio(jogo):
    t = [("texto", "Este jogo é da aba Aleatório puro: os pesos da seção 2 não foram usados. Em cada passo, "
          "todas as dezenas restantes tinham a mesma chance."),
         ("tabela", "ordem  dezena   conta     chance")]
    for i, d in enumerate(jogo["ordem"]):
        resta = TOTAL_DEZENAS - i
        t.append(("tabela", f"  {i + 1}ª     {d:02d}     1 ÷ {resta}    {numero(100 / resta, 2)}%"))
    t.append(("texto", f"Contando as 6! = 720 ordens possíveis, a chance de sair este jogo era 1 em "
              f"{numero(COMBINACOES)}, igual à do sorteio real."))
    return t


def _explicar_discrepancia(h, jogo):
    c = h.comparar(jogo["dezenas"])
    t = [("formula", "discrepância = (6 - dezenas em comum com o sorteio mais parecido) ÷ 6"),
         ("formula", f"discrepância = (6 - {c['maior']}) ÷ 6 = {numero(c['discrepancia'])}%")]
    if c["parecidos"]:
        t.append(("texto", f"Sorteios mais parecidos, com {c['maior']} em comum: " + "; ".join(
            f"{e} ({' '.join(f'{d:02d}' for d in ds)})" for e, ds in c["parecidos"].items()) + "."))
    t.append(("texto", f"Em média, o jogo tem {numero(c['media_comuns'], 2)} dezena em comum com cada sorteio. "
              "Para um jogo ao acaso, o esperado é 6 × 6 ÷ 60 = 0,60."))
    t.append(("texto", "Para saber se isso é muito ou pouco, o programa simulou 20.000 jogos ao acaso:"))
    for k, pct in h.referencia.items():
        marca = "  <- este jogo" if k == c["maior"] else ""
        t.append(("tabela", f"{k} em comum   discrepância {numero(100 * (6 - k) / 6):>3}%   "
                  f"{numero(pct, 1):>4}% dos jogos{marca}"))
    t.append(("texto", "Discrepância alta ou baixa não muda a chance de o jogo ser sorteado."))
    return t


def explicar(historico, jogo=None):
    """Conteúdo da aba Matemática: lista de (estilo, texto)."""
    h = historico
    n = len(h.concursos)
    total = n * POR_JOGO
    media = total / TOTAL_DEZENAS
    mais = h.frequencia.most_common(6)
    nunca = [d for d, f in h.frequencia.items() if f == 0]
    anos = [c["edicao"] for c in h.concursos]
    t = []

    t.append(("titulo", "1. O histórico"))
    t.append(("texto", f"São {n} edições da Mega da Virada ({min(anos)} a {max(anos)}), com 6 dezenas "
              f"cada: {total} dezenas sorteadas. Se todas saíssem igualmente, cada uma teria "
              f"aparecido {total} ÷ 60 = {numero(media, 2)} vezes."))
    t.append(("texto", "Mais sorteadas: " + ", ".join(f"{d:02d} ({f}x)" for d, f in mais) + "."))
    if nunca:
        t.append(("texto", "Nunca saíram: " + ", ".join(f"{d:02d}" for d in nunca) + "."))

    t.append(("titulo", "2. Da frequência ao peso"))
    t.append(("texto", "Cada dezena recebe um peso: o número de vezes que já saiu, mais 1. "
              "O +1 (suavização de Laplace) mantém no jogo as dezenas que nunca saíram."))
    t.append(("formula", "peso(d) = frequência(d) + 1"))
    t.append(("formula", f"soma dos pesos = {total} + 60 = {h.soma_pesos}"))
    t.append(("texto", "A chance de uma dezena ser a primeira escolhida é o peso dela dividido pela soma. "
              "Depois de escolhida, ela sai da urna e o peso dela é descontado da soma."))

    t.append(("titulo", "3. O jogo selecionado, passo a passo"))
    if jogo is None:
        t.append(("texto", "Gere um jogo, ou selecione um na aba Jogos salvos, para ver a conta dele aqui."))
    else:
        t.append(("destaque", f"Jogo nº {jogo['id']}:  " + "  ".join(f"{d:02d}" for d in jogo["dezenas"])))
        t += _explicar_aleatorio(jogo) if jogo["tipo"] == ALEATORIO else _explicar_ponderado(h, jogo)

        d = jogo["dezenas"]
        pares = sum(x % 2 == 0 for x in d)
        p_pares = math.comb(30, pares) * math.comb(30, 6 - pares) / COMBINACOES
        t.append(("texto", f"Perfil: {pares} pares e {6 - pares} ímpares (essa divisão ocorre em "
                  f"{numero(p_pares * 100, 1)}% de todas as combinações); soma {sum(d)} (a média teórica é 183)."))

    t.append(("titulo", "4. Quão diferente ele é dos jogos já sorteados"))
    if jogo is None:
        t.append(("texto", "Selecione um jogo para ver a comparação."))
    else:
        t += _explicar_discrepancia(h, jogo)

    t.append(("titulo", "5. Isso aumenta a chance de ganhar?"))
    t.append(("destaque", "Não. No sorteio real, este e qualquer outro jogo têm a mesma chance."))
    t.append(("formula", f"C(60,6) = 60! ÷ (6! × 54!) = {numero(COMBINACOES)}"))
    t.append(("texto", "Os pesos mudam o que o programa escolhe, não o que o globo sorteia. As bolas não têm "
              "memória: cada edição é independente das anteriores."))
    qui2 = h.qui_quadrado()
    if qui2 <= QUI2_CRITICO:
        conclusao = ("Como ficou abaixo do limite, as diferenças de frequência são compatíveis com puro acaso: "
                     "não há sinal de dezenas favorecidas.")
    else:
        conclusao = ("Ficou acima do limite, o que ocorre por acaso em cerca de 5% dos históricos; "
                     "sozinho, não prova que existam dezenas favorecidas.")
    t.append(("texto", "Dá para testar isso no próprio histórico. O teste qui-quadrado mede o quanto as "
              f"frequências se afastam da média de {numero(media, 2)}:"))
    t.append(("formula", f"χ² = {numero(qui2, 2)}    limite (5%, 59 graus de liberdade) = {numero(QUI2_CRITICO, 2)}"))
    t.append(("texto", conclusao))

    t.append(("titulo", "6. Chances reais de um jogo de 6 dezenas"))
    for nome, k in (("Sena", 6), ("Quina", 5), ("Quadra", 4)):
        casos = math.comb(6, k) * math.comb(54, 6 - k)
        t.append(("tabela", f"{nome:<7} ({k} acertos)   1 em {numero(COMBINACOES / casos)}"))
    t.append(("texto", "A única forma de aumentar a chance é jogar mais combinações: com N jogos diferentes, "
              f"a chance da sena é N em {numero(COMBINACOES)}."))
    return t
