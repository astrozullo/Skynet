"""Motore di Skynet.

Riusa senza modifiche il nucleo GENESI (nucleo13, nucleo14, memoria16).
- correggi: stesso algoritmo di motore19.correggi (GENESI 1.9), con libreria e rete come parametri.
  In modalità base chiama nucleo14.cerca14 originale con la stessa grammatica di GENESI.
- operazioni estese (dalla 0.4): divisione '/' e radice 'sqrt', attivabili per compito.
  Si aggiungono in coda alla tabella OPS di nucleo13; la grammatica base le toglie,
  così le mosse e il loro ordine restano identici a GENESI.
- cerca: copia generica di nucleo14.cerca14 (stesso algoritmo) che accetta un criterio
  di accettazione diverso e una classe di stato diversa. Serve per:
  * cerca_diversa: seconda formula coerente con i dati ma diversa dalla prima su un punto sonda;
  * la ricerca in modalità estesa, con uno stato che tollera i valori non finiti.
- sonde: punti semplici su cui confrontare due formule.
- scrivi: scrittura in C o Python di un albero, comprese le operazioni estese.
"""
import heapq, itertools, math
from time import process_time
import numpy as np
import nucleo13
from nucleo13 import esegui, codice, Stato, OPS
from nucleo14 import cerca14, forma, combinazioni, valuta
from memoria16 import Multi
import inverse

STATI = 100000
COMPLETAMENTI = 100000000
MOSSE = 9          # lunghezza massima di un'espressione (GENESI 1.9: 7; 9 dalla 0.7.2)
RIPARTENZE = 8     # massimo correzioni con controesempi, come in GENESI 1.9

# Operazioni estese: aggiunte in coda, quindi l'ordine delle operazioni originali non cambia.
ESTESE = {'/': ('R', 'RR', np.divide), 'sqrt': ('R', 'R', np.sqrt)}
for _k, _v in ESTESE.items():
    OPS.setdefault(_k, _v)


class _Operazioni(dict):
    """Dalla 0.7.10: la tabella delle operazioni di nucleo13, con le stesse voci, che sa anche ricostruire dal nome le
    operazioni inverse trovate da Skynet (vedi inverse.py). Le inverse non entrano fra le voci, quindi la grammatica e le
    mosse della ricerca restano quelle di prima; si calcolano solo dove compaiono in una formula (pezzi, memoria)."""

    def __missing__(self, k):
        if inverse.e_inversa(k):
            return inverse.operazione(k)
        raise KeyError(k)


OPS = _Operazioni(OPS)
nucleo13.OPS = OPS          # esegui e tipo di nucleo13 leggono la tabella dal loro modulo (il file non cambia)


def sostituisci(t, env):
    """Sostituzione simultanea delle foglie: le variabili in env diventano i sottoalberi dati."""
    if isinstance(t, str):
        return env.get(t, t)
    return (t[0], *(sostituisci(a, env) for a in t[1:]))


class _Pezzi:
    """Pezzi (dalla 0.5): formule confermate usate come una mossa sola, con 1-3 argomenti.
    A differenza dei moduli di GENESI il corpo può ripetere gli argomenti e contenere costanti.
    Si aggiungono in coda alla grammatica, quindi senza pezzi le mosse restano quelle di GENESI."""

    def aggiungi_pezzi(self, pezzi):
        for i, (nome, k, t) in enumerate(pezzi):
            chiave = 'Q%d' % i
            self.lib[chiave] = t
            self.sig[chiave] = ('R', 'R' * k)
            self.pezzi[chiave] = nome

    def applica(self, k, a, simbolico=False):
        if k in self.pezzi:
            env = {'x%d' % i: v for i, v in enumerate(a)}
            return sostituisci(self.lib[k], env) if simbolico else esegui(self.lib[k], env)
        return super().applica(k, a, simbolico)

    def nominato(self, path):
        """Come Grammatica.albero, ma i pezzi restano chiamate per nome: ('#nome', argomenti...)."""
        it = iter(path)

        def rec(tipo):
            k = next(it)
            o, s = self.sig[k]
            a = [rec(t) for t in s]
            if k in self.pezzi:
                return ('#' + self.pezzi[k], *a)
            if k in self.lib:
                return self.applica(k, a, True)
            return (k, *a) if s else k
        return rec('R')


class MultiBase(_Pezzi, Multi):
    """Grammatica di GENESI 1.9: senza le operazioni estese, stesse mosse nello stesso ordine."""

    def __init__(self, n, cost, lib):
        super().__init__(n, cost, lib)
        self.pezzi = {}
        for k in ESTESE:
            self.sig.pop(k, None)


class MultiEsteso(_Pezzi, Multi):
    """Grammatica con divisione e radice."""

    def __init__(self, n, cost, lib):
        super().__init__(n, cost, lib)
        self.pezzi = {}


def _usa_estese(t):
    if isinstance(t, str):
        return False
    return t[0] in ESTESE or any(_usa_estese(a) for a in t[1:])


def serve_stato_esteso(g):
    """Lo stato robusto serve se la grammatica può produrre divisioni o radici: operazioni estese,
    oppure pezzi o moduli che le contengono. Altrimenti si usa lo stato originale di GENESI."""
    return isinstance(g, MultiEsteso) or any(_usa_estese(t) for t in g.lib.values())


def grammatica(n, costanti, lib, esteso=False, pezzi=()):
    g = (MultiEsteso if esteso else MultiBase)(n, list(costanti), lib)
    if pezzi:
        g.aggiungi_pezzi(pezzi)
    return g


class StatoEsteso(Stato):
    """Come nucleo13.Stato, ma le sonde con divisione per zero o radice di negativi
    producono valori grandi e finiti invece di nan/inf, che renderebbero illeggibili le caratteristiche."""

    def stima(self, path):
        with np.errstate(all='ignore'):
            z = super().stima(path)
        return np.nan_to_num(z, nan=1e12, posinf=1e12, neginf=-1e12)


def valori(t, X, nvar):
    """Valuta l'albero t sulle colonne di X (nvar righe). Restituisce sempre un vettore."""
    env = {'x%d' % i: X[i] for i in range(nvar)}
    with np.errstate(all='ignore'):
        return np.broadcast_to(np.asarray(esegui(t, env), dtype=float), (X.shape[1],)).copy()


def uguali(a, b):
    return np.isclose(a, b, atol=1e-9, rtol=1e-9)


def scrivi(t, py=False):
    """Come nucleo13.codice, più divisione e radice. Per le operazioni originali dà lo stesso testo."""
    if isinstance(t, str):
        return t
    k, *args = t
    a = [scrivi(v, py) for v in args]
    if k.startswith('#'):                      # chiamata di un pezzo
        return k[1:] + '(' + ', '.join(a) + ')'
    if inverse.e_inversa(k):                   # dalla 0.7.10: operazione inversa trovata da Skynet
        return inverse.chiamata_py(k, a[0]) if py else inverse.nome(k) + '(' + a[0] + ')'
    if k in ('+', '-', '*', '<', '/'):
        return '(%s %s %s)' % (a[0], k, a[1])
    if k == 'if':
        return '(%s if %s else %s)' % (a[1], a[0], a[2]) if py else '(%s ? %s : %s)' % (a[0], a[1], a[2])
    n = ({'sin': 'math.sin', 'floor': 'math.floor', 'sqrt': 'math.sqrt'} if py
         else {'abs': 'fabs', 'min': 'fmin', 'max': 'fmax'}).get(k, k)
    return n + '(' + ','.join(a) + ')'


def correggi(x, y, v, w, lib, rete, secondi=10., costanti=(), limite=RIPARTENZE, esteso=False, pezzi=()):
    """Sintesi guidata da controesempi con budget cumulativo (GENESI motore19.correggi)."""
    if not np.isfinite(secondi) or secondi <= 0 or limite < 0:
        raise ValueError('Configurazione non valida')
    g = grammatica(len(x), costanti, lib, esteso, pezzi)
    start = process_time()
    tot = dict(stati=0, mosse=0, completamenti=0)
    passi = []

    def fine(stop, t=None):
        out = dict(stop=stop, cpu=process_time() - start, passi=passi, **tot)
        if t is not None:
            out['albero'] = t
        return out

    for giro in range(limite + 1):
        if process_time() - start >= secondi:
            return fine('tempo')
        if tot['stati'] >= STATI:
            return fine('stati')
        if tot['completamenti'] >= COMPLETAMENTI:
            return fine('completamenti')
        with np.errstate(all='ignore'):
            if serve_stato_esteso(g):
                r = cerca(g, x, y, rete, STATI - tot['stati'], COMPLETAMENTI - tot['completamenti'],
                          start + secondi, stato=StatoEsteso)
            else:
                r = cerca14(g, x, y, rete, STATI - tot['stati'], MOSSE,
                            COMPLETAMENTI - tot['completamenti'], start + secondi)
        for k in tot:
            tot[k] += r[k]
        p = dict(cpu=process_time() - start, esempi=len(y), stati=r['stati'], completamenti=r['completamenti'])
        passi.append(p)
        if p['cpu'] > secondi:
            return fine('tempo')
        if 'albero' not in r:
            return fine(next((k for k, b in [('stati', STATI), ('completamenti', COMPLETAMENTI)]
                              if tot[k] >= b), 'coda vuota'))
        t = r['albero']
        p.update(albero=t, formula=codice(t), aggiunti=[], path=r.get('path'))
        if not len(w):
            return fine('senza verifica', t)
        with np.errstate(all='ignore'):
            z = np.broadcast_to(esegui(t, dict(zip(g.var, v))), w.shape)
        bad = np.flatnonzero(~np.isclose(z, w, atol=1e-9, rtol=1e-9))
        p['errori'] = len(bad)
        if not len(bad):
            return fine('verificata', t)
        if giro == limite:
            return fine('limite correzioni')
        # Un errore grande e fino a tre altri punti distribuiti nel campione.
        with np.errstate(all='ignore'):
            worst = bad[np.argmax(abs(z[bad] - w[bad]) / (1 + abs(w[bad])))]
        idx =list(dict.fromkeys([worst, *bad[np.linspace(0, len(bad) - 1, min(4, len(bad)), dtype=int)]]))[:4]
        p['aggiunti'] = [dict(x=v[:, j].tolist(), atteso=float(w[j]), ottenuto=float(z[j])) for j in idx]
        x = np.column_stack((x, v[:, idx]))
        y = np.r_[y, w[idx]]


QUOTA_SENZA_PEZZI = .4      # quota cumulativa di tempo della fase senza pezzi scelti (usa automatico); ridistribuzione provata dopo la 0.6.4 (esperimento «quote», nessun cambio dei valori predefiniti)
QUOTA_TRE_PEZZI = .7        # quota cumulativa alla fine della fase da 3 pezzi (la fase da 6 arriva a 1)
FASE_PEZZO_ESATTO = False   # con un'identità esatta si prova prima quel pezzo da solo: provata nella 0.6.4, non aiuta e peggiora un compito, spenta
MAX_PEZZI = 6      # pezzi per compito, in totale (scelti a mano + scelti da Skynet)


def _ranghi(y):
    return np.argsort(np.argsort(y, kind='stable'), kind='stable') + 1


def dipendenza_bersagli(V, ranghi):
    """Come dipendenza_molti, ma per più bersagli insieme (lista di vettori di ranghi): l'ordinamento
    delle serie si fa una volta sola. Forma del risultato: (bersagli, ...)."""
    n = V.shape[-1]
    if n < 6:
        return np.full((len(ranghi),) + V.shape[:-1], -1.)
    buoni = np.isfinite(V).all(-1)
    V = np.where(np.isfinite(V), V, 0.)
    buoni = buoni & (V.max(-1) > V.min(-1))
    ordine = np.argsort(V, axis=-1, kind='stable')
    out = []
    for ry in ranghi:
        s = 1. - 3. * np.abs(np.diff(ry[ordine], axis=-1)).sum(-1) / (n * n - 1.)
        out.append(np.where(buoni, s, -1.))
    return np.stack(out)


def dipendenza_molti(V, ry):
    """dipendenza di tante serie di valori insieme: V ha forma (..., n), ry sono i ranghi di y (n punti).
    Restituisce un punteggio per ogni serie (-1 se la serie è costante o non finita)."""
    return dipendenza_bersagli(V, [ry])[0]


def dipendenza(v, y):
    """Quanto y è una funzione di v (coefficiente xi di Chatterjee, da circa 0 a circa 1).
    Non richiede che la funzione sia monotona o lineare. Con pochi punti è rumoroso: serve solo a ordinare."""
    return float(dipendenza_molti(np.asarray(v, dtype=float)[None], _ranghi(y))[0])


# Argomenti composti dei pezzi: due foglie unite da una di queste operazioni, per esempio p + p o a * b.
ARGOMENTI_COMPOSTI = (('+', np.add), ('-', np.subtract), ('*', np.multiply))
MARGINE_COMPOSTI = .02      # un argomento composto sostituisce uno semplice solo se lo batte di almeno questo


def argomenti_composti(col, foglie):
    """[(testo, vettore)] per (foglia op foglia) con almeno un ingresso, senza duplicati di valore
    e senza ripetere i valori delle foglie semplici."""
    visti = {np.round(col[k], 9).tobytes() for k in foglie}
    var = [k for k in foglie if k[0] == 'x' and k[1:].isdigit()]
    out = []
    for a in foglie:
        for b in foglie:
            if a not in var and b not in var:
                continue
            for op, f in ARGOMENTI_COMPOSTI:
                with np.errstate(all='ignore'):
                    v = f(col[a], col[b])
                chiave = np.round(v, 9).tobytes()
                if chiave not in visti and np.all(np.isfinite(v)):
                    visti.add(chiave)
                    out.append(('(%s %s %s)' % (a, op, b), v))
    return out


def _valori_pezzo(t, k, pool):
    """Valori del pezzo t (k argomenti) per ogni combinazione di argomenti presi da pool
    (una lista di k matrici (m_j, n)). Forma del risultato: (m_0, ..., m_{k-1}, n)."""
    n = pool[0].shape[1]
    env = {}
    for j, p in enumerate(pool):
        forma = [1] * k + [n]
        forma[j] = p.shape[0]
        env['x%d' % j] = p.reshape(forma)
    with np.errstate(all='ignore'):
        v = esegui(t, env)
    return np.broadcast_to(np.asarray(v, dtype=float), tuple(p.shape[0] for p in pool) + (n,))


def _punteggi(t, k, pool, ry):
    """Punteggi di dipendenza del pezzo t per ogni combinazione di argomenti: forma (m_0, ..., m_{k-1})."""
    return dipendenza_molti(_valori_pezzo(t, k, pool), ry)


MARGINE_ACCANTO = .02       # un pezzo "accanto a un ingresso" sostituisce la scelta diretta solo se la batte di questo


def bersagli_accanto(X, y, esteso=False):
    """Bersagli per i pezzi che servono insieme a un ingresso u: se il risultato è v + u, v - u, u - v, v * u
    (e, con le operazioni estese, v / u, u / v) con v il valore del pezzo, allora y - u, y + u, u - y, y / u
    (y * u, u / y) è una funzione di v. Restituisce [(descrizione, ranghi, dipendenza dal solo u)], senza i
    bersagli non finiti o con divisioni per zero. L'ultimo numero serve a scartare le ipotesi in cui il bersaglio
    è già spiegato da u da solo (succede quando y ha una scala molto più piccola di u): lì qualunque pezzo
    che dipende da u sembrerebbe utile per caso."""
    out = []
    for i in range(X.shape[0]):
        u, nome = X[i], 'x%d' % i
        voci = [('v + ' + nome, y - u), ('v - ' + nome, y + u), (nome + ' - v', u - y)]
        if np.all(np.abs(u) > 1e-9):
            voci.append(('v * ' + nome, y / u))
        if esteso:
            voci.append(('v / ' + nome, y * u))
            if np.all(np.abs(y) > 1e-9):
                voci.append((nome + ' / v', u / y))
        for d, b in voci:
            if np.all(np.isfinite(b)):
                r = _ranghi(b)
                out.append((d, r, float(dipendenza_molti(u[None], r)[0]), b))
    return out


IPOTESI_ESATTE = ('identità', 'due usi', 'annidato')       # le ipotesi di 'con' che sono identità sui valori, non punteggi
MAX_ASSEGNAZIONI_RIPETUTI = 100     # oltre questo numero di assegnazioni (pezzi a 3 argomenti) non si provano i due usi
TOLLERANZA_IDENTITA = 1e-9
MAX_COMBINAZIONI_ANNIDATO = 250000  # dalla 0.7.2: con pezzi a 4 argomenti il controllo «annidato» costava minuti; i pezzi a 3 argomenti restano sotto fino a 12 foglie
MAX_ASSEGNAZIONI_COPPIE = 100       # come per i due usi: le coppie si provano solo fra pezzi con al più tante assegnazioni
BLOCCO_COPPIE = 200000              # coppie di assegnazioni controllate per volta su tutti i punti (limita la memoria)


def _uguali(A, B):
    return np.all(np.abs(A - B) <= TOLLERANZA_IDENTITA * (1. + np.abs(B)), axis=-1)


def valori_assegnazioni(t, k, F, e_var):
    """Valori del pezzo t per ogni assegnazione di foglie agli argomenti, una riga per assegnazione (forma (a, n)),
    tenendo solo quelle con almeno un ingresso, valori finiti e non costanti."""
    V = _valori_pezzo(t, k, [F] * k)
    n = V.shape[-1]
    ok = np.logical_or.reduce(np.meshgrid(*([e_var] * k), indexing='ij')).reshape(-1)
    V = V.reshape(-1, n)
    return V[ok & np.isfinite(V).all(-1) & (V.max(-1) > V.min(-1))]


def ipotesi_coppie(valori, y, nomi):
    """Coppie di pezzi DIVERSI la cui somma o differenza è esattamente il risultato (dalla 0.7.1):
    y = v_P + v_Q, y = v_P - v_Q (comprende y = v_Q - v_P scambiando i ruoli), con v_P e v_Q valori dei due pezzi
    per una qualche assegnazione di foglie (valori_assegnazioni). Stessa tolleranza delle altre identità
    (TOLLERANZA_IDENTITA, su tutti i punti), solo sul risultato y, solo pezzi con al più MAX_ASSEGNAZIONI_COPPIE
    assegnazioni. Il controllo procede per esclusione: primo punto, primi 8 punti, tutti i punti (il risultato è lo
    stesso del controllo diretto su tutti i punti, cambia solo la velocità).
    valori: per ogni pezzo la matrice (a, n) o None; nomi: i nomi dei pezzi.
    Restituisce {indice del pezzo: descrizione}, per esempio 'due pezzi: ipotenusa + scostamento'."""
    blocchi = [(i, V) for i, V in enumerate(valori) if V is not None and 0 < len(V) <= MAX_ASSEGNAZIONI_COPPIE]
    if len(blocchi) < 2:
        return {}
    V = np.concatenate([B for _, B in blocchi])
    chi = np.concatenate([np.full(len(B), i) for i, B in blocchi])
    out = {}
    for op, A in (('+', y[None, :] - V), ('-', V - y[None, :])):     # che cosa dovrebbe valere v_Q, dato v_P (riga)
        M = np.abs(A[:, None, 0] - V[None, :, 0]) <= TOLLERANZA_IDENTITA * (1. + np.abs(V[None, :, 0]))
        M &= chi[:, None] != chi[None, :]                               # due pezzi diversi
        P, Q = np.nonzero(M)
        for s in range(0, len(P), BLOCCO_COPPIE):
            p, q = P[s:s + BLOCCO_COPPIE], Q[s:s + BLOCCO_COPPIE]
            for fine in (8, None):
                if len(p):
                    ok = _uguali(A[p, :fine], V[q, :fine])
                    p, q = p[ok], q[ok]
            for a, b in zip(chi[p], chi[q]):
                d = 'due pezzi: %s %s %s' % (nomi[a], op, nomi[b])
                out.setdefault(int(a), d)
                out.setdefault(int(b), d)
    return out


def ipotesi_ripetute(t, k, F, e_var, bersagli):
    """Identità esatte sui valori (i dati sono esatti), che il punteggio di rango non vede bene quando ci sono
    valori ripetuti (il massimo possibile scende):
      identità:   bersaglio (il risultato, oppure il risultato tolto o combinato con un ingresso) = valore del pezzo;
      due usi:    bersaglio = v_a + v_b oppure v_a - v_b, con v_a e v_b il valore del pezzo con due assegnazioni
                  diverse di argomenti (per esempio volume_cilindro(D, h) - volume_cilindro(d, h));
      annidato:   bersaglio = pezzo con uno degli argomenti uguale al valore del pezzo stesso
                  (per esempio parallelo(parallelo(a, b), c)).
    Il controllo è sull'uguaglianza dei valori, non sulla dipendenza: «T - v_b è una funzione di v_a» sarebbe vero
    anche per due valori grandi legati fra loro (misurato: giri_mandrino(a, b) e giri_mandrino(b, a)).
    bersagli: [(descrizione, bersaglio)]. I due usi si provano solo se le assegnazioni sono al massimo
    MAX_ASSEGNAZIONI_RIPETUTI; l'annidato solo se le combinazioni da calcolare sono al massimo MAX_COMBINAZIONI_ANNIDATO. Restituisce la descrizione della prima identità trovata, o None."""
    V = valori_assegnazioni(t, k, F, e_var)
    if not len(V):
        return None
    uguali = _uguali
    for nome, T in bersagli:
        sfx = '' if nome == 'y' else ' su ' + nome
        if uguali(V, T[None, :]).any():                                 # un solo uso: bersaglio = valore del pezzo
            return 'identità' + sfx
        if len(V) <= MAX_ASSEGNAZIONI_RIPETUTI:
            for segno, op in ((-1., '+'), (1., '-')):                   # T = va + vb → va = T - vb; T = va - vb → va = T + vb
                A = T[None, :] + segno * V                              # (b, n): quello che dovrebbe valere v_a
                M = uguali(A[:, None, :], V[None, :, :])                # (b, a)
                np.fill_diagonal(M, False)
                if M.any():
                    return 'due usi: v_a %s v_b%s' % (op, sfx)
        for j in range(k if len(V) * F.shape[0] ** (k - 1) <= MAX_COMBINAZIONI_ANNIDATO else 0):   # annidato: l'argomento j è il valore del pezzo
            pool = [F] * k
            pool[j] = V
            if uguali(_valori_pezzo(t, k, pool), T).any():
                return 'annidato' + sfx
    return None


def _ranghi_righe(A):
    return np.argsort(np.argsort(A, axis=-1, kind='stable'), axis=-1, kind='stable') + 1


def classifica_pezzi(X, y, candidati, foglie, nvar, composti=True, accanto=True, esteso=False, ripetuti=True,
                     coppie=True):
    """Ordina i pezzi in memoria dal più al meno promettente per questo compito.
    Per ogni pezzo prova i modi di assegnare agli argomenti ingressi o costanti, e tiene il punteggio
    di dipendenza più alto fra il valore del pezzo e il risultato cercato. Con composti=True prova anche
    modi con un solo argomento composto (due foglie unite da + - *, per esempio p + p), che deve battere
    il migliore semplice di almeno MARGINE_COMPOSTI: più combinazioni significano più punteggi alti per caso.
    Con accanto=True prova anche i pezzi che servono insieme a un ingresso (per esempio ipotenusa(a, b) - a):
    se y - a, y + a, a - y o y / a (con esteso anche y * a, a / y) è funzione del valore del pezzo, il pezzo
    conta come promettente. Anche questo deve battere la scelta diretta di almeno MARGINE_ACCANTO.
    Un pezzo che serve in modi più complessi (per esempio ipotenusa(a, b) * c - a) può avere un punteggio
    basso: l'ordine è un'euristica, non una prova di utilità.
    candidati: [(nome, arità, albero)], dal più vecchio al più recente. Restituisce
    [dict(nome, arita, albero, punteggio, argomenti, composti, con)], il migliore per primo
    ('con' dice come si combina con un ingresso, per esempio 'v - x0', oppure None).
    Con coppie=True (dalla 0.7.1) riconosce anche il risultato uguale alla somma o differenza di due pezzi diversi
    (vedi ipotesi_coppie): entrambi i pezzi ricevono il punteggio massimo, come le identità esatte, e 'con' vale
    per esempio 'due pezzi: ipotenusa + scostamento'. Non conta come 'esatto' (la fase del pezzo esatto, spenta,
    prova un pezzo da solo, che qui non basta). Come i due usi, le coppie valgono solo con accanto=True: accanto=False
    resta l'ordine della 0.6.1. Le assegnazioni che valgono esattamente un ingresso non contano come pezzo della coppia."""
    n = X.shape[1]
    col = {k: (X[int(k[1:])] if k[0] == 'x' and k[1:].isdigit() else np.full(n, float(k))) for k in foglie}
    ry = _ranghi(y)
    F = np.stack([col[k] for k in foglie])
    e_var = np.array([k[0] == 'x' and k[1:].isdigit() for k in foglie])
    comp = argomenti_composti(col, foglie) if composti else []
    C = np.stack([v for _, v in comp]) if comp else None
    bers = bersagli_accanto(X, y, esteso) if accanto else []
    solo_u = np.array([b[2] for b in bers])
    # bersagli per i pezzi usati più volte: il risultato stesso (nessun ingresso da togliere) e quelli «accanto»
    rip = ([('y', y)] + [(b[0], b[3]) for b in bers]) if (accanto and ripetuti) else []
    out = []
    valori = []                         # valori per assegnazione di ogni pezzo, per le coppie
    for pos, (nome, k, t) in enumerate(candidati):
        # solo foglie; l'assegnazione fatta solo di costanti dà un valore costante: inutile
        S = _punteggi(t, k, [F] * k, ry)
        S = np.where(np.logical_or.reduce(np.meshgrid(*([e_var] * k), indexing='ij')), S, -1.)
        i = np.unravel_index(np.argmax(S), S.shape)
        migliore, scelta = float(S[i]), tuple(foglie[a] for a in i)
        if C is not None:
            soglia = migliore + MARGINE_COMPOSTI
            for j in range(k):
                pool = [F] * k
                pool[j] = C
                S = _punteggi(t, k, pool, ry)
                i = np.unravel_index(np.argmax(S), S.shape)
                if float(S[i]) > soglia:
                    soglia = float(S[i])
                    migliore = soglia
                    scelta = tuple(comp[a][0] if q == j else foglie[a] for q, a in enumerate(i))
        con = None                      # come il pezzo si combina con un ingresso, se è così che spiega meglio y
        if bers:
            # «y = pezzo ⊕ ingresso» è un'affermazione esatta: se vale, il bersaglio trasformato è il valore del pezzo
            # e la dipendenza è la massima possibile con n punti, (n - 2) / (n + 1). Con più ipotesi da provare
            # (ingressi × operazioni × argomenti) il rumore sale (misurato: mediana 0,26 → 0,58 su dati casuali),
            # quindi un'ipotesi parziale non basta: conta solo quella quasi perfetta.
            n = X.shape[1]
            soglia = max(migliore + MARGINE_ACCANTO, (n - 2.) / (n + 1.) - MARGINE_ACCANTO)
            for j in ([None] + list(range(k)) if C is not None else [None]):
                pool = [F] * k
                if j is not None:
                    pool[j] = C
                S = dipendenza_bersagli(_valori_pezzo(t, k, pool), [b[1] for b in bers])      # (bersagli, m_0, ...)
                # il pezzo conta solo se spiega il bersaglio meglio del solo ingresso
                S = np.where(S > solo_u.reshape((-1,) + (1,) * (S.ndim - 1)) + MARGINE_ACCANTO, S, -1.)
                if j is None:
                    S = np.where(np.logical_or.reduce(np.meshgrid(*([e_var] * k), indexing='ij')), S, -1.)
                i = np.unravel_index(np.argmax(S), S.shape)
                if float(S[i]) > soglia:
                    soglia = migliore = float(S[i])
                    con = bers[i[0]][0]
                    scelta = tuple(comp[a][0] if q == j else foglie[a] for q, a in enumerate(i[1:]))
        if rip:
            # identità esatta sui valori: vale il punteggio massimo possibile, come un'ipotesi «accanto» perfetta
            d = ipotesi_ripetute(t, k, F, e_var, rip)
            if d is not None and (n - 2.) / (n + 1.) > migliore + MARGINE_ACCANTO:
                migliore, con = (n - 2.) / (n + 1.), d
        out.append(dict(nome=nome, arita=k, albero=t, punteggio=migliore, argomenti=scelta, recente=pos,
                        composti=sum(a not in foglie for a in scelta) + (con is not None), con=con,
                        esatto=con is not None and con.startswith(IPOTESI_ESATTE)))
        if coppie and accanto:
            V = valori_assegnazioni(t, k, F, e_var)
            # un'assegnazione che vale esattamente un ingresso (per esempio somma3(a, 0, 0) = a) non è un secondo pezzo:
            # y = pezzo ± ingresso è già l'ipotesi «accanto»; lasciarla promuoverebbe pezzi inutili
            valori.append(V[~_uguali(V[:, None, :], X[None, :, :]).any(-1)])
    if coppie and accanto:
        n = X.shape[1]
        massimo = (n - 2.) / (n + 1.)
        for i, d in ipotesi_coppie(valori, y, [c[0] for c in candidati]).items():
            e = out[i]
            if not e['esatto'] and massimo > e['punteggio'] + MARGINE_ACCANTO:
                e['composti'] += e['con'] is None
                e['punteggio'], e['con'] = massimo, d
    # a parità di punteggio: prima gli argomenti semplici, poi i pezzi imparati più di recente
    out.sort(key=lambda d: (-round(d['punteggio'], 6), d['composti'], -d['recente']))
    return out


def piano_scuola(ordinati, posti, preferiti=()):
    """Insiemi di pezzi da provare, in ordine, con la quota di tempo cumulativa di ogni fase.
    Prima i pezzi già usati con successo per questo compito (se ci sono), poi nessun pezzo scelto,
    poi, se la classifica ha trovato un'identità esatta, quel pezzo da solo (la ricerca con un pezzo solo è
    molto più veloce che con tre), poi i 3 più promettenti, poi tutti quelli che stanno nei posti liberi."""
    scelti = ordinati[:posti]
    pref = [e for e in ordinati if e['nome'] in preferiti][:posti]
    if not scelti:
        return [([], 1.)]
    piano = []
    if pref:
        piano.append((pref, .4))
    senza = QUOTA_SENZA_PEZZI if not pref else QUOTA_SENZA_PEZZI + .15
    piano.append(([], senza))
    esatti = [e for e in scelti if e.get('esatto')][:1] if FASE_PEZZO_ESATTO else []
    if esatti and len(scelti) > 1:
        piano.append((esatti, senza + .15))
    if len(scelti) <= 3:
        return piano + [(scelti, 1.)]
    return piano + [(scelti[:3], QUOTA_TRE_PEZZI + (.05 if pref else 0.) + (.05 if esatti else 0.)), (scelti, 1.)]


def correggi_scuola(x, y, v, w, lib, rete, secondi=10., costanti=(), limite=RIPARTENZE, esteso=False,
                    pezzi=(), candidati=(), preferiti=(), accanto=True):
    """Come correggi, ma se la ricerca senza altri pezzi non trova nulla prova pezzi della memoria scelti
    da Skynet (scuola). Fase 1: solo i pezzi già dati, 40% del tempo. Con FASE_PEZZO_ESATTO (spenta) e un'identità esatta
    (pezzo usato due volte o annidato, vedi ipotesi_ripetute) seguirebbe quel pezzo da solo, fino al 55%. Poi i 3 pezzi
    più promettenti (più quelli dati), fino al 70-75%, poi fino a 6 pezzi in tutto, fino al 100%.
    Se si ripete la ricerca sugli stessi dati (nuovo esempio) i pezzi che avevano funzionato si provano per primi.
    La classifica si calcola solo dopo il fallimento della ricerca semplice (dalla 0.6.4; costa circa 1 s): il tempo
    che richiede NON si toglie dal tempo di ricerca, quindi il tempo totale può superare 'secondi' di quel costo.
    Se ci sono pezzi preferiti la classifica si calcola subito (servono per ordinarli), come prima.
    accanto=True (predefinito dalla 0.6.2) aggiunge alla classifica i pezzi che servono insieme a un ingresso (vedi
    classifica_pezzi), ma solo con ipotesi quasi perfette: nelle prove aiuta quando il risultato è un pezzo più,
    meno, per o diviso un ingresso e non è peggiore dell'ordine diretto. accanto=False dà l'ordine della 0.6.1.
    Il risultato è quello di correggi, con in più 'pezzi_scelti' (nomi) e 'fasi' (diario)."""
    start = process_time()
    posti = MAX_PEZZI - len(pezzi)
    ordinati = []
    perso = 0.              # tempo della classifica: non conta come tempo di ricerca

    def classifica():
        nonlocal perso
        t0 = process_time()
        g0 = grammatica(len(x), costanti, lib, esteso, ())
        out = classifica_pezzi(np.column_stack((x, v)), np.r_[y, w], list(candidati), g0.leaves, len(x),
                               accanto=accanto, esteso=esteso)
        perso += process_time() - t0
        return out

    if posti <= 0 or not candidati:
        piano = [([], 1.)]
    elif preferiti:
        ordinati = classifica()
        piano = piano_scuola(ordinati, posti, preferiti)
    else:
        piano = [([], QUOTA_SENZA_PEZZI)]          # il resto del piano si decide dopo, se serve
    fasi = []
    r = None
    i = 0
    while i < len(piano):
        extra, quota = piano[i]
        resto = secondi * quota - (process_time() - start - perso)
        if i and resto < .05:
            break
        r = correggi(x, y, v, w, lib, rete, max(resto, .05), costanti, limite, esteso,
                     list(pezzi) + [(e['nome'], e['arita'], e['albero']) for e in extra])
        r['pezzi_scelti'] = [e['nome'] for e in extra]
        fasi.append(dict(pezzi=r['pezzi_scelti'], stop=r['stop'], cpu=round(r['cpu'], 3)))
        if 'albero' in r:
            break
        i += 1
        if i == len(piano) and not ordinati and posti > 0 and candidati and not preferiti:
            ordinati = classifica()
            piano = piano[:1] + piano_scuola(ordinati, posti)[1:]
    r['cpu'] = process_time() - start
    r['fasi'] = fasi
    r['classifica'] = [(e['nome'], round(e['punteggio'], 3)) for e in ordinati]
    return r


# Valori in ordine di semplicità: interi piccoli, poi metà e quarti, poi valori più grandi.
# Sono tutti esattamente rappresentabili in binario, così + - * non introducono arrotondamenti.
SEMPLICI = [0., 1., -1., 2., -2., 3., -3., .5, -.5, 4., -4., 5., -5., 1.5, -1.5, 10., -10.,
            2.5, -2.5, .25, -.25, 7., -7., 100., -100.]


def sonde(n, escludi, massimo=4000, seme=0, limiti=None):
    """Punti candidati per una domanda, ordinati dal più semplice al più complesso.
    escludi: insieme di tuple già note (esempi, verifica, prova) da non usare mai.
    limiti: (minimo, massimo) per ogni ingresso, oppure None."""
    rango = {v: i for i, v in enumerate(SEMPLICI)}
    punti = sorted(itertools.product(SEMPLICI, repeat=n),
                   key=lambda p: (sum(rango[a] for a in p), max(rango[a] for a in p)))
    rng = np.random.default_rng(seme)
    lo, hi = limiti if limiti else (-20., 20.)
    # Coda di punti casuali arrotondati a 1/8 per le formule che differiscono solo altrove.
    casuali = [tuple(float(a) for a in np.round(rng.uniform(lo, hi, n) * 8) / 8) for _ in range(500)]
    out, visti = [], set(escludi)
    for p in punti + casuali:
        p = tuple(float(a) + 0. for a in p)
        if limiti and not all(lo <= a <= hi for a in p):
            continue
        if p not in visti:
            visti.add(p)
            out.append(p)
        if len(out) >= massimo:
            break
    if not out:
        return np.zeros((n, 0))
    return np.array(out, dtype=float).T.reshape(n, -1)


def cerca(g, X, y, rete, budget=STATI, limite=None, scadenza=None, f=None, P=None, stato=Stato):
    """Copia generica di nucleo14.cerca14 (stesso ordine di esplorazione e stessi tagli).
    Senza f accetta la prima formula che spiega gli esempi, come cerca14. limite=None: COMPLETAMENTI (letto qui, così
    vale la regolazione dello studente, dalla 0.7.7).
    Con f e P accetta solo una formula che spiega gli esempi e differisce da f su un punto di P:
    restituisce anche 'punto', l'indice del punto più semplice dove differiscono."""
    if limite is None:
        limite = COMPLETAMENTI
    st = stato(g, X, y)
    st.v['?'] = st.probe
    if f is not None:
        m = P.shape[1]
        fP = valori(f, P, len(g.var))
        PP = np.stack([np.broadcast_to(P[g.var.index(k)] if k in g.var else np.full(m, float(k)), (m,))
                       for k in g.leaves])
        tolP = 1e-6 * (1 + abs(fP))
    Q = [(0, 0, (), 'R', 0., ())]
    n = serial = tot = 0
    viste = set()
    ind = np.unique(np.r_[np.argmin(y), np.argmax(y), np.linspace(0, len(y) - 1, min(6, len(y)), dtype=int)])
    piccolo = st.probe[:, ind]
    tol = 1e-9 * (1 + abs(y))

    def info(**k):
        return dict(stati=n, mosse=serial, completamenti=tot, **k)

    while Q and n < budget and tot < limite:
        if scadenza is not None and process_time() >= scadenza:
            return info(stop='tempo')
        _, _, path, h, costo, tr = heapq.heappop(Q)
        n += 1
        mosse, F, _ = st.espandi(path, h, MOSSE)
        if rete is None:
            probs = np.ones(len(mosse)) / len(mosse)
        else:
            logits = np.tanh(((F - rete['mu']) / rete['sd']) @ rete['A'] + rete['b']) @ rete['B']
            probs = np.exp(logits - logits.max())
            probs /= probs.sum()
        candidati = []
        foglie = []
        for (k, resto), p, fe in zip(mosse, probs, F):
            if k in g.leaves:
                foglie.append((p, fe))
            else:
                candidati.append((k, resto, p, fe))
        if foglie:
            candidati.insert(0, ('?', h[1:], sum(p for p, fe in foglie), min(foglie, key=lambda z: z[1][10])[1]))
        for k, r, p, fe in candidati:
            serial += 1
            q = path + (k,)
            full = q + tuple(z for a in r for z in (('?',) if a == 'R' else ('<', '?', '?')))
            t, num, pairs, key = forma(g, full)
            if key not in viste:
                viste.add(key)
                N = len(g.leaves)
                for start in range(0, N ** num, 2048):
                    if tot >= limite or (scadenza is not None and process_time() >= scadenza):
                        break
                    if N ** num <= 2048:
                        ix = combinazioni(N, num, pairs)
                    else:
                        ix = np.array(np.unravel_index(np.arange(start, min(start + 2048, N ** num)), (N,) * num))
                        for a, b in pairs:
                            ix = ix[:, ix[a] <= ix[b]]
                    ix = ix[:, :limite - tot]
                    tot += ix.shape[1]
                    with np.errstate(all='ignore'):
                        z = valuta(t, piccolo[ix], g)
                        poss = np.flatnonzero(np.all(np.abs(z - y[ind]) <= tol[ind], axis=1))
                        if not len(poss):
                            continue
                        allz = valuta(t, st.probe[ix[:, poss]], g)
                        buoni = np.flatnonzero(np.all(np.abs(allz - y) <= tol, axis=1))
                        if not len(buoni):
                            continue
                        sel = ix[:, poss[buoni]]
                        if f is None:
                            j, punto = 0, None
                        else:
                            pz = np.broadcast_to(valuta(t, PP[sel], g), (sel.shape[1], m))
                            diff = np.isfinite(pz) & np.isfinite(fP) & (np.abs(pz - fP) > tolP)
                            righe = np.flatnonzero(diff.any(1))
                            if not len(righe):
                                continue
                            j = righe[0]
                            punto = int(np.argmax(diff[j]))
                    it = iter(g.leaves[c] for c in sel[:, j])
                    seq = tuple(next(it) if a == '?' else a for a in full)
                    out = info(stop='trovata', path=seq, albero=g.albero(seq))
                    if punto is not None:
                        out['punto'] = punto
                    return out
            if not r or len(full) >= MOSSE:
                continue
            nc = costo - math.log(max(float(p), 1.e-9))
            priorita = nc / (len(q) ** .45) + .25 * len(r) + .5 * fe[10] - .8 * fe[13]
            heapq.heappush(Q, (priorita, serial, q, r, nc, tr))
    return info(stop='coda vuota' if not Q else 'limite')


def cerca_diversa(g, X, y, rete, f, P, secondi=5., budget=STATI, limite=None):
    """Seconda formula coerente con gli esempi ma diversa da f su almeno un punto di P."""
    stato = StatoEsteso if serve_stato_esteso(g) else Stato
    with np.errstate(all='ignore'):
        return cerca(g, X, y, rete, budget, limite, process_time() + secondi, f=f, P=P, stato=stato)


def semplifica(t):
    """Semplificazioni esatte per la lettura: x+0, x-0, x*1, x/1 e operazioni fra sole costanti.
    La formula semplificata viene comunque ricontrollata su tutti i dati prima della consegna."""
    if isinstance(t, str):
        return t
    k, *a = t[0], *(semplifica(v) for v in t[1:])
    a = list(a)
    costante = lambda s: isinstance(s, str) and not (s.startswith('x') or s == '@')
    if k in OPS and k not in ('<', 'if') and a and all(costante(v) for v in a):
        with np.errstate(all='ignore'):
            r = float(OPS[k][2](*(float(v) for v in a)))
        if math.isfinite(r):
            return str(r + 0.)
    if k in ('+', '-') and a[1] == '0.0':
        return a[0]
    if k == '+' and a[0] == '0.0':
        return a[1]
    if k in ('*', '/') and a[1] == '1.0':
        return a[0]
    # fabs di un valore mai negativo: fabs(p*p), fabs(sqrt(p)), fabs(fabs(p))   (esatti, a meno del segno dello zero)
    if k == 'abs' and not isinstance(a[0], str):
        u = a[0]
        if (u[0] == '*' and u[1] == u[2]) or u[0] in ('sqrt', 'abs'):
            return u
    # 0 - (p - q) = q - p   e   0 - ((p - q) / r) = (q - p) / r   (esatti, a meno del segno dello zero)
    if k == '-' and a[0] == '0.0' and not isinstance(a[1], str):
        u = a[1]
        if u[0] == '-':
            return ('-', u[2], u[1])
        if u[0] == '/' and not isinstance(u[1], str) and u[1][0] == '-':
            return ('/', ('-', u[1][2], u[1][1]), u[2])
    if k == '*' and a[0] == '1.0':
        return a[1]
    return (k, *a)


import regolazioni     # dalla 0.7.7: manopole regolate dallo studente (regolazioni_skynet.json), dopo tutte le costanti
regolazioni.applica('motore', globals())
