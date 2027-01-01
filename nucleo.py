"""Lógica do gerador: estatística do histórico, sorteio ponderado e arquivo de jogos."""

import csv
import json
import math
import os
import random
import re
import sys
from collections import Counter
from datetime import datetime
from fractions import Fraction
from itertools import combinations
from pathlib import Path

VERSAO = "1.5.1"
TOTAL_DEZENAS = 60
POR_JOGO = 6  # dezenas sorteadas em cada concurso
MAX_POR_JOGO = 20  # máximo que se pode marcar numa aposta
PRECO_SIMPLES = 6  # reais por combinação de 6 dezenas
COMBINACOES = math.comb(TOTAL_DEZENAS, POR_JOGO)  # 50.063.860
SUAVIZACAO = 1  # somado a cada frequência para que nenhuma dezena tenha peso zero
QUI2_CRITICO = 77.93  # qui-quadrado com 59 graus de liberdade, nível de 5%

HISTORICO, ALEATORIO = "historico", "aleatorio"  # tipos de jogo
NOMES_TIPOS = {HISTORICO: "Com estatística", ALEATORIO: "Aleatório puro"}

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
        self._referencias = {}

    def sortear(self, rng=_rng, dezenas=POR_JOGO):
        """Sorteia as dezenas de um jogo sem reposição; devolve-as na ordem em que saíram."""
        restantes = dict(self.pesos)
        ordem = []
        for _ in range(dezenas):
            dezena = rng.choices(list(restantes), weights=restantes.values())[0]
            del restantes[dezena]
            ordem.append(dezena)
        return ordem

    def contem_sorteado(self, dezenas):
        """Diz se o jogo inclui as 6 dezenas de algum sorteio do histórico."""
        return any(s.issubset(dezenas) for s in self.ja_sorteados)

    def gerar(self, quantidade, rng=_rng, dezenas=POR_JOGO):
        """Gera jogos ponderados, diferentes entre si e sem nenhuma combinação já sorteada."""
        jogos, vistos = [], set()
        while len(jogos) < quantidade:
            ordem = self.sortear(rng, dezenas)
            chave = frozenset(ordem)
            if chave not in vistos and not self.contem_sorteado(chave):
                vistos.add(chave)
                jogos.append(ordem)
        return jogos

    def gerar_aleatorio(self, quantidade, rng=_rng, dezenas=POR_JOGO):
        """Gera jogos diferentes entre si, sem usar o histórico: toda dezena tem a mesma chance."""
        jogos, vistos = [], set()
        while len(jogos) < quantidade:
            ordem = rng.sample(range(1, TOTAL_DEZENAS + 1), dezenas)
            chave = frozenset(ordem)
            if chave not in vistos:
                vistos.add(chave)
                jogos.append(ordem)
        return jogos

    def comparar(self, dezenas):
        """Compara um jogo com todos os sorteios do histórico.

        A discrepância é a porcentagem das 6 dezenas do sorteio mais parecido que não estão
        no jogo: 0% contém um jogo já sorteado, 100% não repete nada.
        """
        jogo = set(dezenas)
        comuns = {c["edicao"]: sorted(jogo & set(c["dezenas"])) for c in self.concursos}
        maior = max(map(len, comuns.values()))
        return {
            "maior": maior,
            "discrepancia": 100 * (POR_JOGO - maior) / POR_JOGO,
            "parecidos": {e: d for e, d in comuns.items() if len(d) == maior} if maior else {},
            "media_comuns": sum(map(len, comuns.values())) / len(comuns),
            "media_frequencia": sum(self.frequencia[d] for d in jogo) / len(jogo),
        }

    def referencia(self, dezenas=POR_JOGO):
        """Porcentagem de jogos ao acaso por maior coincidência (simulação de semente fixa)."""
        if dezenas not in self._referencias:
            rng, n = random.Random(2009), 20000
            contagem = Counter()
            for _ in range(n):
                jogo = set(rng.sample(range(1, TOTAL_DEZENAS + 1), dezenas))
                contagem[max(len(jogo & s) for s in self.ja_sorteados)] += 1
            self._referencias[dezenas] = {k: 100 * contagem[k] / n for k in sorted(contagem)}
        return self._referencias[dezenas]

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
        """Chance de o sorteio ponderado dar este conjunto, em qualquer ordem.

        Equivale a somar todas as ordens possíveis, inviável com 20 dezenas (20! ordens).
        Como os pesos são inteiros, a soma é igual à integral de 0 a 1 de
        R x^(R-1) * produto(1 - x^peso), com R = soma dos pesos das dezenas de fora.
        O produto é um polinômio, integrado termo a termo com frações exatas.
        """
        polinomio = Counter({0: 1})
        for d in dezenas:
            novo = Counter(polinomio)
            for grau, coef in polinomio.items():
                novo[grau + self.pesos[d]] -= coef
            polinomio = novo
        resto = self.soma_pesos - sum(self.pesos[d] for d in dezenas)
        return float(sum(Fraction(coef * resto, resto + grau) for grau, coef in polinomio.items()))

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
                    validar_dezenas(j["ordem"], MAX_POR_JOGO)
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


def combinacoes(dezenas):
    """Quantos jogos de 6 cabem numa aposta com esta quantidade de dezenas."""
    return math.comb(dezenas, POR_JOGO)


def premios(marcadas, acertos):
    """Prêmios de uma aposta: {6: senas, 5: quinas, 4: quadras}, só os que houver."""
    contagem = {n: math.comb(acertos, n) * math.comb(marcadas - acertos, POR_JOGO - n) for n in (6, 5, 4)}
    return {n: c for n, c in contagem.items() if c}


def testar_numeros(numeros, jogos):
    """Compara os números escolhidos com cada jogo, do mais parecido para o menos.

    Um jogo "bate" quando os dois lados têm pelo menos uma combinação de 6 em comum.
    """
    numeros = set(numeros)
    resultado = []
    for jogo in jogos:
        comuns = sorted(numeros & set(jogo["dezenas"]))
        resultado.append({"jogo": jogo, "comuns": comuns, "bate": len(comuns) >= POR_JOGO,
                          "igual": numeros == set(jogo["dezenas"])})
    # Empates: primeiro o jogo idêntico, depois o mais recente.
    resultado.sort(key=lambda r: (len(r["comuns"]), r["igual"], r["jogo"]["id"]), reverse=True)
    return resultado


def _posicao(jogo):
    """Posição de uma combinação de 6 dezenas entre as 50.063.860 possíveis (a partir de 0)."""
    return sum(math.comb(d - 1, i) for i, d in enumerate(sorted(jogo), 1))


def _combinacao(posicao):
    """Inverso de _posicao."""
    dezenas = []
    for i in range(POR_JOGO, 0, -1):
        c = i - 1
        while math.comb(c + 1, i) <= posicao:
            c += 1
        posicao -= math.comb(c, i)
        dezenas.append(c + 1)
    return sorted(dezenas)


class Simulacao:
    """Repete sorteios de 6 dezenas até sair uma combinação coberta por algum dos jogos.

    Cada sorteio é um número ao acaso entre as 50.063.860 combinações, todas com a mesma
    chance, o que equivale a tirar 6 bolas do globo e permite milhões de sorteios por segundo.
    """

    def __init__(self, jogos, rng=None):
        self.rng = rng or random.Random()  # semente vinda do sistema operacional
        self.sorteios = 0
        self.resultado = None  # as 6 dezenas do sorteio que acertou
        self.cobertas = 0
        self._mapa = bytearray(COMBINACOES)  # 1 = combinação coberta por algum jogo
        self._pendentes = [sorted(j["dezenas"]) for j in jogos]

    @property
    def preparando(self):
        return bool(self._pendentes)

    def preparar(self):
        """Marca no mapa as combinações de um jogo; repetidas entre jogos contam uma vez."""
        # ti[d] é a parcela da dezena d quando ela é a i-ésima do jogo (ver _posicao)
        t1, t2, t3, t4, t5, t6 = ([0] + [math.comb(d - 1, i) for d in range(1, TOTAL_DEZENAS + 1)]
                                  for i in range(1, POR_JOGO + 1))
        mapa = self._mapa
        for a, b, c, d, e, f in combinations(self._pendentes.pop(), POR_JOGO):
            mapa[t1[a] + t2[b] + t3[c] + t4[d] + t5[e] + t6[f]] = 1
        if not self._pendentes:
            self.cobertas = mapa.count(1)

    @property
    def chance(self):
        """Chance de um único sorteio acertar algum jogo."""
        return self.cobertas / COMBINACOES

    @property
    def chance_acumulada(self):
        """Chance de já ter havido um acerto depois desta quantidade de sorteios."""
        return -math.expm1(self.sorteios * math.log1p(-self.chance))

    def sortear(self, quantidade):
        """Faz até `quantidade` sorteios; devolve True se algum acertou."""
        aleatorio, mapa = self.rng.random, self._mapa
        posicoes = [int(aleatorio() * COMBINACOES) for _ in range(quantidade)]
        if not any(map(mapa.__getitem__, posicoes)):
            self.sorteios += quantidade
            return False
        indice = next(i for i, p in enumerate(posicoes) if mapa[p])
        self.sorteios += indice + 1
        self.resultado = _combinacao(posicoes[indice])
        return True


def validar_dezenas(dezenas, maximo=POR_JOGO):
    """Exige de 6 a `maximo` dezenas diferentes, entre 1 e 60."""
    if not POR_JOGO <= len(dezenas) <= maximo or len(set(dezenas)) != len(dezenas):
        raise ValueError("Informe 6 dezenas diferentes.")
    if not all(isinstance(d, int) and 1 <= d <= TOTAL_DEZENAS for d in dezenas):
        raise ValueError("As dezenas vão de 01 a 60.")


def ler_dezenas(texto):
    """Lê as 6 dezenas de um sorteio, com qualquer separador ou todas juntas (091321323359)."""
    if re.search(r"[^\W\d_]", texto):
        raise ValueError("Digite apenas números.")
    partes = re.findall(r"[0-9]+", texto)
    if len(partes) == 1 and len(partes[0]) == 2 * POR_JOGO:
        partes = re.findall("..", partes[0])
    dezenas = [int(p) for p in partes]
    if len(dezenas) != POR_JOGO:
        raise ValueError(f"São 6 dezenas, e você digitou {len(dezenas)}.")
    validar_dezenas(dezenas)
    return sorted(dezenas)


def numero(valor, casas=0):
    """Formata no padrão brasileiro: 50.063.860 / 1,23."""
    return f"{valor:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def porcentagem(fracao):
    """Porcentagem com casas suficientes para não virar zero: 12,34% / 0,000002%."""
    valor = fracao * 100
    casas = max(2, 1 - math.floor(math.log10(valor))) if valor else 2
    texto = numero(valor, casas)
    if casas > 2:
        texto = texto.rstrip("0")
    return texto + "%"


def exportar_texto(jogos):
    """Um jogo por linha: 03 10 21 32 33 59."""
    return "\n".join(" ".join(f"{d:02d}" for d in sorted(j["dezenas"])) for j in jogos)


def exportar(caminho, jogos):
    """Grava os jogos em .csv (abre no Excel em português) ou, em outra extensão, em texto."""
    caminho = Path(caminho)
    if caminho.suffix.lower() != ".csv":
        caminho.write_text(exportar_texto(jogos) + "\n", encoding="utf-8")
        return
    colunas = max(len(j["dezenas"]) for j in jogos)
    with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.writer(f, delimiter=";")
        escritor.writerow(["Jogo", "Tipo", "Gerado em"] + [f"Dezena {i}" for i in range(1, colunas + 1)])
        for j in jogos:
            data = datetime.fromisoformat(j["gerado_em"]).strftime("%d/%m/%Y %H:%M") if "gerado_em" in j else ""
            escritor.writerow([j.get("id", ""), NOMES_TIPOS.get(j.get("tipo"), "Meus números"), data,
                               *sorted(j["dezenas"])])


def reais(valor):
    return f"R$ {numero(valor, 2)}"


def _explicar_ponderado(h, jogo):
    k = len(jogo["dezenas"])
    t = [("tabela", "ordem  dezena  já saiu  peso   conta      chance")]
    for i, (d, f, p, soma, prob) in enumerate(h.passos(jogo["ordem"]), 1):
        conta = f"{p} ÷ {soma}"
        t.append(("tabela", f" {i:>2}ª     {d:02d}      {f}x      {p}    {conta:<9}  {numero(prob * 100, 2)}%"))
    prob = h.prob_no_gerador(jogo["dezenas"])
    t.append(("texto", f"Essas {k} dezenas poderiam ter saído em {k}! = {numero(math.factorial(k))} ordens "
              f"diferentes. Somando a chance de todas elas, o sorteio com pesos tinha 1 chance em "
              f"{numero(1 / prob)} de montar este jogo, {numero(prob * math.comb(TOTAL_DEZENAS, k), 2)} vezes a "
              "chance dele numa escolha sem pesos."))
    if h.contem_sorteado(jogo["dezenas"]):
        t.append(("texto", "Este jogo contém uma combinação já sorteada, então hoje o gerador o descartaria."))
    else:
        t.append(("texto", f"Se o jogo contiver uma das {len(h.ja_sorteados)} combinações já sorteadas, o programa "
                  "descarta e gera outro."))
    return t


def _explicar_aleatorio(jogo):
    k = len(jogo["dezenas"])
    t = [("texto", "Este jogo é da aba Aleatório puro: os pesos da seção 2 não foram usados. Em cada passo, "
          "todas as dezenas restantes tinham a mesma chance."),
         ("tabela", "ordem  dezena   conta     chance")]
    for i, d in enumerate(jogo["ordem"]):
        resta = TOTAL_DEZENAS - i
        t.append(("tabela", f" {i + 1:>2}ª     {d:02d}     1 ÷ {resta}    {numero(100 / resta, 2)}%"))
    t.append(("texto", f"Contando as {k}! = {numero(math.factorial(k))} ordens possíveis, a chance de o programa "
              f"montar este jogo era 1 em {numero(math.comb(TOTAL_DEZENAS, k))}, igual à de qualquer outro jogo "
              f"de {k} dezenas."))
    return t


def _explicar_discrepancia(h, jogo):
    k = len(jogo["dezenas"])
    c = h.comparar(jogo["dezenas"])
    t = [("formula", "discrepância = (6 - dezenas em comum com o sorteio mais parecido) ÷ 6"),
         ("formula", f"discrepância = (6 - {c['maior']}) ÷ 6 = {numero(c['discrepancia'])}%")]
    if c["parecidos"]:
        t.append(("texto", f"Sorteios mais parecidos, com {c['maior']} em comum: " + "; ".join(
            f"{e} ({' '.join(f'{d:02d}' for d in ds)})" for e, ds in c["parecidos"].items()) + "."))
    t.append(("texto", f"Em média, o jogo tem {numero(c['media_comuns'], 2)} dezena(s) em comum com cada sorteio. "
              f"Para um jogo ao acaso, o esperado é {k} × 6 ÷ 60 = {numero(k * POR_JOGO / TOTAL_DEZENAS, 2)}."))
    t.append(("texto", "Para saber se isso é muito ou pouco, o programa simulou 20.000 jogos ao acaso "
              f"de {k} dezenas:"))
    for comuns, pct in h.referencia(k).items():
        marca = "  <- este jogo" if comuns == c["maior"] else ""
        t.append(("tabela", f"{comuns} em comum   discrepância {numero(100 * (6 - comuns) / 6):>3}%   "
                  f"{numero(pct, 1):>4}% dos jogos{marca}"))
    if k > POR_JOGO:
        t.append(("texto", "Quanto mais dezenas o jogo tem, mais coincidências aparecem e menor fica a discrepância."))
    t.append(("texto", "Discrepância alta ou baixa não muda a chance de o jogo ser sorteado."))
    return t


def explicar(historico, jogo=None):
    """Conteúdo da aba Matemática: lista de (estilo, texto)."""
    h = historico
    k = len(jogo["dezenas"]) if jogo else POR_JOGO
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
        p_pares = math.comb(30, pares) * math.comb(30, k - pares) / math.comb(TOTAL_DEZENAS, k)
        t.append(("texto", f"Perfil: {pares} pares e {k - pares} ímpares (essa divisão ocorre em "
                  f"{numero(p_pares * 100, 1)}% dos jogos possíveis de {k} dezenas); soma {sum(d)} (a média teórica é "
                  f"{numero(k * 30.5, 1)})."))

    t.append(("titulo", "4. Quão diferente ele é dos jogos já sorteados"))
    if jogo is None:
        t.append(("texto", "Selecione um jogo para ver a comparação."))
    else:
        t += _explicar_discrepancia(h, jogo)

    t.append(("titulo", "5. Isso aumenta a chance de ganhar?"))
    t.append(("destaque", "Não. No sorteio real, todo jogo com a mesma quantidade de dezenas tem a mesma chance."))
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

    t.append(("titulo", f"6. Chances reais de um jogo de {k} dezenas"))
    for nome, acertos in (("Sena", 6), ("Quina", 5), ("Quadra", 4)):
        casos = math.comb(k, acertos) * math.comb(TOTAL_DEZENAS - k, POR_JOGO - acertos)
        t.append(("tabela", f"{nome:<7} ({acertos} acertos)   1 em {numero(COMBINACOES / casos)}"))
    if k > POR_JOGO:
        n = combinacoes(k)
        t.append(("formula", f"C({k},6) = {numero(n)} combinações"))
        t.append(("texto", f"Marcar {k} dezenas equivale a fazer {numero(n)} jogos de 6. A chance da sena fica "
                  f"{numero(n)} vezes maior, e o preço também: {reais(n * PRECO_SIMPLES)}. Por real gasto, a chance "
                  "da sena não muda."))
    t.append(("texto", "A única forma de aumentar a chance é jogar mais combinações: com N combinações "
              f"diferentes, a chance da sena é N em {numero(COMBINACOES)}."))
    return t
