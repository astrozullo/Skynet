"""Assiomi: la libreria delle cose certe (dalla 0.7.9, richiesta dell'utente del 18/12/2026).

Tre livelli separati:
- GENESI (dati/moduli_base.json): forme utili per cercare, non verità;
- memoria (memoria_skynet.json): formule confermate dall'utente, verificate sugli esempi;
- assiomi (assiomi_skynet.json, questo modulo): solo cose certe.

Ogni voce ha nome, formula (albero nel formato di Skynet), testo di riferimento scritto a parte, ingressi con unità,
campo valido, fonte, stato e come è stata verificata. Una voce è:
- 'certa'      : scritta da noi con fonte, unità che tornano e ok dell'utente, oppure trovata da Skynet e passata
                 dalla prova esatta (promuovi);
- 'candidata'  : trovata da Skynet ma senza prova esatta possibile (radici, seni, pi, se/allora): resta fuori
                 dall'uso finché l'utente non la approva (approva).

Prova esatta (prova_esatta): solo per formule fatte di + - * / e numeri. Formula e regola si calcolano con frazioni
esatte (modulo fractions) su punti razionali a caso con numeratori grandi: due funzioni razionali diverse coincidono
in un punto a caso con probabilità al più grado/ampiezza (lemma di Schwartz-Zippel), quindi con 24 punti e
numeri fino a 10^12 un errore è praticamente impossibile. Le costanti scritte come numeri decimali valgono
esattamente quel decimale (3.14159 è 314159/100000): la prova dice che la formula calcola esattamente la regola data.

Niente barare: una voce uguale (a meno di un fattore costante e dell'ordine degli ingressi) alla risposta di un
compito del banco o della riserva dello studente non entra (coincidenze). Le prove dello studente vanno fatte
con gli assiomi spenti.

Solo libreria standard e numpy, niente rete, nessun file GENESI modificato.
"""
import ast, itertools, json, math, os, random, tempfile
from datetime import datetime
from fractions import Fraction
from pathlib import Path
import numpy as np
from motore import valori, scrivi

QUI = Path(__file__).resolve().parent
FILE = QUI / 'assiomi_skynet.json'
BANCO = QUI / 'studente' / 'banco.json'
PI = repr(math.pi)                  # come si scrive pi greco nelle foglie degli alberi
PUNTI_ESATTI = 24
AMPIEZZA = 10 ** 12
TOLLERANZA = 1e-9                   # come motore.uguali
CERTA, CANDIDATA = 'certa', 'candidata'


class ErroreAssiomi(ValueError):
    pass


# ---------------------------------------------------------------- espressioni scritte (testo di riferimento, controlli)

FUNZIONI = {'sqrt': math.sqrt, 'abs': abs, 'sin': math.sin, 'cos': math.cos, 'tan': math.tan, 'exp': math.exp,
            'log': math.log, 'floor': math.floor, 'min': min, 'max': max}


def _leggi(testo):
    try:
        return ast.parse(testo.replace('^', '**'), mode='eval').body
    except SyntaxError:
        raise ErroreAssiomi('espressione non leggibile: %s' % testo)


def calcola_testo(testo, ambiente, esatto=False):
    """Valore dell'espressione scritta. esatto=True: frazioni esatte, solo + - * / e potenze intere, pi dall'ambiente;
    con qualunque altra cosa restituisce None (la prova esatta non si può fare)."""
    nodo = _leggi(testo) if isinstance(testo, str) else testo

    def v(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return Fraction(str(n.value)) if esatto else float(n.value)
        if isinstance(n, ast.Name):
            if n.id in ambiente:
                return ambiente[n.id]
            if n.id == 'pi' and not esatto:
                return math.pi
            raise _NonEsatto() if esatto else ErroreAssiomi('nome sconosciuto: %s' % n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            a = v(n.operand)
            return -a if isinstance(n.op, ast.USub) else a
        if isinstance(n, ast.BinOp):
            a, b = v(n.left), v(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                if b == 0:
                    raise ZeroDivisionError
                return a / b
            if isinstance(n.op, ast.Pow):
                if esatto:
                    if not (isinstance(n.right, ast.Constant) and isinstance(n.right.value, int)):
                        raise _NonEsatto()
                    return a ** n.right.value
                return a ** b
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNZIONI and not n.keywords:
            if esatto:
                raise _NonEsatto()
            return FUNZIONI[n.func.id](*(v(x) for x in n.args))
        if esatto:
            raise _NonEsatto()
        raise ErroreAssiomi('espressione non ammessa: %s' % ast.dump(n)[:60])

    try:
        return v(nodo)
    except _NonEsatto:
        return None


class _NonEsatto(Exception):
    pass


def calcola_albero_esatto(t, ambiente):
    """Valore esatto di un albero di Skynet (+ - * / e foglie). None se contiene altro.
    La foglia PI vale ambiente['pi'] se c'è (pi trattato come simbolo), altrimenti non è esatta."""
    if isinstance(t, str):
        if t in ambiente:
            return ambiente[t]
        if t == PI:
            if 'pi' in ambiente:
                return ambiente['pi']
            raise _NonEsatto()
        return Fraction(t)
    k, *a = t
    if k not in ('+', '-', '*', '/'):
        raise _NonEsatto()
    x, y = (calcola_albero_esatto(v, ambiente) for v in a)
    if k == '+':
        return x + y
    if k == '-':
        return x - y
    if k == '*':
        return x * y
    if y == 0:
        raise ZeroDivisionError
    return x / y


def _razionale_a_caso(rnd):
    return Fraction(rnd.randrange(-AMPIEZZA, AMPIEZZA), rnd.randrange(1, AMPIEZZA))


def prova_esatta(albero, testo, nomi, pi_simbolo=False, seme=0):
    """True se l'albero (ingressi x0..xn-1 = nomi) calcola esattamente l'espressione testo; False se differiscono;
    None se la prova esatta non si può fare (operazioni diverse da + - * /, potenze non intere, funzioni, pi
    quando non è un simbolo). pi_simbolo: pi (nel testo) e la foglia PI (nell'albero) valgono lo stesso numero a caso,
    così si prova che la formula è giusta per qualunque valore di pi."""
    rnd = random.Random(seme)
    fatti = 0
    for _ in range(PUNTI_ESATTI * 4):
        punto = [_razionale_a_caso(rnd) for _ in nomi]
        amb_t = dict(zip(nomi, punto))
        amb_a = {'x%d' % i: p for i, p in enumerate(punto)}
        if pi_simbolo:
            amb_t['pi'] = amb_a['pi'] = _razionale_a_caso(rnd)
        try:
            a = calcola_albero_esatto(albero, amb_a)
            b = calcola_testo(testo, amb_t, esatto=True)
        except _NonEsatto:
            return None
        except ZeroDivisionError:
            continue                    # punto fuori dal dominio di una delle due: se ne prende un altro
        if b is None:
            return None
        if a != b:
            return False
        fatti += 1
        if fatti >= PUNTI_ESATTI:
            return True
    return None


# ---------------------------------------------------------------- unità di misura (analisi dimensionale)

BASI = ('m', 'kg', 's', 'K', 'A')
UNITA = {'1': {}, 'm': {'m': 1}, 'mm': {'m': 1}, 'kg': {'kg': 1}, 's': {'s': 1}, 'min': {'s': 1},
         'K': {'K': 1}, 'A': {'A': 1}, 'N': {'kg': 1, 'm': 1, 's': -2}, 'J': {'kg': 1, 'm': 2, 's': -2},
         'W': {'kg': 1, 'm': 2, 's': -3}, 'Pa': {'kg': 1, 'm': -1, 's': -2}, 'V': {'kg': 1, 'm': 2, 's': -3, 'A': -1},
         'ohm': {'kg': 1, 'm': 2, 's': -3, 'A': -2}, 'rad': {}, 'giri': {}, 'gradi': {}}


def dimensione(unita):
    """'kg/m^3', 'm/s^2', '1/min' -> vettore di esponenti sulle BASI."""
    def un(n):
        if isinstance(n, ast.Name):
            if n.id not in UNITA:
                raise ErroreAssiomi('unità sconosciuta: %s' % n.id)
            return np.array([UNITA[n.id].get(b, 0) for b in BASI], dtype=float)
        if isinstance(n, ast.Constant) and n.value == 1:
            return np.zeros(len(BASI))
        if isinstance(n, ast.BinOp):
            if isinstance(n.op, ast.Pow) and isinstance(n.right, ast.Constant):
                return un(n.left) * n.right.value
            a, b = un(n.left), un(n.right)
            if isinstance(n.op, ast.Mult):
                return a + b
            if isinstance(n.op, ast.Div):
                return a - b
        raise ErroreAssiomi('unità non leggibile: %s' % unita)
    return un(_leggi(unita))


def dimensione_albero(t, dims):
    """Dimensione del risultato dell'albero, dati i vettori degli ingressi; ErroreAssiomi se non torna
    (somma di grandezze diverse, radice di esponenti dispari, seno di una grandezza con dimensione)."""
    if isinstance(t, str):
        return dims[t] if t in dims else np.zeros(len(BASI))
    k, *a = t
    d = [dimensione_albero(v, dims) for v in a]
    if k in ('+', '-', 'min', 'max'):
        if not np.allclose(d[0], d[1]):
            raise ErroreAssiomi('somma di grandezze diverse in %s' % scrivi(t))
        return d[0]
    if k == '*':
        return d[0] + d[1]
    if k == '/':
        return d[0] - d[1]
    if k == 'sqrt':
        return d[0] / 2
    if k in ('abs', 'floor'):
        return d[0]
    if k == 'sin':
        if np.any(d[0]):
            raise ErroreAssiomi('seno di una grandezza con dimensione')
        return d[0]
    raise ErroreAssiomi('operazione senza analisi delle unità: %s' % k)


def unita_tornano(voce):
    dims = {'x%d' % i: dimensione(u) for i, u in enumerate(voce['unita_ingressi'])}
    dims.update({k: dimensione(u) for k, u in voce.get('unita_costanti', {}).items()})   # per esempio g in m/s^2
    return bool(np.allclose(dimensione_albero(voce['albero'], dims), dimensione(voce['unita_risultato'])))


# ---------------------------------------------------------------- confronti numerici

def _punti(campo, n, rnd):
    """n punti nel campo (lista di [basso, alto] per ingresso), bordi compresi."""
    lo = np.array([c[0] for c in campo], dtype=float)
    hi = np.array([c[1] for c in campo], dtype=float)
    k = len(campo)
    P = [lo + (hi - lo) * np.array([rnd.random() for _ in range(k)]) for _ in range(n)]
    P += [lo, hi] + [np.where(np.arange(k) == i, hi, lo) for i in range(k)]
    return np.array(P).T            # forma (ingressi, punti) come in motore.valori


def fattore_costante(a, b):
    """c tale che a = c * b su tutti i punti (tolleranza di motore.uguali), oppure None."""
    ok = np.isfinite(a) & np.isfinite(b) & (np.abs(b) > 1e-12)
    if ok.sum() < 3 or not np.isfinite(a).all() or not np.isfinite(b).all():
        return None
    c = float(np.median(a[ok] / b[ok]))
    if c == 0 or not np.isclose(a, c * b, rtol=TOLLERANZA, atol=TOLLERANZA).all():
        return None
    return c


def monomio(t):
    """True se l'albero è solo prodotti e quozienti di ingressi e numeri (come pi*r*r*h): un monomio si riconosce
    solo con fattore 1, perché a meno di un fattore spiegherebbe qualunque prodotto degli stessi ingressi
    (c*M*n sarebbe 'area del rettangolo'), cosa che la ricerca normale trova comunque in pochi istanti."""
    if isinstance(t, str):
        return True
    return t[0] in ('*', '/') and all(monomio(a) for a in t[1:])


def spiega(albero, X, y, n):
    """(ordine degli ingressi, fattore) con cui l'albero spiega y, oppure None. Regola unica, usata sia per
    riconoscere sia per cercare le coincidenze con i compiti di prova: qualunque ordine degli ingressi; fattore
    costante libero (3.14159 al posto di pi), ma 1 per i monomi."""
    for perm in itertools.permutations(range(n)):
        f = valori(albero, X[list(perm)], n)
        if monomio(albero):
            if np.isfinite(f).all() and np.isclose(y, f, rtol=TOLLERANZA, atol=TOLLERANZA).all():
                return perm, 1.0
            continue
        c = fattore_costante(y, f)
        if c is not None:
            return perm, c
    return None


# ---------------------------------------------------------------- compiti di prova (niente barare)

def compiti_di_prova(banco=BANCO):
    """[(file, nome, ingressi, testo del controllo)] dei compiti del banco e della riserva dello studente
    con un solo controllo 'risultato = ...' senza se/allora. Si leggono solo i testi, non si esegue nulla."""
    if not Path(banco).exists():
        return []
    b = json.loads(Path(banco).read_text(encoding='utf-8'))
    files = list(b.get('banco', [])) + ([b['riserva']] if b.get('riserva') else [])
    out = []
    for f in files:
        p = QUI / f
        if not p.exists():
            continue
        nome, ingressi = None, []
        for riga in p.read_text(encoding='utf-8').splitlines():
            r = riga.strip()
            if r.startswith('compito '):
                parti = r.split()
                nome = parti[1]
                ingressi = parti[parti.index('ingressi') + 1:] if 'ingressi' in parti else []
            elif r.startswith('controllo ') and nome:
                testo = r[len('controllo '):].strip()
                if testo.replace(' ', '').startswith('risultato=') and 'se(' not in testo.replace(' ', ''):
                    out.append((f, nome, ingressi, testo.split('=', 1)[1].strip()))
    return out


def coincidenze(albero, arita, compiti=None, seme=0):
    """Compiti di prova a cui la formula risponde, con la stessa regola del riconoscimento (spiega)."""
    compiti = compiti_di_prova() if compiti is None else compiti
    rnd = np.random.default_rng(seme)
    out = []
    for f, nome, ingressi, testo in compiti:
        if len(ingressi) != arita:
            continue
        X = rnd.uniform(1, 10, size=(arita, 40))
        try:
            y = np.array([calcola_testo(testo, dict(zip(ingressi, X[:, j]))) for j in range(X.shape[1])], dtype=float)
        except (ErroreAssiomi, ValueError, ZeroDivisionError):
            continue
        if spiega(albero, X, y, arita) is not None:
            out.append('%s (%s)' % (nome, f))
    return out


# ---------------------------------------------------------------- la libreria

class Assiomi:
    def __init__(self, percorso=FILE):
        self.percorso = Path(percorso)
        d = json.loads(self.percorso.read_text(encoding='utf-8')) if self.percorso.exists() else {}
        self.costanti = d.get('costanti', [])
        self.voci = d.get('voci', [])

    def certe(self, n=None):
        return [v for v in self.voci if v['stato'] == CERTA and (n is None or v['arita'] == n)]

    def cerca_nome(self, nome):
        return next((v for v in self.voci if v['nome'] == nome), None)

    def scrivi(self):
        """Scrittura sicura: file temporaneo nella stessa cartella, poi sostituzione."""
        testo = json.dumps(dict(versione=1, costanti=self.costanti, voci=self.voci), ensure_ascii=False, indent=1)
        fd, tmp = tempfile.mkstemp(dir=self.percorso.parent, suffix='.tmp')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(testo)
        os.replace(tmp, self.percorso)

    # -- uso

    def riconosci(self, X, y, n):
        """Prima voce certa di arità n che spiega gli esempi, in qualunque ordine degli ingressi e a meno di un
        fattore costante (per esempio 3.14159 al posto di pi; 1 per i monomi). Restituisce (voce, ordine, fattore)
        o None."""
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        if X.shape[1] < 3:
            return None                 # con meno di 3 esempi un fattore costante spiega troppo
        for v in self.certe(n):
            r = spiega(v['albero'], X, y, n)
            if r is not None:
                return v, r[0], r[1]
        return None

    def pezzi(self):
        """Alberi delle voci certe, da provare per primi nella ricerca (nome, arità, albero)."""
        return [(v['nome'], v['arita'], v['albero']) for v in self.certe()]

    # -- crescita

    def promuovi(self, nome, albero, nomi, controllo, campo, origine='skynet', compiti=None):
        """Una formula trovata da Skynet entra da sola come certa se (decisione dell'utente, 18/12/2026):
        1. viene da un controllo 'risultato = ESPRESSIONE' (non solo da esempi);
        2. supera la prova esatta (solo + - * /);
        3. è definita e uguale alla regola su tutto il campo valido, bordi compresi;
        4. non risponde a un compito di prova (banco o riserva dello studente).
        Con 1, 3 e 4 ma senza prova esatta possibile entra come candidata. Restituisce la voce."""
        n = len(nomi)
        if self.cerca_nome(nome):
            raise ErroreAssiomi('c\'è già un assioma con nome %s' % nome)
        t = controllo.replace(' ', '')
        if not t.startswith('risultato=') or t.count('=') != 1 or 'se(' in t:
            raise ErroreAssiomi('serve un controllo della forma risultato = espressione, senza se/allora')
        testo = controllo.split('=', 1)[1].strip()
        if len(campo) != n:
            raise ErroreAssiomi('serve un campo valido per ogni ingresso')
        # 3. sul campo: definita ovunque e uguale alla regola (anche dove la prova esatta non arriva)
        rnd = random.Random(0)
        P = _punti(campo, 400, rnd)
        f = valori(albero, P, n)
        r = np.array([_testo_o_nan(testo, dict(zip(nomi, P[:, j]))) for j in range(P.shape[1])])
        if not np.isfinite(f).all() or not np.isfinite(r).all():
            raise ErroreAssiomi('la formula o la regola non è definita in tutto il campo valido')
        if not np.isclose(f, r, rtol=TOLLERANZA, atol=TOLLERANZA).all():
            raise ErroreAssiomi('la formula non è uguale alla regola in tutto il campo valido')
        # doppioni: una voce certa che la spiega già (a meno di ordine e fattore) non serve una seconda volta
        gia = self.riconosci(P, f, n)
        if gia is not None:
            raise ErroreAssiomi('c\'è già: %s * %s' % (repr(round(gia[2], 12)), gia[0]['nome']))
        # 4. niente barare
        c = coincidenze(albero, n, compiti)
        if c:
            raise ErroreAssiomi('risponde a un compito di prova: ' + ', '.join(c))
        # 2. prova esatta
        esito = prova_esatta(albero, testo, nomi)
        voce = dict(nome=nome, arita=n, albero=albero, formula=scrivi(albero), riferimento=testo, ingressi=list(nomi),
                    unita_ingressi=None, unita_risultato=None, campo=[list(map(float, c)) for c in campo],
                    fonte='trovata da Skynet con il controllo: ' + controllo, origine=origine,
                    stato=CERTA if esito else CANDIDATA,
                    verifica=dict(esatta=esito, punti_esatti=PUNTI_ESATTI if esito else 0, punti_campo=P.shape[1],
                                  compiti_di_prova='nessuna coincidenza'),
                    data=datetime.now().isoformat(timespec='seconds'))
        if esito is False:
            raise ErroreAssiomi('la prova esatta dice che la formula è diversa dalla regola')
        self.voci.append(voce)
        self.scrivi()
        return voce

    def approva(self, nome):
        """L'utente approva una candidata: diventa certa."""
        v = self.cerca_nome(nome)
        if not v or v['stato'] != CANDIDATA:
            raise ErroreAssiomi('nessuna candidata con nome %s' % nome)
        v['stato'] = CERTA
        v['verifica']['approvata'] = datetime.now().isoformat(timespec='seconds')
        self.scrivi()
        return v

    # -- controllo di tutta la libreria

    def verifica_tutto(self, compiti=None):
        """Ricontrolla ogni voce: albero uguale al testo di riferimento (esatto dove si può, con pi come simbolo;
        altrimenti numerico su tutto il campo), valori di riferimento della fonte, unità, nessuna coincidenza
        con i compiti di prova. Restituisce [(nome, [problemi])]; lista vuota di problemi = voce a posto."""
        out = []
        nomi_visti = set()
        for v in self.voci:
            prob = []
            if v['nome'] in nomi_visti:
                prob.append('nome ripetuto')
            nomi_visti.add(v['nome'])
            n = v['arita']
            esito = prova_esatta(v['albero'], v['riferimento'], v['ingressi'], pi_simbolo=True)
            if esito is False:
                prob.append('albero diverso dal riferimento (prova esatta)')
            P = _punti(v['campo'], 200, random.Random(1))
            f = valori(v['albero'], P, n)
            r = np.array([_testo_o_nan(v['riferimento'], dict(zip(v['ingressi'], P[:, j]))) for j in range(P.shape[1])])
            if not (np.isfinite(f).all() and np.isclose(f, r, rtol=TOLLERANZA, atol=TOLLERANZA).all()):
                prob.append('albero diverso dal riferimento nel campo')
            for ingressi, atteso in v.get('valori_noti', []):
                got = valori(v['albero'], np.array(ingressi, dtype=float).reshape(n, 1), n)[0]
                if not math.isclose(got, atteso, rel_tol=1e-6, abs_tol=1e-9):
                    prob.append('valore noto sbagliato: %s -> %s invece di %s' % (ingressi, got, atteso))
            if v.get('unita_ingressi'):
                try:
                    if not unita_tornano(v):
                        prob.append('unità che non tornano')
                except ErroreAssiomi as e:
                    prob.append(str(e))
            c = coincidenze(v['albero'], n, compiti)
            if c:
                prob.append('risponde a un compito di prova: ' + ', '.join(c))
            out.append((v['nome'], prob))
        return out


def _testo_o_nan(testo, amb):
    try:
        return float(calcola_testo(testo, amb))
    except (ZeroDivisionError, ValueError, OverflowError):
        return float('nan')


if __name__ == '__main__':
    a = Assiomi()
    tutto = a.verifica_tutto()
    for nome, prob in tutto:
        print(('OK   ' if not prob else 'NO   ') + nome + ('' if not prob else ': ' + '; '.join(prob)))
    print('%d voci, %d a posto' % (len(tutto), sum(not p for _, p in tutto)))
