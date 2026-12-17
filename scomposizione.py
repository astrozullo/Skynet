"""Scomposizione a gradini (dalla 0.7.3): un compito dato con un controllo si spezza in parti più piccole.

Con un controllo Skynet sa calcolare il risultato in qualunque punto (controllo.Proprieta.soluzione). Questo modulo usa
quei valori per riconoscere la forma del problema, provando su punti casuali dell'intervallo:
  - proporzionale a un ingresso:    y = x * g(resto)     (raddoppiando x raddoppia y)
  - inversamente proporzionale:     y = g(resto) / x     (solo con operazioni estese, che hanno la divisione)
  - somma con un ingresso:          y = g(resto) + x  oppure  g(resto) - x
  - somma di due parti separate:    y = G(A) + H(B), con A e B gruppi di ingressi disgiunti
  - termine misto (dalla 0.7.4, solo con 2 ingressi): y = G(a) + H(b) + k*a*b
    (verifica: y(a,b) + y(a',b') = y(a,b') + y(a',b); G(A) = y(A, b0), H(B) = y(a0, B) - y(a0, b0), base 0 o 1)
Si ripete sulle parti; quelle senza altra forma riconoscibile («gradini») Skynet le cerca come compiti normali.
Le prove di forma sono solo un indizio: la formula ricomposta passa poi dalla controprova di Skynet come ogni altra.
Provata il 17/12/2026 (prova_scomposizione.py): 5 compiti su 7 contro 3 senza scomposizione, nessuno perso.
Niente rete, solo numpy.
"""
import itertools
import numpy as np

TOLL = 1e-9
PROVE = 6              # punti casuali per ogni prova di forma
PROFONDITA = 8


class Funzione:
    """Una funzione di alcuni ingressi (indici 0..n-1 del compito), calcolata dal controllo. f(dict indice->valore)."""
    def __init__(self, ingressi, f):
        self.ingressi, self.f = list(ingressi), f

    def __call__(self, env):
        return self.f(env)


def oracolo(proprieta, n):
    cache = {}

    def f(env):
        p = tuple(float(env[i]) for i in range(n))
        if p not in cache:
            cache[p] = proprieta.soluzione(p)[0]
        return cache[p]
    return Funzione(range(n), f)


def _vicini(a, b):
    return a is not None and b is not None and abs(a - b) <= TOLL * (1. + abs(b))


def _punti(ingressi, rng, limiti, k=PROVE):
    return [{a: float(v) for a, v in zip(ingressi, rng.uniform(*limiti, len(ingressi)))} for _ in range(k)]


def prova_forma(F, rng, limiti, diviso=True):
    """Prima forma riconosciuta: (tipo, dati) oppure None."""
    P = _punti(F.ingressi, rng, limiti)
    base = [F(p) for p in P]
    if any(b is None for b in base):
        return None
    for x in F.ingressi:
        doppi = [F({**p, x: 2 * p[x]}) for p in P]
        piu = [F({**p, x: p[x] + 1}) for p in P]
        if all(b != 0 for b in base) and all(_vicini(d, 2 * b) for d, b in zip(doppi, base)):
            return ('per', x)
        if diviso and all(b != 0 for b in base) and all(_vicini(d, .5 * b) for d, b in zip(doppi, base)):
            return ('diviso', x)
        if all(_vicini(q, b + 1) for q, b in zip(piu, base)):
            return ('piu', x)
        if all(_vicini(q, b - 1) for q, b in zip(piu, base)):
            return ('meno', x)
    n = len(F.ingressi)
    for r in range(1, n // 2 + 1):
        for A in itertools.combinations(F.ingressi, r):
            B = [a for a in F.ingressi if a not in A]
            if r * 2 == n and A[0] != F.ingressi[0]:
                continue                                    # ogni divisione una volta sola
            Q = _punti(F.ingressi, rng, limiti)
            ok = True
            for p, q in zip(P, Q):
                ab, a2b2 = F(p), F(q)
                ab2 = F({**{a: p[a] for a in A}, **{b: q[b] for b in B}})
                a2b = F({**{a: q[a] for a in A}, **{b: p[b] for b in B}})
                if None in (ab, a2b2, ab2, a2b) or not _vicini(ab + a2b2, ab2 + a2b):
                    ok = False
                    break
            if ok:
                for b0 in (0., 1.):
                    if F({**{a: b0 for a in A}, **{b: b0 for b in B}}) is not None:
                        return ('somma', (list(A), B, b0))
    if n == 2:                                          # termine misto (dalla 0.7.4): f = G(a) + H(b) + k*a*b
        a, b = F.ingressi
        z = F({a: 0., b: 0.})
        if z is not None:
            ks = []
            for p in _punti(F.ingressi, rng, limiti):
                u, ga, hb = F(p), F({a: p[a], b: 0.}), F({a: 0., b: p[b]})
                if None in (u, ga, hb) or p[a] * p[b] == 0:
                    return None
                ks.append((u - ga - hb + z) / (p[a] * p[b]))
            if ks[0] != 0 and all(_vicini(k, ks[0]) for k in ks):
                return ('misto', (a, b, ks[0]))
    return None


def scomponi(F, rng, limiti, diviso=True, profondita=0):
    """Albero: ('gradino', F) | ('per'|'diviso'|'piu'|'meno', x, sotto) | ('somma', sotto_A, sotto_B) | ('costante', v)."""
    if not F.ingressi:
        v = F({})
        return ('costante', v) if v is not None else ('gradino', F)
    if profondita > PROFONDITA:
        return ('gradino', F)
    forma = prova_forma(F, rng, limiti, diviso)
    if forma is None:
        return ('gradino', F)
    tipo, dati = forma
    if tipo in ('per', 'diviso', 'piu', 'meno'):
        x = dati

        def g(env, F=F, x=x, tipo=tipo):
            v = F({**env, x: 1.})                      # g non dipende da x: la si calcola con x = 1
            if v is None:
                return None
            return {'per': v, 'diviso': v, 'piu': v - 1., 'meno': v + 1.}[tipo]
        return (tipo, x, scomponi(Funzione([a for a in F.ingressi if a != x], g), rng, limiti, diviso, profondita + 1))
    if tipo == 'misto':
        a, b, k = dati

        def Ga(env, F=F, b=b):
            return F({**env, b: 0.})

        def Hb(env, F=F, a=a):
            u, w = F({**env, a: 0.}), F({a: 0., b: 0.})
            return None if u is None or w is None else u - w
        return ('misto', scomponi(Funzione([a], Ga), rng, limiti, diviso, profondita + 1),
                scomponi(Funzione([b], Hb), rng, limiti, diviso, profondita + 1), k, a, b)
    A, B, b0 = dati

    def G(env, F=F, B=B, b0=b0):
        return F({**env, **{b: b0 for b in B}})

    def H(env, F=F, A=A, B=B, b0=b0):
        u, w = F({**{a: b0 for a in A}, **env}), F({**{a: b0 for a in A}, **{b: b0 for b in B}})
        return None if u is None or w is None else u - w
    return ('somma', scomponi(Funzione(A, G), rng, limiti, diviso, profondita + 1),
            scomponi(Funzione(B, H), rng, limiti, diviso, profondita + 1))


def gradini(albero):
    if albero[0] == 'gradino':
        return [albero[1]]
    if albero[0] == 'costante':
        return []
    if albero[0] in ('somma', 'misto'):
        return gradini(albero[1]) + gradini(albero[2])
    return gradini(albero[2])


def descrivi(albero, nomi):
    t = albero[0]
    if t == 'gradino':
        return 'gradino(%s)' % ', '.join(nomi[i] for i in albero[1].ingressi)
    if t == 'costante':
        return '%.12g' % albero[1]
    if t == 'somma':
        return '(%s + %s)' % (descrivi(albero[1], nomi), descrivi(albero[2], nomi))
    if t == 'misto':
        return '(%s + %s + %.12g*%s*%s)' % (descrivi(albero[1], nomi), descrivi(albero[2], nomi), albero[3],
                                            nomi[albero[4]], nomi[albero[5]])
    return '(%s %s %s)' % (descrivi(albero[2], nomi), {'per': '*', 'diviso': '/', 'piu': '+', 'meno': '-'}[t], nomi[albero[1]])


def ricomponi(albero, formule):
    """Albero di Skynet (variabili x0..) dalle formule dei gradini: formule[id(F)] è l'albero del gradino,
    già scritto con le variabili del compito intero."""
    t = albero[0]
    if t == 'gradino':
        return formule[id(albero[1])]
    if t == 'costante':
        return str(float('%.12g' % albero[1]) + 0.)
    if t == 'somma':
        return ('+', ricomponi(albero[1], formule), ricomponi(albero[2], formule))
    if t == 'misto':
        k = str(float('%.12g' % albero[3]) + 0.)
        return ('+', ('+', ricomponi(albero[1], formule), ricomponi(albero[2], formule)),
                ('*', ('*', k, 'x%d' % albero[4]), 'x%d' % albero[5]))
    return ({'per': '*', 'diviso': '/', 'piu': '+', 'meno': '-'}[t], ricomponi(albero[2], formule), 'x%d' % albero[1])
