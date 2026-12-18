"""Ricerca di `usa automatico` su più processori insieme (dalla 0.7, 16/12/2026).

Invece di provare una dopo l'altra le fasi «senza pezzi», «3 pezzi», «6 pezzi» (ognuna con una quota del tempo,
vedi motore.correggi_scuola), le prova tutte insieme, ognuna con quasi tutto il tempo, ciascuna in un processo
separato; vince la prima che trova una formula che passa i controlli e le altre si fermano. Con 4 processi: senza
pezzi, i 3 pezzi più promettenti, i 6 più promettenti, i 2 più promettenti (se ci sono pezzi preferiti, quelli
prendono il posto dei 2). Misure in `risultati/ESPERIMENTO-OFFICINA.md`.

Cosa cambia rispetto alla ricerca in sequenza:
- il tempo è tempo reale (orologio), non CPU di un processo: `r['cpu']` qui è il tempo reale trascorso, e
  `tempo_reale` lo ripete; `tempo` del compito è il tempo reale totale, non per processo;
- chi vince è chi arriva per primo: la formula trovata può non essere quella della ricerca in sequenza (tutte
  superano i controlli, ma non è detto che la più leggibile arrivi per prima);
- ogni processo usa `motore.correggi`, identica alla ricerca in sequenza.

Si attiva da sola solo se il PC ha almeno 5 processori logici (`processi_predefiniti`); con il comando `processi 1`
si torna alla ricerca in sequenza. Se i processi non si riescono ad avviare o a interrogare, la ricerca ricomincia in
sequenza (campo `processi` = 1 nel risultato).

Niente rete: i processi parlano con il processo principale solo con `multiprocessing` (tubi locali del sistema).
Nessuna libreria esterna oltre a numpy. I processi di lavoro sono «demoniaci»: finiscono quando finisce Skynet.
Chi avvia Skynet deve proteggere l'avvio con `if __name__ == '__main__':` (Windows avvia i processi di lavoro
riimportando il programma principale).
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')      # un solo thread per processo (i processi sono già in parallelo)
import atexit
import multiprocessing as mp
from multiprocessing.connection import wait
from time import perf_counter
import numpy as np
import motore

PROCESSI_MASSIMI = 8
ATTESA_INIZIALE = .5     # secondi di tempo reale in cui si aspetta la fase senza pezzi prima di calcolare la classifica
MARGINE = 3.             # secondi oltre il tempo: dopo si chiude comunque (un processo che non risponde si ferma)
# Prova «girovaghi» (17/12/2026, solo per l'esperimento: spenta di default, Skynet non la usa): processi in più che non
# hanno un insieme di pezzi fisso ma provano, uno dopo l'altro, coppie di pezzi presi dai primi GIROVAGHI_TOP della
# classifica (ordine: somma dei posti), ognuna per PASSO_GIROVAGO secondi.
GIROVAGHI = 0
GIROVAGHI_TOP = 10
PASSO_GIROVAGO = 1.
# Dalla 0.7.7: pezzi più promettenti dati ai processi dopo il primo (che cerca senza pezzi). (3, 6, 2) è la scelta
# della 0.7.0; lo studente può cambiarla (regolazioni_skynet.json). 0 = quel processo non parte.
RICETTA = (3, 6, 2)

import regolazioni
regolazioni.applica('parallelo', globals())


def processi_predefiniti():
    """4 se il PC ha almeno 5 processori logici (uno resta al programma e al sistema), altrimenti 1 (in sequenza)."""
    return 4 if (os.cpu_count() or 1) >= 5 else 1


def _operaio(conn):
    """Processo di lavoro: riceve ricerche, le esegue con motore.correggi, restituisce il risultato."""
    import motore as m
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            return
        if msg is None:
            return
        idm, a = msg
        try:
            r = m.correggi(a['x'], a['y'], a['v'], a['w'], a['lib'], a['rete'], a['secondi'], a['costanti'],
                           a['limite'], a['esteso'], a['pezzi'])
        except Exception as e:                       # l'errore torna al processo principale come ricerca fallita
            r = dict(stop='errore: %s' % e, cpu=0., passi=[], stati=0, completamenti=0)
        try:
            conn.send((idm, r))
        except (EOFError, OSError):
            return


class Squadra:
    """Processi di lavoro già pronti (si evita di riavviarli a ogni ricerca; quelli fermati si sostituiscono)."""

    def __init__(self, n):
        self.n = n
        self.ctx = mp.get_context('spawn')
        self.operai = []                              # (processo, tubo)
        self.riempi()

    def riempi(self):
        self.operai = [(p, c) for p, c in self.operai if p.is_alive()]
        while len(self.operai) < self.n:
            a, b = self.ctx.Pipe()
            p = self.ctx.Process(target=_operaio, args=(b,), daemon=True)
            p.start()
            b.close()
            self.operai.append((p, a))

    def libero(self, occupati):
        for p, c in self.operai:
            if c not in occupati and p.is_alive():
                return p, c
        raise RuntimeError('nessun processo libero')

    def ferma(self, conn):
        for p, c in self.operai:
            if c is conn:
                p.terminate()
        try:
            conn.close()
        except OSError:
            pass


_squadre = {}


def squadra(n):
    s = _squadre.get(n)
    if s is None:
        s = _squadre[n] = Squadra(n)
    s.riempi()
    return s


def chiudi():
    """Ferma tutti i processi di lavoro (si richiamano da soli alla prossima ricerca parallela)."""
    for s in list(_squadre.values()):
        for p, c in s.operai:
            try:
                p.terminate()
            except Exception:
                pass
    _squadre.clear()


atexit.register(chiudi)


def motivo_complessivo(motivi, ancora_in_corso):
    """Motivo di una ricerca parallela senza formula (dalla 0.7.4). Prima era «coda vuota» se tutte le fasi lo erano,
    altrimenti sempre «tempo», anche quando tutte si erano fermate al tetto dei completamenti."""
    if ancora_in_corso or not motivi:
        return 'tempo'
    diversi = sorted(set(motivi))
    if len(diversi) == 1:
        return diversi[0]
    return 'tempo' if 'tempo' in diversi else ' e '.join(diversi)


def correggi_scuola_parallelo(x, y, v, w, lib, rete, secondi=10., costanti=(), limite=motore.RIPARTENZE, esteso=False,
                              pezzi=(), candidati=(), preferiti=(), accanto=True, processi=None):
    """Come motore.correggi_scuola (stessi argomenti e stessa forma del risultato), ma con le fasi in parallelo.
    processi=None: processi_predefiniti(). Con meno di 2 processi, o in caso di guasto, va in sequenza."""
    processi = processi_predefiniti() if processi is None else min(int(processi), PROCESSI_MASSIMI)
    if processi >= 2 and motore.MAX_PEZZI - len(pezzi) > 0 and candidati:
        try:
            return _parallela(x, y, v, w, lib, rete, secondi, costanti, limite, esteso, pezzi, candidati, preferiti,
                              accanto, processi)
        except (OSError, RuntimeError, EOFError, ValueError):       # processi non avviabili o tubo guasto
            chiudi()
    r = motore.correggi_scuola(x, y, v, w, lib, rete, secondi, costanti, limite, esteso, pezzi, candidati,
                               preferiti, accanto)
    r['processi'] = 1
    return r


def _parallela(x, y, v, w, lib, rete, secondi, costanti, limite, esteso, pezzi, candidati, preferiti, accanto,
               processi):
    t0 = perf_counter()
    posti = motore.MAX_PEZZI - len(pezzi)
    girovaghi = GIROVAGHI
    sq = squadra(processi + girovaghi)
    in_corso = {}                   # tubo -> insieme di pezzi (elenco di voci della classifica)
    chiusi = []                     # (insieme, risultato) delle ricerche finite senza successo
    idm = [0]

    girovago = set()                # tubi dei processi girovaghi
    coppie = []                     # coppie di pezzi ancora da provare
    provate = [0]

    def invia(extra, resto, c=None):
        if c is None:
            p, c = sq.libero(in_corso)
        idm[0] += 1
        c.send((idm[0], dict(x=x, y=y, v=v, w=w, lib=lib, rete=rete, secondi=max(resto, .05), costanti=costanti,
                             limite=limite, esteso=esteso,
                             pezzi=list(pezzi) + [(e['nome'], e['arita'], e['albero']) for e in extra])))
        in_corso[c] = extra

    def aspetta(fino):
        """Raccoglie risultati finché arriva una formula o finisce il tempo `fino`. Restituisce (insieme, r) o None."""
        while in_corso:
            pronti = wait(list(in_corso), timeout=max(.0, fino - perf_counter()))
            if not pronti:
                return None
            for c in pronti:
                try:
                    _, r = c.recv()
                except (EOFError, OSError):
                    chiusi.append((in_corso.pop(c), dict(stop='processo interrotto', cpu=0., passi=[], stati=0,
                                                         completamenti=0)))
                    continue
                ins = in_corso.pop(c)
                if 'albero' in r:
                    return ins, r
                if c in girovago:
                    prossima(c, t0 + secondi)
                else:
                    chiusi.append((ins, r))
        return None

    def prossima(c, fino):
        """Dà al processo girovago `c` la prossima coppia, se resta tempo; altrimenti lo lascia libero."""
        resto = fino - perf_counter()
        if not coppie or resto < .15:
            girovago.discard(c)
            return
        invia(coppie.pop(0), min(PASSO_GIROVAGO, resto), c)
        provate[0] += 1

    ordinati = []
    invia([], secondi)
    vinto = aspetta(min(t0 + ATTESA_INIZIALE, t0 + secondi))          # ricerca semplice: spesso basta
    if vinto is None:
        g0 = motore.grammatica(len(x), costanti, lib, esteso, ())
        ordinati = motore.classifica_pezzi(np.column_stack((x, v)), np.r_[y, w], list(candidati), g0.leaves, len(x),
                                           accanto=accanto, esteso=esteso)
        scelti = ordinati[:posti]
        insiemi = []
        pref = [e for e in ordinati if e['nome'] in preferiti][:posti]
        for ins in ([pref] if pref else []) + [scelti[:k] for k in RICETTA]:
            nomi = [e['nome'] for e in ins]
            if ins and all(nomi != [e['nome'] for e in i] for i in insiemi):
                insiemi.append(ins)
        resto = secondi - (perf_counter() - t0)
        if resto > .05:
            for ins in insiemi[:processi - 1]:
                invia(ins, resto)
            if girovaghi:
                gia = {tuple(e['nome'] for e in i) for i in insiemi[:processi - 1]}
                top = ordinati[:min(GIROVAGHI_TOP, posti)]
                tutte = sorted(((a, b) for a in range(len(top)) for b in range(a + 1, len(top))),
                               key=lambda ab: (ab[0] + ab[1], ab[0]))
                coppie.extend([top[a], top[b]] for a, b in tutte if (top[a]['nome'], top[b]['nome']) not in gia)
                for _ in range(girovaghi):
                    p, c = sq.libero(in_corso)
                    girovago.add(c)
                    prossima(c, t0 + secondi)
        vinto = aspetta(t0 + secondi + MARGINE)
    # chi non ha finito si ferma e si sostituisce
    ancora = [(ins, 'ancora in corso') for ins in in_corso.values()]
    for c in list(in_corso):
        sq.ferma(c)
    in_corso.clear()
    sq.riempi()
    if vinto is not None:
        ins, r = vinto
        r = dict(r)
    else:
        ins = []
        prima = next((r for i, r in chiusi if not i), None)
        r = dict(stop=motivo_complessivo([r['stop'] for _, r in chiusi], bool(ancora)),
                 cpu=0., passi=(prima or {}).get('passi', []), stati=sum(r['stati'] for _, r in chiusi),
                 completamenti=sum(r['completamenti'] for _, r in chiusi))
    r['pezzi_scelti'] = [e['nome'] for e in ins]
    fasi = [dict(pezzi=[e['nome'] for e in i], stop=rr['stop'], cpu=round(rr['cpu'], 3)) for i, rr in chiusi]
    if vinto is not None:
        fasi.append(dict(pezzi=r['pezzi_scelti'], stop=r['stop'], cpu=round(r['cpu'], 3)))
    fasi += [dict(pezzi=[e['nome'] for e in i], stop=s, cpu=None) for i, s in ancora]
    if girovaghi:
        fasi.append(dict(pezzi=[], stop='girovaghi: %d coppie provate' % provate[0], cpu=None))
    r['fasi'] = fasi
    r['classifica'] = [(e['nome'], round(e['punteggio'], 3)) for e in ordinati]
    r['tempo_reale'] = perf_counter() - t0
    r['cpu'] = r['tempo_reale']
    r['processi'] = processi
    return r
