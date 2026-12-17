"""Controlli: proprietà che il risultato deve rispettare, al posto delle soluzioni calcolate a mano.

Un controllo è una relazione fra due espressioni, per esempio  2*risultato + a = b.
- `risultato` è il valore che la formula cercata deve restituire; gli altri nomi sono gli ingressi.
- Relazioni: =  <  >  <=  >=   (== vale come =).
- Operazioni: + - * / ^ (potenza, anche **), parentesi, numeri con il punto decimale,
  funzioni abs sqrt sin cos tan exp log floor min max, costante pi.
- Dalla 0.7.5: se(condizione, A, B) vale A dove la condizione è vera e B altrove; la condizione è un solo confronto
  fra due espressioni con < > <= >= (per esempio se(q > 100, 0.8*q*p, q*p)). I confronti sono ammessi solo lì.
Le espressioni sono lette con il modulo ast di Python e una lista bianca di nodi:
nessun altro nome, attributo, indice o chiamata è ammesso, quindi non si può eseguire codice.

Usi:
- oracolo: in un punto trova numericamente il risultato che rispetta tutti i controlli
  (scansione di una griglia, bisezione, soluzione unica);
- controprova: verifica una formula su molti punti senza conoscere le soluzioni.
"""
import ast, math
import numpy as np

FUNZIONI = {'abs': np.abs, 'sqrt': np.sqrt, 'sin': np.sin, 'cos': np.cos, 'tan': np.tan, 'exp': np.exp,
            'log': np.log, 'floor': np.floor, 'min': np.minimum, 'max': np.maximum}
COSTANTI = {'pi': math.pi}
RISULTATO = 'risultato'
RELAZIONI = ('<=', '>=', '==', '=', '<', '>')
OPERAZIONI = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide, ast.Pow: np.power}
TOLLERANZA = 1e-9
SE = 'se'
CONFRONTI = {ast.Lt: np.less, ast.Gt: np.greater, ast.LtE: np.less_equal, ast.GtE: np.greater_equal}

# Griglia per cercare le soluzioni: fitta vicino allo zero, rada fino a un milione.
_g = np.r_[np.linspace(-100, 100, 4001), np.logspace(-6, 6, 400), -np.logspace(-6, 6, 400), 0.]
GRIGLIA = np.unique(_g)


class ErroreControllo(ValueError):
    pass


def _compila(testo, nomi):
    testo = testo.strip()
    if not testo:
        raise ErroreControllo('espressione vuota')
    if ',' in testo.replace(' ', '') and not any(f + '(' in testo.replace(' ', '') for f in ('min', 'max', SE)):
        raise ErroreControllo('usa il punto per i decimali')
    try:
        albero = ast.parse(testo.replace('^', '**'), mode='eval')
    except SyntaxError:
        raise ErroreControllo('espressione non leggibile: %s' % testo)
    usati = set()

    def controlla(n):
        if isinstance(n, ast.Expression):
            return controlla(n.body)
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool) or not isinstance(n.value, (int, float)):
                raise ErroreControllo('valore non ammesso: %r' % (n.value,))
            return
        if isinstance(n, ast.Name):
            if n.id not in nomi and n.id != RISULTATO and n.id not in COSTANTI:
                raise ErroreControllo('nome sconosciuto: %s (ammessi: %s, %s)' % (n.id, ', '.join(nomi), RISULTATO))
            usati.add(n.id)
            return
        if isinstance(n, ast.BinOp) and type(n.op) in OPERAZIONI:
            controlla(n.left)
            controlla(n.right)
            return
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            controlla(n.operand)
            return
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == SE and not n.keywords:
            if len(n.args) != 3:
                raise ErroreControllo('se vuole 3 argomenti: se(condizione, valore se vera, valore se falsa)')
            cond = n.args[0]
            if not (isinstance(cond, ast.Compare) and len(cond.ops) == 1 and type(cond.ops[0]) in CONFRONTI):
                raise ErroreControllo('la condizione di se deve essere un solo confronto con < > <= >=')
            controlla(cond.left)
            controlla(cond.comparators[0])
            controlla(n.args[1])
            controlla(n.args[2])
            return
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNZIONI and not n.keywords:
            atteso = 2 if n.func.id in ('min', 'max') else 1
            if len(n.args) != atteso:
                raise ErroreControllo('%s vuole %d argomenti' % (n.func.id, atteso))
            for a in n.args:
                controlla(a)
            return
        raise ErroreControllo('elemento non ammesso nell\'espressione: %s' % type(n).__name__)
    controlla(albero)

    def valuta(n, env):
        if isinstance(n, ast.Expression):
            return valuta(n.body, env)
        if isinstance(n, ast.Constant):
            return float(n.value)
        if isinstance(n, ast.Name):
            return COSTANTI[n.id] if n.id in COSTANTI else env[n.id]
        if isinstance(n, ast.BinOp):
            return OPERAZIONI[type(n.op)](valuta(n.left, env), valuta(n.right, env))
        if isinstance(n, ast.UnaryOp):
            v = valuta(n.operand, env)
            return -v if isinstance(n.op, ast.USub) else v
        if n.func.id == SE:
            c = n.args[0]
            vera = CONFRONTI[type(c.ops[0])](valuta(c.left, env), valuta(c.comparators[0], env))
            return np.where(vera, valuta(n.args[1], env), valuta(n.args[2], env))
        return FUNZIONI[n.func.id](*(valuta(a, env) for a in n.args))
    return (lambda env: valuta(albero, env)), usati


class Controllo:
    def __init__(self, testo, nomi):
        self.testo = ' '.join(testo.split())
        livello = 0
        trovati = []
        i = 0
        while i < len(testo):
            ch = testo[i]
            livello += (ch == '(') - (ch == ')')
            if livello == 0:
                for r in RELAZIONI:
                    if testo.startswith(r, i):
                        trovati.append((i, r))
                        i += len(r) - 1
                        break
            i += 1
        if '!=' in testo:
            raise ErroreControllo('la relazione != non è ammessa')
        if len(trovati) != 1:
            raise ErroreControllo('serve una sola relazione fra = < > <= >=')
        pos, r = trovati[0]
        self.relazione = '=' if r == '==' else r
        self.sx, u1 = _compila(testo[:pos], nomi)
        self.dx, u2 = _compila(testo[pos + len(r):], nomi)
        if RISULTATO not in u1 | u2:
            raise ErroreControllo('il controllo deve contenere %s' % RISULTATO)

    @property
    def equazione(self):
        return self.relazione == '='

    def lati(self, env):
        with np.errstate(all='ignore'):
            return np.asarray(self.sx(env), dtype=float), np.asarray(self.dx(env), dtype=float)

    def esito(self, env):
        """(rispettato, definito) elemento per elemento."""
        a, b = self.lati(env)
        a, b = np.broadcast_arrays(a, b)
        definito = np.isfinite(a) & np.isfinite(b)
        tol = TOLLERANZA * (1 + np.abs(a) + np.abs(b))
        with np.errstate(all='ignore'):
            ok = {'=': np.abs(a - b) <= tol, '<': a < b + tol, '>': a > b - tol,
                  '<=': a <= b + tol, '>=': a >= b - tol}[self.relazione]
        return ok & definito, definito


class Proprieta:
    """Insieme dei controlli di un compito: tutti devono valere."""

    def __init__(self, controlli, nomi):
        self.controlli = controlli
        self.nomi = list(nomi)

    def __bool__(self):
        return bool(self.controlli)

    @property
    def equazioni(self):
        return [c for c in self.controlli if c.equazione]

    def ambiente(self, P, Y):
        env = {a: P[i] for i, a in enumerate(self.nomi)}
        env[RISULTATO] = Y
        return env

    def rispetta(self, P, Y):
        """P: ingressi (n x m), Y: risultati (m). Restituisce (rispettato, definito)."""
        env = self.ambiente(P, np.asarray(Y, dtype=float))
        ok = np.ones(P.shape[1], bool)
        definito = np.ones(P.shape[1], bool)
        for c in self.controlli:
            o, d = c.esito(env)
            ok &= np.broadcast_to(o, ok.shape)
            definito &= np.broadcast_to(d, definito.shape)
        return ok, definito

    def soluzione(self, p):
        """Risultato unico che rispetta tutti i controlli nel punto p (tupla), oppure (None, motivo)."""
        if not self.equazioni:
            return None, 'nessuna equazione'
        P = np.array(p, dtype=float)[:, None]
        eq = self.equazioni[0]
        env = self.ambiente(P, GRIGLIA)
        a, b = eq.lati(env)
        with np.errstate(all='ignore'):
            r = np.broadcast_to(a - b, GRIGLIA.shape)
        candidati = list(GRIGLIA[r == 0])
        segno = np.sign(r)
        cambi = np.flatnonzero(np.isfinite(r[:-1]) & np.isfinite(r[1:]) & (segno[:-1] * segno[1:] < 0))
        def residuo(y):
            u, v = eq.lati(self.ambiente(P, np.array([y])))
            with np.errstate(all='ignore'):
                return float(np.broadcast_to(u - v, (1,))[0])
        for k in cambi:
            lo, hi, flo = GRIGLIA[k], GRIGLIA[k + 1], r[k]
            for _ in range(200):           # bisezione fino a due numeri macchina adiacenti
                mid = 0.5 * (lo + hi)
                if mid in (lo, hi):
                    break
                fm = residuo(mid)
                if fm == 0 or not math.isfinite(fm):
                    lo = hi = mid
                    break
                if (fm < 0) == (flo < 0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            candidati += [lo, hi]
        # Tiene i candidati che rispettano davvero tutti i controlli (scarta i salti delle funzioni a gradino).
        buoni = []
        for y in sorted(set(candidati)):
            ok, _ = self.rispetta(P, np.array([y]))
            if ok[0] and not any(abs(y - z) <= TOLLERANZA * (1 + abs(z)) for z in buoni):
                buoni.append(float(y))
        if not buoni:
            return None, 'nessuna soluzione fra -1000000 e 1000000'
        if len(buoni) > 1:
            return None, 'più soluzioni (%s)' % ', '.join('%.6g' % v for v in buoni[:3])
        return buoni[0], None
