import math
import random
import time
import unittest
from collections import Counter

import analise
from analise import analisar, distribuicoes, medir


class TestesAnalise(unittest.TestCase):
    def test_distribuicoes_somam_1(self):
        for k in range(6, 21):
            for nome, (pmf, _) in distribuicoes(k).items():
                self.assertAlmostEqual(sum(pmf.values()), 1, msg=(k, nome))

    def test_distribuicoes_batem_com_simulacao(self):
        for k in (6, 13):
            rng, n = random.Random(5), 20000
            contagem = {nome: Counter() for nome in analise.CRITERIOS}
            for _ in range(n):
                for nome, v in medir(rng.sample(range(1, 61), k))[0].items():
                    contagem[nome][v] += 1
            for nome, (pmf, _) in distribuicoes(k).items():
                self.assertLessEqual(set(contagem[nome]), set(pmf))
                for v, p in pmf.items():
                    erro = 5 * math.sqrt(p * (1 - p) / n) + 1e-3
                    self.assertAlmostEqual(contagem[nome][v] / n, p, delta=erro, msg=(k, nome, v))

    def test_valores_exatos(self):
        c60 = math.comb(60, 6)
        t = distribuicoes(6)
        self.assertAlmostEqual(t["pares"][1][6], 2 * math.comb(30, 6) / c60)  # 6 pares ou 6 ímpares
        self.assertAlmostEqual(t["coluna"][1][6] * c60, 10)  # uma por coluna
        self.assertAlmostEqual(t["linha"][1][6] * c60, 6 * math.comb(10, 6))
        self.assertAlmostEqual(t["seguidas"][1][6] * c60, 55)  # 1-6 até 55-60
        self.assertAlmostEqual(t["soma"][1][21] * c60, 2)  # 1-6 e 55-60
        self.assertAlmostEqual(t["datas"][1][6], math.comb(31, 6) / c60)

    def test_medidas(self):
        valores, grupos = medir([3, 13, 23, 33, 34, 35])
        self.assertEqual(valores, {"pares": 1, "coluna": 4, "linha": 3, "seguidas": 3, "datas": 3, "soma": 141,
                                   "espacamento": 0})
        self.assertEqual((grupos["coluna"], grupos["seguidas"]), ([3, 13, 23, 33], [33, 34, 35]))

    def test_padroes_humanos_sao_apontados(self):
        for jogo, criterio in (([1, 2, 3, 4, 5, 6], "seguidas"), ([5, 10, 15, 20, 25, 30], "espacamento"),
                               ([3, 13, 23, 33, 43, 53], "coluna")):
            a = analisar(jogo)
            self.assertEqual(a["avaliacao"], "Muito fora do padrão", jogo)
            item = next(c for c in a["criterios"] if c["nome"] == criterio)
            self.assertEqual(item["avaliacao"], "Muito fora do padrão")

    def test_so_pares_foge_do_padrao(self):
        item = analisar([2, 14, 26, 38, 40, 52])["criterios"][0]
        self.assertEqual((item["nome"], item["valor"], item["comum"]), ("pares", 6, 3))
        self.assertEqual(item["avaliacao"], "Fora do padrão")  # 2,4% dos jogos

    def test_nota_geral_e_calibrada(self):
        # Jogos ao acaso devem ficar abaixo do limite de 10% em cerca de 10% das vezes.
        rng = random.Random(99)
        notas = [analisar(rng.sample(range(1, 61), 6))["chance"] for _ in range(3000)]
        fora = sum(c < 0.10 for c in notas) / len(notas)
        self.assertLess(fora, 0.13)
        self.assertGreater(fora, 0.05)

    def test_limites(self):
        for k in (5, 21):
            with self.assertRaises(ValueError):
                analisar(range(1, k + 1))


if __name__ == "__main__":
    unittest.main()
