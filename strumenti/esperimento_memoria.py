"""Esperimento: la memoria serve davvero su compiti nuovi?

Uso: python strumenti/esperimento_memoria.py CARTELLA_FASE0_DI_GENESI [CARTELLA_USCITA]
Serve la cartella fase0 completa di GENESI 1.9 (generatore di esercizi e impronte dei dati già usati).

PROTOCOLLO (fissato prima di eseguire)
Domanda. I moduli di memoria migliorano la ricerca su compiti che NON sono stati costruiti con la memoria?
Compiti. Generati con il generatore di GENESI (sonno13.lezioni) usando la grammatica SENZA moduli,
  a 2 e a 3 ingressi, escludendo per comportamento (impronta su 128 punti) tutti i compiti già usati
  da GENESI: dati di addestramento della rete (impronte13.json) e banchi 15, 16 e 17.
  Addestramento: 30 + 30 compiti. Prova: 50 + 50 compiti, diversi da quelli di addestramento.
Memoria appresa. I compiti di addestramento si risolvono con la memoria di base; quelli giudicati
  giusti si "confermano" in una memoria temporanea; i moduli appresi sono quelli estratti da Skynet
  (frammenti presenti in almeno 2 soluzioni confermate).
Condizioni sui compiti di prova (stessa rete, operazioni base, 10 s CPU, correzione con controesempi):
  S spenta (nessun modulo) | B base (12 moduli di GENESI) | A solo appresi | M mista (base + appresi).
Ripetizioni. 3 per compito, ognuna con esempi (20) e punti di verifica (768) estratti a caso di nuovo.
Giudizio. 580 punti mai usati nella ricerca, fissi per compito: 256 uniformi in [-6, 6] e 324 valori
  vicinissimi a 0, 0.5, 1, 2, -1, -2 (come banco16.giudica). Tolleranza 1e-9.
Misure. Successi; sforzo di ricerca = numero di formule provate (completamenti), che a parità di dati
  è deterministico. Il tempo CPU si riporta solo come descrizione.
Analisi. Differenze appaiate per compito (media sulle 3 ripetizioni), intervallo al 95% con bootstrap
  sui compiti (10000 ricampionamenti, seme fisso). Confronti: B-S (memoria di base),
  M-B (memoria appresa aggiunta alla base), A-S (memoria appresa da sola).
Regole di decisione.
  "Serve" se la differenza di successi ha l'estremo inferiore dell'intervallo > 0, oppure se i successi
  non peggiorano (intervallo che contiene 0) e il rapporto di sforzo sui compiti risolti in entrambe le
  condizioni ha l'estremo superiore dell'intervallo < 0.9 (almeno il 10% in meno).
  Se le due condizioni hanno la stessa libreria il confronto non si fa.
Modifica dichiarata. La prima versione usava il tempo CPU con soglia 1. Una prova rapida (6 compiti,
  prima dell'esecuzione vera) ha mostrato che per ricerche di pochi millisecondi il rumore di misura
  basta a far risultare "SERVE" il confronto fra due condizioni identiche. Per questo si è passati al
  numero di formule provate, con soglia 0.9, e si è aggiunta la categoria simmetrica "rallenta",
  prima di eseguire l'esperimento completo.
  "Peggiora" se l'estremo superiore della differenza di successi è < 0.
  "Rallenta" se i successi non cambiano (intervallo che contiene 0) e il rapporto di sforzo ha
  l'estremo inferiore > 1.1 (almeno il 10% in più): simmetrica a "serve".
  Altrimenti "nessun effetto dimostrato" (che non equivale a "dimostrato che non c'è effetto").
"""
import os, sys, json, math, time, hashlib, tempfile
from pathlib import Path
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
SKY = Path(__file__).resolve().parent.parent
GEN = Path(sys.argv[1]).resolve()
USCITA = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path.cwd() / 'esperimento_memoria'
USCITA.mkdir(parents=True, exist_ok=True)
N_ADD = int(os.environ.get('SKYNET_ADD', 30))       # valori del protocollo; si riducono solo per una prova rapida
N_PROVA = int(os.environ.get('SKYNET_PROVA', 50))
RIP = int(os.environ.get('SKYNET_RIP', 3))
SECONDI = 10.
os.chdir(GEN)
sys.path.insert(0, str(GEN))
import numpy as np

# ---------------------------------------------------------------- fase 1: solo codice GENESI
# Le impronte dei compiti già usati si calcolano prima di importare Skynet, che aggiunge
# operazioni alla tabella condivisa di nucleo13 e cambierebbe i generatori di GENESI.
from nucleo13 import esegui
from sonno13 import lezioni
from banco16 import casi
from banco17 import esempi
from lezioni15 import serie

def impronta(t, n):
    z = esegui(t, dict(zip(['x0', 'x1', 'x2'], np.random.default_rng(998).uniform(-4, 4, (n, 128)))))
    z = np.broadcast_to(z, (128,))
    return hashlib.sha256((z.round(9) + 0.).tobytes()).hexdigest()

t0 = time.time()
usati = set(json.loads(Path('impronte13.json').read_text()))
for _, _, _, (_, _, _, t) in serie():
    usati.add(impronta(t, 2))
for _, _, (x, _, _, t) in casi():
    usati.add(impronta(t, len(x)))
for _, _, x, _, t in esempi():
    usati.add(impronta(t, len(x)))
print('impronte escluse: %d (%.0f s)' % (len(usati), time.time() - t0), flush=True)

# ---------------------------------------------------------------- fase 2: Skynet
sys.path.insert(0, str(SKY))
from motore import MultiBase, correggi, valori
from memoria import Memoria

def genera(n, quanti, seme):
    out = []
    for x, y, p, t in lezioni(MultiBase(n, [], []), 20000, seme, usati):
        env = dict(zip(['x0', 'x1', 'x2'], x))
        if n == 3 and any(np.allclose(y, esegui(t, {**env, v: np.roll(a, 1)})) for v, a in env.items()):
            continue                                         # un ingresso irrilevante: scartato come in GENESI
        out.append(t)
        if len(out) == quanti:
            return out
    raise RuntimeError('compiti insufficienti')

ADD = [(2, t) for t in genera(2, N_ADD, 51000)] + [(3, t) for t in genera(3, N_ADD, 51001)]
PROVA = [(2, t) for t in genera(2, N_PROVA, 52000)] + [(3, t) for t in genera(3, N_PROVA, 52001)]
print('compiti: addestramento %d, prova %d' % (len(ADD), len(PROVA)), flush=True)

def esempi_ripetizione(i, r, n, t):
    rng = np.random.default_rng(700000 + 1000 * i + r)
    for _ in range(100):
        x = rng.uniform(-3, 3, (n, 20))
        x[:, :3] = [0., 1., -.5]
        y = valori(t, x, n)
        if len(np.unique(y)) >= 3 and np.isfinite(y).all():
            break
    v = rng.uniform(-8, 8, (n, 768))
    v[:, 256:512] = rng.uniform(-1, 1, (n, 256))
    if n > 1:
        v[0, 512:640] = v[1, 512:640]
        v[1, 640:] = rng.choice([0., 1., -1., .5, 2., -2.], 128)
    return x, y, v, valori(t, v, n)

def giudice(i, n, t):
    s = [math.nextafter(a, b) for a in (0., .5, 1., 2., -1., -2.) for b in (-math.inf, a, math.inf)]
    rng = np.random.default_rng(900000 + i)
    z = np.column_stack([rng.uniform(-6, 6, (n, 256)), rng.choice(s, (n, 324))])
    return z, valori(t, z, n)

def corsa(arg):
    i, n, t, r, lib, nome = arg
    with np.load(SKY / 'dati' / 'rete13.npz') as zz:
        rete = dict(zz)
    x, y, v, w = esempi_ripetizione(i, r, n, t)
    out = correggi(x, y, v, w, lib, rete, SECONDI)
    Z, att = giudice(i, n, t)
    ok = 'albero' in out and bool(np.allclose(valori(out['albero'], Z, n), att, atol=1e-9, rtol=1e-9))
    return dict(compito=i, n=n, rip=r, condizione=nome, ok=ok, cpu=out['cpu'], stop=out['stop'],
                completamenti=out['completamenti'], albero=out.get('albero'))

if __name__ == '__main__':
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    lavoratori = max(1, min(4, (os.cpu_count() or 2)))
    # I lavoratori ereditano i compiti già generati (fork); dove fork non esiste, li rigenerano uguali.
    ctx = multiprocessing.get_context('fork') if 'fork' in multiprocessing.get_all_start_methods() else None
    mem_tmp = Path(tempfile.mkdtemp()) / 'memoria.json'
    mem = Memoria(mem_tmp)
    base = mem.libreria('base')

    # Addestramento: memoria di base, si confermano le soluzioni giudicate giuste.
    t1 = time.time()
    with ProcessPoolExecutor(lavoratori, mp_context=ctx) as pool:
        add = list(pool.map(corsa, [(1000 + k, n, t, 0, base, 'B') for k, (n, t) in enumerate(ADD)]))
    for a, (n, t) in zip(add, ADD):
        if a['ok']:
            mem.salva('a%d' % a['compito'], n, a['albero'], ['x%d' % j for j in range(n)], 20)
    appresi = mem.appresi()
    print('addestramento: %d/%d giusti, %d moduli appresi: %s (%.0f s)' % (
        sum(a['ok'] for a in add), len(add), len(appresi), '; '.join(m['formula'] for m in appresi),
        time.time() - t1), flush=True)
    libs = {'S': [], 'B': base, 'A': [m['albero'] for m in appresi], 'M': mem.libreria('mista')}

    # Prova
    lavori = [(k, n, t, r, libs[c], c) for k, (n, t) in enumerate(PROVA) for r in range(RIP) for c in 'SBAM']
    t2 = time.time()
    with ProcessPoolExecutor(lavoratori, mp_context=ctx) as pool, open(USCITA / 'esiti.jsonl', 'w') as f:
        ris = []
        for a in pool.map(corsa, lavori, chunksize=4):
            ris.append(a)
            print(json.dumps({k: v for k, v in a.items() if k != 'albero'}), file=f, flush=True)
    print('prova: %d ricerche (%.0f s)' % (len(ris), time.time() - t2), flush=True)

    # Analisi
    rng = np.random.default_rng(12345)
    compiti = sorted({a['compito'] for a in ris})
    idx = {(a['compito'], a['rip'], a['condizione']): a for a in ris}

    def successo(c):
        return np.array([np.mean([idx[(k, r, c)]['ok'] for r in range(RIP)]) for k in compiti])

    def boot(v):
        m = rng.integers(0, len(v), (10000, len(v)))
        b = v[m].mean(1)
        return float(v.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))

    def rapporto_sforzo(c1, c2):
        # log del rapporto di formule provate sulle ricerche risolte in entrambe le condizioni, media per compito
        per = []
        for k in compiti:
            l = [math.log(max(idx[(k, r, c1)]['completamenti'], 1) / max(idx[(k, r, c2)]['completamenti'], 1))
                 for r in range(RIP) if idx[(k, r, c1)]['ok'] and idx[(k, r, c2)]['ok']]
            if l:
                per.append(np.mean(l))
        if not per:
            return float('nan'), float('nan'), float('nan'), 0
        m, lo, hi = boot(np.array(per))
        return math.exp(m), math.exp(lo), math.exp(hi), len(per)

    righe = []
    righe.append('ESPERIMENTO MEMORIA | %d compiti di prova x %d ripetizioni x 4 condizioni | budget %g s CPU'
                 % (len(compiti), RIP, SECONDI))
    righe.append('Moduli appresi in addestramento (%d): %s' % (len(appresi), '; '.join(m['formula'] for m in appresi)))
    righe.append('')
    nomi = {'S': 'spenta', 'B': 'base', 'A': 'solo appresi', 'M': 'mista'}
    for c in 'SBAM':
        r = [a for a in ris if a['condizione'] == c]
        righe.append('%-13s risolti %3d/%d (%.1f%%) | formule provate, mediana %9.0f | CPU totale %7.1f s | per 2 ingressi %d/%d, per 3 ingressi %d/%d'
                     % (nomi[c], sum(a['ok'] for a in r), len(r), 100 * np.mean([a['ok'] for a in r]),
                        float(np.median([a['completamenti'] for a in r])), sum(a['cpu'] for a in r),
                        sum(a['ok'] for a in r if a['n'] == 2), sum(1 for a in r if a['n'] == 2),
                        sum(a['ok'] for a in r if a['n'] == 3), sum(1 for a in r if a['n'] == 3)))
    righe.append('')
    for c1, c2, cosa in (('B', 'S', 'memoria di base'), ('M', 'B', 'memoria appresa aggiunta alla base'),
                         ('A', 'S', 'memoria appresa da sola')):
        if json.dumps(libs[c1]) == json.dumps(libs[c2]):
            righe.append('%s (%s contro %s): non applicabile, le due condizioni hanno la stessa libreria'
                         % (cosa, nomi[c1], nomi[c2]))
            continue
        d = successo(c1) - successo(c2)
        m, lo, hi = boot(d)
        cr, clo, chi, nc = rapporto_sforzo(c1, c2)
        vinti = int(sum(d > 0)); persi = int(sum(d < 0))
        if lo > 0 or (lo <= 0 <= hi and chi < 0.9):
            verdetto = 'SERVE'
        elif hi < 0:
            verdetto = 'PEGGIORA'
        elif lo <= 0 <= hi and clo > 1.1:
            verdetto = 'RALLENTA (stessi successi, più formule provate)'
        else:
            verdetto = 'NESSUN EFFETTO DIMOSTRATO'
        righe.append('%s (%s contro %s): differenza di successi %+.1f punti percentuali [IC95 %+.1f, %+.1f]; '
                     'compiti migliorati %d, peggiorati %d; formule provate %s/%s = %.2f [IC95 %.2f, %.2f] su %d compiti risolti in entrambe -> %s'
                     % (cosa, nomi[c1], nomi[c2], 100 * m, 100 * lo, 100 * hi, vinti, persi, nomi[c1], nomi[c2],
                        cr, clo, chi, nc, verdetto))
    testo = '\n'.join(righe)
    (USCITA / 'rapporto.txt').write_text(testo + '\n', encoding='utf-8')
    print(testo)
