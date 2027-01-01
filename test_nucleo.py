import random
import tempfile
import unittest
from collections import Counter
from itertools import combinations, permutations
from pathlib import Path

from nucleo import (ALEATORIO, COMBINACOES, HISTORICO, Historico, JogosSalvos, Simulacao, _combinacao, _posicao,
                    combinacoes, explicar, exportar, exportar_texto, ler_dezenas, porcentagem, premios,
                    testar_numeros)


class Testes(unittest.TestCase):
    def setUp(self):
        self.h = Historico()

    def test_historico(self):
        self.assertEqual(sum(self.h.frequencia.values()), 6 * len(self.h.concursos))
        self.assertEqual(len(self.h.pesos), 60)
        self.assertGreater(min(self.h.pesos.values()), 0)

    def test_jogos_validos_e_distintos(self):
        jogos = self.h.gerar(500)
        self.assertEqual(len({frozenset(j) for j in jogos}), 500)
        for j in jogos:
            self.assertEqual(len(set(j)), 6)
            self.assertTrue(all(1 <= d <= 60 for d in j))

    def test_primeira_dezena_segue_os_pesos(self):
        rng, n = random.Random(1), 20000
        mais = self.h.frequencia.most_common(1)[0][0]
        obtido = sum(self.h.sortear(rng)[0] == mais for _ in range(n)) / n
        self.assertAlmostEqual(obtido, self.h.pesos[mais] / self.h.soma_pesos, delta=0.005)

    def test_probabilidade_do_conjunto(self):
        # Com pesos iguais, precisa coincidir com 1 / C(60,6).
        self.h.pesos = dict.fromkeys(range(1, 61), 1)
        self.h.soma_pesos = 60
        self.assertAlmostEqual(self.h.prob_no_gerador([1, 2, 3, 4, 5, 6]) * COMBINACOES, 1)
        # Numa urna de 8 dezenas, as chances de todos os conjuntos somam 1.
        self.h.pesos = {d: d for d in range(1, 9)}
        self.h.soma_pesos = 36
        self.assertAlmostEqual(sum(map(self.h.prob_no_gerador, combinations(range(1, 9), 6))), 1)

    def test_probabilidade_igual_a_soma_das_ordens(self):
        jogo = [10, 33, 5, 7, 42, 60, 17]
        soma_ordens = 0
        for ordem in permutations(self.h.pesos[d] for d in jogo):
            resta, p = self.h.soma_pesos, 1
            for peso in ordem:
                p *= peso / resta
                resta -= peso
            soma_ordens += p
        self.assertAlmostEqual(self.h.prob_no_gerador(jogo) / soma_ordens, 1)

    def test_jogos_com_mais_dezenas(self):
        for k in range(6, 21):
            for jogos in (self.h.gerar(20, dezenas=k), self.h.gerar_aleatorio(20, dezenas=k)):
                self.assertTrue(all(len(j) == len(set(j)) == k for j in jogos))
        for jogo in self.h.gerar(2000, dezenas=20):
            self.assertLess(self.h.comparar(jogo)["maior"], 6)

    def test_premios_conferem_com_contagem_direta(self):
        sorteio = set(range(1, 7))
        for marcadas in (6, 7, 10):
            for acertos in range(7):
                aposta = list(range(1, acertos + 1)) + list(range(20, 20 + marcadas - acertos))
                contagem = Counter(len(sorteio & set(c)) for c in combinations(aposta, 6))
                esperado = {n: contagem[n] for n in (6, 5, 4) if contagem[n]}
                self.assertEqual(premios(marcadas, acertos), esperado)
        self.assertEqual((combinacoes(7), combinacoes(20)), (7, 38760))

    def test_posicao_e_unica_e_reversivel(self):
        self.assertEqual(_posicao([1, 2, 3, 4, 5, 6]), 0)
        self.assertEqual(_posicao(range(55, 61)), COMBINACOES - 1)
        # As combinações de 12 dezenas ocupam exatamente as primeiras C(12,6) posições.
        self.assertEqual({_posicao(c) for c in combinations(range(1, 13), 6)}, set(range(924)))
        for jogo in self.h.gerar_aleatorio(500):
            self.assertEqual(_combinacao(_posicao(jogo)), sorted(jogo))

    def simular(self, jogos, semente):
        s = Simulacao(jogos, random.Random(semente))
        while s.preparando:
            s.preparar()
        return s

    def test_simulacao_para_num_jogo_da_lista(self):
        jogos = [{"dezenas": list(range(1, 21))}, {"dezenas": list(range(15, 35))}]
        s = self.simular(jogos, 1)
        # As 6 dezenas em comum (15 a 20) formam uma combinação, contada uma vez só.
        self.assertEqual(s.cobertas, 2 * 38760 - 1)
        while not s.sortear(1000):
            pass
        self.assertTrue(any(set(s.resultado) <= set(j["dezenas"]) for j in jogos))
        self.assertGreater(s.sorteios, 0)

    def test_simulacao_segue_a_chance_teorica(self):
        s = self.simular([{"dezenas": list(range(1, 21))}], 7)  # 1 em 1.292
        total, acertos = 0, 3000
        for _ in range(acertos):
            s.sorteios = 0
            while not s.sortear(500):
                pass
            total += s.sorteios
        self.assertAlmostEqual(total / acertos * s.chance, 1, delta=0.08)  # desvio padrão ~0,018
        s.sorteios = 1292
        self.assertAlmostEqual(s.chance_acumulada, 0.632, places=3)

    def test_porcentagem(self):
        self.assertEqual([porcentagem(x) for x in (1 / COMBINACOES, 5 / COMBINACOES, 0.5, 1 / 1292)],
                         ["0,000002%", "0,00001%", "50,00%", "0,077%"])

    def test_exportar(self):
        jogos = [{"id": 7, "tipo": ALEATORIO, "gerado_em": "2026-12-30T10:05:00", "dezenas": [1, 2, 3, 4, 5, 60, 9]},
                 {"dezenas": [33, 21, 10, 3, 32, 59]}]
        self.assertEqual(exportar_texto(jogos), "01 02 03 04 05 09 60\n03 10 21 32 33 59")
        with tempfile.TemporaryDirectory() as p:
            exportar(Path(p) / "a.txt", jogos)
            self.assertEqual((Path(p) / "a.txt").read_text(encoding="utf-8"), exportar_texto(jogos) + "\n")
            exportar(Path(p) / "a.csv", jogos)
            linhas = (Path(p) / "a.csv").read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(linhas[0].count(";"), 9)
        self.assertEqual(linhas[1], "7;Aleatório puro;30/12/2026 10:05;1;2;3;4;5;9;60")
        self.assertEqual(linhas[2], ";Meus números;;3;10;21;32;33;59")

    def test_testar_numeros(self):
        jogos = [{"id": i, "dezenas": d} for i, d in enumerate(
            ([1, 2, 3, 4, 5, 6, 7], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 60], [50, 51, 52, 53, 54, 55]), 1)]
        r = testar_numeros([6, 5, 4, 3, 2, 1], jogos)
        self.assertEqual([x["jogo"]["id"] for x in r], [2, 1, 3, 4])
        self.assertEqual([(x["bate"], x["igual"]) for x in r],
                         [(True, True), (True, False), (False, False), (False, False)])
        self.assertEqual(r[2]["comuns"], [1, 2, 3, 4, 5])

    def test_gerador_descarta_jogos_ja_sorteados(self):
        # Urna de 7 dezenas: só há 7 jogos possíveis; com 6 já sorteados, sobra um.
        self.h.pesos = dict.fromkeys(range(1, 8), 1)
        todos = [frozenset(c) for c in combinations(range(1, 8), 6)]
        self.h.ja_sorteados = set(todos[:6])
        for _ in range(50):
            self.assertEqual(frozenset(self.h.gerar(1)[0]), todos[6])

    def test_aleatorio_puro_e_uniforme(self):
        jogos = self.h.gerar_aleatorio(20000, random.Random(3))
        self.assertTrue(all(len(set(j)) == 6 for j in jogos))
        contagem = Counter(d for j in jogos for d in j)
        self.assertEqual(set(contagem), set(range(1, 61)))
        for vezes in contagem.values():  # esperado 2000, desvio padrão ~42
            self.assertAlmostEqual(vezes, 2000, delta=210)

    def test_comparar(self):
        c = self.h.comparar([9, 13, 21, 32, 33, 59])  # sorteio da edição 2025
        self.assertEqual((c["discrepancia"], list(c["parecidos"])), (0, [2025]))
        c = self.h.comparar([7, 8, 26, 28, 39, 44])  # dezenas que nunca saíram
        self.assertEqual((c["discrepancia"], c["parecidos"], c["media_comuns"]), (100, {}, 0))
        self.assertAlmostEqual(sum(self.h.referencia().values()), 100)

    def test_arquivo_da_versao_1_0(self):
        with tempfile.TemporaryDirectory() as p:
            arq = Path(p) / "jogos.json"
            arq.write_text('{"jogos":[{"id":1,"gerado_em":"2026-12-23T15:00:00",'
                           '"dezenas":[1,2,3,4,5,6],"ordem":[6,5,4,3,2,1]}]}', encoding="utf-8")
            self.assertEqual(JogosSalvos(arq).jogos[0]["tipo"], "historico")

    def test_salvar_reabrir_excluir(self):
        with tempfile.TemporaryDirectory() as p:
            arq = Path(p) / "sub" / "jogos.json"
            JogosSalvos(arq).adicionar(self.h.gerar(2) + self.h.gerar(1, dezenas=20))
            s = JogosSalvos(arq)
            self.assertEqual([j["id"] for j in s.jogos], [1, 2, 3])
            s.excluir([2])
            self.assertEqual([j["id"] for j in JogosSalvos(arq).jogos], [1, 3])

    def test_arquivo_corrompido_e_preservado(self):
        with tempfile.TemporaryDirectory() as p:
            arq = Path(p) / "jogos.json"
            arq.write_text("{quebrado", encoding="utf-8")
            self.assertEqual(JogosSalvos(arq).jogos, [])
            self.assertEqual(len(list(Path(p).glob("*.corrompido"))), 1)

    def test_ler_dezenas(self):
        self.assertEqual(ler_dezenas("59, 09-13 21;32 33"), [9, 13, 21, 32, 33, 59])
        for texto in ("091321323359", "09.13.21.32.33.59", "09/13/21/32/33/59", "09 | 13\t21\n32 33 59", "9 13 21 32 33 59"):
            self.assertEqual(ler_dezenas(texto), [9, 13, 21, 32, 33, 59], texto)
        for ruim in ("", "0913213233", "000102030405", "991321323359", "1 2 3 4 5", "1 1 2 3 4 5", "0 1 2 3 4 5", "1 2 3 4 5 61", "1 2 3 4 5 6 7", "a b c d e f"):
            with self.assertRaises(ValueError):
                ler_dezenas(ruim)

    def test_explicacao(self):
        self.assertIn("50.063.860", " ".join(t for _, t in explicar(self.h)))
        puro = {"id": 1, "tipo": ALEATORIO, "ordem": [6, 5, 4, 3, 2, 1], "dezenas": [1, 2, 3, 4, 5, 6]}
        self.assertIn("1 ÷ 55", " ".join(t for _, t in explicar(self.h, puro)))
        for tipo in (HISTORICO, ALEATORIO):
            jogo = {"id": 1, "tipo": tipo, "ordem": list(range(7, 0, -1)), "dezenas": list(range(1, 8))}
            texto = " ".join(t for _, t in explicar(self.h, jogo))
            for trecho in ("1 em 7.151.980", "1 em 44.981", "1 em 1.038", "R$ 42,00"):  # tabela da Caixa
                self.assertIn(trecho, texto)


if __name__ == "__main__":
    unittest.main()
