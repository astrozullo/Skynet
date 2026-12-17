"""Memoria che cresce.

Tre livelli, come nell'ipotesi iniziale di GENESI (sezione 3, "Prima la libreria"):
1. riuso diretto: una formula già confermata che supera tutti i dati viene usata senza ricerca;
2. moduli di base: i 6 moduli unari (memoria13) e i 6 a più argomenti (memoria16) di GENESI 1.9;
3. moduli appresi: frammenti che ricorrono in almeno 2 soluzioni confermate, estratti con
   le stesse regole di sonno13.frammenti (unari) e memoria16.schemi/estrai (più argomenti).
Solo le formule confermate dall'utente entrano in memoria.
"""
import json, os, tempfile
from datetime import datetime
from pathlib import Path
from collections import defaultdict
import numpy as np
from nucleo13 import codice, tipo
from memoria16 import schemi
from motore import valori, uguali, scrivi

QUI = Path(__file__).resolve().parent
BASE = QUI / 'dati' / 'moduli_base.json'
MAX_UNARI = 6       # come i 6 moduli di sonno13
MAX_MULTI = 3       # per arità, come memoria16.estrai
MIN_FONTI = 2       # un frammento diventa modulo se compare in almeno 2 soluzioni


def lista(t):
    """Albero in forma JSON (liste annidate)."""
    return t if isinstance(t, str) else [t[0], *(lista(a) for a in t[1:])]


def frammenti(t, nomi=('x0', 'x1', 'x2')):
    """sonno13.frammenti esteso a tre variabili: sottoalberi con una sola variabile,
    almeno due operazioni o la variabile ripetuta, con la variabile sostituita da '@'."""
    if isinstance(t, str):
        return
    s = codice(t)
    vv = {v for v in nomi if v in s}
    if len(vv) == 1 and tipo(t) == 'R':
        var = next(iter(vv))

        def normalizza(a):
            if isinstance(a, str):
                return '@' if a == var else a
            return (a[0], *(normalizza(b) for b in a[1:]))
        if s.count('(') >= 2 or s.count(var) > 1:
            yield normalizza(t)
    for v in t[1:]:
        yield from frammenti(v, nomi)


class Memoria:
    def __init__(self, percorso):
        self.percorso = Path(percorso)
        if self.percorso.exists():
            self.dati = json.loads(self.percorso.read_text(encoding='utf-8'))
            if self.dati.get('versione') != 1:
                raise ValueError('Versione del file di memoria non riconosciuta')
        else:
            self.dati = dict(versione=1, soluzioni=[])
        base = json.loads(BASE.read_text(encoding='utf-8'))
        self.base_unari = base['unari']
        self.base_multi = base['multi']

    @property
    def soluzioni(self):
        return self.dati['soluzioni']

    def scrivi(self):
        # Scrittura atomica: file temporaneo nella stessa cartella, poi sostituzione.
        self.percorso.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.percorso.parent, suffix='.tmp')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(self.dati, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.percorso)

    def salva(self, nome, arita, albero, nomi, esempi, composta=None):
        tipo(albero)
        voce = dict(nome=nome, arita=arita, albero=lista(albero), formula=scrivi(albero),
                    ingressi=list(nomi), esempi=esempi, data=datetime.now().isoformat(timespec='seconds'))
        if composta is not None:          # forma con i pezzi chiamati per nome, solo per la lettura
            voce['composta'] = lista(composta)
        sostituita = any(s['nome'] == nome for s in self.soluzioni)
        self.dati['soluzioni'] = [s for s in self.soluzioni if s['nome'] != nome] + [voce]
        self.scrivi()
        return sostituita

    def dimentica(self, nome):
        prima = len(self.soluzioni)
        self.dati['soluzioni'] = [s for s in self.soluzioni if s['nome'] != nome]
        if len(self.soluzioni) == prima:
            return False
        self.scrivi()
        return True

    def riuso(self, n, gruppi):
        """Prima formula confermata di arità n che supera tutti i gruppi (X, y) forniti."""
        for s in reversed(self.soluzioni):
            if s['arita'] != n:
                continue
            if all(not len(y) or uguali(valori(s['albero'], X, n), y).all() for X, y in gruppi):
                return s
        return None

    def appresi(self):
        """Moduli estratti dalle soluzioni confermate, esclusi quelli già nella base."""
        alberi = [s['albero'] for s in self.soluzioni]
        noti = {codice(t) for t in self.base_unari + self.base_multi}
        fonti_u = defaultdict(set)
        fonti_m = defaultdict(set)
        for i, t in enumerate(alberi):
            for m in frammenti(t):
                fonti_u[m].add(i)
            for k in schemi(t):
                fonti_m[k].add(i)
        unari = sorted((m for m, f in fonti_u.items() if len(f) >= MIN_FONTI and codice(m) not in noti),
                       key=lambda m: (-len(fonti_u[m]), codice(m)))[:MAX_UNARI]
        multi = []
        for a in (2, 3):
            c = sorted((m for (ar, m), f in fonti_m.items()
                        if ar == a and len(f) >= MIN_FONTI and codice(m) not in noti),
                       key=lambda m: (-len(fonti_m[(a, m)]), codice(m)))[:MAX_MULTI]
            multi += [(a, m, len(fonti_m[(a, m)])) for m in c]
        return ([dict(albero=lista(m), formula=scrivi(m), fonti=len(fonti_u[m])) for m in unari] +
                [dict(albero=lista(m), formula=scrivi(m), fonti=f, arita=a) for a, m, f in multi])

    def libreria(self, modo):
        if modo == 'spenta':
            return []
        lib = self.base_unari + self.base_multi
        if modo == 'mista':
            lib = lib + [m['albero'] for m in self.appresi()]
        return lib
