"""Esperimento: la scuola (pezzi scelti da Skynet) aiuta sui compiti nuovi?

Non richiede i file di GENESI: usa solo Skynet.

1. 'impara': una sessione Skynet con memoria temporanea segue un piccolo programma scolastico
   (formule semplici, poi formule che usano le precedenti come pezzi) e conferma ogni risultato.
   Fra i pezzi ci sono anche distrattori che non servono a nessun compito di prova.
2. 'prova': compiti NUOVI (formule mai viste in memoria). Ognuno è risolto in condizioni diverse:
     base          memoria mista, nessun pezzo (comportamento della 0.5.1)
     spenta        memoria spenta, nessun pezzo
     scuola        memoria mista + 'usa automatico'
     scuola_diretta memoria mista + 'usa automatico diretto' (ordine della 0.6.1, senza i pezzi «accanto a un ingresso»)
     scuola_spenta memoria spenta + 'usa automatico'
     oracolo       memoria mista + pezzi scelti a mano da chi ha scritto il compito
   I compiti 'servono pezzi' hanno una formula troppo lunga per 7 mosse senza pezzi.
   I compiti 'controllo' si risolvono anche senza pezzi: misurano il costo della scuola.

Uso: py strumenti\\esperimento_scuola.py impara  MEMORIA.json [ampia]      (ampia: 21 pezzi invece di 11)
     py strumenti\\esperimento_scuola.py prova   MEMORIA.json ESITI.jsonl [--condizioni a,b] [--compiti x,y] [--lavori N]
     py strumenti\\esperimento_scuola.py rapporto ESITI.jsonl
"""
import json, os, sys
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TEMPO = 10
# ----------------------------------------------------------------------------- programma scolastico
# (nome, righe del compito). Ogni compito chiude con cerca e conferma.
def corso(nome, ingressi, controlli, intervallo=None, estese=False, usa=(), costanti=()):
    r = ['compito %s ingressi %s' % (nome, ' '.join(ingressi))]
    r += ['controllo ' + c for c in controlli]
    if intervallo:
        r.append('intervallo %s %s' % intervallo)
    if costanti:
        r.append('costante ' + ' '.join(map(str, costanti)))
    if estese:
        r.append('operazioni estese')
    if usa:
        r.append('usa ' + ' '.join(usa))
    r += ['domande 0', 'tempo domanda 2', 'tempo %d' % TEMPO, 'cerca', 'conferma']
    return r


PROGRAMMA = [
    # primi anni: formule corte
    corso('somma_quadrati', 'ab', ['risultato = a*a + b*b']),
    corso('scostamento', ['misura', 'nominale'], ['risultato^2 = (misura - nominale)^2', 'risultato >= 0']),
    corso('quattro_ac', 'ac', ['risultato = 4*a*c'], costanti=[4]),
    corso('media', 'ab', ['2*risultato = a + b']),
    corso('differenza_quadrati', 'ab', ['risultato = a*a - b*b']),
    corso('somma3', 'abc', ['risultato = a + b + c']),
    # anni successivi: formule costruite con i pezzi dei primi anni
    corso('ipotenusa', ['cateto1', 'cateto2'], ['risultato^2 = cateto1^2 + cateto2^2', 'risultato >= 0'],
          (0, 10), True, ['somma_quadrati']),
    corso('delta', 'abc', ['risultato = b*b - 4*a*c'], usa=['quattro_ac']),
    corso('radice_delta', 'abc', ['risultato = sqrt(b*b - 4*a*c)'], estese=True, usa=['delta']),
    corso('numeratore', 'abc', ['risultato = sqrt(b*b - 4*a*c) - b'], estese=True, usa=['radice_delta']),
    corso('mezzo_numeratore', 'abc', ['risultato = (sqrt(b*b - 4*a*c) - b) / 2'], estese=True, usa=['numeratore']),
]


# Pezzi che non servono a nessun compito di prova: nella versione 'ampia' la memoria passa da 11 a 21 pezzi,
# metà imparati prima e metà dopo quelli utili, così l'ordine di arrivo non dice nulla.
DISTRATTORI = [
    corso('prodotto2', 'ab', ['risultato = a*b']),
    corso('quadrato', 'a', ['risultato = a*a']),
    corso('cubo', 'a', ['risultato = a*a*a']),
    corso('triplo', 'a', ['risultato = 3*a'], costanti=[3]),
    corso('somma_prodotto', 'abc', ['risultato = a*b + c']),
    corso('differenza3', 'abc', ['risultato = a - b - c']),
    corso('max3', 'abc', ['risultato = max(max(a, b), c)']),
    corso('min3', 'abc', ['risultato = min(min(a, b), c)']),
    corso('opposto_somma', 'ab', ['risultato = -(a + b)']),
    corso('doppio_prodotto', 'ab', ['risultato = 2*a*b']),
]


def programma(ampio):
    if not ampio:
        return PROGRAMMA
    return DISTRATTORI[:5] + PROGRAMMA + DISTRATTORI[5:]


def impara(percorso, ampio=False):
    import skynet
    p = Path(percorso)
    if p.exists():
        p.unlink()
    s = skynet.crea_sessione(p)
    for righe in programma(ampio):
        nome = righe[0].split()[1]
        esiti = [e for r in righe for e in s.esegui(r)]
        sol = next((e for e in esiti if e['tipo'] == 'soluzione'), None)
        mem = next((e for e in esiti if e['tipo'] == 'memoria'), None)
        print('%-20s %s | %s' % (nome, sol['stato'] if sol else 'nessuna soluzione', mem['formula'] if mem else '-'),
              flush=True)
        if mem is None:
            sys.exit('il programma scolastico non è riuscito: %s' % nome)


# ----------------------------------------------------------------------------- compiti di prova
# genere: 'serve' (formula lunga, servono i pezzi) o 'controllo' (si risolve anche senza)
COMPITI = [
    dict(nome='diagonale3d', genere='serve', ingressi='abc', controlli=['risultato^2 = a*a + b*b + c*c', 'risultato >= 0'],
         intervallo=(0, 10), estese=True, oracolo=['ipotenusa']),
    dict(nome='cateto', genere='serve', ingressi='ca', controlli=['risultato^2 = c*c - a*a', 'risultato >= 0'],
         intervallo=(0, 10), estese=True, oracolo=['differenza_quadrati']),
    dict(nome='ipotenusa_doppia', genere='serve', ingressi=['p', 'q'], controlli=['risultato^2 = 4*p*p + q*q', 'risultato >= 0'],
         intervallo=(0, 10), estese=True, costanti=[4], oracolo=['somma_quadrati']),
    dict(nome='mezza_ipotenusa', genere='serve', ingressi='ab', controlli=['2*risultato = sqrt(a*a + b*b)'],
         intervallo=(0, 10), estese=True, oracolo=['ipotenusa']),
    dict(nome='ipotenusa_piu_c', genere='serve', ingressi='abc', controlli=['risultato = sqrt(a*a + b*b) + c'],
         intervallo=(0, 10), estese=True, oracolo=['ipotenusa']),
    dict(nome='delta_monico', genere='serve', ingressi='bc', controlli=['risultato = b*b - 4*c'],
         costanti=[4], oracolo=['delta']),
    dict(nome='radice_monica', genere='serve', ingressi='bc',
         controlli=['risultato*risultato + b*risultato + c = 0', '2*risultato + b >= 0'],
         intervallo=(-10, 10), estese=True, oracolo=['mezzo_numeratore']),
    dict(nome='altra_radice', genere='serve', ingressi='abc',
         controlli=['a*risultato^2 + b*risultato + c = 0', '2*a*risultato + b <= 0'],
         intervallo=(0.5, 10), estese=True, oracolo=['mezzo_numeratore']),
    dict(nome='prodotto3', genere='controllo', ingressi='abc', controlli=['risultato = a*b*c']),
    dict(nome='max_meno_c', genere='controllo', ingressi='abc', controlli=['risultato = max(a, b) - c']),
    dict(nome='quadrato_somma', genere='controllo', ingressi='ab', controlli=['risultato = (a + b)^2']),
    dict(nome='distanza_da_dieci', genere='controllo', ingressi='ab',
         controlli=['risultato^2 = (a - b)^2', 'risultato >= 0']),
]

# Compiti di riserva: scritti il 16/12/2026 DOPO aver aggiunto gli argomenti composti alla classifica e prima di
# provarli. Non sono stati usati per sviluppare né per regolare nulla. Come i 'serve', hanno una formula troppo
# lunga per 7 mosse senza pezzi.
COMPITI += [
    dict(nome='ipotenusa_tripla', genere='riserva', ingressi='pq', controlli=['risultato^2 = 9*p*p + q*q', 'risultato >= 0'],
         intervallo=(0, 10), estese=True, costanti=[3, 9], oracolo=['somma_quadrati']),
    dict(nome='somma_tre_quadrati', genere='riserva', ingressi='abc', controlli=['risultato = a*a + b*b + c*c'],
         intervallo=(-10, 10), oracolo=['somma_quadrati']),
    dict(nome='ipotenusa_meno_cateto', genere='riserva', ingressi='ab',
         controlli=['risultato = sqrt(a*a + b*b) - a'], intervallo=(0, 10), estese=True, oracolo=['ipotenusa']),
    dict(nome='radice_con_a_due', genere='riserva', ingressi='bc',
         controlli=['2*risultato^2 + b*risultato + c = 0', '4*risultato + b >= 0'],
         intervallo=(-10, 10), estese=True, oracolo=['mezzo_numeratore']),
    dict(nome='scarto_dalla_media', genere='riserva', ingressi='abc',
         controlli=['risultato^2 = ((a + b)/2 - c)^2', 'risultato >= 0'], intervallo=(-10, 10), estese=True,
         oracolo=['media', 'scostamento']),
    dict(nome='ipotenusa_doppia_lati', genere='riserva', ingressi='ab',
         controlli=['risultato^2 = 4*a*a + 4*b*b', 'risultato >= 0'], intervallo=(0, 10), estese=True,
         costanti=[4], oracolo=['ipotenusa']),
    dict(nome='cubo_piu_quadrato', genere='riserva', ingressi='ab', controlli=['risultato = a*a*a + b*b'],
         intervallo=(-10, 10), oracolo=['cubo', 'quadrato']),
]

# Seconda riserva (0.6.2): scritta il 16/12/2026 PRIMA di implementare il pezzo "accanto a un ingresso" e prima di
# provarla. Il risultato dipende dal pezzo e da un altro ingresso insieme (il caso che la 0.6.1 sbagliava).
COMPITI += [
    dict(nome='cateto_piu_a', genere='riserva2', ingressi=['c', 'a'],
         controlli=['(risultato - a)^2 = c*c - a*a', 'risultato >= a'], intervallo=(0, 10), estese=True,
         oracolo=['differenza_quadrati']),
    dict(nome='ipotenusa_per_c', genere='riserva2', ingressi='abc',
         controlli=['risultato^2 = c*c*(a*a + b*b)', 'risultato >= 0'], intervallo=(1, 10), estese=True,
         oracolo=['ipotenusa']),
    dict(nome='delta_meno_b', genere='riserva2', ingressi='abc', controlli=['risultato = b*b - 4*a*c - b'],
         intervallo=(-10, 10), costanti=[4], oracolo=['delta']),
    dict(nome='ipotenusa_diviso_c', genere='riserva2', ingressi='abc',
         controlli=['risultato^2 * c*c = a*a + b*b', 'risultato >= 0'], intervallo=(1, 10), estese=True,
         oracolo=['ipotenusa']),
    dict(nome='c_meno_ipotenusa', genere='riserva2', ingressi='abc',
         controlli=['(c - risultato)^2 = a*a + b*b', 'c - risultato >= 0'], intervallo=(0, 10), estese=True,
         oracolo=['ipotenusa']),
]

# Terza riserva (0.6.2): scritta il 16/12/2026 DOPO aver deciso il punteggio "pezzo accanto a un ingresso" (con la
# regola che il pezzo deve spiegare il bersaglio meglio del solo ingresso) e prima di provarla. Misura soprattutto se
# la novità peggiora i casi in cui servono più pezzi annidati (il caso di diagonale3d).
COMPITI += [
    dict(nome='norma3_doppia', genere='riserva3', ingressi='abc',
         controlli=['risultato^2 = 4*(a*a + b*b + c*c)', 'risultato >= 0'], intervallo=(0, 10), estese=True,
         costanti=[4], oracolo=['ipotenusa']),
    dict(nome='differenza_ipotenuse', genere='riserva3', ingressi='abc',
         controlli=['risultato = sqrt(a*a + b*b) - sqrt(a*a + c*c)'], intervallo=(0, 10), estese=True,
         oracolo=['ipotenusa']),
    dict(nome='media_scarto', genere='riserva3', ingressi='abc', controlli=['risultato = (abs(a - b) + c)/2'],
         intervallo=(-10, 10), oracolo=['media', 'scostamento']),
    dict(nome='ipotenusa_scarti', genere='riserva3', ingressi='abc',
         controlli=['risultato^2 = (a - b)^2 + c*c', 'risultato >= 0'], intervallo=(-10, 10), estese=True,
         oracolo=['ipotenusa']),
    dict(nome='triplo_ipotenusa', genere='riserva3', ingressi='ab',
         controlli=['risultato^2 = 9*(a*a + b*b)', 'risultato >= 0'], intervallo=(0, 10), estese=True,
         costanti=[3, 9], oracolo=['triplo', 'ipotenusa']),
]

# Dalla 0.6.2 'usa automatico' considera anche i pezzi usati insieme a un ingresso (condizione 'scuola');
# 'scuola_diretta' è l'ordine della 0.6.1. Nei file di esiti prodotti prima del cambio del predefinito
# (`risultati/scuola_esiti_8_*` e `_9_*`) le etichette sono invertite: lì 'scuola' = diretta, 'scuola_accanto' = quella di oggi.
# Quarta riserva (0.6.2, soglia «dipendenza quasi perfetta»): scritta il 16/12/2026 DOPO aver deciso la soglia e
# PRIMA di provarla. Tre compiti dove `accanto` dovrebbe aiutare (delta·a, delta+a, ipotenusa/a) e due dove potrebbe
# peggiorare (pezzo con argomento composto, due pezzi insieme).
COMPITI += [
    dict(nome='delta_per_a', genere='riserva4', ingressi='abc', controlli=['risultato = (b*b - 4*a*c) * a'],
         intervallo=(-10, 10), costanti=[4], oracolo=['delta']),
    dict(nome='delta_piu_a', genere='riserva4', ingressi='abc', controlli=['risultato = (b*b - 4*a*c) + a'],
         intervallo=(-10, 10), costanti=[4], oracolo=['delta']),
    dict(nome='ipotenusa_su_a', genere='riserva4', ingressi='ab', controlli=['risultato = sqrt(a*a + b*b) / a'],
         intervallo=(1, 10), estese=True, oracolo=['ipotenusa']),
    dict(nome='ipotenusa_della_somma', genere='riserva4', ingressi='abc',
         controlli=['risultato = sqrt((a + b)*(a + b) + c*c)'], intervallo=(0, 10), estese=True,
         oracolo=['ipotenusa']),
    dict(nome='norma_con_scarto', genere='riserva4', ingressi='abc',
         controlli=['risultato = sqrt(a*a + b*b) + abs(a - c)'], intervallo=(0, 10), estese=True,
         oracolo=['ipotenusa', 'scostamento']),
]

# Serie «coppie» (17/12/2026), scritta PRIMA di cambiare la classifica e di provarla: la somma o la differenza di due
# pezzi DIVERSI della memoria (vedi ESPERIMENTO-OFFICINA.md, sezione sulle coppie di pezzi).
COMPITI += [
    dict(nome='ipotenusa_piu_media', genere='coppie', ingressi='abc', controlli=['risultato = sqrt(a*a + b*b) + (a + c)/2'],
         intervallo=(0, 10), estese=True, oracolo=['ipotenusa', 'media']),
    dict(nome='delta_meno_scarto', genere='coppie', ingressi='abc', controlli=['risultato = b*b - 4*a*c - abs(a - c)'],
         intervallo=(-10, 10), costanti=[4], oracolo=['delta', 'scostamento']),
    dict(nome='ipotenusa_meno_scarto', genere='coppie', ingressi='abc', controlli=['risultato = sqrt(a*a + b*b) - abs(b - c)'],
         intervallo=(0, 10), estese=True, oracolo=['ipotenusa', 'scostamento']),
    dict(nome='ipotenusa_piu_quadrati', genere='coppie', ingressi='abc', controlli=['risultato = sqrt(a*a + b*b) + a*a + c*c'],
         intervallo=(0, 10), estese=True, oracolo=['ipotenusa', 'somma_quadrati']),
    dict(nome='media_piu_scarto', genere='coppie', ingressi='abc', controlli=['risultato = (a + b)/2 + abs(b - c)'],
         intervallo=(0, 10), estese=True, oracolo=['media', 'scostamento']),
]

CONDIZIONI = ['base', 'spenta', 'scuola', 'scuola_diretta', 'scuola_spenta', 'oracolo']
# Controlli sull'ordine dei pezzi (memoria mista + usa automatico): stesse fasi, ordine diverso.
ABLAZIONI = ['scuola_senza_fase_esatta', 'scuola_senza_ripetuti', 'scuola_recente', 'scuola_casuale1', 'scuola_casuale2', 'scuola_casuale3']
TUTTE = CONDIZIONI + ABLAZIONI


def scuola(cond):
    return cond.startswith('scuola')


def cambia_ordine(cond):
    """Sostituisce l'ordinamento dei pezzi di Skynet con la recenza o con un ordine casuale (solo nei controlli)."""
    import motore, random
    if not hasattr(motore, '_classifica_originale'):         # il processo può eseguire più lavori: si parte sempre dall'originale
        motore._classifica_originale = motore.classifica_pezzi
    originale = motore._classifica_originale
    motore.FASE_PEZZO_ESATTO = cond != 'scuola_senza_fase_esatta' and not cond.startswith('scuola_quote_') and cond != 'scuola_classifica_subito' and not cond.startswith('scuola_parallela') and not cond.startswith('scuola_girovaghi') and cond != 'scuola_predefinita'   # queste condizioni hanno la fase del pezzo esatto spenta (predefinito dalla 0.6.4)
    # 'scuola_quote_A_B' (esperimento «quote», dopo la 0.6.4): fase senza pezzi fino ad A% del tempo, fase da 3 pezzi fino a B%; senza questa condizione 40 e 70 (predefinite)
    motore.QUOTA_SENZA_PEZZI, motore.QUOTA_TRE_PEZZI = .4, .7          # il processo può eseguire più lavori
    if cond.startswith('scuola_quote_'):
        a, b = cond[len('scuola_quote_'):].split('_')
        motore.QUOTA_SENZA_PEZZI, motore.QUOTA_TRE_PEZZI = int(a) / 100., int(b) / 100.
    if cond == 'scuola_senza_ripetuti':                       # 0.6.2 prima delle ipotesi «pezzo usato più volte / annidato»
        def f(*a, **k):
            k['ripetuti'] = False
            return originale(*a, **k)
    elif cond.endswith('_senza_coppie'):                     # classifica di prima della 0.7.1 (nessuna coppia di pezzi diversi)
        def f(*a, **k):
            k['coppie'] = False
            return originale(*a, **k)
    elif cond == 'scuola_recente':
        def f(*a, **k):
            out = originale(*a, **k)
            out.sort(key=lambda d: -d['recente'])
            return out
    elif cond.startswith('scuola_casuale'):
        seme = int(cond[len('scuola_casuale'):])

        def f(*a, **k):
            out = originale(*a, **k)
            random.Random(seme).shuffle(out)
            return out
    else:
        f = originale

    def registrata(*a, **k):
        # per il rapporto delle coppie (0.7.1): quali pezzi hanno avuto 'due pezzi' e quanto è costata la classifica
        from time import perf_counter
        t0 = perf_counter()
        out = f(*a, **k)
        _classifica[0] += perf_counter() - t0
        _coppie.extend((e['nome'], e['con']) for e in out if (e.get('con') or '').startswith('due pezzi'))
        return out
    motore.classifica_pezzi = registrata


_classifica = [0.]      # tempo reale speso nella classifica dei pezzi (dalla 0.7.1, per il costo delle coppie)
_coppie = []            # (pezzo, descrizione) delle identità «due pezzi» trovate dalla classifica


def righe_compito(t, cond):
    r = ['compito %s ingressi %s' % (t['nome'], ' '.join(t['ingressi']))]
    r += ['controllo ' + c for c in t['controlli']]
    if t.get('intervallo'):
        r.append('intervallo %s %s' % tuple(t['intervallo']))
    if t.get('costanti'):
        r.append('costante ' + ' '.join(map(str, t['costanti'])))
    if t.get('estese'):
        r.append('operazioni estese')
    if cond in ('spenta', 'scuola_spenta'):
        r.append('memoria spenta')
    if scuola(cond):
        r.append('usa automatico diretto' if cond == 'scuola_diretta' else 'usa automatico')
    if cond == 'oracolo':
        r.append('usa ' + ' '.join(t['oracolo']))
    r += ['domande 0', 'tempo domanda 2', 'tempo %d' % TEMPO, 'cerca']
    return r


_verifica = [0.]        # CPU spesa nella ricerca di formule alternative (verifiche), per escluderla da 'cpu'


def misura_verifica():
    """Dal 16/12/2026 la CPU degli esiti esclude le ricerche di alternative dopo la soluzione (skynet.cerca_diversa):
    hanno un budget di tempo (tempo domanda) e trovare o no un'ultima alternativa al limite dà passi di circa 2 s
    (vedi ESPERIMENTO-OFFICINA.md). 'cpu_con_verifica' conserva il valore che riporta Skynet. Gli esiti vecchi
    hanno la CPU con le verifiche: non sono confrontabili con questi."""
    import skynet
    from time import process_time
    if getattr(skynet.cerca_diversa, '_misurata', False):
        return
    originale = skynet.cerca_diversa

    def misurata(*a, **k):
        t0 = process_time()
        try:
            return originale(*a, **k)
        finally:
            _verifica[0] += process_time() - t0
    misurata._misurata = True
    skynet.cerca_diversa = misurata


def classifica_subito(attiva):
    """Condizione 'scuola_classifica_subito': somiglia alla 0.6.3, la classifica dei pezzi si calcola prima della ricerca
    semplice (il suo tempo si somma alla CPU). Serve solo a misurare quanto costa sui compiti facili, che la ricerca
    semplice risolve da sola; sui compiti che richiedono pezzi la classifica si calcola due volte, quindi la CPU
    di quei compiti non va letta. Non è la 0.6.3 (lì il tempo della classifica si toglieva dal tempo di ricerca).
    Dalla 0.7 Skynet chiama skynet.correggi_scuola_parallelo (con processi=1 è la ricerca in sequenza)."""
    import skynet, motore
    import numpy as np
    from time import process_time
    if not hasattr(skynet, '_ricerca_originale'):
        skynet._ricerca_originale = skynet.correggi_scuola_parallelo
    originale = skynet._ricerca_originale
    if not attiva:
        skynet.correggi_scuola_parallelo = originale
        return

    def con_classifica(x, y, v, w, lib, rete, secondi=10., costanti=(), limite=motore.RIPARTENZE, esteso=False,
                       pezzi=(), candidati=(), preferiti=(), accanto=True, processi=None):
        t0 = process_time()
        if candidati:
            g0 = motore.grammatica(len(x), costanti, lib, esteso, ())
            motore.classifica_pezzi(np.column_stack((x, v)), np.r_[y, w], list(candidati), g0.leaves, len(x),
                                    accanto=accanto, esteso=esteso)
        dt = process_time() - t0
        r = originale(x, y, v, w, lib, rete, secondi, costanti, limite, esteso, pezzi, candidati, preferiti, accanto,
                      processi=1)
        r['cpu'] += dt
        return r
    skynet.correggi_scuola_parallelo = con_classifica


_ricerca_reale = [0.]    # tempo reale (orologio) speso nella ricerca di usa automatico, qualunque sia la condizione


def imposta_ricerca(cond):
    """Misura il tempo reale della ricerca di `usa automatico` (`tempo_ricerca` negli esiti).
    Dalla 0.7 la sessione ha 4 processi di default: tutte le condizioni 'scuola*' usano la ricerca in sequenza
    (processi 1, come prima), tranne 'scuola_parallelaN' (N processi) e 'scuola_predefinita' (il predefinito di Skynet);
    vedi un_lavoro."""
    import skynet
    from time import perf_counter
    classifica_subito(cond == 'scuola_classifica_subito')       # assegna skynet.correggi_scuola_parallelo (originale o con classifica)
    interna = skynet.correggi_scuola_parallelo

    def misurata(*a, **k):
        t0 = perf_counter()
        try:
            return interna(*a, **k)
        finally:
            _ricerca_reale[0] += perf_counter() - t0
    skynet.correggi_scuola_parallelo = misurata


def un_lavoro(arg):
    memoria, t, cond = arg
    import skynet, tempfile, shutil
    cambia_ordine(cond)
    misura_verifica()
    imposta_ricerca(cond)
    _verifica[0] = 0.
    _ricerca_reale[0] = 0.
    _classifica[0] = 0.
    del _coppie[:]
    with tempfile.TemporaryDirectory() as d:
        copia = Path(d) / 'm.json'
        shutil.copy(memoria, copia)
        s = skynet.crea_sessione(copia)
        import parallelo
        parallelo.GIROVAGHI = 0
        if cond.startswith('scuola_parallela'):          # anche 'scuola_parallela4_senza_coppie'
            s.processi = int(cond[len('scuola_parallela'):].split('_')[0])
        elif cond.startswith('scuola_girovaghi'):       # 4 processi come scuola_parallela4 + N processi girovaghi (parallelo.py)
            s.processi = 4
            parallelo.GIROVAGHI = int(cond[len('scuola_girovaghi'):])
        elif cond != 'scuola_predefinita':
            s.processi = 1                      # ricerca in sequenza, come prima della 0.7
        esiti = [e for r in righe_compito(t, cond) for e in s.esegui(r)]
        diario = getattr(s.compito, 'diario', None)
    sol = next((e for e in esiti if e['tipo'] == 'soluzione'), None)
    no = next((e for e in esiti if e['tipo'] == 'nessuna_soluzione'), None)
    err = next((e for e in esiti if e['tipo'] == 'errore'), None)
    out = dict(compito=t['nome'], genere=t['genere'], condizione=cond)
    out['tempo_ricerca'] = round(_ricerca_reale[0], 3) if _ricerca_reale[0] else None   # tempo reale di correggi_scuola
    out['classifica_s'] = round(_classifica[0], 3) if _classifica[0] else None
    out['coppie'] = list(_coppie)
    if diario:
        nomi = [n for n, _ in diario['classifica']]
        out['fasi'] = diario['fasi']
        out['rango_oracolo'] = {p: nomi.index(p) + 1 for p in t.get('oracolo', []) if p in nomi}
        out['pezzi_in_memoria'] = len(nomi)
    if sol:
        out.update(riuscito=sol['stato'] == 'superata' and not (sol.get('controprova') or {}).get('falliti'),
                   stato=sol['stato'], formula=sol['formula'], cpu=max(0., round(sol['cpu'] - _verifica[0], 3)),
                   cpu_con_verifica=sol['cpu'], origine=sol['origine'])
    else:
        out.update(riuscito=False, stato='errore' if err else 'nessuna soluzione',
                   cpu=max(0., round(no['cpu'] - _verifica[0], 3)) if no else None, cpu_con_verifica=no['cpu'] if no else None, motivo=(err or no or {}).get('messaggio') or (no or {}).get('motivo'))
    return out


def prova(memoria, esiti, condizioni, compiti, lavori):
    lav = [(str(memoria), t, c) for t in COMPITI if not compiti or t['nome'] in compiti
           for c in condizioni if t['genere'] != 'controllo' or (c != 'oracolo' and c not in ABLAZIONI)]
    with open(esiti, 'a', encoding='utf-8') as f, ProcessPoolExecutor(lavori) as ex:
        for r in ex.map(un_lavoro, lav):
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
            f.flush()
            print('%-18s %-14s %-10s %6s s  %s' % (r['compito'], r['condizione'], 'OK' if r['riuscito'] else 'no',
                  '%.1f' % r['cpu'] if r['cpu'] is not None else '-', r.get('formula') or r.get('motivo') or ''),
                  flush=True)


def rapporto(esiti):
    righe = [json.loads(l) for l in Path(esiti).read_text(encoding='utf-8').splitlines() if l.strip()]
    for genere in dict.fromkeys(r['genere'] for r in righe):        # nell'ordine in cui compaiono nel file
        sub = [r for r in righe if r['genere'] == genere]
        if not sub:
            continue
        print('\nCompiti "%s"' % genere)
        compiti = sorted({r['compito'] for r in sub}, key=lambda n: [r['compito'] for r in sub].index(n))
        conds = [c for c in TUTTE if any(r['condizione'] == c for r in sub)]
        conds += sorted({r['condizione'] for r in sub} - set(conds))      # 'scuola_quote_*' e altre condizioni non elencate
        print('%-18s' % 'compito' + ''.join('%-16s' % c for c in conds))
        for n in compiti:
            cel = []
            for c in conds:
                r = next((r for r in sub if r['compito'] == n and r['condizione'] == c), None)
                cel.append('-' if r is None else ('OK %.1fs' % r['cpu'] if r['riuscito'] else 'no %s' % ('%.1fs' % r['cpu'] if r['cpu'] is not None else '')))
            print('%-18s' % n + ''.join('%-16s' % x for x in cel))
        print('%-18s' % 'riusciti' + ''.join('%-16s' % ('%d/%d' % (sum(r['riuscito'] for r in sub if r['condizione'] == c),
                                                                    sum(1 for r in sub if r['condizione'] == c))) for c in conds))
        print('%-18s' % 'CPU totale' + ''.join('%-16s' % ('%.1f s' % sum(r['cpu'] or 0 for r in sub if r['condizione'] == c)) for c in conds))


def principale(a):
    if not a:
        sys.exit(__doc__)
    opz = {}
    pos = []
    i = 0
    while i < len(a):
        if a[i].startswith('--'):
            opz[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    if pos[0] == 'impara':
        impara(pos[1], len(pos) > 2 and pos[2] == 'ampia')
    elif pos[0] == 'prova':
        prova(pos[1], pos[2], opz.get('condizioni', ','.join(CONDIZIONI)).split(','),
              set(filter(None, opz.get('compiti', '').split(','))), int(opz.get('lavori', 3)))
    elif pos[0] == 'rapporto':
        rapporto(pos[1])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    principale(sys.argv[1:])
