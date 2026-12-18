"""Test di Skynet. Uso: python test_skynet.py"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import json, tempfile, unittest
from pathlib import Path
import numpy as np
from skynet import Sessione, QUI
from memoria import Memoria
from motore import semplifica
from nucleo13 import codice


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.mem = Path(self.dir.name) / 'memoria.json'
        with np.load(QUI / 'dati' / 'rete13.npz') as z:
            self.s = Sessione(Memoria(self.mem), dict(z))
        self.s.processi = 1          # ricerca in sequenza: i test di TestParallelo provano quella su più processi

    def tearDown(self):
        self.dir.cleanup()

    def run_(self, righe):
        out = []
        for r in righe:
            out += self.s.esegui(r)
        return out

    def tipo(self, ev, t):
        return [e for e in ev if e['tipo'] == t]

    def abs_base(self, extra=()):
        return (['compito modulo ingressi x'] + ['esempio %d -> %d' % (v, v) for v in range(4)] + list(extra))


class TestRicerca(Base):
    def test_correzione_come_genesi(self):
        ev = self.run_(self.abs_base(['verifica -2 -> 2', 'verifica -1 -> 1', 'verifica -0.5 -> 0.5',
                                      'prova -7 -> 7', 'prova 0.25 -> 0.25', 'prova -4.5 -> 4.5',
                                      'domande 0', 'cerca']))
        self.assertEqual([e['formula'] for e in self.tipo(ev, 'tentativo')], ['x', 'fabs(x)'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual(sol['stato'], 'superata')
        self.assertIn('double modulo(double x){return fabs(x);}', sol['C'])

    def test_domanda_e_risposta(self):
        ev = self.run_(self.abs_base(['domande 2', 'cerca']))
        d = ev[-1]
        self.assertEqual(d['tipo'], 'domanda')
        self.assertLess(d['valori'][0], 0)                 # la differenza sta sui negativi
        ev = self.s.esegui('risposta %r' % abs(d['valori'][0]))
        self.assertIn('fabs(x)', [e['formula'] for e in self.tipo(ev, 'tentativo')])

    def test_prova_non_alimenta_la_ricerca(self):
        ev = self.run_(self.abs_base(['prova -7 -> 7', 'domande 0', 'cerca']))
        self.assertEqual(len(self.tipo(ev, 'tentativo')), 1)
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['stato'], 'respinta prova')

    def test_domande_mai_sui_punti_di_prova(self):
        ev = self.run_(self.abs_base(['prova -1 -> 1', 'domande 1', 'cerca']))
        d = self.tipo(ev, 'domanda')
        self.assertTrue(d)
        self.assertNotEqual(d[0]['valori'], [-1.0])

    def test_budget(self):
        # Compito che con la sola memoria base richiede oltre 10 s: con 0.3 s deve fermarsi per tempo.
        # Il tempo CPU su Windows avanza a scatti, quindi il test non usa budget sotto la risoluzione.
        # scomponi no: dalla 0.7.6 la soglia dagli esempi trova |a - b| come formula a tratti (a - b <= 0).
        pts = [(0, 0), (1, 3), (4, 1), (-2, 5), (2.5, -1), (3, 3)]
        ev = self.run_(['compito triplo ingressi a b'] +
                       ['esempio %r %r -> %r' % (a, b, abs(a - b) * 3 + 0.5) for a, b in pts] +
                       ['costante 3', 'memoria base', 'tempo 0.3', 'domande 0', 'scomponi no', 'cerca'])
        self.assertEqual(self.tipo(ev, 'nessuna_soluzione')[0]['motivo'], 'tempo')
        self.assertEqual(self.s.esegui('tempo 0.000001')[0]['tipo'], 'errore')


class TestDati(Base):
    def test_conflitto(self):
        ev = self.run_(self.abs_base(['verifica 0 -> 1']))
        self.assertEqual(ev[-1]['tipo'], 'errore')

    def test_duplicati(self):
        ev = self.run_(self.abs_base(['prova 1 -> 1', 'domande 0', 'cerca']))
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['stato'], 'senza prova finale')

    def test_formati(self):
        ev = self.run_(['compito area ingressi base altezza', 'esempio 2,5 1 -> 3', 'esempio 2 3->6',
                        'esempio 1 -> 2', 'compito if', 'compito ok ingressi x0'])
        self.assertEqual([e['tipo'] for e in ev], ['ok', 'errore', 'ok', 'errore', 'errore', 'errore'])

    def test_quattro_ingressi(self):
        # 0.7.1: fino a 4 ingressi (prima 3); 5 restano un errore, con nomi e con il numero
        ev = self.run_(['compito q ingressi a b c d', 'controllo risultato = a*b + c*d', 'intervallo 1 10', 'cerca'])
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(sol and sol[0]['stato'] == 'superata', ev[-1])
        self.assertIn('double q(double a, double b, double c, double d)', sol[0]['C'])
        ev = self.run_(['compito c ingressi 4', 'compito z ingressi a b c d e', 'compito z ingressi 5'])
        self.assertEqual([e['tipo'] for e in ev], ['ok', 'errore', 'errore'])

    def test_scomposizione_a_gradini(self):
        # 0.7.3: con un controllo il compito si spezza in gradini; la formula ricomposta passa la controprova e si conferma
        righe = ['compito toro ingressi R r', 'controllo risultato = 2*3.14159*3.14159*R*r*r', 'intervallo 1 10',
                 'costante 3.14159', 'domande 0', 'tempo 10', 'polinomi no']   # 0.7.8: qui si prova la scomposizione
        ev = self.run_(righe + ['scomponi no', 'tempo 2', 'cerca'])   # scomponi no: solo la ricerca normale
        self.assertFalse(any(e.get('origine', '').startswith('scomposizione') for e in self.tipo(ev, 'soluzione')))
        self.assertFalse(any(e['tipo'] == 'ok' and e['messaggio'].startswith('scomposizione:') for e in ev))
        ev = self.run_(righe + ['cerca'])
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(sol and sol[0]['stato'] == 'superata', ev[-1])
        self.assertTrue(sol[0]['origine'].startswith('scomposizione a gradini: (gradino(r) * R)'), sol[0]['origine'])
        self.assertTrue(any(e['tipo'] == 'ok' and e['messaggio'].startswith('gradino 1 (r):') for e in ev))
        ev = self.run_(['conferma'])
        self.assertEqual(ev[-1]['azione'], 'salvata')
        ev = self.run_(['compito toro2 ingressi R r', 'esempio 2 3 -> %r' % (2 * 3.14159 ** 2 * 2 * 9),
                        'esempio 1 1 -> %r' % (2 * 3.14159 ** 2), 'domande 0', 'cerca'])
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['origine'], 'memoria: toro')

    def test_scomposizione_solo_sbucciature_e_somma(self):
        ev = self.run_(['compito p ingressi a b c', 'controllo risultato = 0.25*a*b*c', 'intervallo 1 10',
                        'costante 0.25', 'domande 0', 'polinomi no', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual(sol['stato'], 'superata')
        self.assertNotIn('gradino(', sol['origine'])        # tutto sbucciato: nessun gradino da cercare
        ev = self.run_(['compito s ingressi a b', 'controllo risultato = a*a*a + 3*b*b', 'intervallo 1 10',
                        'costante 3', 'domande 0', 'polinomi no', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual(sol['stato'], 'superata')
        self.assertIn('(gradino(a) + gradino(b))', sol['origine'])

    def test_scomposizione_fallita_ricade_sulla_ricerca(self):
        # gradino troppo difficile per 1 s: si torna alla ricerca normale sul compito intero (che qui fallisce anch'essa)
        ev = self.run_(['compito f ingressi a b', 'controllo risultato = a*(b*b*b*b*b*b*b + 3.7*b*b + 1.3)',
                        'intervallo 1 3', 'domande 0', 'tempo 1', 'cerca'])
        msg = [e['messaggio'] for e in ev if e['tipo'] == 'ok']
        self.assertIn('scomposizione: (gradino(b) * a)', msg)
        self.assertTrue(any('non risolto: ricerca normale' in m for m in msg), msg)
        self.assertEqual(ev[-1]['tipo'], 'nessuna_soluzione')

    def test_scomposizione_termine_misto(self):
        # 0.7.4: con 2 ingressi riconosce f = G(a) + H(b) + k*a*b (il gradino del tronco di cono)
        ev = self.run_(['compito tc ingressi D d', 'controllo risultato = 0.261799*(D*D + D*d + d*d)', 'intervallo 1 10',
                        'costante 0.261799', 'domande 0', 'tempo 10', 'polinomi no', 'cerca'])
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(sol and sol[0]['stato'] == 'superata', ev[-1])
        self.assertIn('(gradino(D) + gradino(d) + 0.261799*D*d)', sol[0]['origine'])

    def test_se_nei_controlli(self):
        # 0.7.5: se(condizione, A, B) nei controlli, con un solo confronto
        from controllo import Controllo, Proprieta, ErroreControllo
        P = Proprieta([Controllo('risultato = se(n >= 50, n*t + 30, 1.5*n*t)', ['n', 't'])], ['n', 't'])
        self.assertEqual(P.soluzione((50, 2))[0], 130.)
        self.assertEqual(P.soluzione((49, 2))[0], 147.)
        for cattivo in ('risultato = se(n > 1, 2)', 'risultato = se(1 < n < 2, 1, 2)', 'risultato = se(n == 1, 1, 2)',
                        'risultato = se(n, 1, 2)'):
            with self.assertRaises(ErroreControllo):
                Controllo(cattivo, ['n', 't'])

    def test_trova_soglia_solo_dove_c_e(self):
        # 0.7.5: nessuna soglia nelle funzioni lisce; soglia (gomito o salto) allo stesso posto per ogni base
        import scomposizione as sc
        rng = np.random.default_rng(0)
        lisce = [lambda e: np.sin(e[0]) * e[1], lambda e: e[0] ** 3 - e[1], lambda e: np.exp(e[0] / 3) + e[1],
                 lambda e: 1 / e[0] + e[1] * e[0], lambda e: 0.0490874 * (e[0] ** 4 - e[1] ** 4)]
        for f in lisce:
            self.assertIsNone(sc.trova_soglia(sc.Funzione([0, 1], f), rng, (1., 10.)))
        x, j, a, b = sc.trova_soglia(sc.Funzione([0, 1], lambda e: e[0] * e[1] if e[1] > 6.3 else e[0] + e[1]), rng,
                                     (1., 10.))
        self.assertTrue(x == 1 and j is None and a < 6.3 < b, (x, j, a, b))
        # dalla 0.7.6 una soglia fra due ingressi si riconosce come tale (prima: nessuna soglia)
        x, j, a, b = sc.trova_soglia(sc.Funzione([0, 1], lambda e: 1. if e[0] > e[1] else 0.), rng, (1., 10.))
        self.assertTrue(j is not None and a < 0 < b, (x, j, a, b))

    def test_scomposizione_a_tratti(self):
        # 0.7.5: formula a tratti con la soglia trovata da Skynet; con >= il punto della soglia va a destra
        ev = self.run_(['compito tl ingressi n t', 'controllo risultato = se(n >= 50, n*t + 30, 1.5*n*t)',
                        'intervallo 1 100', 'costante 30 1.5', 'domande 0', 'tempo 10', 'cerca'])
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(sol and sol[0]['stato'] == 'superata', ev[-1])
        self.assertIn('se(n < 50,', sol[0]['origine'])
        spazio = {}
        exec(sol[0]['Python'], spazio)
        for n, t, atteso in ((50, 2, 130), (49.999999, 2, 149.999997), (50.000001, 2, 130.000002), (10, 3, 45)):
            self.assertAlmostEqual(spazio['tl'](n, t), atteso, places=6)

    def test_soglia_relativa(self):
        # 0.7.6: soglia fra due ingressi (x < x_j + c), non scambiata per una soglia fissa
        import scomposizione as sc
        rng = np.random.default_rng(0)
        F = sc.Funzione([0, 1], lambda e: e[0] * e[1] if e[0] > e[1] + 2 else e[0] + e[1])
        x, j, a, b = sc.trova_soglia(F, rng, (0., 10.))
        self.assertTrue(j is not None and a < 2 < b and {x, j} == {0, 1}, (x, j, a, b))
        self.assertIsNone(sc.trova_soglia(sc.Funzione([0, 1], lambda e: e[0] * e[1] if e[0] > 2 * e[1] else 0.), rng,
                                          (1., 10.)))

    def test_scomposizione_soglia_fra_ingressi(self):
        # 0.7.6: con un controllo, se(a > b, ...) diventa (b < a) ? ... : ...; a = b va a destra della condizione
        ev = self.run_(['compito ps ingressi a b', 'controllo risultato = se(a > b, a*b, a + b)', 'intervallo 0 10',
                        'domande 0', 'tempo 10', 'cerca'])
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(sol and sol[0]['stato'] == 'superata', ev[-1])
        self.assertIn('se(a <= b,', sol[0]['origine'])
        spazio = {}
        exec(sol[0]['Python'], spazio)
        for a, b in ((3, 3), (3.000001, 3), (2.999999, 3), (7, 2), (1, 8)):
            self.assertAlmostEqual(spazio['ps'](a, b), a * b if a > b else a + b, places=6)

    def test_soglia_dagli_esempi(self):
        # 0.7.6: senza controllo, se la ricerca normale fallisce la soglia si ricava dagli esempi (buco fra -4 e -2)
        f = lambda x: x ** 3 if x < -3 else 2 * x + 1
        ev = self.run_(['compito sl ingressi x'] + ['esempio %d -> %d' % (x, f(x)) for x in range(-8, 9, 2)] +
                       ['prova %d -> %d' % (x, f(x)) for x in (-7, -5, 1, 7)] + ['domande 0', 'tempo 5', 'cerca'])
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(sol and sol[0]['stato'] == 'superata', ev[-1])
        self.assertTrue(sol[0]['origine'].startswith('se/allora dagli esempi: se(x <= -3'), sol[0]['origine'])

    def test_esempi_senza_soglia(self):
        # 0.7.6: se la ricerca normale riesce, nessuna soglia dagli esempi
        ev = self.run_(['compito ss ingressi a b'] + ['esempio %d %d -> %d' % (a, b, a * b + a) for a, b in
                                                      [(1, 2), (3, 4), (2, 2), (5, 1), (4, 3), (6, 2), (0, 5)]] +
                       ['domande 0', 'cerca'])
        self.assertFalse(any(e['tipo'] == 'ok' and 'soglia' in e['messaggio'] for e in ev))
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['origine'], 'ricerca')

    def test_tratti_ma_formula_corta_senza_se(self):
        # fmax ha la soglia a = b, fra due ingressi (trovata dalla 0.7.6): il tentativo breve senza soglie la trova
        # come fmax, senza se (fabs(x), soglia su x, la copre test_modulo_con_condizione)
        ev = self.run_(['compito mx ingressi a b', 'controllo risultato = max(a, b)', 'intervallo -10 10', 'domande 0',
                        'tempo 10', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual(sol['stato'], 'superata')
        self.assertNotIn('?', sol['C'].split('double mx')[1])

    def test_motivo_complessivo_parallelo(self):
        # 0.7.4: il motivo dice «completamenti» quando tutte le fasi si sono fermate a quel tetto (prima: «tempo»)
        from parallelo import motivo_complessivo
        self.assertEqual(motivo_complessivo(['completamenti'] * 4, False), 'completamenti')
        self.assertEqual(motivo_complessivo(['coda vuota', 'coda vuota'], False), 'coda vuota')
        self.assertEqual(motivo_complessivo(['completamenti', 'coda vuota'], False), 'coda vuota e completamenti')
        self.assertEqual(motivo_complessivo(['completamenti', 'tempo'], False), 'tempo')
        self.assertEqual(motivo_complessivo(['completamenti'], True), 'tempo')

    def test_scomposizione_non_tocca_i_compiti_senza_controllo(self):
        ev = self.run_(['compito m ingressi a b'] + ['esempio %d %d -> %d' % (a, b, 2 * a * b) for a, b in
                                                    [(1, 2), (3, 4), (2, 2), (5, 1), (4, 3)]] + ['domande 0', 'cerca'])
        self.assertFalse(any(e['tipo'] == 'ok' and 'scomposizione' in e['messaggio'] for e in ev))
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['origine'], 'ricerca')

    def test_nomi_nel_codice(self):
        ev = self.run_(['compito area ingressi base altezza'] +
                       ['esempio %g %g -> %g' % (a, b, a * b) for a, b in [(1, 2), (3, 4), (2, 2), (-1, 5), (0.5, 4)]] +
                       ['domande 0', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertIn('double area(double base, double altezza)', sol['C'])
        self.assertIn('def area(base, altezza):', sol['Python'])


class TestPolinomi(Base):
    """0.7.8: polinomi, rapporti di polinomi e loro radici ricavati dai punti (polinomi.py)."""

    def test_polinomio_con_controllo(self):
        ev = self.run_(['compito cava ingressi D d', 'controllo risultato = 0.523599*(D*D*D - d*d*d)', 'intervallo 1 10',
                        'costante 0.523599', 'domande 0', 'tempo domanda 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('((((D * D) * D) - ((d * d) * d)) * 0.523599)', 'superata'))
        self.assertTrue(sol['origine'].startswith('polinomi: polinomio di grado 3, 2 termini'), sol['origine'])
        self.assertFalse(any(e['tipo'] == 'ok' and e['messaggio'].startswith('scomposizione') for e in ev))

    def test_costante_divisa_riconosciuta(self):
        # pi data come 3.14159 e un coefficiente pi/3 che non c'è fra le costanti: si riconosce e si scrive diviso 3
        ev = self.run_(['compito q ingressi a b', 'controllo risultato = 3.14159*a*b*b/3', 'intervallo 1 10',
                        'costante 3.14159', 'domande 0', 'tempo domanda 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('((((a * b) * b) * 3.14159) / 3.0)', 'superata'))
        self.assertIn('costanti: 3.14159 (data)', sol['origine'])

    def test_rapporto_solo_con_operazioni_estese(self):
        righe = ['compito par ingressi a b', 'controllo risultato = a*b/(a+b)', 'intervallo 1 10', 'domande 0',
                 'tempo domanda 1', 'tempo 1']
        ev = self.run_(righe + ['cerca'])
        self.assertTrue(any(e['tipo'] == 'ok' and e['messaggio'].startswith('polinomi: nessuna famiglia') for e in ev))
        ev = self.run_(righe + ['operazioni estese', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('((a * b) / (a + b))', 'superata'))
        self.assertTrue(sol['origine'].startswith('polinomi: rapporto di polinomi'), sol['origine'])

    def test_fuori_famiglia_non_tocca_nulla(self):
        ev = self.run_(['compito s ingressi a', 'controllo risultato = sin(a) + a', 'intervallo 1 10', 'domande 0',
                        'tempo domanda 1', 'tempo 3', 'cerca'])
        self.assertTrue(any(e['tipo'] == 'ok' and e['messaggio'].startswith('polinomi: nessuna famiglia') for e in ev))
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(not sol or not sol[0]['origine'].startswith('polinomi'))

    def test_senza_controllo_dopo_la_ricerca(self):
        f = lambda a, b: 1.3 * a * b * b + a * a + 0.5
        punti = [(1.5, 2.), (3., 1.2), (2.2, 4.1), (5., 5.), (6.3, 1.1), (7.7, 3.3), (8.1, 9.2), (2.4, 7.5),
                 (9.9, 2.6), (4.4, 6.6), (1.1, 8.8), (3.7, 3.9), (5.5, 7.2), (6.6, 4.2)]
        righe = ['compito sc ingressi a b', 'costante 1.3'] + ['esempio %r %r -> %r' % (a, b, f(a, b)) for a, b in punti]
        ev = self.run_(righe + ['verifica 2 3 -> %r' % f(2, 3), 'prova 4 5 -> %r' % f(4, 5), 'domande 0', 'tempo 1',
                                'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('(((((a * b) * b) * 1.3) + (a * a)) + 0.5)', 'superata'))
        self.assertTrue(sol['origine'].startswith('polinomi:'), sol['origine'])
        # una verifica che non torna: il polinomio non si consegna
        ev = self.run_(righe + ['verifica 2 3 -> 1', 'domande 0', 'tempo 1', 'cerca'])
        self.assertTrue(any(e['tipo'] == 'ok' and 'non sulla verifica' in e['messaggio'] for e in ev))
        self.assertFalse(any(e.get('origine', '').startswith('polinomi') for e in self.tipo(ev, 'soluzione')))

    def test_pochi_esempi_niente_polinomi(self):
        # 5 esempi non bastano per un polinomio di grado 2 in 2 ingressi (6 incognite + 3): resta la ricerca
        ev = self.run_(['compito m ingressi a b'] + ['esempio %d %d -> %d' % (a, b, 2 * a * b) for a, b in
                                                    [(1, 2), (3, 4), (2, 2), (5, 1), (4, 3)]] + ['domande 0', 'cerca'])
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['origine'], 'ricerca')

    def test_comando_polinomi(self):
        ev = self.run_(['compito c ingressi a b', 'polinomi no'])
        self.assertEqual(ev[-1]['messaggio'], 'polinomi: no')
        self.assertFalse(self.s.compito.polinomi)
        self.assertEqual(self.run_(['polinomi forse'])[0]['tipo'], 'errore')
        ev = self.run_(['controllo risultato = a*a + b', 'intervallo 1 10', 'domande 0', 'tempo 2', 'cerca'])
        self.assertFalse(any(e['tipo'] == 'ok' and e['messaggio'].startswith('polinomi') for e in ev))

    def test_riconoscimento_delle_costanti(self):
        import math, polinomi
        from fractions import Fraction
        B = polinomi.basi([3.14159, 3.])
        self.assertEqual([b[1] for b in B], [[], ['3.14159'], ['3.141592653589793'], ['3.14159', '3.14159'],
                                             ['3.141592653589793', '3.141592653589793']])
        self.assertEqual(polinomi.riconosci(3.14159 / 3, B)[:1], (Fraction(1, 3),))
        self.assertEqual(polinomi.riconosci(3.14159 / 3, B)[1][1], ['3.14159'])
        self.assertEqual(polinomi.riconosci(math.pi / 3, B)[1][1], ['3.141592653589793'])
        self.assertEqual(polinomi.riconosci(-2.5, B), (Fraction(-5, 2), B[0]))
        self.assertIsNone(polinomi.riconosci(1.2345678, B))

    def test_famiglie_e_incognite(self):
        import polinomi
        self.assertEqual(polinomi.incognite(2, 3, 0), 10)
        self.assertEqual(polinomi.incognite(3, 3, 2), 29)
        f = polinomi.famiglie(2, False)
        self.assertEqual(f, [(1, d, 0) for d in range(5)])
        self.assertTrue(all(polinomi.incognite(4, dp, dq) <= polinomi.MAX_INCOGNITE
                            for _, dp, dq in polinomi.famiglie(4, True)))


class TestInverse(Base):
    """0.7.10: Skynet applica al risultato le funzioni che conosce e crea da sé l'operazione inversa (inverse.py)."""

    def asin_righe(self, nome='angolo'):
        import math
        righe = ['compito %s ingressi x' % nome]
        for sez, xs in (('esempio', (-1.8, -1.2, -0.5, 0.2, 0.7, 1.1, 1.5, 1.9)), ('verifica', (-1.4, 0.4, 1.3)),
                        ('prova', (-0.9, 0.9))):
            righe += ['%s %r -> %r' % (sez, x, math.asin(x / 2)) for x in xs]
        return righe + ['domande 0', 'tempo 1']

    def test_arcoseno_dagli_esempi(self):
        ev = self.run_(self.asin_righe() + ['cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('inversa_sin((x * 0.5))', 'superata'))
        self.assertTrue(sol['origine'].startswith('inversa: sin(risultato) = (x * 0.5)'), sol['origine'])
        self.assertIn('fra -pi/2 e pi/2', sol['origine'])

    def test_inverti_no(self):
        ev = self.run_(self.asin_righe() + ['inverti no', 'cerca'])
        self.assertTrue(self.tipo(ev, 'nessuna_soluzione'))

    def test_radice_cubica_con_controllo(self):
        ev = self.run_(['compito cub ingressi a b', 'controllo risultato*risultato*risultato = a - b', 'intervallo -5 5',
                        'scomponi no', 'domande 0', 'tempo domanda 1', 'tempo 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('inversa_cubo((a - b))', 'superata'))
        self.assertEqual(sol['controprova']['falliti'], 0)

    def test_fuori_famiglia_nessuna_formula(self):
        # Keplero: il risultato compare due volte, nessuna funzione nota lo isola
        ev = self.run_(['compito kep ingressi M', 'controllo risultato + 0.5*sin(risultato) = M', 'intervallo 0 6',
                        'domande 0', 'tempo domanda 1', 'tempo 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(not sol or sol[0]['stato'] == 'superata')
        self.assertTrue(any(e['tipo'] == 'ok' and e['messaggio'].startswith('inverse: nessuna') for e in ev))

    def test_ramo_e_calcolo(self):
        import math, inverse
        g = inverse.funzione('sin(y)')
        self.assertEqual(inverse.ramo(g, np.linspace(2, 4, 6)), (math.pi / 2, 3 * math.pi / 2))
        self.assertIsNone(inverse.ramo(g, np.linspace(0, 3, 6)))          # sale e poi scende: non è invertibile
        k = inverse.chiave('sin', 'sin(y)', -math.pi / 2, math.pi / 2)
        z = np.linspace(-1, 1, 101)
        self.assertTrue(np.allclose(inverse.operazione(k)[2](z), np.arcsin(z), atol=1e-7))
        self.assertTrue(np.isnan(inverse.operazione(k)[2](np.array([1.01]))[0]))
        with self.assertRaises(inverse.ErroreInversa):
            inverse.funzione('__import__("os")')

    def test_codice_e_motore(self):
        import math, inverse, nucleo13
        from motore import valori
        from verifica import sorgenti
        k = inverse.chiave('cubo', 'y*y*y', -1e15, 1e15)
        t = ('+', (k, 'x0'), 'x1')
        self.assertEqual(nucleo13.tipo(t), 'R')
        self.assertTrue(np.allclose(valori(t, np.array([[8., -27.], [1., 1.]]), 2), [3., -2.]))
        c, py = sorgenti(t, ['a', 'b'], 'f')
        self.assertIn('static double inversa_cubo(double z)', c)
        spazio = {}
        exec(py, spazio)
        self.assertAlmostEqual(spazio['f'](125., 0.5), 5.5)
        self.assertNotIn(k, nucleo13.OPS)                  # le inverse non diventano mosse della ricerca

    def test_pezzo_inverso_in_memoria(self):
        import math
        self.run_(self.asin_righe('arco') + ['cerca', 'conferma arco'])
        with np.load(QUI / 'dati' / 'rete13.npz') as z:
            s2 = Sessione(Memoria(self.mem), dict(z))       # sessione nuova: l'operazione si ricostruisce dal file
        s2.processi = 1
        pts = [(-1.6, 1.), (-0.8, 3.), (-0.2, -2.), (0.4, 0.5), (0.9, 4.), (1.3, -1.), (1.7, 2.), (1.95, -3.)]
        f = lambda a, b: math.asin(a / 2) + b
        ev = []
        for r in (['compito uso ingressi a b', 'usa arco'] + ['esempio %r %r -> %r' % (a, b, f(a, b)) for a, b in pts]
                  + ['verifica 1 1 -> %r' % f(1, 1), 'domande 0', 'tempo 5', 'cerca']):
            ev += s2.esegui(r)
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual(sol['formula'], '(arco(a) + b)')
        self.assertEqual(sol['espansa'], '(inversa_sin((a * 0.5)) + b)')
        self.assertNotEqual(sol['stato'][:8], 'respinta')


class TestMemoria(Base):
    def conferma(self, nome, f):
        pts = [(0, 0), (1, 3), (4, 1), (-2, 5), (2.5, -1), (3, 3)]
        righe = ['compito %s ingressi a b' % nome] + ['esempio %r %r -> %r' % (a, b, f(a, b)) for a, b in pts]
        ev = self.run_(righe + ['domande 0', 'cerca', 'conferma'])
        return ev

    def test_crescita_e_riuso(self):
        self.conferma('d1', lambda a, b: abs(a - b))
        ev = self.conferma('d2', lambda a, b: abs(a - b) + 1)
        self.assertIn('fabs((x0 - x1))', ev[-1]['nuovi_moduli'])
        ev = self.conferma('d3', lambda a, b: abs(a - b))
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['origine'], 'memoria: d1')
        dati = json.loads(self.mem.read_text(encoding='utf-8'))
        self.assertEqual([s['nome'] for s in dati['soluzioni']], ['d1', 'd2', 'd3'])
        self.assertEqual(self.s.esegui('dimentica d3')[0]['soluzioni'], 2)
        self.assertEqual(len(Memoria(self.mem).soluzioni), 2)

    def test_memoria_spenta_non_riusa(self):
        self.conferma('d1', lambda a, b: abs(a - b))
        pts = [(0, 0), (1, 3), (4, 1), (-2, 5), (2.5, -1), (3, 3)]
        ev = self.run_(['compito d4 ingressi a b'] + ['esempio %r %r -> %r' % (a, b, abs(a - b)) for a, b in pts]
                       + ['memoria spenta', 'domande 0', 'cerca'])
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['origine'], 'ricerca')

    def test_respinta_non_entra(self):
        ev = self.run_(self.abs_base(['prova -7 -> 7', 'domande 0', 'cerca', 'conferma']))
        self.assertEqual(ev[-1]['tipo'], 'errore')
        self.assertFalse(self.mem.exists())


class TestAssiomi(Base):
    """Dalla 0.7.9: libreria degli assiomi (copia in una cartella temporanea; il file vero non si tocca)."""
    def setUp(self):
        super().setUp()
        import shutil, assiomi
        self.file_ass = Path(self.dir.name) / 'assiomi.json'
        shutil.copy(QUI / 'assiomi_skynet.json', self.file_ass)
        self.prima = (QUI / 'assiomi_skynet.json').read_bytes()
        self.s.assiomi = assiomi.Assiomi(self.file_ass)
        self.s.scrivi_assiomi = True

    def tearDown(self):
        self.assertEqual((QUI / 'assiomi_skynet.json').read_bytes(), self.prima)
        super().tearDown()

    def ipotenusa(self, extra=()):
        return (['compito ipo ingressi a b'] + list(extra) +
                ['esempio 3 4 -> 5', 'esempio 5 12 -> 13', 'esempio 8 15 -> 17', 'esempio 1 1 -> 1.4142135623730951',
                 'verifica 7 24 -> 25', 'domande 0', 'tempo 1', 'cerca'])

    def test_riconoscimento_diretto(self):
        ev = self.run_(self.ipotenusa())
        sol = self.tipo(ev, 'soluzione')
        self.assertTrue(sol and sol[-1]['origine'] == 'assioma: ipotenusa', ev)

    def test_assiomi_no(self):
        ev = self.run_(self.ipotenusa(['assiomi no']))
        self.assertFalse(any(e.get('origine', '').startswith('assioma') for e in ev))

    def test_controllo_con_fattore_e_ordine(self):
        ev = self.run_(['compito sc ingressi h r', 'controllo risultato = 2*3.14159*r*(r + h)', 'intervallo 1 10',
                        'domande 0', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[-1]
        self.assertEqual(sol['origine'], 'assioma: superficie_cilindro')
        self.assertEqual(sol['stato'], 'superata')

    def test_promozione_alla_conferma(self):
        ev = self.run_(['compito quarta ingressi a b', 'controllo risultato = (a - b)^4', 'intervallo 1 10',
                        'domande 0', 'cerca', 'conferma quarta_differenza'])
        self.assertTrue(any('quarta_differenza entra come certa' in e.get('messaggio', '') for e in ev), ev)
        self.assertEqual(self.s.assiomi.cerca_nome('quarta_differenza')['stato'], 'certa')
        # senza permesso di scrittura (prove su una copia della memoria) non entra nulla
        self.s.scrivi_assiomi = False
        ev = self.run_(['compito cubo ingressi a b', 'controllo risultato = (a - b)^3', 'intervallo 1 10',
                        'domande 0', 'cerca', 'conferma cubo_differenza'])
        self.assertIsNone(self.s.assiomi.cerca_nome('cubo_differenza'))

    def test_senza_assiomi_spenti(self):
        self.s.assiomi = None
        ev = self.run_(self.ipotenusa())
        self.assertFalse(any(e.get('origine', '').startswith('assioma') for e in ev))


class TestControllo(Base):
    def test_equazione_senza_esempi(self):
        ev = self.run_(['compito sx ingressi a b', 'controllo 2*risultato + a = b', 'domande 0',
                        'tempo domanda 1', 'cerca'])
        self.assertEqual(self.tipo(ev, 'controllo')[0]['esempi'], 6)
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual(sol['stato'], 'superata')
        self.assertEqual(sol['controprova']['falliti'], 0)
        self.assertEqual(self.tipo(ev, 'domanda'), [])
        rng = np.random.default_rng(5)
        a, b = rng.uniform(-50, 50, (2, 100))
        spazio = {}
        exec(sol['Python'], spazio)
        self.assertTrue(np.allclose([spazio['sx'](u, v) for u, v in zip(a, b)], (b - a) / 2))

    def test_modulo_con_condizione(self):
        ev = self.run_(['compito modulo ingressi x', 'controllo risultato^2 = x^2', 'controllo risultato >= 0',
                        'domande 0', 'tempo domanda 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('fabs(x)', 'superata'))

    def test_ambiguo_chiede_una_condizione(self):
        ev = self.run_(['compito modulo ingressi x', 'controllo risultato^2 = x^2', 'cerca'])
        self.assertEqual(ev[-1]['tipo'], 'errore')
        self.assertIn('risultato >= 0', ev[-1]['messaggio'])

    def test_dati_contrari(self):
        ev = self.run_(['compito sx ingressi a b', 'controllo 2*risultato + a = b', 'esempio 1 7 -> 4', 'cerca'])
        self.assertEqual(ev[-1]['tipo'], 'errore')

    def test_risposta_contraria_rifiutata(self):
        ev = self.run_(self.abs_base(['controllo risultato >= x', 'domande 1', 'cerca']))
        d = self.tipo(ev, 'domanda')
        self.assertTrue(d)
        x = d[0]['valori'][0]
        self.assertEqual(self.s.esegui('risposta %r' % (x - 5))[0]['tipo'], 'errore')

    def test_controprova_fallita_fa_ripartire(self):
        from controllo import Controllo
        ev = self.run_(['compito sx ingressi a b', 'controllo 2*risultato + a = b', 'domande 0',
                        'tempo domanda 1', 'cerca'])
        c = self.s.compito
        c.ricomincia()
        c.formula = ('*', 'x1', '0.5')               # formula sbagliata inserita apposta
        c.origine = 'prova'
        ev = self.s.concludi(c, 'test')
        self.assertEqual(ev[0]['tipo'], 'controprova')
        self.assertEqual(len(ev[0]['aggiunti']), 4)
        self.assertEqual(self.tipo(ev, 'soluzione')[-1]['stato'], 'superata')

    def test_lettore_sicuro(self):
        from controllo import Controllo, ErroreControllo
        for t in ["__import__('os').system('x') = risultato", 'risultato.real = 1', 'x[0] = risultato',
                  'risultato = y', 'risultato = 1 = 2', "risultato = 'a'", 'risultato = 2,5', 'x = 1']:
            with self.assertRaises(ErroreControllo):
                Controllo(t, ['x'])
        self.assertEqual(Controllo('risultato = max(x, 1) + sqrt(abs(x))^2', ['x']).relazione, '=')


class TestOperazioniEstese(Base):
    def test_divisione(self):
        ev = self.run_(['compito q ingressi a b', 'controllo a*risultato = b', 'intervallo 1 10',
                        'operazioni estese', 'domande 0', 'tempo domanda 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('(b / a)', 'superata'))
        self.assertIn('return (b / a);', sol['C'])

    def test_radice(self):
        ev = self.run_(['compito r ingressi a', 'controllo risultato^2 = a', 'controllo risultato >= 0',
                        'intervallo 0 10', 'operazioni estese', 'domande 0', 'tempo domanda 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('sqrt(a)', 'superata'))
        self.assertIn('math.sqrt(a)', sol['Python'])

    def test_base_senza_divisione(self):
        from motore import grammatica, ESTESE
        g = grammatica(2, [], [], esteso=False)
        self.assertFalse(set(ESTESE) & set(g.sig))
        self.assertTrue(set(ESTESE) <= set(grammatica(2, [], [], esteso=True).sig))
        ev = self.run_(['compito q ingressi a b', 'controllo a*risultato = b', 'intervallo 1 10',
                        'domande 0', 'tempo 0.5', 'cerca'])
        self.assertIn(self.tipo(ev, 'nessuna_soluzione')[0]['motivo'], ('tempo', 'coda vuota'))

    def test_scrittura(self):
        from motore import scrivi
        mem = Memoria(self.mem)
        alberi = mem.base_unari + mem.base_multi + [('if', ('<', 'x0', '1.0'), ('sin', 'x1'), ('floor', 'x0'))]
        for a in alberi:
            self.assertEqual(scrivi(a), codice(a))
            self.assertEqual(scrivi(a, True), codice(a, True))
        self.assertEqual(scrivi(('sqrt', ('/', 'x0', 'x1'))), 'sqrt((x0 / x1))')
        self.assertEqual(scrivi(('sqrt', ('/', 'x0', 'x1')), True), 'math.sqrt((x0 / x1))')

    def test_python_divisione_per_zero(self):
        from verifica import controlla, sorgenti
        cs, py = sorgenti(('/', 'x1', 'x0'), ['a', 'b'], 'q')
        X = np.array([[1., 2.], [2., 4.]])
        self.assertEqual(controlla(cs, py, 'q', 2, [(X, np.array([2., 2.]))])[0][0], True)
        X = np.array([[1., 0.], [2., 5.]])
        # In Python 5/0 solleva un errore: il punto conta come risultato non valido, senza interrompere.
        self.assertEqual(controlla(cs, py, 'q', 2, [(X, np.array([2., 0.]))])[0][0], False)

    def test_semplifica_segni(self):
        casi = {('-', '0.0', ('/', ('-', 'x1', 'x2'), 'x0')): '((x2 - x1) / x0)',
                ('-', '0.0', ('-', 'x0', 'x1')): '(x1 - x0)', ('/', 'x0', '1.0'): 'x0'}
        from motore import scrivi
        for t, atteso in casi.items():
            self.assertEqual(scrivi(semplifica(t)), atteso)


class TestPezzi(Base):
    def somma_quadrati(self):
        return self.run_(['compito somma_quadrati ingressi a b', 'controllo risultato = a*a + b*b',
                          'domande 0', 'tempo domanda 1', 'cerca', 'conferma'])

    def test_ipotenusa_composta(self):
        self.somma_quadrati()
        ev = self.run_(['compito ipotenusa ingressi p q', 'controllo risultato^2 = p^2 + q^2',
                        'controllo risultato >= 0', 'intervallo 0 10', 'operazioni estese', 'memoria base',
                        'usa somma_quadrati', 'domande 0', 'tempo domanda 1', 'cerca', 'conferma'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('sqrt(somma_quadrati(p, q))', 'superata'))
        self.assertIn('double somma_quadrati(double a, double b)', sol['C'])
        self.assertIn('return sqrt(somma_quadrati(p, q));', sol['C'])
        self.assertIn('def somma_quadrati(a, b):', sol['Python'])
        spazio = {}
        exec(sol['Python'], spazio)
        self.assertAlmostEqual(spazio['ipotenusa'](3., 4.), 5.)
        voce = json.loads(self.mem.read_text(encoding='utf-8'))['soluzioni'][-1]
        self.assertEqual(voce['composta'][0], 'sqrt')

    def test_errori_di_uso(self):
        self.somma_quadrati()
        ev = self.run_(['compito k ingressi somma_quadrati b', 'compito k ingressi a b', 'usa inesistente',
                        'usa somma_quadrati', 'compito somma_quadrati ingressi a b', 'usa somma_quadrati'])
        self.assertEqual([e['tipo'] for e in ev], ['ok', 'ok', 'errore', 'ok', 'ok', 'errore'])
        self.s.esegui('dimentica somma_quadrati')
        ev = self.run_(['compito k ingressi a b', 'usa nessuno', 'esempio 1 2 -> 3', 'esempio 4 -1 -> 3',
                        'esempio 0.5 2 -> 2.5', 'domande 0', 'cerca'])
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['formula'], '(a + b)')

    def test_pezzo_cancellato(self):
        self.somma_quadrati()
        self.run_(['compito k ingressi a b', 'usa somma_quadrati', 'esempio 1 2 -> 5'])
        self.s.esegui('dimentica somma_quadrati')
        self.assertEqual(self.s.esegui('cerca')[0]['tipo'], 'errore')

    def test_pezzo_con_radice_senza_operazioni_estese(self):
        # Un pezzo con sqrt usato in un compito con operazioni base: serve lo stato robusto (difetto 0.5).
        self.run_(['compito radq ingressi a', 'controllo risultato = sqrt(a)', 'operazioni estese',
                   'domande 0', 'tempo domanda 1', 'cerca', 'conferma'])
        ev = self.run_(['compito k ingressi a b c', 'controllo risultato = sqrt(a) - b + 0*c', 'usa radq',
                        'memoria base', 'domande 0', 'tempo domanda 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('(radq(a) - b)', 'superata'))

    def test_controprova_senza_soluzione_reale(self):
        ev = self.run_(['compito r ingressi a', 'controllo risultato = sqrt(a)', 'operazioni estese',
                        'domande 0', 'tempo domanda 1', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('sqrt(a)', 'superata'))
        self.assertGreater(sol['controprova']['saltati'], 0)     # i punti con a < 0 non hanno soluzione

    def test_semplifica_valori_assoluti(self):
        from motore import scrivi
        casi = {('abs', ('*', 'x0', 'x0')): '(x0 * x0)', ('abs', ('sqrt', 'x0')): 'sqrt(x0)',
                ('abs', ('abs', 'x0')): 'fabs(x0)', ('abs', ('*', 'x0', 'x1')): 'fabs((x0 * x1))'}
        for t, atteso in casi.items():
            self.assertEqual(scrivi(semplifica(t)), atteso)


class TestScuola(Base):
    """Pezzi scelti da Skynet (usa automatico, dalla 0.6)."""

    def somma_quadrati(self):
        return self.run_(['compito somma_quadrati ingressi a b', 'controllo risultato = a*a + b*b',
                          'domande 0', 'tempo domanda 1', 'cerca', 'conferma'])

    def test_dipendenza(self):
        from motore import dipendenza
        x = np.linspace(-3, 3, 30)
        self.assertGreater(dipendenza(x ** 2, np.sqrt(x ** 2 + 1)), .8)          # y funzione di v, anche non monotona
        self.assertGreater(dipendenza(x, (x - 1) ** 2), .6)
        rng = np.random.default_rng(1)
        self.assertLess(dipendenza(x, rng.uniform(size=30)), .35)                  # indipendenti
        self.assertEqual(dipendenza(np.ones(30), x), -1.)                          # valore costante
        self.assertEqual(dipendenza(x[:4], x[:4]), -1.)                            # troppo pochi punti

    def test_classifica(self):
        from motore import classifica_pezzi
        rng = np.random.default_rng(2)
        X = rng.uniform(0, 10, (2, 30))
        y = np.sqrt(X[0] ** 2 + X[1] ** 2)
        cand = [('scostamento', 2, ['abs', ['-', 'x0', 'x1']]),
                ('somma_quadrati', 2, ['+', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']]),
                ('somma3', 3, ['+', ['+', 'x0', 'x1'], 'x2'])]
        c = classifica_pezzi(X, y, cand, ['x0', 'x1', '0.0', '1.0', '2.0', '0.5'], 2)
        self.assertEqual([e['nome'] for e in c][0], 'somma_quadrati')
        self.assertEqual(sorted(c[0]['argomenti']), ['x0', 'x1'])

    def test_dipendenza_molti_come_una_alla_volta(self):
        from motore import dipendenza, dipendenza_molti, _ranghi
        rng = np.random.default_rng(5)
        V, y = rng.normal(size=(6, 26)), rng.normal(size=26)
        V[2] = 3.                                                    # una serie costante
        V[4, 0] = np.nan                                             # una serie con un valore non finito
        atteso = [dipendenza(v, y) for v in V]
        self.assertTrue(np.allclose(dipendenza_molti(V, _ranghi(y)), atteso))
        self.assertEqual((atteso[2], atteso[4]), (-1., -1.))

    def test_classifica_con_argomenti_composti(self):
        from motore import classifica_pezzi
        rng = np.random.default_rng(3)
        X = rng.uniform(0, 10, (2, 30))
        y = np.sqrt(4 * X[0] ** 2 + X[1] ** 2)                       # serve somma_quadrati(p + p, q)
        cand = [('scostamento', 2, ['abs', ['-', 'x0', 'x1']]),
                ('somma_quadrati', 2, ['+', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']]),
                ('somma3', 3, ['+', ['+', 'x0', 'x1'], 'x2'])]
        foglie = ['x0', 'x1', '0.0', '0.5', '1.0', '2.0']
        senza = {e['nome']: e for e in classifica_pezzi(X, y, cand, foglie, 2, composti=False, accanto=False)}
        con = classifica_pezzi(X, y, cand, foglie, 2, accanto=False)
        self.assertLess(senza['somma_quadrati']['punteggio'], .7)    # con soli ingressi e costanti non si vede
        self.assertEqual(con[0]['nome'], 'somma_quadrati')
        self.assertGreater(con[0]['punteggio'], .8)
        self.assertEqual(con[0]['composti'], 1)
        self.assertTrue(any(a not in foglie for a in con[0]['argomenti']))

    def test_composti_non_battono_i_semplici_per_rumore(self):
        from motore import classifica_pezzi
        rng = np.random.default_rng(2)
        X = rng.uniform(0, 10, (2, 30))
        y = np.sqrt(X[0] ** 2 + X[1] ** 2)
        cand = [('somma_quadrati', 2, ['+', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']])]
        c = classifica_pezzi(X, y, cand, ['x0', 'x1', '0.0', '1.0'], 2)
        self.assertEqual((c[0]['composti'], sorted(c[0]['argomenti'])), (0, ['x0', 'x1']))

    def test_pezzo_accanto_a_un_ingresso(self):
        from motore import classifica_pezzi
        rng = np.random.default_rng(4)
        X = rng.uniform(1, 10, (3, 30))
        y = np.hypot(X[0], X[1]) - X[0]                              # ipotenusa(a, b) - a
        cand = [('scostamento', 2, ['abs', ['-', 'x0', 'x1']]),
                ('somma3', 3, ['+', ['+', 'x0', 'x1'], 'x2']),
                ('ipo', 2, ['sqrt', ['+', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']]])]
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        senza = {e['nome']: e for e in classifica_pezzi(X, y, cand, foglie, 3, accanto=False)}
        con = classifica_pezzi(X, y, cand, foglie, 3)
        self.assertLess(senza['ipo']['punteggio'], .75)              # da solo il pezzo spiega poco
        self.assertEqual((con[0]['nome'], con[0]['con']), ('ipo', 'v - x0'))   # y = v - x0
        self.assertGreater(con[0]['punteggio'], .8)

    def test_accanto_non_scavalca_il_diretto(self):
        from motore import classifica_pezzi
        rng = np.random.default_rng(6)
        X = rng.uniform(1, 10, (3, 30))
        y = np.hypot(X[0], X[1])
        cand = [('ipo', 2, ['sqrt', ['+', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']]])]
        c = classifica_pezzi(X, y, cand, ['x0', 'x1', 'x2', '0.0', '1.0'], 3)
        self.assertEqual((c[0]['con'], sorted(c[0]['argomenti'])), (None, ['x0', 'x1']))

    def test_accanto_solo_se_l_ipotesi_e_quasi_perfetta(self):
        # y = ipotenusa(a, b) * c - a: nessuna ipotesi «pezzo ⊕ un ingresso» è esatta. Con più ipotesi da provare il
        # rumore sale, quindi un'ipotesi solo parziale non deve contare (prima della soglia contava).
        from motore import classifica_pezzi
        rng = np.random.default_rng(3)
        X = rng.uniform(1, 10, (3, 26))
        y = np.hypot(X[0], X[1]) * X[2] - X[0]
        cand = [('ipo', 2, ['sqrt', ['+', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']]]),
                ('somma3', 3, ['+', ['+', 'x0', 'x1'], 'x2']),
                ('doppio', 2, ['*', ['+', 'x0', 'x0'], 'x1'])]
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        con = classifica_pezzi(X, y, cand, foglie, 3)
        senza = classifica_pezzi(X, y, cand, foglie, 3, accanto=False)
        self.assertTrue(all(e['con'] is None for e in con))
        self.assertEqual([(e['nome'], round(e['punteggio'], 6)) for e in con],
                         [(e['nome'], round(e['punteggio'], 6)) for e in senza])   # stesso ordine della 0.6.1

    def _pezzi_officina(self):
        vol = ['*', ['*', 'x0', 'x0'], 'x1']                          # x0 * x0 * x1
        par = ['/', 'x0', ['+', ['/', 'x0', 'x1'], '1.0']]            # x0 * x1 / (x0 + x1)
        return [('vol', 2, vol), ('par', 2, par), ('somma3', 3, ['+', ['+', 'x0', 'x1'], 'x2']),
                ('doppio', 2, ['*', ['+', 'x0', 'x0'], 'x1'])]

    def test_pezzo_usato_due_volte(self):
        from motore import classifica_pezzi
        rng = np.random.default_rng(11)
        X = rng.uniform(1, 10, (3, 26))
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        for nome, y in (('differenza', X[0] ** 2 * X[2] - X[1] ** 2 * X[2]), ('somma', X[0] ** 2 * X[2] + X[1] ** 2 * X[2])):
            c = classifica_pezzi(X, y, self._pezzi_officina(), foglie, 3)
            primo = next(e for e in c if e['nome'] == 'vol')
            self.assertTrue(primo['con'].startswith('due usi'), (nome, primo['con']))
            self.assertLessEqual([e['nome'] for e in c].index('vol'), 1, nome)
            senza = classifica_pezzi(X, y, self._pezzi_officina(), foglie, 3, ripetuti=False)
            self.assertFalse((next(e for e in senza if e['nome'] == 'vol')['con'] or '').startswith('due usi'))
            self.assertTrue(primo['esatto'])
            self.assertFalse(next(e for e in senza if e['nome'] == 'vol')['esatto'])

    def test_pezzo_dentro_se_stesso(self):
        from motore import classifica_pezzi
        rng = np.random.default_rng(12)
        X = rng.uniform(1, 10, (3, 26))
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        a, b, c3 = X
        p = lambda u, v: u * v / (u + v)
        c = classifica_pezzi(X, p(p(a, b), c3), self._pezzi_officina(), foglie, 3)
        self.assertEqual((c[0]['nome'], c[0]['con']), ('par', 'annidato'))

    def test_ripetuti_non_scattano_a_caso(self):
        # identità esatte su valori: con un risultato che non c'entra non devono trovarne (nessun falso positivo)
        from motore import classifica_pezzi
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        for seme in range(6):
            rng = np.random.default_rng(100 + seme)
            X = rng.uniform(1, 10, (3, 26))
            for y in (rng.uniform(0, 100, 26), rng.permutation(X[0] ** 2 * X[2] - X[1] ** 2 * X[2])):
                for e in classifica_pezzi(X, y, self._pezzi_officina(), foglie, 3):
                    self.assertFalse((e['con'] or '').startswith(('due usi', 'annidato', 'identità')), (seme, e['nome'], e['con']))

    def _pezzi_coppie(self):
        return [('ipo', 2, ['sqrt', ['+', ['*', 'x0', 'x0'], ['*', 'x1', 'x1']]]),
                ('media', 2, ['*', ['+', 'x0', 'x1'], '0.5']),
                ('vol', 2, ['*', ['*', 'x0', 'x0'], 'x1']),
                ('doppio', 2, ['*', ['+', 'x0', 'x0'], 'x1'])]

    def test_due_pezzi_diversi(self):
        # 0.7.1: y = ipo(a, b) ± media(a, c) → entrambi i pezzi in cima, con 'due pezzi'; senza coppie no
        from motore import classifica_pezzi
        rng = np.random.default_rng(21)
        X = rng.uniform(1, 10, (3, 26))
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        ipo, med = np.hypot(X[0], X[1]), (X[0] + X[2]) / 2
        for y in (ipo + med, ipo - med, med - ipo):
            c = classifica_pezzi(X, y, self._pezzi_coppie(), foglie, 3)
            self.assertEqual({e['nome'] for e in c[:2]}, {'ipo', 'media'})
            for e in c[:2]:
                self.assertTrue(e['con'].startswith('due pezzi'), e['con'])
                self.assertFalse(e['esatto'])
            senza = classifica_pezzi(X, y, self._pezzi_coppie(), foglie, 3, coppie=False)
            self.assertFalse(any((e['con'] or '').startswith('due pezzi') for e in senza))

    def test_coppie_non_scattano_a_caso(self):
        from motore import classifica_pezzi
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        for seme in range(6):
            rng = np.random.default_rng(200 + seme)
            X = rng.uniform(1, 10, (3, 26))
            giusto = np.hypot(X[0], X[1]) + (X[0] + X[2]) / 2
            for y in (rng.uniform(0, 100, 26), rng.permutation(giusto)):
                for e in classifica_pezzi(X, y, self._pezzi_coppie() + self._pezzi_officina(), foglie, 3):
                    self.assertFalse((e['con'] or '').startswith('due pezzi'), (seme, e['nome'], e['con']))

    def test_ipotesi_coppie_diretta(self):
        # la funzione da sola: stesso pezzo non conta come coppia (quello è «due usi»), pezzi troppo grandi esclusi
        import motore
        rng = np.random.default_rng(22)
        V1, V2 = rng.uniform(1, 10, (5, 30)), rng.uniform(1, 10, (4, 30))
        y = V1[2] - V2[3]
        self.assertEqual(motore.ipotesi_coppie([V1, V2], y, ['p', 'q']), {0: 'due pezzi: p - q', 1: 'due pezzi: p - q'})
        self.assertEqual(motore.ipotesi_coppie([V1, None], y, ['p', 'q']), {})
        self.assertEqual(motore.ipotesi_coppie([V1, V1.copy()[:1]], V1[1] + V1[2], ['p', 'q']), {})
        grande = np.concatenate([V2, rng.uniform(1, 10, (motore.MAX_ASSEGNAZIONI_COPPIE, 30))])
        self.assertEqual(motore.ipotesi_coppie([V1, grande], y, ['p', 'q']), {})

    def test_annidato_limitato(self):
        # 0.7.2: con un pezzo a 4 argomenti e 4 ingressi il controllo «annidato» non si fa (costava minuti); con 2 sì
        import time
        import motore
        rng = np.random.default_rng(31)
        X = rng.uniform(1, 10, (4, 26))
        foglie = ['x0', 'x1', 'x2', 'x3', '0.0', '0.5', '1.0', '2.0']
        F = np.stack([X[int(f[1:])] if f[0] == 'x' else np.full(26, float(f)) for f in foglie])
        e_var = np.array([f[0] == 'x' for f in foglie])
        prodotto4 = ['*', ['*', ['*', 'x0', 'x1'], 'x2'], 'x3']
        y = rng.uniform(1, 100, 26)
        t0 = time.perf_counter()
        self.assertIsNone(motore.ipotesi_ripetute(prodotto4, 4, F, e_var, [('y', y)]))
        self.assertLess(time.perf_counter() - t0, 20)
        par = ['/', 'x0', ['+', ['/', 'x0', 'x1'], '1.0']]
        p = lambda u, v: u * v / (u + v)
        self.assertEqual(motore.ipotesi_ripetute(par, 2, F, e_var, [('y', p(p(X[0], X[1]), X[2]))]), 'annidato')

    def test_identita_esatta(self):
        # Controllo diretto della funzione: y = r1 + par(r2, r3) → y - r1 è identico al valore del pezzo.
        # (Sui dati veri dell'esperimento «officina» il punteggio di rango scende a 0,844 per i valori ripetuti
        # e l'ipotesi «accanto» non scatta; qui non riesco a ricostruire quel caso in piccolo, quindi si prova la funzione.)
        from motore import ipotesi_ripetute
        rng = np.random.default_rng(13)
        X = rng.uniform(1, 10, (3, 26))
        y = X[0] + X[1] * X[2] / (X[1] + X[2])
        foglie = ['x0', 'x1', 'x2', '0.0', '0.5', '1.0', '2.0']
        F = np.stack([X[int(f[1:])] if f[0] == 'x' else np.full(26, float(f)) for f in foglie])
        e_var = np.array([f[0] == 'x' for f in foglie])
        _, k, par = self._pezzi_officina()[1]
        self.assertEqual(ipotesi_ripetute(par, 2, F, e_var, [('y', y), ('v + x0', y - X[0])]), 'identità su v + x0')
        self.assertIsNone(ipotesi_ripetute(par, 2, F, e_var, [('y', y), ('v + x1', y - X[1])]))
        self.assertIsNone(ipotesi_ripetute(par, 2, F, e_var, [('y', rng.uniform(0, 5, 26))]))

    def test_bersagli_accanto(self):
        from motore import bersagli_accanto, dipendenza_molti
        rng = np.random.default_rng(8)
        X = rng.uniform(1, 10, (2, 30))
        v = rng.uniform(1, 2, 30)                                    # valore del pezzo, mai zero
        casi = {'v + x0': v + X[0], 'v - x0': v - X[0], 'x0 - v': X[0] - v, 'v * x0': v * X[0],
                'v / x0': v / X[0], 'x0 / v': X[0] / v}
        for esteso in (False, True):                                 # le divisioni solo con le operazioni estese
            nomi = [b[0] for b in bersagli_accanto(X, X[0] + 1., esteso)]
            self.assertEqual(any('/' in d for d in nomi), esteso)
        for d, y in casi.items():
            bers = {b[0]: b[1] for b in bersagli_accanto(X, y, True)}
            self.assertGreater(float(dipendenza_molti(v[None], bers[d])[0]), .8, d)

    def test_accanto_scarta_il_bersaglio_spiegato_dal_solo_ingresso(self):
        # y molto più piccolo degli ingressi (e indipendente da loro): y - x0 è quasi solo -x0. Un pezzo che
        # dipende solo da x0 (qui x0 * x0) non deve sembrare promettente per questo: senza il controllo
        # il punteggio sarebbe vicino a 0,89, con il controllo resta al livello del caso.
        from motore import classifica_pezzi
        rng = np.random.default_rng(9)
        X = rng.uniform(1, 10, (3, 30))
        y = rng.uniform(0, .01, 30)
        cand = [('quadrato', 1, ['*', 'x0', 'x0'])]
        c = classifica_pezzi(X, y, cand, ['x0', 'x1', 'x2', '0.0', '1.0'], 3)
        self.assertLess(c[0]['punteggio'], .75)
        self.assertNotIn(c[0]['con'], ('v + x0', 'v - x0', 'x0 - v'))

    def test_piano(self):
        from motore import piano_scuola
        e = [dict(nome=n) for n in 'abcdefgh']
        self.assertEqual(piano_scuola([], 6), [([], 1.)])
        self.assertEqual([(len(p), q) for p, q in piano_scuola(e[:2], 6)], [(0, .4), (2, 1.)])
        self.assertEqual([(len(p), q) for p, q in piano_scuola(e, 6)], [(0, .4), (3, .7), (6, 1.)])
        self.assertEqual([(len(p), q) for p, q in piano_scuola(e, 4)], [(0, .4), (3, .7), (4, 1.)])
        self.assertEqual([[x['nome'] for x in p] for p, q in piano_scuola(e, 6, ['c'])][0], ['c'])   # preferiti per primi

    def test_piano_con_identita_esatta(self):
        # dalla 0.6.4: se la classifica ha trovato un'identità esatta, quel pezzo si prova da solo prima dei 3 migliori
        import motore
        from motore import piano_scuola
        e = [dict(nome=n) for n in 'abcdefgh']
        e[2]['esatto'] = True
        self.assertFalse(motore.FASE_PEZZO_ESATTO)                                       # spenta: nelle prove non aiuta
        self.assertEqual([(len(p), q) for p, q in piano_scuola(e, 6)], [(0, .4), (3, .7), (6, 1.)])
        motore.FASE_PEZZO_ESATTO = True
        self.addCleanup(setattr, motore, 'FASE_PEZZO_ESATTO', False)
        quote = lambda piano: [(sorted(x['nome'] for x in p), q) for p, q in piano]
        self.assertEqual(quote(piano_scuola(e, 6)), [([], .4), (['c'], .55), (['a', 'b', 'c'], .75), (list('abcdef'), 1.)])
        self.assertEqual(quote(piano_scuola(e[:3], 6)), [([], .4), (['c'], .55), (['a', 'b', 'c'], 1.)])
        self.assertEqual(quote(piano_scuola(e[:1], 6)), [([], .4), (['a'], 1.)])          # un solo pezzo: niente fase doppia
        e[0]['esatto'] = True
        self.assertEqual(quote(piano_scuola(e, 6))[1], (['a'], .55))                      # il primo della classifica
        self.assertEqual([(len(p), q) for p, q in piano_scuola([dict(nome=n) for n in 'abcdefgh'], 6)],
                         [(0, .4), (3, .7), (6, 1.)])                                      # senza identità: come prima

    def test_classifica_solo_se_serve(self):
        # dalla 0.6.4 la classifica si calcola solo se la ricerca semplice fallisce
        import motore
        self.somma_quadrati()
        chiamate = []
        originale = motore.classifica_pezzi
        motore.classifica_pezzi = lambda *a, **k: (chiamate.append(1), originale(*a, **k))[1]
        try:
            self.run_(['compito somma ingressi a b', 'esempio 1 2 -> 3', 'esempio 4 -1 -> 3', 'esempio 0.5 2 -> 2.5',
                       'usa automatico', 'domande 0', 'cerca'])
            self.assertEqual(chiamate, [])
            self.assertEqual(self.s.compito.diario['classifica'], [])
            self.run_(['compito ipotenusa ingressi p q', 'controllo risultato^2 = p^2 + q^2', 'controllo risultato >= 0',
                       'intervallo 0 10', 'operazioni estese', 'memoria base', 'usa automatico', 'domande 0',
                       'tempo domanda 1', 'polinomi no', 'cerca'])
            self.assertEqual(len(chiamate), 1)
            self.assertEqual(self.s.compito.pezzi_scelti, ['somma_quadrati'])
            self.assertEqual([f['pezzi'] for f in self.s.compito.diario['fasi']], [[], ['somma_quadrati']])
        finally:
            motore.classifica_pezzi = originale

    def test_pezzo_esatto_da_solo(self):
        # il pezzo usato dentro se stesso si trova con la classifica e si prova da solo, anche con un altro pezzo in memoria
        self.somma_quadrati()
        self.run_(['compito par ingressi a b', 'controllo risultato = a*b/(a+b)', 'intervallo 1 10',
                   'operazioni estese', 'domande 0', 'tempo domanda 1', 'polinomi no', 'cerca', 'conferma'])
        import motore
        motore.FASE_PEZZO_ESATTO = True
        self.addCleanup(setattr, motore, 'FASE_PEZZO_ESATTO', False)
        ev = self.run_(['compito tre ingressi a b c', 'controllo risultato = (a*b/(a+b))*c/((a*b/(a+b))+c)',
                        'intervallo 1 10', 'operazioni estese', 'usa automatico', 'domande 0', 'tempo domanda 1',
                        'tempo 6', 'polinomi no', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('par(par(a, b), c)', 'superata'))
        fasi = self.s.compito.diario['fasi']
        self.assertEqual([f['pezzi'] for f in fasi], [[], ['par']])                      # prima da solo, non con l'altro pezzo
        self.assertTrue(next(e for e in self.s.compito.diario['classifica'] if e[0] == 'par')[1] > .85)

    def test_sceglie_il_pezzo(self):
        self.somma_quadrati()
        ev = self.run_(['compito ipotenusa ingressi p q', 'controllo risultato^2 = p^2 + q^2',
                        'controllo risultato >= 0', 'intervallo 0 10', 'operazioni estese', 'memoria base',
                        'usa automatico', 'domande 0', 'tempo domanda 1', 'polinomi no', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('sqrt(somma_quadrati(p, q))', 'superata'))
        self.assertIn('somma_quadrati', sol['origine'])
        self.assertIn('def somma_quadrati(a, b):', sol['Python'])
        self.assertEqual(self.s.compito.pezzi_scelti, ['somma_quadrati'])
        self.assertEqual(self.s.compito.pezzi, [])                  # quelli dell'utente restano suoi

    def test_senza_bisogno_non_sceglie(self):
        self.somma_quadrati()
        ev = self.run_(['compito somma ingressi a b', 'esempio 1 2 -> 3', 'esempio 4 -1 -> 3', 'esempio 0.5 2 -> 2.5',
                        'usa automatico', 'domande 0', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['origine']), ('(a + b)', 'ricerca'))
        self.assertEqual(self.s.compito.pezzi_scelti, [])

    def test_memoria_vuota_come_prima(self):
        ev = self.run_(['compito somma ingressi a b', 'esempio 1 2 -> 3', 'esempio 4 -1 -> 3', 'esempio 0.5 2 -> 2.5',
                        'usa automatico', 'domande 0', 'cerca'])
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['formula'], '(a + b)')

    def test_comandi(self):
        ev = self.run_(['compito k', 'usa automatico'])
        self.assertEqual(ev[-1]['tipo'], 'errore')                  # prima servono gli ingressi
        ev = self.run_(['compito k ingressi a b', 'usa automatico', 'mostra compito'])
        self.assertIn('pezzi automatici: sì', ev[-1]['righe'])
        self.assertFalse(self.s.compito.scuola_diretta)              # di default: anche i pezzi «accanto a un ingresso»
        ev = self.run_(['usa automatico diretto', 'mostra compito'])
        self.assertTrue(self.s.compito.scuola_diretta)
        self.assertIn('pezzi automatici: sì (ordine diretto)', ev[-1]['righe'])
        self.run_(['usa automatico'])
        self.assertFalse(self.s.compito.scuola_diretta)
        self.run_(['usa automatico diretto', 'usa automatico accanto'])   # 'accanto' resta, come il predefinito
        self.assertFalse(self.s.compito.scuola_diretta)
        self.assertEqual(self.run_(['usa automatico altro'])[0]['tipo'], 'errore')
        self.run_(['usa automatico diretto', 'usa nessuno'])
        self.assertFalse(self.s.compito.scuola or self.s.compito.scuola_diretta)

    def test_fallimento_dice_le_fasi(self):
        self.somma_quadrati()
        ev = self.run_(['compito impossibile ingressi a b', 'esempio 1 2 -> 7', 'esempio 2 1 -> 1', 'esempio 3 5 -> 11',
                        'esempio 0 0 -> 4', 'esempio 4 4 -> 9', 'esempio 1 1 -> 3', 'esempio 5 2 -> 8',
                        'usa automatico', 'tempo 1', 'domande 0', 'cerca'])
        r = self.tipo(ev, 'nessuna_soluzione')
        if r:                                                        # se per caso esiste una formula, il test non dice nulla
            self.assertIn('fasi:', r[0]['motivo'])


def finestra_disponibile():
    try:
        import tkinter
        tkinter.Tk().destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(finestra_disponibile(), 'tkinter o display non disponibili')
class TestParallelo(Base):
    """Ricerca di usa automatico su più processi (dalla 0.7)."""

    def setUp(self):
        super().setUp()
        import parallelo
        self.par = parallelo
        self.addCleanup(parallelo.chiudi)
        self.run_(['compito somma_quadrati ingressi a b', 'controllo risultato = a*a + b*b',
                   'domande 0', 'tempo domanda 1', 'cerca', 'conferma'])

    def ipotenusa(self):
        return self.run_(['compito ipotenusa ingressi p q', 'controllo risultato^2 = p^2 + q^2',
                          'controllo risultato >= 0', 'intervallo 0 10', 'operazioni estese', 'memoria base',
                          'usa automatico', 'domande 0', 'tempo domanda 1', 'polinomi no', 'cerca'])

    def test_comando_processi(self):
        self.assertIn('1 (in sequenza)', self.run_(['processi'])[0]['messaggio'])
        self.assertEqual(self.run_(['processi 3'])[0]['tipo'], 'ok')
        self.assertEqual(self.s.processi, 3)
        for brutto in ('processi 0', 'processi 9', 'processi 2.5', 'processi a', 'processi 2 3'):
            self.assertEqual(self.run_([brutto])[0]['tipo'], 'errore', brutto)
        self.assertEqual(self.s.processi, 3)
        self.run_(['processi 1'])
        self.assertEqual(self.s.processi, 1)

    def test_predefinito(self):
        with np.load(QUI / 'dati' / 'rete13.npz') as z:
            nuova = Sessione(Memoria(Path(self.dir.name) / 'altra.json'), dict(z))
        self.assertEqual(nuova.processi, self.par.processi_predefiniti())
        self.assertIn(self.par.processi_predefiniti(), (1, 4))

    def test_ricerca_in_parallelo(self):
        from skynet import testo
        self.run_(['processi 3'])
        ev = self.ipotenusa()
        sol = self.tipo(ev, 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['stato']), ('sqrt(somma_quadrati(p, q))', 'superata'))
        self.assertEqual(sol['processi'], 3)
        self.assertIn('tempo reale', testo(sol))
        self.assertIn('3 processi', testo(sol))
        self.assertEqual(self.s.compito.pezzi_scelti, ['somma_quadrati'])
        self.assertIn((['somma_quadrati'], True), [(f['pezzi'], f['stop'].startswith('verific'))
                                                    for f in self.s.compito.diario['fasi']])
        self.assertIn('3 processi', ' '.join(self.run_(['mostra compito'])[0]['righe']))
        # dopo chiudi() i processi si riavviano da soli
        self.s.chiudi()
        sol = self.tipo(self.ipotenusa(), 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['processi']), ('sqrt(somma_quadrati(p, q))', 3))

    def test_compito_facile_in_parallelo(self):
        self.run_(['processi 3'])
        ev = self.run_(['compito somma ingressi a b', 'esempio 1 2 -> 3', 'esempio 4 -1 -> 3', 'esempio 0.5 2 -> 2.5',
                        'usa automatico', 'domande 0', 'cerca'])
        sol = self.tipo(ev, 'soluzione')[0]
        # dalla 0.7.2 (9 mosse) la ricerca semplice può arrivare dopo un processo con pezzi: conta la formula, non chi vince
        self.assertEqual(sol['formula'], '(a + b)')
        self.assertTrue(sol['origine'] == 'ricerca' or sol['origine'].startswith('ricerca con pezzi'), sol['origine'])

    def test_senza_processi_si_torna_in_sequenza(self):
        self.run_(['processi 3'])

        def guasto(n):
            raise OSError('non si avviano')
        originale = self.par.squadra
        self.par.squadra = guasto
        self.addCleanup(setattr, self.par, 'squadra', originale)
        sol = self.tipo(self.ipotenusa(), 'soluzione')[0]
        self.assertEqual((sol['formula'], sol['processi']), ('sqrt(somma_quadrati(p, q))', 1))

    def test_ricerca_senza_pezzi_non_cambia(self):
        # senza usa automatico la ricerca è quella di sempre, in un solo processo
        self.run_(['processi 3'])
        ev = self.run_(['compito somma ingressi a b', 'esempio 1 2 -> 3', 'esempio 4 -1 -> 3', 'esempio 0.5 2 -> 2.5',
                        'domande 0', 'cerca'])
        self.assertEqual(self.tipo(ev, 'soluzione')[0]['processi'], 1)


class TestFinestra(Base):
    def test_dialogo(self):
        import time, tkinter as tk
        import finestra
        r = tk.Tk()
        r.withdraw()
        f = finestra.Finestra(r, self.s, self.mem)

        def attendi():
            t0 = time.time()
            while (f.occupato or not f.coda.empty()) and time.time() - t0 < 60:
                r.update()
                time.sleep(0.02)
            r.update()
        f.ingresso.insert('1.0', '\n'.join(self.abs_base(['domande 1', 'cerca'])))
        f.invia_ingresso()
        attendi()
        self.assertEqual(str(f.risposta.cget('state')), 'normal')
        punto = self.s.compito.attesa['punto'][0]
        f.risposta.insert(0, repr(abs(punto)))
        f.rispondi()
        self.assertEqual(f.risposta.get(), '')
        attendi()
        testo = f.out.get('1.0', 'end')
        self.assertIn('SOLUZIONE fabs(x)', testo)
        self.assertEqual(str(f.risposta.cget('state')), 'disabled')
        r.destroy()


class TestSemplifica(unittest.TestCase):
    def test_regole(self):
        casi = {('-', ('abs', 'x0'), '0.0'): 'fabs(x0)', ('+', ('+', '0.5', '2.0'), 'x0'): '(2.5 + x0)',
                ('*', '1.0', ('floor', 'x1')): 'floor(x1)', ('-', '0.0', 'x0'): '(0.0 - x0)'}
        for t, atteso in casi.items():
            self.assertEqual(codice(semplifica(t)), atteso)


class TestStudente(unittest.TestCase):
    """Dalla 0.7.7: regolazioni e studente. Tutto in cartelle temporanee: non tocca regolazioni_skynet.json,
    l'archivio vero, il diario vero né la memoria."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.d = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def avvia(self, codice, reg=None):
        import subprocess, sys
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        env['SKYNET_REGOLAZIONI'] = str(self.d / 'nessuna.json')
        if reg is not None:
            (self.d / 'reg.json').write_text(json.dumps(reg), encoding='utf-8')
            env['SKYNET_REGOLAZIONI'] = str(self.d / 'reg.json')
        prog = self.d / 'prog.py'
        prog.write_text(codice, encoding='utf-8')
        p = subprocess.run([sys.executable, str(prog)], cwd=QUI, env=env, capture_output=True, text=True,
                           timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout.strip().splitlines()[-1])

    def test_predefiniti_uguali_al_codice(self):
        import regolazioni
        v = self.avvia('import sys, json\nsys.path.insert(0, %r)\nimport skynet, motore, scomposizione, parallelo\n'
                       'm = dict(skynet=skynet, motore=motore, scomposizione=scomposizione, parallelo=parallelo)\n'
                       'import regolazioni\nprint(json.dumps({"%%s.%%s" %% k: getattr(m[k[0]], k[1]) '
                       'for k in regolazioni.PREDEFINITI}))\n' % str(QUI))
        for (m, n), atteso in regolazioni.PREDEFINITI.items():
            got = v['%s.%s' % (m, n)]
            self.assertEqual(tuple(got) if isinstance(got, list) else got, atteso, (m, n))

    def test_regolazioni_arrivano_ai_processi_di_lavoro(self):
        codice = ('import sys, json\nsys.path.insert(0, %r)\nimport multiprocessing as mp\n'
                  'def leggi(q):\n    import motore, parallelo\n    q.put([motore.MOSSE, list(parallelo.RICETTA)])\n'
                  'if __name__ == "__main__":\n    ctx = mp.get_context("spawn")\n    q = ctx.Queue()\n'
                  '    p = ctx.Process(target=leggi, args=(q,))\n    p.start()\n    v = q.get(timeout=60)\n'
                  '    p.join()\n    print(json.dumps(v))\n' % str(QUI))
        self.assertEqual(self.avvia(codice, {'motore': {'MOSSE': 8}, 'parallelo': {'RICETTA': [2, 4, 0]}}),
                         [8, [2, 4, 0]])

    def test_file_non_ammesso_ignorato(self):
        import regolazioni
        self.assertTrue(regolazioni.controlla({'motore': {'MOSSE': 20}}))
        self.assertTrue(regolazioni.controlla({'motore': {'NUOVA': 1}}))
        self.assertTrue(regolazioni.controlla({'motore': {'QUOTA_SENZA_PEZZI': .5, 'QUOTA_TRE_PEZZI': .55}}))
        self.assertTrue(regolazioni.controlla({'parallelo': {'RICETTA': [0, 0, 0]}}))
        self.assertFalse(regolazioni.controlla({'motore': {'MOSSE': 10}, 'parallelo': {'RICETTA': [3, 6, 0]}}))
        p = self.d / 'guasto.json'
        p.write_text(json.dumps({'motore': {'MOSSE': 20, 'QUOTA_SENZA_PEZZI': .3}}), encoding='utf-8')
        dati, problema = regolazioni.leggi(p)
        self.assertEqual(dati, {})
        self.assertIn('MOSSE', problema)
        v = self.avvia('import sys, json\nsys.path.insert(0, %r)\nimport motore\nprint(json.dumps(motore.MOSSE))\n'
                       % str(QUI), {'motore': {'MOSSE': 20}})
        self.assertEqual(v, 9)

    def test_vicini_un_cambio_dentro_i_limiti(self):
        import regolazioni, studente
        vic = studente.vicini({})
        self.assertGreater(len(vic), 15)
        for testo, c in vic:
            self.assertFalse(regolazioni.controlla(c), testo)
            cambiate = [(m, n) for m in c for n in c[m]]
            self.assertEqual(len(cambiate), 1, testo)
        # dal limite non si esce: MOSSE 11 propone solo 10
        self.assertFalse([t for t, c in studente.vicini({'motore': {'MOSSE': 11}}) if 'MOSSE 11 -> 12' in t])
        self.assertTrue([t for t, c in studente.vicini({'motore': {'MOSSE': 11}}) if 'MOSSE 11 -> 10' in t])

    @staticmethod
    def prova(**tempi):
        """Una prova finta: compito -> tempo (None = non superato)."""
        return {c: dict(superato=t is not None, tempo=t if t is not None else 60., formula=None, motivo=None)
                for c, t in tempi.items()}

    def test_giudizio(self):
        import studente
        rif = [self.prova(a=1., b=2., c=None)] * 3
        self.assertFalse(studente.giudizio(rif, [self.prova(a=1., b=None, c=None)] * 3)['passa'])
        self.assertTrue(studente.giudizio(rif, [self.prova(a=1., b=2., c=3.)] * 3)['passa'])
        self.assertTrue(studente.giudizio(rif, [self.prova(a=.8, b=1.6, c=None)] * 3)['passa'])
        self.assertFalse(studente.giudizio(rif, [self.prova(a=.9, b=1.8, c=None)] * 3)['passa'])
        # più veloce in due prove su tre: non basta
        self.assertFalse(studente.giudizio(rif, [self.prova(a=.8, b=1.6, c=None)] * 2
                                           + [self.prova(a=1., b=2., c=None)])['passa'])
        # guadagna un compito ma il tempo totale cresce oltre il 20%
        lenta = [self.prova(a=40., b=40., c=3.)] * 3
        self.assertFalse(studente.giudizio(rif, lenta)['passa'])
        # un compito superato solo in 2 prove su 3 non conta come guadagnato
        self.assertFalse(studente.giudizio(rif, [self.prova(a=1., b=2., c=3.)] * 2
                                           + [self.prova(a=1., b=2., c=None)])['passa'])

    def test_adotta_tiene_le_ultime_5(self):
        import studente
        f, a = self.d / 'regolazioni_skynet.json', self.d / 'archivio'
        for m in (7, 8, 10, 11, 10, 8, 7):
            studente.adotta({'motore': {'MOSSE': m}}, f, a)
        self.assertEqual(len(studente.archiviate(a)), 5)
        self.assertEqual(studente.attiva(f), {'motore': {'MOSSE': 7}})
        self.assertEqual(json.loads(studente.archiviate(a)[-1].read_text(encoding='utf-8')),
                         {'motore': {'MOSSE': 8}})
        nome = studente.ripristina(f, a, self.d / 'scartate')
        self.assertEqual(studente.attiva(f), {'motore': {'MOSSE': 8}})
        self.assertEqual(len(studente.archiviate(a)), 4)
        self.assertNotIn(nome, [p.name for p in studente.archiviate(a)])

    def studente_finto(self, esito):
        """Uno studente con misure finte: esito(reg) -> prova. Niente sottoprocessi."""
        import studente

        class Finte(studente.Misure):
            def __init__(s):
                s.codice = 'finto'

            def prova(s, files, reg, i):
                return esito(reg)

        st = studente.Studente(banco=['finto.sky'], file=self.d / 'reg.json', archivio=self.d / 'archivio',
                               lavoro=self.d / 'lavoro', test=False, scrivi=lambda s: None)
        st.misure = Finte()
        return st

    def test_giro_adotta_solo_se_migliore(self):
        import studente
        # solo MOSSE 10 guadagna un compito; tutte le altre candidate sono uguali
        st = self.studente_finto(lambda reg: self.prova(
            a=1., b=2. if reg.get('motore', {}).get('MOSSE') == 10 else None))
        voci = st.studia(30)
        adottate = [v for v in voci if v['esito'] == 'adottata']
        self.assertEqual(len(adottate), 1)
        self.assertEqual(adottate[0]['cambio'], 'motore.MOSSE 9 -> 10')
        self.assertEqual(studente.attiva(st.file), {'motore': {'MOSSE': 10}})
        self.assertEqual(len(studente.archiviate(st.archivio)), 1)
        self.assertEqual(voci[-1]['esito'], 'nessuna candidata nuova')       # provate tutte: si ferma
        self.assertTrue(all(v['esito'] == 'respinta' for v in voci[:-1] if v is not adottate[0]),
                        [v['esito'] for v in voci])
        # una candidata già provata non si ripropone con lo stesso codice
        coppie = [(studente.chiave_reg(v['base']), studente.chiave_reg(v['candidata'])) for v in voci[:-1]]
        self.assertEqual(len(coppie), len(set(coppie)))

    def test_candidata_senza_guadagno_si_ferma_alla_prima_prova(self):
        chiamate = []

        def esito(reg):
            chiamate.append(json.dumps(reg, sort_keys=True))
            return self.prova(a=1., b=2.)
        st = self.studente_finto(esito)
        v = st.giro()
        self.assertEqual(v['esito'], 'respinta')
        self.assertEqual(v['giudizio']['prove_candidata'], 1)
        self.assertEqual(chiamate.count(json.dumps(v['candidata'], sort_keys=True)), 1)
        self.assertEqual(chiamate.count('{}'), 3)          # l'attiva si misura tutte e 3 le volte

    def test_ritorno_indietro(self):
        import studente
        studente.adotta({'motore': {'MOSSE': 10}}, self.d / 'reg.json', self.d / 'archivio')
        # ora (codice cambiato) l'attiva con MOSSE 10 perde un compito che la vecchia supera
        st = self.studente_finto(lambda reg: self.prova(
            a=1., b=None if reg.get('motore', {}).get('MOSSE') == 10 else 2.))
        self.assertIsNotNone(st.ritorno())
        self.assertEqual(studente.attiva(st.file), {})
        self.assertEqual(studente.archiviate(st.archivio), [])

    def test_serie_vera(self):
        """Una serie piccola eseguita davvero con skynet.py e una regolazione: esiti letti dall'uscita JSON."""
        import studente
        sky = self.d / 'piccola.sky'
        sky.write_text('\n'.join(['compito modulo ingressi x'] + ['esempio %d -> %d' % (v, abs(v))
                                  for v in (-3, -1, 0, 2, 5)] + ['verifica -2 -> 2', 'prova -7 -> 7', 'prova 4 -> 4',
                                  'domande 0', 'tempo 10', 'cerca']), encoding='utf-8')
        mem = self.d / 'memoria.json'
        r = studente.esegui_serie(sky, {'motore': {'MOSSE': 8}}, memoria=QUI / 'dati' / 'non_esiste.json'
                                  if False else self._memoria_vuota(mem))
        self.assertEqual(list(r), ['piccola:modulo'])
        self.assertTrue(r['piccola:modulo']['superato'])
        self.assertEqual(r['piccola:modulo']['formula'], 'fabs(x)')

    def _memoria_vuota(self, p):
        Memoria(p)
        if not p.exists():
            p.write_text(json.dumps({'versione': 1, 'soluzioni': []}), encoding='utf-8')
        return p


if __name__ == '__main__':
    unittest.main()
