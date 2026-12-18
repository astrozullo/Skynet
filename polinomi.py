"""Skynet 0.7.8: formule polinomiali e razionali ricavate dai punti con l'algebra lineare.

Un meccanismo generale, non una forma per compito (vedi risultati/CRITERI_POLINOMI.md). Famiglie, in ordine di incognite:
- P: polinomio negli ingressi di grado fino a GRADO_MAX (sempre);
- P/Q: rapporto di polinomi, Q di grado 1..GRADO_DEN (solo con operazioni estese: divide per gli ingressi);
- sqrt(P/Q) e sqrt(P): stessa cosa sul quadrato del risultato (solo con operazioni estese).
Per ogni famiglia i coefficienti si ricavano con i minimi quadrati (per P/Q: f*Q - P = 0, lineare nei coefficienti, con
un coefficiente di Q fissato a 1). La famiglia vale solo se torna esatta su tutti i punti, che devono essere almeno
MARGINE più delle incognite, e se la soluzione è unica. Poi si tolgono i termini trascurabili, si rifà il conto sui
termini rimasti e si riconosce ogni coefficiente come razionale semplice per 1, K o K*K (K: le costanti date e pi greco);
quelli non riconosciuti restano decimali (il più corto che torna) e si dice.
Solo numpy e la libreria standard; nessuna rete.
"""
import itertools, math
from fractions import Fraction
from time import perf_counter
import numpy as np

GRADO_MAX = 4          # grado massimo del numeratore
GRADO_DEN = 2          # grado massimo del denominatore (P/Q, solo con operazioni estese)
MAX_INCOGNITE = 90
MARGINE = 3            # punti in più delle incognite, che fanno da controllo
TOLL = 1e-9            # residuo massimo, relativo al valore più grande
TOLL_TERMINE = 1e-10   # termine trascurabile: contributo relativo sotto questa soglia
TOLL_RANGO = 1e-12     # valori singolari (colonne normalizzate) sotto questa soglia: soluzione non unica
MAX_DENOMINATORE = 24
MAX_NUMERATORE = 100000
MAX_TERMINI = 12       # oltre, la formula sarebbe illeggibile: la si lascia alle altre strade
PI = math.pi


# ---------------------------------------------------------------- basi di monomi
def monomi(n, d):
    """Esponenti dei monomi in n ingressi di grado da 0 a d, in ordine di grado."""
    out = []
    for k in range(d + 1):
        for c in itertools.combinations_with_replacement(range(n), k):
            e = [0] * n
            for v in c:
                e[v] += 1
            out.append(tuple(e))
    return out


def colonne(X, mon):
    """Valori dei monomi sui punti: matrice punti x monomi."""
    N = X.shape[1]
    A = np.empty((N, len(mon)))
    for j, e in enumerate(mon):
        col = np.ones(N)
        for v, k in enumerate(e):
            if k:
                col = col * X[v] ** k
        A[:, j] = col
    return A


def incognite(n, dp, dq):
    m = lambda d: math.comb(n + d, d)
    return m(dp) + (m(dq) - 1 if dq else 0)


def famiglie(n, esteso):
    """(k, dp, dq): il risultato alla k (1 o 2) è P di grado dp diviso Q di grado dq (dq = 0: nessun denominatore)."""
    fam = [(1, dp, 0) for dp in range(GRADO_MAX + 1)]
    if esteso:
        fam += [(1, dp, dq) for dq in range(1, GRADO_DEN + 1) for dp in range(GRADO_MAX + 1)]
        fam += [(2, dp, dq) for dq in range(GRADO_DEN + 1) for dp in range(1, GRADO_MAX + 1)]
    fam = [f for f in fam if incognite(n, f[1], f[2]) <= MAX_INCOGNITE]
    return sorted(fam, key=lambda f: (incognite(n, f[1], f[2]), f[0], f[2]))


# ---------------------------------------------------------------- minimi quadrati esatti
def _minimi(A, b):
    """Minimi quadrati con le colonne normalizzate. None se la soluzione non è unica o il residuo non è nullo."""
    if A.shape[1] == 0:
        return np.zeros(0) if np.max(np.abs(b)) <= TOLL * max(np.max(np.abs(b)), 1e-300) else None
    nrm = np.linalg.norm(A, axis=0)
    if not np.all(np.isfinite(nrm)) or np.any(nrm == 0):
        return None
    An = A / nrm
    z, _, rango, s = np.linalg.lstsq(An, b, rcond=None)
    if rango < A.shape[1] or s[-1] < TOLL_RANGO * s[0]:
        return None
    c = z / nrm
    scala = max(np.max(np.abs(b)), 1e-300)
    if not np.max(np.abs(A @ c - b)) <= TOLL * scala:
        return None
    return c


def _risolvi(t, Mp, Mq, piv):
    """Coefficienti di P (colonne Mp) e Q (colonne Mq, il coefficiente piv di Q vale 1) con P = t*Q sui punti."""
    if Mq is None:
        c = _minimi(Mp, t)
        return None if c is None else (c, np.ones(1))
    altre = [j for j in range(Mq.shape[1]) if j != piv]
    A = np.hstack([Mp, -t[:, None] * Mq[:, altre]])
    c = _minimi(A, t * Mq[:, piv])
    if c is None:
        return None
    q = np.empty(Mq.shape[1])
    q[piv], q[altre] = 1., c[Mp.shape[1]:]
    return c[:Mp.shape[1]], q


def _pivot(t, Mp, Mq):
    """Monomi di Q da fissare a 1, i più probabili prima (dal nucleo di [Mp, -t*Mq])."""
    A = np.hstack([Mp, -t[:, None] * Mq])
    nrm = np.linalg.norm(A, axis=0)
    if not np.all(np.isfinite(nrm)) or np.any(nrm == 0):
        return []
    s, Vt = np.linalg.svd(A / nrm, full_matrices=False)[1:]
    if s[-1] > 1e-7 * s[0]:
        return []                                   # nessun nucleo: la famiglia non torna
    q = np.abs(Vt[-1, Mp.shape[1]:])
    ordine = np.argsort(-q, kind='stable')
    return [int(j) for j in ordine[:3] if q[j] > 1e-6 * q.max()]


def adatta(X, t, dp, dq):
    """Polinomi P (grado dp) e Q (grado dq, o None) esatti sui punti, con i termini trascurabili tolti.
    Restituisce (P, Q) come dizionari {esponenti: coefficiente}, oppure None."""
    n = X.shape[0]
    mp, mq = monomi(n, dp), (monomi(n, dq) if dq else [tuple([0] * n)])
    Mp, Mq = colonne(X, mp), (colonne(X, mq) if dq else None)
    pivot = _pivot(t, Mp, Mq) if dq else [0]
    for piv in pivot:
        r = _risolvi(t, Mp, Mq, piv)
        if r is None:
            continue
        p, q = r
        # termini trascurabili: contributo (coefficiente per norma della colonna) piccolo rispetto al più grande
        cp = np.abs(p) * np.linalg.norm(Mp, axis=0)
        sp = [j for j in range(len(mp)) if cp[j] > TOLL_TERMINE * cp.max()] if cp.size and cp.max() > 0 else []
        if dq:
            cq = np.abs(q) * np.linalg.norm(Mq, axis=0)
            sq = [j for j in range(len(mq)) if cq[j] > TOLL_TERMINE * cq.max() or j == piv]
        else:
            sq = [0]
        if len(sp) + len(sq) - 1 > MAX_TERMINI:
            return None
        if not sp:
            return None                                 # risultato nullo: lo trova la ricerca
        # di nuovo, solo sui termini rimasti: coefficienti più precisi
        Mq2 = Mq[:, sq] if dq else None
        r = _risolvi(t, Mp[:, sp], Mq2, sq.index(piv) if dq else 0)
        if r is None:
            continue
        p, q = r
        P = {mp[j]: float(v) for j, v in zip(sp, p)}
        Q = {mq[j]: float(v) for j, v in zip(sq, q)} if dq else {mq[0]: 1.}
        return P, Q
    return None


# ---------------------------------------------------------------- costanti riconosciute
def _foglia(v):
    return str(float(v) + 0.)


def _razionale(v):
    """Razionale semplice uguale a v (a meno di 1e-9 relativo), oppure None."""
    if not math.isfinite(v) or v == 0:
        return Fraction(0) if v == 0 else None
    r = Fraction(v).limit_denominator(MAX_DENOMINATORE)
    if r == 0 or abs(r.numerator) > MAX_NUMERATORE or abs(float(r) - v) > 1e-9 * abs(v):
        return None
    return r


def basi(costanti):
    """Costanti con cui riconoscere i coefficienti: (valore, albero, nome). Prima 1, poi K, poi K*K."""
    noti = []
    for K, nome in [(float(k), 'data') for k in costanti] + [(PI, 'pi greco')]:
        if K == 0 or not math.isfinite(K) or _razionale(K) is not None:
            continue                                  # i razionali semplici non servono come base
        if any(abs(K - v) <= 1e-12 * abs(v) for v, _, _ in noti):
            continue
        noti.append((K, [_foglia(K)], '%s (%s)' % (_foglia(K), nome)))
    # l'albero di una base è una lista di fattori: a parte, così la semplificazione non li fonde in un decimale
    return ([(1., [], None)] + noti +
            [(K * K, s + s, '%s al quadrato' % d) for K, s, d in noti])


def riconosci(v, B):
    """(razionale, base) con v = razionale * valore della base, oppure None."""
    for base in B:
        r = _razionale(v / base[0])
        if r is not None and r != 0:
            return r, base
    return None


# ---------------------------------------------------------------- scrittura
def _prodotto(fattori):
    fattori = [f for f in fattori if f is not None]
    if not fattori:
        return None
    t = fattori[0]
    for f in fattori[1:]:
        t = ('*', t, f)
    return t


def _monomio(e):
    return _prodotto(['x%d' % v for v, k in enumerate(e) for _ in range(k)])


def _decimale_esatto(r):
    """Il razionale r scritto come decimale breve, se è esatto (denominatore fatto di 2 e di 5), altrimenti None."""
    d = r.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d != 1:
        return None
    s = _foglia(float(r))
    return s if Fraction(s) == r else None


def _ordine(e):
    return (-sum(e), tuple(-k for k in e))


def _somma(termini):
    """termini: lista di (segno, albero). Il primo positivo, se c'è, va davanti."""
    termini = sorted(termini, key=lambda st: st[0] < 0)
    s, t = termini[0]
    out = t if s > 0 else ('-', '0.0', t)
    for s, t in termini[1:]:
        out = ('+' if s > 0 else '-', out, t)
    return out


def scrivi_polinomio(P, B, cifre):
    """Albero del polinomio {esponenti: coefficiente}; ogni coefficiente riconosciuto se possibile, altrimenti un decimale
    con 'cifre' cifre significative. Restituisce (albero, descrizioni delle costanti, quanti non riconosciuti)."""
    if not P:
        return '0.0', [], 0
    n = len(next(iter(P)))
    voci = sorted(P.items(), key=lambda ev: _ordine(ev[0]))
    ric = [riconosci(v, B) for _, v in voci]
    comune = tuple(min(e[v] for e, _ in voci) for v in range(n))
    resto = [tuple(a - b for a, b in zip(e, comune)) for e, _ in voci]
    nomi = sorted({r[1][2] for r in ric if r is not None and r[1][2]})
    ignoti = sum(r is None for r in ric)
    stessa = ignoti == 0 and len({tuple(r[1][1]) for r in ric}) == 1
    if stessa and not ric[0][1][1] and all(_decimale_esatto(abs(r[0])) is not None for r in ric):
        stessa = False                               # solo decimali brevi (1.3, 0.5): si scrivono termine per termine
    if stessa:
        # stessa base per tutti: si raccoglie g * base, con g razionale (segno del primo termine) e interi dentro
        base = ric[0][1]
        num = [r[0] for r in ric]
        g = Fraction(math.gcd(*(abs(r.numerator) for r in num)), math.lcm(*(r.denominator for r in num)))
        if num[0] < 0:
            g = -g
        interni = []
        for (r, _), e in zip(ric, resto):
            m = r / g                                  # intero, il primo positivo
            a, mono = abs(m.numerator), _monomio(e)
            interni.append((1 if m > 0 else -1, _prodotto([None if a == 1 else _foglia(a), mono]) or '1.0'))
        dentro = _somma(interni) if len(interni) > 1 else None
        a, b = abs(g.numerator), g.denominator
        dec = _decimale_esatto(abs(g)) if b != 1 else None
        if dec is not None:
            coeff, den = dec, None
        else:
            coeff, den = (None if a == 1 else _foglia(a)), (None if b == 1 else b)
        t = _prodotto([_monomio(comune), dentro, coeff, *base[1]]) or '1.0'
        if den is not None:
            t = ('/', t, _foglia(den))
        if g < 0:
            t = ('-', '0.0', t)
        return t, nomi, 0
    termini = []
    for (e, v), r in zip(voci, ric):
        mono = _monomio(e)
        if r is None:
            termini.append((1 if v > 0 else -1, _prodotto([mono, '%.*g' % (cifre, abs(v))])))
            continue
        q, base = r
        dec = _decimale_esatto(abs(q))
        if q.denominator == 1 or dec is not None:
            k = abs(q)
            t = _prodotto([mono, None if k == 1 else (_foglia(k) if q.denominator == 1 else dec), *base[1]])
            termini.append((1 if q > 0 else -1, t if t is not None else '1.0'))
        else:
            a = abs(q.numerator)
            t = _prodotto([mono, None if a == 1 else _foglia(a), *base[1]])
            termini.append((1 if q > 0 else -1, ('/', t if t is not None else '1.0', _foglia(q.denominator))))
    return _somma(termini), nomi, ignoti


def scrivi(P, Q, k, segno, B, cifre):
    tp, np_, ip = scrivi_polinomio(P, B, cifre)
    t = tp
    nomi, ignoti = list(np_), ip
    if len(Q) > 1 or any(sum(e) for e in Q):
        tq, nq, iq = scrivi_polinomio(Q, B, cifre)
        t = ('/', tp, tq)
        nomi += [d for d in nq if d not in nomi]
        ignoti += iq
    if k == 2:
        t = ('sqrt', t)
        if segno < 0:
            t = ('-', '0.0', t)
    return t, nomi, ignoti


# ---------------------------------------------------------------- ricerca
def trova(X, y, costanti=(), esteso=False, altri=None, scadenza=None, valuta=None):
    """Prima famiglia che torna esatta sui punti (X: ingressi x punti, y: risultati).
    altri(k): fino a k punti nuovi (X, y), per esempio calcolati da un controllo; None se non ce ne sono.
    valuta(albero, X): valori di un albero sui punti (serve per scegliere le cifre dei decimali).
    Restituisce un dizionario con albero, descrizione, famiglia, punti, provate; oppure dict(provate=..., punti=...)
    senza albero."""
    n = X.shape[0]
    tieni = np.isfinite(y) & np.all(np.isfinite(X), axis=0)
    X, y = X[:, tieni], y[tieni]
    B = basi(costanti)
    provate = 0
    for k, dp, dq in famiglie(n, esteso):
        if scadenza is not None and perf_counter() > scadenza:
            break
        u = incognite(n, dp, dq)
        voluti = 2 * u + 10
        if altri is not None and len(y) < voluti:
            Xa, ya = altri(voluti - len(y))
            if len(ya):
                X, y = np.hstack([X, Xa]), np.r_[y, ya]
        if len(y) < u + MARGINE:
            continue
        segno = 1
        if k == 2:
            if np.all(y >= 0):
                segno = 1
            elif np.all(y <= 0):
                segno = -1
            else:
                continue
        provate += 1
        t = y if k == 1 else y * y
        r = adatta(X, t, dp, dq)
        if r is None:
            continue
        P, Q = r
        for cifre in (6, 8, 10, 12, 15, 17):
            albero, nomi, ignoti = scrivi(P, Q, k, segno, B, cifre)
            if valuta is None:
                break
            with np.errstate(all='ignore'):
                v = valuta(albero, X)
            if np.all(np.isclose(v, y, atol=1e-9, rtol=1e-9)):
                break
            if not ignoti:
                albero = None                  # le costanti riconosciute non tornano: la famiglia non vale
                break
        else:
            albero = None
        if albero is None:
            continue
        nome = {(1, 0): 'polinomio', (2, 0): 'radice di un polinomio'}.get((k, min(dq, 1)),
                                                                        'radice di un rapporto di polinomi' if k == 2
                                                                        else 'rapporto di polinomi')
        gradi = 'grado %d' % dp + (' su grado %d' % dq if dq else '')
        termini = len(P) + (len(Q) if dq else 0)
        descr = '%s di %s, %d %s, da %d punti' % (nome, gradi, termini, 'termine' if termini == 1 else 'termini', len(y))
        if nomi:
            descr += '; costanti: ' + ', '.join(nomi)
        if ignoti:
            descr += '; %d coefficienti non riconosciuti (decimali)' % ignoti
        return dict(albero=albero, descrizione=descr, famiglia=(k, dp, dq), punti=len(y), provate=provate)
    return dict(provate=provate, punti=len(y))
