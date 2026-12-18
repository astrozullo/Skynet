"""Scomposizione a gradini (dalla 0.7.3): un compito dato con un controllo si spezza in parti più piccole.

Con un controllo Skynet sa calcolare il risultato in qualunque punto (controllo.Proprieta.soluzione). Questo modulo usa
quei valori per riconoscere la forma del problema, provando su punti casuali dell'intervallo:
  - proporzionale a un ingresso:    y = x * g(resto)     (raddoppiando x raddoppia y)
  - inversamente proporzionale:     y = g(resto) / x     (solo con operazioni estese, che hanno la divisione)
  - somma con un ingresso:          y = g(resto) + x  oppure  g(resto) - x
  - somma di due parti separate:    y = G(A) + H(B), con A e B gruppi di ingressi disgiunti
  - termine misto (dalla 0.7.4, solo con 2 ingressi): y = G(a) + H(b) + k*a*b
    (verifica: y(a,b) + y(a',b') = y(a,b') + y(a',b); G(A) = y(A, b0), H(B) = y(a0, B) - y(a0, b0), base 0 o 1)
  - a tratti (dalla 0.7.5): y = se(x < s, G, H) con la soglia s su un solo ingresso x, uguale per ogni valore degli
    altri ingressi. Si cerca per prima: lungo x, per alcuni punti di base, un gomito o un salto nelle differenze terze
    allo stesso posto. I due lati diventano funzioni con dominio ristretto (Funzione.dominio) e si scompongono ancora.
    La soglia esatta si fissa dopo, quando i rami sono trovati (fissa_soglie).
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


GRIGLIA = 121           # punti lungo un ingresso per cercare una soglia (dalla 0.7.5)
BASI = 2               # punti di base degli altri ingressi
PICCO = 50.            # un gomito o salto: differenza terza almeno PICCO volte quelle vicine

import regolazioni     # dalla 0.7.7: manopole regolate dallo studente (regolazioni_skynet.json)
regolazioni.applica('scomposizione', globals())


class Funzione:
    """Una funzione di alcuni ingressi (indici 0..n-1 del compito), calcolata dal controllo. f(dict indice->valore).
    dominio (dalla 0.7.5): {indice: (minimo, massimo)} per gli ingressi ristretti a un lato di una soglia;
    vincoli (dalla 0.7.6): [(i, j, minimo, massimo)] con minimo <= x_i - x_j <= massimo (soglie fra due ingressi);
    fuori dal dominio o dai vincoli la funzione vale None. ristretta: lei o una funzione da cui è calcolata ha limiti."""
    def __init__(self, ingressi, f, dominio=None, vincoli=(), ristretta=False):
        self.ingressi, self.f = list(ingressi), f
        self.dominio = {i: d for i, d in (dominio or {}).items() if i in self.ingressi}
        self.vincoli = [v for v in vincoli if v[0] in self.ingressi and v[1] in self.ingressi]
        self.ristretta = bool(ristretta or self.dominio or self.vincoli or getattr(f, 'ristretta', False))

    def dentro(self, env):
        for i, (lo, hi) in self.dominio.items():
            if not lo <= env[i] <= hi:
                return False
        for i, j, lo, hi in self.vincoli:
            if not lo <= env[i] - env[j] <= hi:
                return False
        return True

    def __call__(self, env):
        return self.f(env) if self.dentro(env) else None

    def limiti(self, i, limiti):
        return self.dominio.get(i, limiti)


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


def _punti(ingressi, rng, limiti, k=None, dominio=None):
    k = PROVE if k is None else k          # letto qui: vale la regolazione dello studente (0.7.7)
    dominio = dominio or {}
    return [{a: float(rng.uniform(*dominio.get(a, limiti))) for a in ingressi} for _ in range(k)]


def _campioni(F, rng, limiti, k=None):
    """Punti casuali dove F è definita per dominio e vincoli (dalla 0.7.6). Senza vincoli come _punti."""
    k = PROVE if k is None else k
    if not F.vincoli:
        return _punti(F.ingressi, rng, limiti, k, F.dominio)
    out = []
    for _ in range(200 * k):
        p = {a: float(rng.uniform(*F.limiti(a, limiti))) for a in F.ingressi}
        if F.dentro(p):
            out.append(p)
            if len(out) == k:
                break
    return out


def _scansione(F, x, base, xs):
    """Tratti della griglia xs (lungo x, altri ingressi da base) con un picco, come coppie di indici, oppure None se la
    scansione non si può usare. Funzione ristretta (dalla 0.7.6): si usa il pezzo dove è definita, se è uno solo."""
    v = [F({**base, x: float(t)}) for t in xs]
    if not F.ristretta:
        if any(u is None or not np.isfinite(u) for u in v):
            return None
        return [(max(k0 - 1, 0), min(k1 + 4, GRIGLIA - 1)) for k0, k1 in _picchi(np.array(v))]
    idx = np.array([k for k, u in enumerate(v) if u is not None and np.isfinite(u)])
    if len(idx) < 30 or np.any(np.diff(idx) != 1):
        return None
    w = np.array([v[k] for k in idx])
    out = []
    for k0, k1 in _picchi(w):
        i0, i1 = idx[0] + max(k0 - 1, 0), idx[0] + min(k1 + 4, len(w) - 1)
        if i0 > idx[0] + 1 and i1 < idx[-1] - 1:          # al bordo del pezzo definito un picco può essere il bordo
            out.append((int(i0), int(i1)))
    return out


def _picchi(v):
    """Gruppi di indici della griglia dove le differenze terze di v hanno un picco (gomito o salto)."""
    d = np.abs(np.diff(v, 3))
    soglia = 1e-8 * (1. + np.abs(v).max())
    sospetti = []
    for k in range(len(d)):
        vicini = np.r_[d[max(k - 10, 0):max(k - 3, 0)], d[k + 4:k + 11]]
        if len(vicini) and d[k] > PICCO * np.median(vicini) + soglia:
            sospetti.append(k)
    gruppi = []
    for k in sospetti:
        if gruppi and k <= gruppi[-1][1] + 1:
            gruppi[-1][1] = k
        else:
            gruppi.append([k, k])
    return gruppi


def trova_soglia(F, rng, limiti):
    """Prima soglia su un solo ingresso: (x, a, b) con la soglia fra a e b (punti della griglia), oppure None.
    La soglia deve cadere nello stesso tratto della griglia per tutti i punti di base degli altri ingressi."""
    for x in F.ingressi:
        lo, hi = F.limiti(x, limiti)
        xs = np.linspace(lo, hi, GRIGLIA)
        altri = [a for a in F.ingressi if a != x]
        tratti = []
        for base in _punti(altri, rng, limiti, BASI, F.dominio):
            # [primo, ultimo] punto della griglia che contiene il picco, un punto di margine per parte
            t = _scansione(F, x, base, xs)
            if t is None:
                break
            tratti.append(t)
        if len(tratti) < BASI:
            continue
        for i0, i1 in tratti[0]:
            if i0 <= 1 or i1 >= GRIGLIA - 2:
                continue                      # ai bordi della griglia un picco può essere solo il bordo
            for altro in tratti[1:]:
                pari = [(j0, j1) for j0, j1 in altro if j0 <= i1 and i0 <= j1]
                if not pari:
                    break
                i0, i1 = min(i0, pari[0][0]), max(i1, pari[0][1])
            else:
                if altri and not _conferma(F, x, altri, xs, i0, i1, None, limiti):
                    continue                  # due basi vicine per caso: la soglia si sposta con un altro ingresso
                return x, None, float(xs[i0]), float(xs[i1])
    return soglia_relativa(F, rng, limiti)


def _conferma(F, x, altri, xs, i0, i1, j, limiti, quante=2):
    """Altre basi (generatore a parte, per non cambiare quello della scomposizione) devono avere il picco allo stesso
    posto (j None) o allo stesso x - x_j. Una base con la soglia fuori dalla griglia non conta."""
    rng = np.random.default_rng(99)
    ua, ub = xs[i0], xs[i1]
    for base in _punti(altri, rng, limiti, quante, F.dominio):
        off = 0. if j is None else base[j]
        t = _scansione(F, x, base, xs)
        if t is None:
            continue
        if j is not None and (ub + off < xs[2] or ua + off > xs[-3]):
            continue
        if not any(xs[k0] - off <= ub and ua <= xs[k1] - off for k0, k1 in t):
            return False
    return True


def soglia_relativa(F, rng, limiti, basi=4):
    """Dalla 0.7.6: soglia fra due ingressi, x < x_j + c con lo stesso c per tutte le basi che la vedono (almeno 2).
    Restituisce (x, j, ua, ub) con c fra ua e ub, oppure None."""
    if len(F.ingressi) < 2:
        return None
    for x in F.ingressi:
        lo, hi = F.limiti(x, limiti)
        xs = np.linspace(lo, hi, GRIGLIA)
        altri = [a for a in F.ingressi if a != x]
        scans = [(b, _scansione(F, x, b, xs)) for b in _punti(altri, rng, limiti, basi, F.dominio)]
        scans = [(b, t) for b, t in scans if t is not None]
        for j in altri:
            for n0, (b0, t0) in enumerate(scans):
                for i0, i1 in t0:
                    if i0 <= 1 or i1 >= GRIGLIA - 2:
                        continue
                    ua, ub = xs[i0] - b0[j], xs[i1] - b0[j]
                    conferme, ok = 1, True
                    for n1, (b1, t1) in enumerate(scans):
                        if n1 == n0 or ub + b1[j] < xs[2] or ua + b1[j] > xs[-3]:
                            continue          # la stessa base, o la soglia cadrebbe fuori dalla griglia
                        pari = [(k0, k1) for k0, k1 in t1 if xs[k0] - b1[j] <= ub and ua <= xs[k1] - b1[j]]
                        if not pari:
                            ok = False
                            break
                        k0, k1 = pari[0]
                        ua, ub = min(ua, xs[k0] - b1[j]), max(ub, xs[k1] - b1[j])
                        conferme += 1
                    if ok and conferme >= 2:
                        return x, j, float(ua), float(ub)
    return None


def prova_forma(F, rng, limiti, diviso=True):
    """Prima forma riconosciuta: (tipo, dati) oppure None."""
    P = _campioni(F, rng, limiti)
    base = [F(p) for p in P]
    if len(P) < PROVE or any(b is None for b in base):
        return None
    # Dalla 0.7.6: con un vincolo x_i - x_j il dominio non è un prodotto: niente forme che separano x_i da x_j.
    legati = {i for v in F.vincoli for i in v[:2]}
    for x in F.ingressi:
        if x in legati:
            continue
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
            if any((i in A) != (j in A) for i, j, _, _ in F.vincoli):
                continue
            Q = _campioni(F, rng, limiti)
            if len(Q) < len(P):
                continue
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
    if n == 2 and not F.vincoli:                        # termine misto (dalla 0.7.4): f = G(a) + H(b) + k*a*b
        a, b = F.ingressi
        z = F({a: 0., b: 0.})
        if z is not None:
            ks = []
            for p in _campioni(F, rng, limiti):
                u, ga, hb = F(p), F({a: p[a], b: 0.}), F({a: 0., b: p[b]})
                if None in (u, ga, hb) or p[a] * p[b] == 0:
                    return None
                ks.append((u - ga - hb + z) / (p[a] * p[b]))
            if ks[0] != 0 and all(_vicini(k, ks[0]) for k in ks):
                return ('misto', (a, b, ks[0]))
    return None


def scomponi(F, rng, limiti, diviso=True, profondita=0, tratti=True):
    """Albero: ('gradino', F) | ('per'|'diviso'|'piu'|'meno', x, sotto) | ('somma', sotto_A, sotto_B) | ('costante', v)
    | ('tratti', x, a, b, sotto_sinistra, sotto_destra, F, info) (dalla 0.7.5; info si riempie in fissa_soglie)."""
    if not F.ingressi:
        v = F({})
        return ('costante', v) if v is not None else ('gradino', F)
    if profondita > PROFONDITA:
        return ('gradino', F)
    if tratti:
        s = trova_soglia(F, rng, limiti)
        if s is not None:
            x, j, a, b = s
            sx, dx, _ = _lati(F, x, j, a, b, limiti)
            return ('tratti', x, a, b, scomponi(sx, rng, limiti, diviso, profondita + 1, tratti),
                    scomponi(dx, rng, limiti, diviso, profondita + 1, tratti), F, {'rel': j})
    forma = prova_forma(F, rng, limiti, diviso)
    if forma is None:
        return ('gradino', F)
    tipo, dati = forma
    if tipo in ('per', 'diviso', 'piu', 'meno'):
        x = dati

        lo, hi = F.limiti(x, limiti)
        r = 1. if lo <= 1. <= hi else float('%.3g' % (.5 * (lo + hi)))   # dalla 0.7.5: x = 1 solo se è nel dominio

        def g(env, F=F, x=x, tipo=tipo, r=r):
            v = F({**env, x: r})                       # g non dipende da x: la si calcola con x = r (di solito 1)
            if v is None:
                return None
            return {'per': v / r, 'diviso': v * r, 'piu': v - r, 'meno': v + r}[tipo]
        return (tipo, x, scomponi(Funzione([a for a in F.ingressi if a != x], g, F.dominio, F.vincoli, F.ristretta), rng, limiti, diviso,
                                  profondita + 1, tratti))
    if tipo == 'misto':
        a, b, k = dati

        def Ga(env, F=F, b=b):
            return F({**env, b: 0.})

        def Hb(env, F=F, a=a):
            u, w = F({**env, a: 0.}), F({a: 0., b: 0.})
            return None if u is None or w is None else u - w
        return ('misto', scomponi(Funzione([a], Ga, F.dominio, F.vincoli, F.ristretta), rng, limiti, diviso, profondita + 1, tratti),
                scomponi(Funzione([b], Hb, F.dominio, F.vincoli, F.ristretta), rng, limiti, diviso, profondita + 1, tratti), k, a, b)
    A, B, b0 = dati

    def G(env, F=F, B=B, b0=b0):
        return F({**env, **{b: b0 for b in B}})

    def H(env, F=F, A=A, B=B, b0=b0):
        u, w = F({**{a: b0 for a in A}, **env}), F({**{a: b0 for a in A}, **{b: b0 for b in B}})
        return None if u is None or w is None else u - w
    return ('somma', scomponi(Funzione(A, G, F.dominio, F.vincoli, F.ristretta), rng, limiti, diviso, profondita + 1, tratti),
            scomponi(Funzione(B, H, F.dominio, F.vincoli, F.ristretta), rng, limiti, diviso, profondita + 1, tratti))


def _lati(F, x, j, a, b, limiti):
    """Le parti di F a sinistra, a destra e nel buco di una soglia (u = x, o u = x - x_j, fra a e b)."""
    if j is None:
        lo, hi = F.limiti(x, limiti)
        return tuple(Funzione(F.ingressi, F, {**F.dominio, x: d}, F.vincoli, F.ristretta)
                     for d in ((lo, a), (b, hi), (a, b)))
    return tuple(Funzione(F.ingressi, F, F.dominio, F.vincoli + [(x, j, u, w)], True)
                 for u, w in ((-np.inf, a), (b, np.inf), (a, b)))


def gradini(albero):
    if albero[0] == 'gradino':
        return [albero[1]]
    if albero[0] == 'costante':
        return []
    if albero[0] in ('somma', 'misto'):
        return gradini(albero[1]) + gradini(albero[2])
    if albero[0] == 'tratti':
        return gradini(albero[4]) + gradini(albero[5])
    return gradini(albero[2])


def descrivi(albero, nomi):
    t = albero[0]
    if t == 'gradino':
        return 'gradino(%s)' % ', '.join(nomi[i] for i in albero[1].ingressi)
    if t == 'costante':
        return '%.12g' % albero[1]
    if t == 'tratti':
        x, a, b, sx, dx, _, info = albero[1:]
        if 'solo' in info:
            return descrivi(sx if info['solo'] == 'sinistra' else dx, nomi)
        j = info.get('rel')
        rif = '' if j is None else nomi[j]
        if 'soglia' in info:
            c = info['soglia']
            dx_ = ('%.12g' % c) if j is None else (rif if c == 0 else '%s + %.12g' % (rif, c))
            cond = '%s %s %s' % (nomi[x], '<' if info['uguale_a_destra'] else '<=', dx_)
        elif j is None:
            cond = '%s < soglia fra %.6g e %.6g' % (nomi[x], a, b)
        else:
            cond = '%s - %s < soglia fra %.6g e %.6g' % (nomi[x], rif, a, b)
        return 'se(%s, %s, %s)' % (cond, descrivi(sx, nomi), descrivi(dx, nomi))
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
    if t == 'tratti':
        x, a, b, sx, dx, _, info = albero[1:]
        if info.get('solo') == 'sinistra':
            return ricomponi(sx, formule)
        if info.get('solo') == 'destra':
            return ricomponi(dx, formule)
        s, v = str(info['soglia'] + 0.), 'x%d' % x
        if info.get('rel') is not None:                  # dalla 0.7.6: soglia fra due ingressi, x < x_j + c
            s = 'x%d' % info['rel'] if info['soglia'] == 0 else ('+', 'x%d' % info['rel'], s)
        if info['uguale_a_destra']:                    # x < s: sinistra; x >= s: destra
            return ('if', ('<', v, s), ricomponi(sx, formule), ricomponi(dx, formule))
        return ('if', ('<', s, v), ricomponi(dx, formule), ricomponi(sx, formule))   # x <= s: sinistra
    if t == 'somma':
        return ('+', ricomponi(albero[1], formule), ricomponi(albero[2], formule))
    if t == 'misto':
        k = str(float('%.12g' % albero[3]) + 0.)
        return ('+', ('+', ricomponi(albero[1], formule), ricomponi(albero[2], formule)),
                ('*', ('*', k, 'x%d' % albero[4]), 'x%d' % albero[5]))
    return ({'per': '*', 'diviso': '/', 'piu': '+', 'meno': '-'}[t], ricomponi(albero[2], formule), 'x%d' % albero[1])


# ---------------------------------------------------------------- soglie (dalla 0.7.5)
def _uguale(u, v):
    return u is not None and v is not None and np.isfinite(v) and abs(u - v) <= 1e-9 * (1. + abs(u))


def fissa_soglie(albero, formule, valuta, rng, limiti):
    """Dopo aver trovato i gradini fissa ogni soglia: valuta(formula, env) dà il valore di una formula del compito intero
    in un punto {indice: valore}. Riempie info di ogni nodo 'tratti'. Restituisce False se una soglia non torna
    (allora la scomposizione non vale e si fa la ricerca normale)."""
    t = albero[0]
    if t in ('gradino', 'costante'):
        return True
    if t in ('somma', 'misto'):
        return fissa_soglie(albero[1], formule, valuta, rng, limiti) and fissa_soglie(albero[2], formule, valuta, rng, limiti)
    if t != 'tratti':
        return fissa_soglie(albero[2], formule, valuta, rng, limiti)
    x, a, b, sx, dx, F, info = albero[1:]
    if not (fissa_soglie(sx, formule, valuta, rng, limiti) and fissa_soglie(dx, formule, valuta, rng, limiti)):
        return False
    fs, fd = ricomponi(sx, formule), ricomponi(dx, formule)
    j = info.get('rel')
    lato_sx, lato_dx, _ = _lati(F, x, j, a, b, limiti)
    # Soglia finta: un ramo spiega anche l'altro lato.
    for nome, f, lato in (('sinistra', fs, lato_dx), ('destra', fd, lato_sx)):
        P = _campioni(lato, rng, limiti, 20)
        if P and all(_uguale(F(p), valuta(f, p)) for p in P):
            info['solo'] = nome
            return True
    basi = _punti([i for i in F.ingressi if i != x], rng, limiti, 3, F.dominio)
    base = basi[0]
    off = lambda q: 0. if j is None else q[j]            # u = x - off: la soglia è su u
    punto = lambda q, u: {**q, x: u + off(q)}
    sinistra = lambda u, base=base: _uguale(F(punto(base, u)), valuta(fs, punto(base, u)))
    destra = lambda u, base=base: _uguale(F(punto(base, u)), valuta(fd, punto(base, u)))
    if not (sinistra(a) and destra(b)):
        return False
    u, w = a, b
    for _ in range(200):                          # bisezione fino a due numeri macchina adiacenti
        m = .5 * (u + w)
        if m in (u, w):
            break
        l, r = sinistra(m), destra(m)
        if l and r:                               # i rami coincidono qui (soglia senza salto): basta così
            u = w = m
            break
        if l:
            u = m
        elif r:
            w = m
        else:
            return False
    s = .5 * (u + w)

    def coerente(c):
        d = 1e-7 * (1. + abs(c))
        for q in basi:
            for p, f in ((c - d, fs), (c + d, fd)):
                env = punto(q, p)
                if not _uguale(F(env), valuta(f, env)):
                    return False
        return True
    for cifre in range(-6, 18):                     # decimali: prima i numeri più corti (100, 9.5, 0 e non -4e-61)
        c = float(round(s, cifre)) + 0.
        if a < c < b and coerente(c):
            break
    else:
        return False
    l = all(_uguale(F(punto(q, c)), valuta(fs, punto(q, c))) for q in basi)
    r = all(_uguale(F(punto(q, c)), valuta(fd, punto(q, c))) for q in basi)
    if not (l or r):
        return False
    info['soglia'], info['uguale_a_destra'] = c, r
    return True


def punti_ai_lati(albero, rng, limiti, k=20):
    """Punti {indice: valore} da entrambi i lati di ogni soglia dell'albero (per controllare una formula senza soglie)."""
    out = []
    if albero[0] == 'tratti':
        x, a, b, sx, dx, F, info = albero[1:]
        for lato in _lati(F, x, info.get('rel'), a, b, limiti):
            out += [p for p in _campioni(lato, rng, limiti, k) if F(p) is not None]
        out += punti_ai_lati(sx, rng, limiti, k) + punti_ai_lati(dx, rng, limiti, k)
    elif albero[0] in ('somma', 'misto'):
        out += punti_ai_lati(albero[1], rng, limiti, k) + punti_ai_lati(albero[2], rng, limiti, k)
    elif albero[0] in ('per', 'diviso', 'piu', 'meno'):
        out += punti_ai_lati(albero[2], rng, limiti, k)
    return out
