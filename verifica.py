"""Traduzione in C e Python e controllo finale, come risolvi19.verifica di GENESI 1.9.
Il controllo in C si fa solo se gcc è disponibile (su Windows: MinGW-w64 nel PATH)."""
import ctypes, re, shutil, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from motore import scrivi
import inverse

RISERVATI = {
    'auto', 'break', 'case', 'char', 'const', 'continue', 'default', 'do', 'double', 'else', 'enum',
    'extern', 'float', 'for', 'goto', 'if', 'inline', 'int', 'long', 'register', 'restrict', 'return',
    'short', 'signed', 'sizeof', 'static', 'struct', 'switch', 'typedef', 'union', 'unsigned', 'void',
    'volatile', 'while', 'fabs', 'fmin', 'fmax', 'floor', 'sin', 'math', 'abs', 'min', 'max',
    'and', 'or', 'not', 'in', 'is', 'lambda', 'def', 'pass', 'none', 'true', 'false', 'soluzione',
    'risultato', 'pi', 'sqrt', 'cos', 'tan', 'exp', 'log',
    # altre funzioni di math.h: un pezzo con questi nomi andrebbe in conflitto nel codice C
    'pow', 'ceil', 'round', 'trunc', 'fmod', 'hypot', 'exp2', 'log2', 'log10', 'cbrt', 'atan', 'atan2',
    'asin', 'acos', 'sinh', 'cosh', 'tanh', 'asinh', 'acosh', 'atanh', 'erf', 'erfc', 'gamma', 'lgamma',
    'tgamma', 'remainder', 'copysign', 'nan', 'ldexp', 'frexp', 'modf', 'nearbyint', 'rint', 'lrint',
    'lround', 'fdim', 'fma', 'scalbn', 'ilogb', 'logb', 'expm1', 'log1p', 'isnan', 'isinf', 'isfinite',
    'signbit', 'j0', 'j1', 'jn', 'y0', 'y1', 'yn', 'main', 'printf'}


def nome_valido(s):
    return bool(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,40}', s)) and s.lower() not in RISERVATI \
        and not re.fullmatch(r'x[0-9]+', s) and not s.lower().startswith(inverse.PREFISSO)


def rinomina(t, nomi):
    mappa = {'x%d' % i: a for i, a in enumerate(nomi)}
    if isinstance(t, str):
        return mappa.get(t, t)
    return (t[0], *(rinomina(a, nomi) for a in t[1:]))


def chiamati(t):
    """Nomi dei pezzi chiamati in un albero composto, in ordine di comparsa."""
    if isinstance(t, str):
        return []
    out = [t[0][1:]] if t[0].startswith('#') else []
    for a in t[1:]:
        out += [n for n in chiamati(a) if n not in out]
    return list(dict.fromkeys(out))


def sorgenti(t, nomi, nome='soluzione', composta=None, pezzi=()):
    """Codice C (senza #include) e Python. Con una formula composta, ogni pezzo chiamato diventa
    una funzione ausiliaria scritta prima della funzione principale.
    pezzi: elenco di dict con nome, ingressi, albero (formula espansa del pezzo)."""
    aus_c, aus_py = [], []
    if composta is not None:
        usati = set(chiamati(composta))
        for p in pezzi:
            if p['nome'] in usati:
                corpo = rinomina(p['albero'], p['ingressi'])
                aus_c.append('double %s(%s){return %s;}' % (
                    p['nome'], ', '.join('double ' + a for a in p['ingressi']), scrivi(corpo)))
                aus_py.append('def %s(%s):\n    return %s\n' % (p['nome'], ', '.join(p['ingressi']), scrivi(corpo, True)))
        t = composta
    t = rinomina(t, nomi)
    # dalla 0.7.10: una funzione ausiliaria per ogni operazione inversa (nel corpo dei pezzi o nella formula)
    inv = inverse.chiavi(t)
    for p in pezzi:
        if composta is not None and p['nome'] in set(chiamati(composta)):
            inv += [k for k in inverse.chiavi(p['albero']) if k not in inv]
    aus_c = [inverse.aiuto_c(k) for k in inv] + aus_c
    c = '\n'.join(aus_c + ['double ' + nome + '(' + ', '.join('double ' + a for a in nomi) + '){return ' + scrivi(t) + ';}'])
    py = 'import math\n' + (inverse.AIUTO_PY if inv else '') + ''.join(aus_py) + 'def ' + nome + '(' + ', '.join(nomi) + '):\n    return ' + scrivi(t, True) + '\n'
    return c, py


def chiama(f, a):
    # In Python la divisione per zero e la radice di un negativo sollevano un errore;
    # qui contano come risultato non valido, come nan/inf in C.
    try:
        return f(*a)
    except (ZeroDivisionError, ValueError, OverflowError):
        return float('nan')


def gcc():
    return shutil.which('gcc')


def controlla(c, py, nome, n, gruppi):
    """Prova il codice C e Python esattamente come viene consegnato.
    gruppi: lista di (X, y). Restituisce per ogni gruppo (ok_python, ok_c o None se gcc assente)."""
    spazio = {}
    exec(py, spazio)                      # codice generato da alberi interni, non da testo esterno
    fp = spazio[nome]
    fc = None
    lib = None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        if gcc():
            est = '.dll' if sys.platform == 'win32' else '.so'
            out = str(Path(d) / ('f' + est))
            cmd = [gcc(), '-O1', '-shared', '-x', 'c', '-', '-lm', '-o', out]
            if sys.platform != 'win32':
                cmd.insert(3, '-fPIC')
            subprocess.run(cmd, check=True, text=True, input='#include <math.h>\n' + c)
            lib = ctypes.CDLL(out)
            fc = getattr(lib, nome)
            fc.argtypes = [ctypes.c_double] * n
            fc.restype = ctypes.c_double
        esiti = []
        for X, y in gruppi:
            righe = [tuple(float(v) for v in r) for r in zip(*X)] if len(y) else []   # numeri Python veri
            ok_py = bool(np.allclose([chiama(fp, a) for a in righe], y, atol=1e-9, rtol=1e-9)) if len(y) else True
            ok_c = None
            if fc is not None:
                ok_c = bool(np.allclose([fc(*a) for a in righe], y, atol=1e-9, rtol=1e-9)) if len(y) else True
            esiti.append((ok_py, ok_c))
        if lib is not None and sys.platform == 'win32':
            ctypes.windll.kernel32.FreeLibrary(ctypes.c_void_p(lib._handle))
    return esiti
