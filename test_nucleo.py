import random
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

from nucleo import COMBINACOES, Historico, JogosSalvos, explicar, ler_dezenas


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

    def test_salvar_reabrir_excluir(self):
        with tempfile.TemporaryDirectory() as p:
            arq = Path(p) / "sub" / "jogos.json"
            JogosSalvos(arq).adicionar(self.h.gerar(3))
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
        for ruim in ("", "1 2 3 4 5", "1 1 2 3 4 5", "0 1 2 3 4 5", "1 2 3 4 5 61", "a b c d e f"):
            with self.assertRaises(ValueError):
                ler_dezenas(ruim)

    def test_explicacao(self):
        self.assertIn("50.063.860", " ".join(t for _, t in explicar(self.h)))


if __name__ == "__main__":
    unittest.main()
