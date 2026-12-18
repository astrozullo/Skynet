"""Test della libreria degli assiomi (assiomi.py). Usano una cartella temporanea: assiomi_skynet.json non si tocca.
Avvio: py test_assiomi.py"""
import json, math, shutil, tempfile, unittest
from pathlib import Path
import numpy as np
import assiomi
from assiomi import Assiomi, ErroreAssiomi, prova_esatta, PI

QUI = Path(__file__).resolve().parent
COMPITI_FINTI = [('finto.sky', 'corona', ['D', 'd'], '0.785398*(D*D - d*d)')]


class TestAssiomi(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.file = self.dir / 'assiomi.json'
        shutil.copy(QUI / 'assiomi_skynet.json', self.file)
        self.prima = (QUI / 'assiomi_skynet.json').read_bytes()

    def tearDown(self):
        shutil.rmtree(self.dir)
        self.assertEqual((QUI / 'assiomi_skynet.json').read_bytes(), self.prima)

    def test_libreria_iniziale_a_posto(self):
        for nome, prob in Assiomi(self.file).verifica_tutto():
            self.assertEqual(prob, [], nome)

    def test_verifica_trova_gli_errori(self):
        a = Assiomi(self.file)
        v = a.cerca_nome('volume_sfera')
        v['albero'] = ['*', v['albero'], '1.000001']             # albero sbagliato di poco
        p = a.cerca_nome('peso')
        p['unita_risultato'] = 'kg'                               # unità sbagliate
        c = a.cerca_nome('circonferenza')
        c['valori_noti'] = [[[1.0], 6.0]]                         # valore noto sbagliato
        esiti = dict(a.verifica_tutto())
        self.assertTrue(any('riferimento' in x for x in esiti['volume_sfera']))
        self.assertIn('unità che non tornano', esiti['peso'])
        self.assertTrue(any('valore noto' in x for x in esiti['circonferenza']))

    def test_prova_esatta(self):
        diff = ['*', ['-', 'x0', 'x1'], ['+', 'x0', 'x1']]
        self.assertTrue(prova_esatta(diff, 'a^2 - b^2', ['a', 'b']))
        self.assertFalse(prova_esatta(diff, 'a^2 - b^2 + 0.000000001', ['a', 'b']))
        self.assertIsNone(prova_esatta(['sqrt', 'x0'], 'a^0.5', ['a']))       # radice: niente prova esatta
        self.assertIsNone(prova_esatta(['*', PI, 'x0'], 'pi*a', ['a']))       # pi senza simbolo: niente prova esatta
        self.assertTrue(prova_esatta(['*', PI, 'x0'], 'pi*a', ['a'], pi_simbolo=True))
        self.assertTrue(prova_esatta(['/', '1.0', ['+', ['/', '1.0', 'x0'], ['/', '1.0', 'x1']]],
                                     'a*b/(a+b)', ['a', 'b']))

    def test_promuovi_certa_candidata_rifiutata(self):
        a = Assiomi(self.file)
        n = len(a.voci)
        v = a.promuovi('somma_cubi', ['+', ['*', ['*', 'x0', 'x0'], 'x0'], ['*', ['*', 'x1', 'x1'], 'x1']], ['a', 'b'],
                       'risultato = a^3 + b^3', [[0, 10], [0, 10]], compiti=COMPITI_FINTI)
        self.assertEqual(v['stato'], 'certa')
        v = a.promuovi('radice_somma', ['sqrt', ['+', 'x0', 'x1']], ['a', 'b'], 'risultato = sqrt(a + b)',
                       [[0, 10], [0, 10]], compiti=COMPITI_FINTI)
        self.assertEqual(v['stato'], 'candidata')
        self.assertEqual(Assiomi(self.file).cerca_nome('radice_somma')['stato'], 'candidata')
        with self.assertRaises(ErroreAssiomi):          # risponde a un compito di prova
            a.promuovi('corona', ['*', ['-', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']], '0.785398'], ['D', 'd'],
                       'risultato = 0.785398*(D^2 - d^2)', [[1, 10], [1, 10]], compiti=COMPITI_FINTI)
        with self.assertRaises(ErroreAssiomi):          # doppione: 2 * area_trapezio
            a.promuovi('trapezio_doppio', ['*', ['+', 'x0', 'x1'], 'x2'], ['B', 'b', 'h'], 'risultato = (B + b)*h',
                       [[1, 10]] * 3, compiti=[])
        with self.assertRaises(ErroreAssiomi):          # non uguale alla regola
            a.promuovi('sbagliata', ['+', 'x0', 'x0'], ['a'], 'risultato = 3*a', [[0, 10]], compiti=[])
        with self.assertRaises(ErroreAssiomi):          # non definita nel campo (divisione per zero al bordo)
            a.promuovi('inverso', ['/', '1.0', 'x0'], ['a'], 'risultato = 1/a', [[0, 10]], compiti=[])
        with self.assertRaises(ErroreAssiomi):          # serve un controllo, non esempi
            a.promuovi('con_se', ['+', 'x0', '1.0'], ['a'], 'risultato = se(a > 1, a + 1, a + 1)', [[0, 10]], compiti=[])
        self.assertEqual(len(Assiomi(self.file).voci), n + 2)
        a.approva('radice_somma')
        self.assertEqual(Assiomi(self.file).cerca_nome('radice_somma')['stato'], 'certa')

    def test_riconosci(self):
        a = Assiomi(self.file)
        rnd = np.random.default_rng(3)
        X = rnd.uniform(1, 10, size=(2, 6))
        # ipotenusa con gli ingressi scambiati e un fattore: riconosciuta
        y = 2.5 * np.sqrt(X[1] ** 2 + X[0] ** 2)
        voce, ordine, c = a.riconosci(X, y, 2)
        self.assertEqual(voce['nome'], 'ipotenusa')
        self.assertAlmostEqual(c, 2.5)
        # superficie del cilindro con 3.14159 al posto di pi: riconosciuta a meno del fattore
        r, h = X
        voce, ordine, c = a.riconosci(np.array([h, r]), 2 * 3.14159 * r * (r + h), 2)
        self.assertEqual(voce['nome'], 'superficie_cilindro')
        self.assertEqual(ordine, (1, 0))
        # un prodotto con un fattore qualunque NON è riconosciuto (monomio: solo fattore 1)
        self.assertIsNone(a.riconosci(X, 0.10472 * X[0] * X[1], 2))
        self.assertEqual(a.riconosci(X, X[0] * X[1], 2)[0]['nome'], 'area_rettangolo')
        self.assertIsNone(a.riconosci(X, X[0] ** 2 + X[1], 2))

    def test_compiti_di_prova_letti(self):
        nomi = {c[1] for c in assiomi.compiti_di_prova()}
        self.assertIn('volume_toroide', nomi)
        self.assertGreater(len(nomi), 10)


if __name__ == '__main__':
    unittest.main()
