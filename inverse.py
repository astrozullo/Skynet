"""Skynet 0.7.10: funzioni inverse trovate da Skynet (vedi risultati/CRITERI_INVERSE.md).

Quando nessuna strada spiega il risultato y, Skynet applica a y le funzioni che conosce (g) e guarda se g(y) diventa
facile da spiegare con gli ingressi. Se g(y) = F(ingressi), allora y è «il numero il cui g vale F»: un'operazione nuova,
l'inversa di g, che Skynet costruisce da sé e calcola con la bisezione sul ramo in cui g sale o scende sempre.

Un'operazione inversa è una stringa che porta con sé tutto quello che serve per calcolarla, così si ricostruisce ovunque
(anche nei processi di lavoro e dalla memoria su disco):  inversa_NOME[a,b]{TESTO}
- NOME: nome della funzione (sin, cubo, ...), usato per scrivere la formula (inversa_sin) e il codice C;
- [a,b]: il ramo, estremi compresi;
- TESTO: g scritta con la variabile y, + - * / e sin cos tan exp log sqrt (valida in Python con math. e in C).
Solo numpy e la libreria standard (math, ast, struct, re); nessuna rete.
"""
import ast, math, re, struct
from fractions import Fraction
import numpy as np

PREFISSO = 'inversa_'
LIMITE = 1e15          # un ramo che non finisce prima si ferma qui
PUNTI_TRATTO = 65      # punti per tratto quando si allarga il ramo
PUNTI_DATI = 513       # punti fra il più piccolo e il più grande risultato per controllare che g sia monotona
TOLL_ESTREMO = 1e-6    # un estremo si riconosce come frazione di pi greco entro questa distanza (relativa)
MAX_DEN = 12

# Funzioni note a Skynet a un argomento (dalle operazioni e dal linguaggio dei controlli). L'ordine conta solo se più di
# una spiega gli stessi dati: si prende la prima.
TRASFORMAZIONI = [('sin', 'sin(y)'), ('cos', 'cos(y)'), ('tan', 'tan(y)'), ('exp', 'exp(y)'), ('log', 'log(y)'),
                  ('cubo', 'y*y*y'), ('quadrato', 'y*y'), ('reciproco', '1/y'), ('radice', 'sqrt(y)')]

_FUNZIONI = {'sin': np.sin, 'cos': np.cos, 'tan': np.tan, 'exp': np.exp, 'log': np.log, 'sqrt': np.sqrt}
_BINARIE = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide}
_FORMA = re.compile(r'^inversa_([A-Za-z0-9_]+)\[([^,\]]+),([^\]]+)\]\{(.+)\}$')


class ErroreInversa(ValueError):
    pass


# ---------------------------------------------------------------- g dal testo (lista bianca, niente eval)
def funzione(testo):
    """g(y) vettoriale dal testo. Ammessi: y, numeri, + - * /, meno unario, sin cos tan exp log sqrt."""
    try:
        nodo = ast.parse(testo, mode='eval').body
    except SyntaxError:
        raise ErroreInversa('funzione non leggibile: %s' % testo)

    def controlla(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return
        if isinstance(n, ast.Name) and n.id == 'y':
            return
        if isinstance(n, ast.BinOp) and type(n.op) in _BINARIE:
            controlla(n.left)
            controlla(n.right)
            return
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            controlla(n.operand)
            return
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNZIONI and len(n.args) == 1 \
                and not n.keywords:
            controlla(n.args[0])
            return
        raise ErroreInversa('funzione non ammessa: %s' % testo)
    controlla(nodo)

    def valuta(n, y):
        if isinstance(n, ast.Constant):
            return float(n.value)
        if isinstance(n, ast.Name):
            return y
        if isinstance(n, ast.BinOp):
            return _BINARIE[type(n.op)](valuta(n.left, y), valuta(n.right, y))
        if isinstance(n, ast.UnaryOp):
            return -valuta(n.operand, y)
        return _FUNZIONI[n.func.id](valuta(n.args[0], y))

    def g(y):
        y = np.asarray(y, dtype=float)
        with np.errstate(all='ignore'):
            return np.broadcast_to(np.asarray(valuta(nodo, y), dtype=float), y.shape).copy()
    return g


def testo_py(testo):
    return re.sub(r'\b(sin|cos|tan|exp|log|sqrt)\(', r'math.\1(', testo)


# ---------------------------------------------------------------- bisezione sui numeri macchina
_SEGNO = np.int64(-0x8000000000000000)
_MASCHERA = np.int64(0x7FFFFFFFFFFFFFFF)


def _ordine(x):
    """Numeri macchina -> interi nello stesso ordine (numeri vicini, interi vicini)."""
    i = np.asarray(x, dtype=np.float64).view(np.int64)
    return np.where(i < 0, -(i & _MASCHERA), i)


def _numero(o):
    o = np.asarray(o, dtype=np.int64)
    return np.where(o < 0, (-o) | _SEGNO, o).view(np.float64)


def _mezzo(lo, hi):
    return (lo >> 1) + (hi >> 1) + (lo & hi & 1)


def calcola(g, a, b, z):
    """y in [a, b] con g(y) = z (g monotona su [a, b]); nan dove z è fuori dai valori di g sul ramo."""
    z = np.asarray(z, dtype=float)
    ga, gb = (float(v) for v in g(np.array([a, b])))
    crescente = gb > ga
    zmin, zmax = (ga, gb) if crescente else (gb, ga)
    margine = 1e-12 * max(1., abs(zmin) if math.isfinite(zmin) else 1., abs(zmax) if math.isfinite(zmax) else 1.)
    dentro = np.isfinite(z) & (z >= zmin - margine) & (z <= zmax + margine)
    zz = np.where(dentro, np.clip(z, zmin, zmax), 0.5 * (ga + gb) if math.isfinite(ga + gb) else 0.)
    lo = np.full(zz.shape, _ordine(a), dtype=np.int64)
    hi = np.full(zz.shape, _ordine(b), dtype=np.int64)
    for _ in range(66):
        m = _mezzo(lo, hi)
        gm = g(_numero(m))
        sotto = gm < zz if crescente else gm > zz
        lo, hi = np.where(sotto, m, lo), np.where(sotto, hi, m)
    ylo, yhi = _numero(lo), _numero(hi)
    with np.errstate(all='ignore'):
        y = np.where(np.abs(g(ylo) - zz) <= np.abs(g(yhi) - zz), ylo, yhi)
    return np.where(dentro, y, np.nan)


# ---------------------------------------------------------------- il ramo
def _riconosci(e):
    """Estremo riconosciuto come numero semplice o frazione semplice di pi greco; altrimenti e."""
    r = Fraction(e).limit_denominator(MAX_DEN)
    if abs(float(r) - e) <= TOLL_ESTREMO:
        return float(r)
    p = Fraction(e / math.pi).limit_denominator(MAX_DEN)
    v = p.numerator * math.pi / p.denominator
    if p != 0 and abs(v - e) <= TOLL_ESTREMO * max(1., abs(e)):
        return v
    return e


def _bisezione(buono, u, w, passi=200):
    """Ultimo punto buono fra u (buono) e w (non buono), sui numeri macchina."""
    lo, hi = int(_ordine(u)), int(_ordine(w))
    verso = 1 if hi > lo else -1
    for _ in range(passi):
        if abs(hi - lo) <= 1:
            break
        m = int(_mezzo(np.int64(lo), np.int64(hi)))
        if buono(float(_numero(m))):
            lo = m
        else:
            hi = m
    return float(_numero(lo)), verso


def _estendi(g, p, verso, s, scala):
    """Allarga il ramo da p nella direzione verso (+1, -1) finché g resta definita e monotona (segno s)."""
    d = scala / 16.
    q = p
    while True:
        r = q + verso * d
        ultimo = abs(r) >= LIMITE
        if ultimo:
            r = verso * LIMITE
        P = np.linspace(q, r, PUNTI_TRATTO)
        v = g(P)
        finito = np.isfinite(v)
        with np.errstate(all='ignore'):
            passo = np.diff(v) * s * verso > 0
        k_inf = int(np.argmin(finito)) if not finito.all() else None
        k_mon = int(np.argmin(passo)) if not passo.all() else None
        if k_inf is not None and (k_mon is None or k_inf <= k_mon + 1):
            # g smette di essere definita fra P[k_inf - 1] e P[k_inf]
            e, _ = _bisezione(lambda x: bool(np.isfinite(g(np.array([x]))[0])), float(P[k_inf - 1]), float(P[k_inf]))
            return _estremo(g, e)
        if k_mon is not None:
            # un massimo, un minimo o un salto fra P[k_mon - 1] e P[k_mon + 1]: dove la pendenza cambia segno
            u = float(P[max(k_mon - 1, 0)])
            w = float(P[k_mon + 1])
            gu = float(v[max(k_mon - 1, 0)])

            def buono(x):
                # g cambia ancora nel verso giusto arrivando in x (pendenza dal lato di u) e non è tornata indietro
                # oltre il valore in u (serve per i salti, come tan e 1/y)
                h = 1e-8 * max(1., abs(x))
                a, c = g(np.array([x - verso * h, x]))
                return bool(np.isfinite(a) and np.isfinite(c) and (c - a) * s * verso > 0 and (c - gu) * s * verso >= 0)
            if not buono(u):
                u, gu = float(P[k_mon]), float(v[k_mon])
            e, _ = _bisezione(buono, u, w)
            return _estremo(g, e)
        if ultimo:
            return float(r)
        q = r
        d *= 2.


def _estremo(g, e):
    """L'estremo riconosciuto, se g lì è un numero o un infinito; altrimenti quello trovato."""
    r = _riconosci(e)
    if r != e:
        v = g(np.array([r]))[0]
        if not np.isnan(v):
            return r
    return e


def ramo(g, y):
    """(a, b) tratto più largo che contiene tutti i valori y su cui g è definita e strettamente monotona;
    None se g non lo è già fra il più piccolo e il più grande dei valori."""
    y = np.asarray(y, dtype=float)
    y = y[np.isfinite(y)]
    if len(y) < 2:
        return None
    lo, hi = float(y.min()), float(y.max())
    if not hi > lo:
        return None
    G = np.linspace(lo, hi, PUNTI_DATI)
    u = np.unique(y)
    vicino = np.abs(G[:, None] - u[None, :]).min(axis=1) <= 1e-9 * max(hi - lo, abs(lo), abs(hi))
    P = np.unique(np.r_[G[~vicino], u])        # niente punti della griglia attaccati a un risultato
    v = g(P)
    if not np.isfinite(v).all():
        return None
    d = np.diff(v)
    if (d > 0).all():
        s = 1
    elif (d < 0).all():
        s = -1
    else:
        return None
    scala = max(hi - lo, abs(lo), abs(hi), 1.)
    return _estendi(g, lo, -1, s, scala), _estendi(g, hi, 1, s, scala)


def lineare(y, z):
    """True se z = p*y + q esattamente sui punti: g lineare non dà niente di nuovo."""
    A = np.c_[y, np.ones_like(y)]
    c, *_ = np.linalg.lstsq(A, z, rcond=None)
    return bool(np.allclose(A @ c, z, rtol=1e-9, atol=1e-12 * max(1., float(np.max(np.abs(z))))))


# ---------------------------------------------------------------- l'operazione
def chiave(nome, testo, a, b):
    if not re.fullmatch(r'[A-Za-z0-9_]{1,40}', nome):
        raise ErroreInversa('nome non valido: %s' % nome)
    funzione(testo)
    return '%s%s[%r,%r]{%s}' % (PREFISSO, nome, float(a), float(b), testo)


def leggi(k):
    """(nome, a, b, testo) da una chiave; None se non è un'operazione inversa."""
    m = _FORMA.match(k) if isinstance(k, str) else None
    if m is None:
        return None
    return m.group(1), float(m.group(2)), float(m.group(3)), m.group(4)


def e_inversa(k):
    return isinstance(k, str) and k.startswith(PREFISSO) and leggi(k) is not None


_CACHE = {}


def operazione(k):
    """('R', 'R', funzione numpy) per la tabella delle operazioni del motore."""
    if k not in _CACHE:
        p = leggi(k)
        if p is None:
            raise KeyError(k)
        nome, a, b, testo = p
        g = funzione(testo)
        _CACHE[k] = ('R', 'R', lambda z, g=g, a=a, b=b: calcola(g, a, b, z))
    return _CACHE[k]


def nome(k):
    return PREFISSO + leggi(k)[0]


def _bello(v):
    if not math.isfinite(v):
        return repr(v)
    if abs(v) >= LIMITE:
        return ('' if v > 0 else '-') + '1e15'
    p = Fraction(v / math.pi).limit_denominator(MAX_DEN)
    if p != 0 and p.numerator * math.pi / p.denominator == v:
        n, d = p.numerator, p.denominator
        t = ('pi' if abs(n) == 1 else '%d*pi' % abs(n)) + ('' if d == 1 else '/%d' % d)
        return ('-' if n < 0 else '') + t
    return '%.12g' % v


def descrivi(k):
    nome_, a, b, testo = leggi(k)
    return 'il numero y fra %s e %s con %s = valore' % (_bello(a), _bello(b), testo)


def chiamata_py(k, arg):
    _, a, b, testo = leggi(k)
    return '_inversa(lambda y: %s, %r, %r, %s)' % (testo_py(testo), a, b, arg)


AIUTO_PY = '''import struct
def _inversa(g, a, b, z):
    # y in [a, b] con g(y) = z, g monotona sul ramo: bisezione sui numeri macchina (come Skynet)
    o = lambda x: (lambda i: i if i >= 0 else -(i & 0x7FFFFFFFFFFFFFFF))(struct.unpack('<q', struct.pack('<d', x))[0])
    n = lambda i: struct.unpack('<d', struct.pack('<q', i if i >= 0 else ((-i) | -0x8000000000000000)))[0]
    ga, gb = g(a), g(b)
    zmin, zmax = min(ga, gb), max(ga, gb)
    m0 = 1e-12 * max(1.0, abs(zmin) if math.isfinite(zmin) else 1.0, abs(zmax) if math.isfinite(zmax) else 1.0)
    if not (zmin - m0 <= z <= zmax + m0):
        return float('nan')
    z = min(max(z, zmin), zmax)
    lo, hi = o(a), o(b)
    for _ in range(66):
        m = (lo >> 1) + (hi >> 1) + (lo & hi & 1)
        gm = g(n(m))
        if (gm < z) if gb > ga else (gm > z):
            lo = m
        else:
            hi = m
    return n(lo) if abs(g(n(lo)) - z) <= abs(g(n(hi)) - z) else n(hi)
'''


def aiuto_c(k):
    """Funzione C con la stessa bisezione (sui double, fino a due numeri vicini)."""
    _, a, b, testo = leggi(k)
    return ('static double %s(double z){double a=%r,b=%r,y,ga,gb,lo,hi,m,gm,zmin,zmax;int i;'
            'y=a;ga=(%s);y=b;gb=(%s);zmin=ga<gb?ga:gb;zmax=ga<gb?gb:ga;'
            'if(!(z>=zmin-1e-12*fmax(1.0,fabs(zmin))&&z<=zmax+1e-12*fmax(1.0,fabs(zmax))))return NAN;'
            'z=fmin(fmax(z,zmin),zmax);lo=a;hi=b;'
            'for(i=0;i<2200;i++){m=0.5*(lo+hi);if(m==lo||m==hi)break;y=m;gm=(%s);'
            'if(gb>ga?gm<z:gm>z)lo=m;else hi=m;}'
            'y=lo;ga=(%s);y=hi;gb=(%s);return fabs(ga-z)<=fabs(gb-z)?lo:hi;}'
            % (nome(k), a, b, testo, testo, testo, testo, testo))


def chiavi(t):
    """Operazioni inverse in un albero, in ordine di comparsa."""
    if isinstance(t, str):
        return []
    out = [t[0]] if e_inversa(t[0]) else []
    for v in t[1:]:
        out += [k for k in chiavi(v) if k not in out]
    return out


def testo_da_albero(t):
    """Testo di g (variabile y) da un albero di Skynet a un ingresso, se usa solo + - * / sqrt sin; altrimenti None.
    Serve per usare come g anche i pezzi della memoria e degli assiomi a un argomento."""
    if isinstance(t, str):
        if t == 'x0':
            return 'y'
        try:
            v = float(t)
        except ValueError:
            return None
        return repr(v) if math.isfinite(v) and v >= 0 else ('(%r)' % v if math.isfinite(v) else None)
    k, *a = t
    a = [testo_da_albero(v) for v in a]
    if any(v is None for v in a):
        return None
    if k in ('+', '-', '*', '/') and len(a) == 2:
        return '(%s %s %s)' % (a[0], k, a[1])
    if k in ('sqrt', 'sin') and len(a) == 1:
        return '%s(%s)' % (k, a[0])
    return None


def trasformazioni(pezzi=()):
    """Le g da provare: le funzioni note e i pezzi a un argomento (nome, albero) scrivibili come testo."""
    out = list(TRASFORMAZIONI)
    noti = {t for _, t in out}
    for nome_, albero in pezzi:
        t = testo_da_albero(albero)
        if t is not None and t not in noti and re.fullmatch(r'[A-Za-z0-9_]{1,40}', nome_):
            out.append((nome_, t))
            noti.add(t)
    return out
