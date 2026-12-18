"""Regolazioni di Skynet (dalla 0.7.7, 18/12/2026): le «manopole» che lo studente può cambiare da solo.

Il file `regolazioni_skynet.json` (accanto a questo) contiene, per modulo, i valori che sostituiscono quelli scritti nel
codice. Se il file non c'è valgono quelli del codice. La variabile d'ambiente SKYNET_REGOLAZIONI indica un altro file:
lo studente la usa per provare una candidata (i processi di lavoro di `parallelo.py` la ereditano). Ogni modulo chiama
`applica(nome, globals())` subito dopo le sue costanti.

Si possono cambiare solo le manopole di LIMITI, dentro i loro limiti (risultati\\CRITERI_STUDENTE.md). Un file con una
voce sconosciuta o fuori dai limiti viene ignorato tutto: valgono i valori del codice e `problema()` dice perché.
Solo libreria standard (json, os, pathlib). Niente rete.
"""
import json, os
from pathlib import Path

QUI = Path(__file__).resolve().parent
FILE = QUI / 'regolazioni_skynet.json'
VARIABILE = 'SKYNET_REGOLAZIONI'

# (modulo, nome): (minimo, massimo, tipo). RICETTA: pezzi dei processi 2, 3, 4 della ricerca parallela.
LIMITI = {
    ('motore', 'QUOTA_SENZA_PEZZI'): (.2, .6, float),
    ('motore', 'QUOTA_TRE_PEZZI'): (.3, .85, float),
    ('motore', 'MOSSE'): (7, 11, int),
    ('motore', 'COMPLETAMENTI'): (50000000, 300000000, int),
    ('motore', 'MARGINE_COMPOSTI'): (.005, .05, float),
    ('motore', 'MARGINE_ACCANTO'): (.005, .05, float),
    ('scomposizione', 'PICCO'): (10., 200., float),
    ('scomposizione', 'GRIGLIA'): (61, 241, int),
    ('scomposizione', 'PROVE'): (4, 12, int),
    ('skynet', 'TRATTI_ESEMPI'): (3, 5, int),
    ('skynet', 'PROVA_SENZA_SOGLIE'): (1., 5., float),
    ('parallelo', 'RICETTA'): (0, 6, 'ricetta'),
}

# Valori scritti nel codice (un test controlla che siano uguali a quelli dei moduli senza regolazioni).
PREDEFINITI = {
    ('motore', 'QUOTA_SENZA_PEZZI'): .4,
    ('motore', 'QUOTA_TRE_PEZZI'): .7,
    ('motore', 'MOSSE'): 9,
    ('motore', 'COMPLETAMENTI'): 100000000,
    ('motore', 'MARGINE_COMPOSTI'): .02,
    ('motore', 'MARGINE_ACCANTO'): .02,
    ('scomposizione', 'PICCO'): 50.,
    ('scomposizione', 'GRIGLIA'): 121,
    ('scomposizione', 'PROVE'): 6,
    ('skynet', 'TRATTI_ESEMPI'): 3,
    ('skynet', 'PROVA_SENZA_SOGLIE'): 2.,
    ('parallelo', 'RICETTA'): (3, 6, 2),
}

_letto = {}          # percorso -> (dati validi o {}, problema o None)


def percorso():
    return Path(os.environ.get(VARIABILE) or FILE)


def controlla(dati):
    """Elenco dei problemi di un dizionario di regolazioni ({modulo: {nome: valore}}); vuoto se va bene."""
    problemi = []
    if not isinstance(dati, dict):
        return ['il file deve contenere un oggetto {modulo: {nome: valore}}']
    for modulo, voci in dati.items():
        if not isinstance(voci, dict):
            problemi.append('%s: atteso un oggetto' % modulo)
            continue
        for nome, v in voci.items():
            lim = LIMITI.get((modulo, nome))
            if lim is None:
                problemi.append('%s.%s: manopola sconosciuta' % (modulo, nome))
                continue
            lo, hi, tipo = lim
            if tipo == 'ricetta':
                ok = (isinstance(v, list) and len(v) == 3
                      and all(isinstance(k, int) and not isinstance(k, bool) and lo <= k <= hi for k in v)
                      and any(v))
            elif tipo is int:
                ok = isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
            else:
                ok = isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
            if not ok:
                problemi.append('%s.%s = %r: fuori dai limiti %s..%s' % (modulo, nome, v, lo, hi))
    m = dati.get('motore', {}) if isinstance(dati.get('motore'), dict) else {}
    senza = m.get('QUOTA_SENZA_PEZZI', .4)
    tre = m.get('QUOTA_TRE_PEZZI', .7)
    if isinstance(senza, (int, float)) and isinstance(tre, (int, float)) and tre < senza + .1:
        problemi.append('motore.QUOTA_TRE_PEZZI deve superare QUOTA_SENZA_PEZZI di almeno 0.1')
    return problemi


def leggi(p=None):
    """(regolazioni valide, problema). Senza file: ({}, None). File guasto o non ammesso: ({}, motivo)."""
    p = Path(p) if p is not None else percorso()
    chiave = str(p)
    if chiave not in _letto:
        if not p.exists():
            _letto[chiave] = ({}, None)
        else:
            try:
                dati = json.loads(p.read_text(encoding='utf-8'))
            except (OSError, ValueError) as e:
                _letto[chiave] = ({}, 'file non leggibile: %s' % e)
            else:
                problemi = controlla(dati)
                _letto[chiave] = ({}, '; '.join(problemi)) if problemi else (dati, None)
    return _letto[chiave]


def applica(modulo, spazio):
    """Sostituisce nello spazio del modulo (globals()) le manopole regolate. Restituisce quelle cambiate."""
    dati, _ = leggi()
    cambiate = {}
    for nome, v in dati.get(modulo, {}).items():
        spazio[nome] = tuple(v) if isinstance(v, list) else v
        cambiate[nome] = v
    return cambiate


def problema():
    return leggi()[1]


def attive():
    return leggi()[0]


def scrivi(dati, p):
    """Scrive in modo sicuro: prima un file a parte, poi lo rinomina (un'interruzione non lascia un file a metà)."""
    problemi = controlla(dati)
    if problemi:
        raise ValueError('; '.join(problemi))
    p = Path(p)
    tmp = p.with_name(p.name + '.tmp')
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1, sort_keys=True), encoding='utf-8')
    os.replace(tmp, p)
    _letto.pop(str(p), None)
