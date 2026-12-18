"""Lo studente di Skynet (dalla 0.7.7, 18/12/2026): prova da solo una regolazione nuova e la tiene se è migliore.

Uso:  py studente.py [--giri N]        (oppure il comando `studia [N]` di Skynet)

Un giro:
 0. ritorno indietro: se c'è una regolazione archiviata, la versione attiva viene rimisurata contro l'ultima archiviata
    sul banco; se l'attiva perde un compito, torna quella archiviata;
 1. candidata: la regolazione attiva con UN cambio (una manopola un passo su o giù, o un numero della ricetta del
    parallelo), mai provata prima con lo stesso codice;
 2. banco: le serie di `studente/banco.json`, PROVE volte, ognuna con una copia nuova della memoria vera; se la
    candidata perde un compito ci si ferma subito;
 3. giudizio (risultati/CRITERI_STUDENTE.md, fissato da Andrea): nessun compito perso, un guadagno vero (un compito in
    più, oppure a parità il tempo mediano più basso di almeno il 15% in ogni prova), tempo totale non oltre +20%;
 4. riserva (`studente/riserva.sky`): nessun compito perso; poi tutti i test con la candidata;
 5. adozione: la candidata diventa `regolazioni_skynet.json` (scritta a parte e rinominata), la vecchia va in
    `.copie/studente/` e se ne tengono le ultime 5 (decisione di Andrea, 18/12/2026).

Cosa non può fare: toccare i .py, i file GENESI, la memoria vera (usa sempre una copia), i criteri, il banco e la
riserva. Ogni giro lascia una riga in `.studente/diario.jsonl`. Le misure si conservano in `.studente/misure/`
(chiave: regolazione, codice, memoria, file, prova), così l'attiva non si rimisura a ogni giro.

Solo libreria standard (subprocess avvia `skynet.py` e `test_skynet.py` in locale). Niente rete.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import argparse, hashlib, json, shutil, statistics, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path
import regolazioni
from regolazioni import LIMITI, PREDEFINITI

QUI = Path(__file__).resolve().parent
CARTELLA = QUI / 'studente'                 # banco e riserva: li cambia solo Andrea
LAVORO = QUI / '.studente'                  # diario e misure (cartella nascosta)
ARCHIVIO = QUI / '.copie' / 'studente'
MEMORIA = QUI / 'memoria_skynet.json'
TENERE = 5
PROVE = 3
GUADAGNO_TEMPO = .15
TETTO_TEMPO = .20
USI_RISERVA = 20
ATTESA_FILE = 3600          # secondi massimi per una serie

# passo di ogni manopola: ('+', d) somma e toglie d, ('*', f) moltiplica e divide per f
PASSI = {
    ('motore', 'QUOTA_SENZA_PEZZI'): ('+', .1),
    ('motore', 'QUOTA_TRE_PEZZI'): ('+', .1),
    ('motore', 'MOSSE'): ('+', 1),
    ('motore', 'COMPLETAMENTI'): ('*', 1.5),
    ('motore', 'MARGINE_COMPOSTI'): ('*', 2.),
    ('motore', 'MARGINE_ACCANTO'): ('*', 2.),
    ('scomposizione', 'PICCO'): ('*', 2.),
    ('scomposizione', 'GRIGLIA'): ('+', 30),
    ('scomposizione', 'PROVE'): ('+', 2),
    ('skynet', 'TRATTI_ESEMPI'): ('+', 1),
    ('skynet', 'PROVA_SENZA_SOGLIE'): ('+', 1.),
}


# ------------------------------------------------------------------ candidate
def valore(reg, chiave):
    m, n = chiave
    v = reg.get(m, {}).get(n, PREDEFINITI[chiave])
    return list(v) if isinstance(v, (list, tuple)) else v


def con(reg, chiave, v):
    """Copia di reg con la manopola chiave = v (tolta se torna al valore del codice)."""
    nuovo = json.loads(json.dumps(reg))
    m, n = chiave
    pred = PREDEFINITI[chiave]
    if (list(v) if isinstance(v, (list, tuple)) else v) == (list(pred) if isinstance(pred, tuple) else pred):
        nuovo.get(m, {}).pop(n, None)
        if m in nuovo and not nuovo[m]:
            del nuovo[m]
    else:
        nuovo.setdefault(m, {})[n] = list(v) if isinstance(v, tuple) else v
    return nuovo


def vicini(reg):
    """Candidate con un solo cambio, nell'ordine: ogni manopola su e giù, poi la ricetta. Solo dentro i limiti."""
    out = []
    for chiave, (modo, d) in PASSI.items():
        v = valore(reg, chiave)
        tipo = LIMITI[chiave][2]
        for nuovo in ((v + d, v - d) if modo == '+' else (v * d, v / d)):
            nuovo = int(round(nuovo)) if tipo is int else round(float(nuovo), 6)
            if nuovo != v:
                out.append(('%s.%s %s -> %s' % (chiave[0], chiave[1], v, nuovo), con(reg, chiave, nuovo)))
    chiave = ('parallelo', 'RICETTA')
    r = valore(reg, chiave)
    for i in range(3):
        for d in (1, -1):
            nuova = list(r)
            nuova[i] += d
            out.append(('parallelo.RICETTA %s -> %s' % (r, nuova), con(reg, chiave, nuova)))
    return [(t, c) for t, c in out if not regolazioni.controlla(c)]


def chiave_reg(reg):
    return json.dumps(reg, sort_keys=True)


# ------------------------------------------------------------------ impronte
def impronta_bytes(*parti):
    h = hashlib.sha256()
    for p in parti:
        h.update(p if isinstance(p, bytes) else str(p).encode('utf-8'))
        h.update(b'\0')
    return h.hexdigest()


def impronta_codice():
    """I .py di Skynet e la rete: se cambiano, le misure vecchie non valgono più."""
    file = sorted(p for p in QUI.glob('*.py') if p.name not in ('studente.py', 'test_skynet.py', 'cruscotto.py'))
    file.append(QUI / 'dati' / 'rete13.npz')
    return impronta_bytes(*[p.name.encode() + p.read_bytes() for p in file])


def impronta_file(p):
    return impronta_bytes(Path(p).read_bytes())


# ------------------------------------------------------------------ esecuzione
def esiti(uscita, nome_file):
    """{compito: dict(superato, tempo, formula, motivo)} dall'uscita JSON di skynet.py."""
    out, corrente = {}, None
    for riga in uscita.splitlines():
        riga = riga.strip()
        if not riga.startswith('{'):
            continue
        try:
            e = json.loads(riga)
        except ValueError:
            continue
        msg = e.get('messaggio', '')
        if e.get('tipo') == 'ok' and msg.startswith('compito ') and ' aperto' in msg:
            corrente = '%s:%s' % (nome_file, msg.split()[1])
            out[corrente] = dict(superato=False, tempo=0., formula=None, motivo='nessun esito')
        elif corrente and e.get('tipo') == 'soluzione':
            out[corrente] = dict(superato=e.get('stato') == 'superata', tempo=float(e.get('cpu') or 0.),
                                 formula=e.get('formula'), motivo=e.get('stato'))
        elif corrente and e.get('tipo') == 'nessuna_soluzione':
            out[corrente] = dict(superato=False, tempo=float(e.get('cpu') or 0.), formula=None,
                                 motivo=e.get('motivo'))
        elif corrente and e.get('tipo') == 'errore':
            out[corrente].update(superato=False, motivo='errore: %s' % msg)
    return out


def esegui_serie(sky, reg, python=None, memoria=None):
    """Esegue un file .sky con la regolazione reg su una copia della memoria. Restituisce gli esiti."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        mem = d / 'memoria.json'
        shutil.copyfile(memoria or MEMORIA, mem)
        rp = d / 'regolazioni.json'
        regolazioni.scrivi(reg, rp)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
        env[regolazioni.VARIABILE] = str(rp)
        # Dalla 0.7.9: banco e riserva senza assiomi, così la libreria che cresce non cambia le misure (e non bara).
        p = subprocess.run([python or sys.executable, str(QUI / 'skynet.py'), '--json', '--memoria', str(mem),
                            '--senza-assiomi', str(sky)], cwd=QUI, env=env, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=ATTESA_FILE)
    return esiti(p.stdout, Path(sky).stem)


class Misure:
    """Misure conservate su disco: la stessa regolazione con lo stesso codice e la stessa memoria non si rimisura."""

    def __init__(self, cartella=None, memoria=None, python=None):
        self.cartella = Path(cartella or LAVORO / 'misure')
        self.memoria = Path(memoria or MEMORIA)
        self.python = python
        self.codice = impronta_codice()

    def serie(self, sky, reg, prova):
        k = impronta_bytes(chiave_reg(reg), self.codice, impronta_file(self.memoria), impronta_file(sky), prova)
        p = self.cartella / (k + '.json')
        if p.exists():
            return json.loads(p.read_text(encoding='utf-8'))
        r = esegui_serie(sky, reg, self.python, self.memoria)
        self.cartella.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(r, ensure_ascii=False), encoding='utf-8')
        return r

    def prova(self, files, reg, i):
        out = {}
        for f in files:
            out.update(self.serie(f, reg, i))
        return out


# ------------------------------------------------------------------ giudizio
def superati(prove):
    """Compiti superati in tutte le prove."""
    tutti = set().union(*prove) if prove else set()
    return {c for c in tutti if all(p.get(c, {}).get('superato') for p in prove)}


def persi(rif, cand):
    return sorted(superati(rif) - superati(cand))


def mediana_comuni(prova, comuni):
    t = [prova[c]['tempo'] for c in comuni if c in prova]
    return statistics.median(t) if t else 0.


def totale(prova):
    return sum(e['tempo'] for e in prova.values())


def guadagno_possibile(rif, prova):
    """Una sola prova della candidata mostra un guadagno (un compito in più o tempo mediano -15%)? Se no, la candidata
    è già respinta: il guadagno va ripetuto in tutte le prove (dalla 0.7.7, per accorciare i giri)."""
    if superati([prova]) - superati(rif):
        return True
    comuni = superati(rif) & superati([prova])
    med_rif = statistics.median([mediana_comuni(x, comuni) for x in rif])
    return bool(comuni) and med_rif > 0 and mediana_comuni(prova, comuni) <= (1 - GUADAGNO_TEMPO) * med_rif


def giudizio(rif, cand):
    """dict(passa, motivo, ...) secondo risultati/CRITERI_STUDENTE.md (rif = versione attiva, cand = candidata)."""
    p = persi(rif, cand)
    guadagnati = sorted(superati(cand) - superati(rif))
    comuni = superati(rif) & superati(cand)
    med_rif = statistics.median([mediana_comuni(x, comuni) for x in rif])
    med_cand = [mediana_comuni(x, comuni) for x in cand]
    veloce = bool(comuni) and med_rif > 0 and all(m <= (1 - GUADAGNO_TEMPO) * med_rif for m in med_cand)
    tot_rif = statistics.mean(totale(x) for x in rif)
    tot_cand = statistics.mean(totale(x) for x in cand)
    tetto = tot_cand <= (1 + TETTO_TEMPO) * tot_rif
    d = dict(persi=p, guadagnati=guadagnati, mediana_attiva=round(med_rif, 3),
             mediane_candidata=[round(m, 3) for m in med_cand], totale_attiva=round(tot_rif, 1),
             totale_candidata=round(tot_cand, 1))
    if p:
        return dict(d, passa=False, motivo='perde %s' % ', '.join(p))
    if not tetto:
        return dict(d, passa=False, motivo='tempo totale oltre +%d%%' % round(100 * TETTO_TEMPO))
    if guadagnati:
        return dict(d, passa=True, motivo='guadagna %s' % ', '.join(guadagnati))
    if veloce:
        return dict(d, passa=True, motivo='stessi compiti, tempo mediano almeno -%d%% in ogni prova'
                    % round(100 * GUADAGNO_TEMPO))
    return dict(d, passa=False, motivo='nessun guadagno')


# ------------------------------------------------------------------ archivio
def attiva(file=None):
    p = Path(file or regolazioni.FILE)
    if not p.exists():
        return {}
    dati = json.loads(p.read_text(encoding='utf-8'))
    if regolazioni.controlla(dati):
        raise ValueError('regolazioni attive non valide: %s' % '; '.join(regolazioni.controlla(dati)))
    return dati


def archiviate(archivio=None):
    a = Path(archivio or ARCHIVIO)
    return sorted(a.glob('regolazioni_*.json')) if a.exists() else []


def adotta(cand, file=None, archivio=None, tenere=TENERE):
    """La candidata diventa attiva; la vecchia va in archivio; si tengono le ultime `tenere`."""
    file = Path(file or regolazioni.FILE)
    archivio = Path(archivio or ARCHIVIO)
    archivio.mkdir(parents=True, exist_ok=True)
    vecchia = attiva(file)
    nome = 'regolazioni_%s.json' % datetime.now().strftime('%Y-%m-%d_%H%M%S_%f')
    regolazioni.scrivi(vecchia, archivio / nome)
    regolazioni.scrivi(cand, file)
    tolte = []
    for p in archiviate(archivio)[:-tenere]:
        p.unlink()
        tolte.append(p.name)
    return nome, tolte


def ripristina(file=None, archivio=None, scartate=None):
    """Torna all'ultima archiviata: l'attiva va fra le scartate, l'archiviata torna attiva ed esce dall'archivio."""
    file = Path(file or regolazioni.FILE)
    ultima = archiviate(archivio)[-1]
    scartate = Path(scartate or LAVORO / 'scartate')
    scartate.mkdir(parents=True, exist_ok=True)
    regolazioni.scrivi(attiva(file), scartate / ('scartata_%s.json' % datetime.now().strftime('%Y-%m-%d_%H%M%S_%f')))
    regolazioni.scrivi(json.loads(ultima.read_text(encoding='utf-8')), file)
    ultima.unlink()
    return ultima.name


# ------------------------------------------------------------------ il giro
class Studente:
    def __init__(self, banco=None, riserva=None, file=None, archivio=None, lavoro=None, memoria=None, prove=PROVE,
                 test=True, python=None, scrivi=print):
        conf = json.loads((CARTELLA / 'banco.json').read_text(encoding='utf-8')) if banco is None else None
        self.banco = [QUI / f for f in conf['banco']] if banco is None else [Path(f) for f in banco]
        self.riserva = Path(QUI / conf['riserva'] if riserva is None else riserva) if (riserva or conf) else None
        self.file = Path(file or regolazioni.FILE)
        self.archivio = Path(archivio or ARCHIVIO)
        self.lavoro = Path(lavoro or LAVORO)
        self.prove = prove
        self.test = test
        self.python = python or sys.executable
        self.misure = Misure(self.lavoro / 'misure', memoria, python)
        self.scrivi = scrivi

    def diario(self, voce):
        self.lavoro.mkdir(parents=True, exist_ok=True)
        voce = dict(data=datetime.now().isoformat(timespec='seconds'), **voce)
        with open(self.lavoro / 'diario.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps(voce, ensure_ascii=False) + '\n')
        return voce

    def provate(self):
        p = self.lavoro / 'diario.jsonl'
        if not p.exists():
            return set()
        out = set()
        for r in p.read_text(encoding='utf-8').splitlines():
            v = json.loads(r)
            if v.get('candidata') is not None and v.get('codice') == self.misure.codice:
                out.add((chiave_reg(v.get('base', {})), chiave_reg(v['candidata'])))
        return out

    def misura(self, files, reg, ferma_se_perde=None, solo_se_guadagna=False):
        """Le prove di reg su files; con ferma_se_perde (prove di riferimento) si ferma alla prima prova che perde
        un compito, e con solo_se_guadagna anche alla prima prova senza guadagno (giudizio già deciso: il guadagno
        deve esserci in ogni prova)."""
        prove = []
        for i in range(self.prove):
            prove.append(self.misure.prova(files, reg, i))
            if ferma_se_perde is not None and persi(ferma_se_perde, [prove[-1]]):
                break
            if solo_se_guadagna and not guadagno_possibile(ferma_se_perde, prove[-1]):
                break
        return prove

    def usi_riserva(self, aggiungi=False):
        p = self.lavoro / 'riserva_usi.json'
        dati = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
        k = impronta_file(self.riserva)
        if aggiungi:
            dati[k] = dati.get(k, 0) + 1
            self.lavoro.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(dati), encoding='utf-8')
        return dati.get(k, 0)

    def ritorno(self):
        """Passo 0: l'attiva contro l'ultima archiviata. Restituisce il nome ripristinato o None."""
        arch = archiviate(self.archivio)
        if not arch:
            return None
        att = attiva(self.file)
        ultima = json.loads(arch[-1].read_text(encoding='utf-8'))
        if chiave_reg(ultima) == chiave_reg(att):
            return None
        self.scrivi('ritorno indietro: controllo l\'attiva contro %s' % arch[-1].name)
        rif = self.misura(self.banco, ultima)
        ora = self.misura(self.banco, att, ferma_se_perde=rif)
        p = persi(rif, ora)
        if not p:
            return None
        nome = ripristina(self.file, self.archivio, self.lavoro / 'scartate')
        self.diario(dict(tipo='ritorno', ripristinata=nome, persi=p, codice=self.misure.codice))
        self.scrivi('l\'attiva perde %s: torna %s' % (', '.join(p), nome))
        return nome

    def giro(self, n=0):
        tornata = self.ritorno()
        att = attiva(self.file)
        gia = self.provate()
        possibili = [(t, c) for t, c in vicini(att) if (chiave_reg(att), chiave_reg(c)) not in gia]
        if not possibili:
            v = self.diario(dict(tipo='giro', esito='nessuna candidata nuova', candidata=None,
                                 codice=self.misure.codice))
            self.scrivi('nessuna candidata nuova da provare con questo codice')
            return dict(v, tornata=tornata)
        cambio, cand = possibili[n % len(possibili)]
        self.scrivi('candidata: %s' % cambio)
        base = dict(tipo='giro', cambio=cambio, base=att, candidata=cand, codice=self.misure.codice, tornata=tornata)
        rif = self.misura(self.banco, att)
        prove = self.misura(self.banco, cand, ferma_se_perde=rif, solo_se_guadagna=True)
        g = giudizio(rif, prove)
        if len(prove) < self.prove:
            g['passa'] = False
            if not persi(rif, prove):
                g['motivo'] = 'nessun guadagno nella prova %d (fermata lì)' % len(prove)
        g['prove_candidata'] = len(prove)
        self.scrivi('banco: %s' % g['motivo'])
        if not g['passa']:
            return self.diario(dict(base, esito='respinta', giudizio=g))
        if self.riserva is not None:
            if self.usi_riserva() >= USI_RISERVA:
                self.scrivi('riserva usata %d volte: va rinnovata, la candidata non si adotta' % USI_RISERVA)
                return self.diario(dict(base, esito='sospesa: riserva da rinnovare', giudizio=g))
            self.usi_riserva(aggiungi=True)
            rr = self.misura([self.riserva], att)
            rc = self.misura([self.riserva], cand, ferma_se_perde=rr)
            p = persi(rr, rc)
            g['riserva'] = dict(persi=p, attiva=len(superati(rr)), candidata=len(superati(rc)))
            self.scrivi('riserva: %s' % ('perde ' + ', '.join(p) if p else 'nessun compito perso'))
            if p:
                return self.diario(dict(base, esito='respinta dalla riserva', giudizio=g))
        if self.test:
            ok, coda = self.prova_test(cand)
            g['test'] = coda
            self.scrivi('test: %s' % ('superati' if ok else 'falliti'))
            if not ok:
                return self.diario(dict(base, esito='respinta dai test', giudizio=g))
        nome, tolte = adotta(cand, self.file, self.archivio)
        self.scrivi('adottata; la vecchia è in archivio (%s)%s'
                    % (nome, '; tolte dall\'archivio: ' + ', '.join(tolte) if tolte else ''))
        return self.diario(dict(base, esito='adottata', giudizio=g, archiviata=nome, tolte=tolte))

    def prova_test(self, cand):
        with tempfile.TemporaryDirectory() as d:
            rp = Path(d) / 'regolazioni.json'
            regolazioni.scrivi(cand, rp)
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
            env[regolazioni.VARIABILE] = str(rp)
            p = subprocess.run([self.python, str(QUI / 'test_skynet.py')], cwd=QUI, env=env, capture_output=True,
                               text=True, encoding='utf-8', errors='replace', timeout=ATTESA_FILE)
        return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()[-3:]

    def studia(self, giri=1):
        out = []
        for _ in range(giri):
            n = sum(1 for _ in open(self.lavoro / 'diario.jsonl', encoding='utf-8')) \
                if (self.lavoro / 'diario.jsonl').exists() else 0
            out.append(self.giro(n))
            if out[-1].get('candidata') is None:
                break
        return out


def principale(argv=None):
    ap = argparse.ArgumentParser(description='Lo studente di Skynet: prova una regolazione nuova e la tiene se è migliore')
    ap.add_argument('--giri', type=int, default=1)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    for v in Studente(scrivi=lambda s: print(s, flush=True)).studia(a.giri):
        print(json.dumps(v, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(principale())
