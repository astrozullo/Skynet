"""Skynet 0.6.4: interprete del linguaggio Skynet (vedi LINGUAGGIO.md).

Uso:
  python skynet.py                 dialogo interattivo (una riga per comando)
  python skynet.py comandi.sky     esegue un file di comandi
Opzioni: --json (una risposta JSON per riga), --memoria FILE (default memoria_skynet.json qui accanto),
--assiomi FILE (default assiomi_skynet.json qui accanto), --senza-assiomi.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import argparse, json, math, sys
from pathlib import Path
from time import process_time
import numpy as np
from motore import (correggi, cerca_diversa, sonde, valori, uguali, semplifica, scrivi,
                    grammatica, RIPARTENZE, MAX_PEZZI)
from memoria import Memoria, lista
from parallelo import correggi_scuola_parallelo, processi_predefiniti, chiudi as chiudi_processi, PROCESSI_MASSIMI
from verifica import nome_valido, rinomina, sorgenti, controlla, gcc, chiamati
from controllo import Controllo, Proprieta, ErroreControllo, RISULTATO
import scomposizione
import polinomi
import inverse
import assiomi as libreria_assiomi
from motore import sostituisci
from time import perf_counter

VERSIONE = '0.7.10'
MAX_INGRESSI = 4      # dalla 0.7.1 (prima 3); il motore non ha un limite proprio, il tetto vero sono le 7 mosse
QUI = Path(__file__).resolve().parent
SEZIONI = ('esempio', 'verifica', 'prova')
MODI = ('mista', 'base', 'spenta')
TRATTI_ESEMPI = 3        # dalla 0.7.6: esempi per lato nella ricerca di una soglia dagli esempi
PROVA_SENZA_SOGLIE = 2.  # dalla 0.7.5: secondi del tentativo senza soglie quando la scomposizione ne trova una
AUTO_ESEMPI = 6        # esempi generati dal controllo
AUTO_VERIFICA = 20     # punti di verifica generati dal controllo (metà semplici, metà casuali)
MAX_AUTO = 10          # alternative decise dal controllo per ogni cerca
MAX_GIRI = 3           # ripartenze dopo una controprova fallita
CONTROPROVA = 2000     # punti casuali della controprova
MIN_GENERATI = 6       # sotto questa soglia il controllo non basta a generare esempi
MAX_NONFINITI = CONTROPROVA  # punti con risultato non numerico: si controllano tutti, uno per uno

import regolazioni     # dalla 0.7.7: manopole regolate dallo studente (regolazioni_skynet.json)
regolazioni.applica('skynet', globals())


class Errore(Exception):
    pass


def numero(s):
    if ',' in s:
        raise Errore('numero non valido: %s (usa il punto per i decimali e lo spazio fra i valori)' % s)
    try:
        v = float(s)
    except ValueError:
        raise Errore('numero non valido: %s' % s)
    if not math.isfinite(v):
        raise Errore('numero non finito: %s' % s)
    return v + 0.


def fmt(v):
    v = float(v)
    return str(int(v)) if v.is_integer() and abs(v) < 1e15 else repr(v)


def intero(s, minimo, massimo, cosa):
    try:
        v = int(s)
    except ValueError:
        raise Errore('%s: serve un intero, trovato %s' % (cosa, s))
    if not minimo <= v <= massimo:
        raise Errore('%s: serve un valore fra %d e %d' % (cosa, minimo, massimo))
    return v


class Compito:
    def __init__(self, nome, nomi=None):
        self.nome = nome
        self.nomi = nomi
        self.dati = {s: {} for s in SEZIONI}
        self.costanti = []
        self.tempo = 10.
        self.tempo_domanda = 5.
        self.domande = 3
        self.modo = 'mista'
        self.controlli = []
        self.intervallo = (-10., 10.)
        self.esteso = False      # operazioni estese: divisione e radice
        self.pezzi = []          # nomi delle formule in memoria usate come mosse (scelte dall'utente)
        self.scuola = False      # usa automatico: se la ricerca semplice non basta, Skynet sceglie pezzi dalla memoria
        self.scuola_diretta = False   # usa automatico diretto: niente ipotesi «pezzo ⊕ ingresso» nella classifica (ordine della 0.6.1)
        self.pezzi_scelti = []   # pezzi scelti da Skynet nell'ultima ricerca (solo con scuola)
        self.processi_usati = 1  # processi usati dall'ultima ricerca (1 = in sequenza; con più processi cpu è tempo reale)
        self.scomponi = True     # dalla 0.7.3: con un controllo, prima prova a spezzare il compito in gradini (scomponi no per toglierla)
        self.polinomi = True     # dalla 0.7.8: polinomi e rapporti di polinomi ricavati dai punti (polinomi no per toglierli)
        self.assiomi = True      # dalla 0.7.9: riconoscimento diretto e pezzi dalla libreria degli assiomi (assiomi no)
        self.inverti = True      # dalla 0.7.10: se tutto fallisce, funzioni inverse trovate da Skynet (inverti no)
        self.azzera()

    def azzera(self):
        """Annulla esito, domande e dati generati: serve un nuovo cerca."""
        self.auto = {'esempio': {}, 'verifica': {}}
        self.fatte = 0            # domande poste all'utente
        self.auto_fatte = 0       # alternative decise dal controllo
        self.giri = 0             # ripartenze dopo controprova fallita
        self.scelti_prima = []    # pezzi scelti da Skynet che avevano funzionato (da riprovare per primi)
        self.diario = None        # ultima ricerca con pezzi automatici: fasi tentate e classifica dei pezzi
        self.scomposto = False    # scomposizione già tentata in questo cerca (si tenta una volta sola)
        self.polinomiato = False  # polinomi già tentati in questo cerca (dalla 0.7.8, una volta sola)
        self.invertito = False    # inverse già tentate in questo cerca (dalla 0.7.10, una volta sola)
        self.cpu = 0.
        self.ricomincia()

    def ricomincia(self):
        """Nuova ricerca sugli stessi dati, conservando contatori e dati aggiunti."""
        self.formula = None       # albero interno (variabili x0..), con i pezzi espansi
        self.pezzi_scelti = []
        self.composta = None      # stessa formula con i pezzi come chiamate per nome, se ne usa
        self.origine = None
        self.attesa = None        # domanda in sospeso
        self.esito = None

    @property
    def n(self):
        return len(self.nomi) if self.nomi else None

    @property
    def usati(self):
        """Pezzi della ricerca corrente: quelli dell'utente, poi quelli scelti da Skynet."""
        return self.pezzi + self.pezzi_scelti

    @property
    def proprieta(self):
        return Proprieta(self.controlli, self.nomi or [])

    def aggiungi(self, sezione, x, y):
        if self.nomi is None:
            if not 1 <= len(x) <= MAX_INGRESSI:
                raise Errore('servono da 1 a %d ingressi, trovati %d' % (MAX_INGRESSI, len(x)))
            self.nomi = ['x%d' % i for i in range(len(x))]
        if len(x) != self.n:
            raise Errore('il compito ha %d ingressi, la riga ne ha %d' % (self.n, len(x)))
        for s in SEZIONI:
            if x in self.dati[s] and self.dati[s][x] != y:
                raise Errore('uscite incompatibili per lo stesso ingresso: %s in %s vale %s'
                             % (self.punto(x), s, fmt(self.dati[s][x])))
        nuovo = all(x not in self.dati[s] for s in SEZIONI)
        self.dati[sezione][x] = y
        return nuovo

    def noti(self):
        return set().union(*(self.dati[s] for s in SEZIONI), *self.auto.values())

    def matrici(self):
        """Esempi, verifica e prova senza ripetizioni. Precedenza: esempi dati, esempi generati,
        verifica data, verifica generata, prova."""
        visti = set()
        out = []
        for gruppo in ((self.dati['esempio'], self.auto['esempio']),
                       (self.dati['verifica'], self.auto['verifica']), (self.dati['prova'],)):
            punti = []
            for d in gruppo:
                nuovi = [(x, y) for x, y in d.items() if x not in visti]
                visti.update(x for x, _ in nuovi)
                punti += nuovi
            X = np.array([x for x, _ in punti], dtype=float).reshape(-1, self.n).T
            out.append((X, np.array([y for _, y in punti], dtype=float)))
        return out

    def punto(self, x):
        return ' '.join('%s=%s' % (a, fmt(v)) for a, v in zip(self.nomi or [], x))

    def formula_vista(self, t):
        return scrivi(rinomina(t, self.nomi))


class Sessione:
    def __init__(self, memoria, rete, assiomi=None, scrivi_assiomi=False):
        self.memoria = memoria
        self.rete = rete
        # Dalla 0.7.9: la libreria delle cose certe (assiomi.py). None = spenta per tutta la sessione.
        # Si scrive (promozione alla conferma) solo se scrivi_assiomi: memoria vera o --assiomi dato a mano,
        # così le prove su una copia della memoria non toccano la libreria vera.
        self.assiomi = assiomi
        self.scrivi_assiomi = scrivi_assiomi
        self.compito = None
        self.processi = processi_predefiniti()      # processi per la ricerca di usa automatico (1 = in sequenza); vedi parallelo.py

    def chiudi(self):
        """Ferma i processi di lavoro della ricerca parallela (si riavviano da soli se servono ancora)."""
        chiudi_processi()

    # ---------------------------------------------------------------- lettura comandi
    def esegui(self, riga):
        riga = riga.split('#', 1)[0].strip()
        if not riga:
            return []
        parole = riga.split()
        cmd, arg = parole[0].lower(), parole[1:]
        try:
            f = getattr(self, 'c_' + cmd, None)
            if f is None:
                raise Errore('comando sconosciuto: %s (scrivi aiuto)' % cmd)
            if cmd in SEZIONI:
                return f(cmd, arg)
            return f(arg)
        except Errore as e:
            return [dict(tipo='errore', messaggio=str(e))]
        except Exception as e:      # guasto imprevisto: lo si mostra senza chiudere la sessione
            return [dict(tipo='errore', messaggio='errore interno %s: %s' % (type(e).__name__, e))]

    def serve_compito(self):
        if self.compito is None:
            raise Errore('nessun compito aperto: inizia con compito NOME')
        return self.compito

    def riga_dati(self, arg):
        parti = ' '.join(arg).split('->')
        if len(parti) != 2:
            raise Errore('formato atteso: valori -> risultato')
        sx, dx = parti[0].split(), parti[1].split()
        if not sx or len(dx) != 1:
            raise Errore('formato atteso: valori -> risultato (un solo risultato)')
        return tuple(numero(a) for a in sx), numero(dx[0])

    # ---------------------------------------------------------------- comandi
    def c_aiuto(self, arg):
        return [dict(tipo='aiuto', testo=(Path(QUI / 'LINGUAGGIO.md').read_text(encoding='utf-8')
                                          if (QUI / 'LINGUAGGIO.md').exists() else 'Vedi LINGUAGGIO.md'))]

    def c_compito(self, arg):
        if not arg:
            raise Errore('formato atteso: compito NOME [ingressi N | ingressi NOME1 NOME2 ...]')
        nome = arg[0]
        if not nome_valido(nome):
            raise Errore('nome non valido: %s (lettere, cifre e _, non parole riservate)' % nome)
        nomi = None
        if len(arg) > 1:
            if arg[1].lower() != 'ingressi' or len(arg) < 3:
                raise Errore('formato atteso: compito NOME ingressi N oppure ingressi NOME1 NOME2 ...')
            resto = arg[2:]
            if len(resto) == 1 and resto[0].isdigit():
                nomi = ['x%d' % i for i in range(intero(resto[0], 1, MAX_INGRESSI, 'ingressi'))]
            else:
                if not 1 <= len(resto) <= MAX_INGRESSI:
                    raise Errore('servono da 1 a %d ingressi' % MAX_INGRESSI)
                for a in resto:
                    if not nome_valido(a) or a == nome:
                        raise Errore('nome di ingresso non valido: %s' % a)
                if len(set(resto)) != len(resto):
                    raise Errore('nomi di ingresso ripetuti')
                nomi = list(resto)
        self.compito = Compito(nome, nomi)
        return [dict(tipo='ok', messaggio='compito %s aperto' % nome
                     + (' (ingressi: %s)' % ', '.join(nomi) if nomi else ''))]

    def c_esempio(self, sezione, arg):
        c = self.serve_compito()
        x, y = self.riga_dati(arg)
        nuovo = c.aggiungi(sezione, x, y)
        c.azzera()
        conta = len(c.dati[sezione])
        msg = '%s %s -> %s (%s: %d)' % (sezione, c.punto(x), fmt(y), sezione, conta)
        if not nuovo:
            msg += ' | punto già presente: conta la prima sezione (esempio > verifica > prova)'
        return [dict(tipo='ok', messaggio=msg)]

    c_verifica = c_esempio
    c_prova = c_esempio

    def c_processi(self, arg):
        if not arg:
            return [dict(tipo='ok', messaggio='processi per la ricerca di usa automatico: %d%s' % (
                self.processi, ' (in sequenza)' if self.processi == 1 else ' (in parallelo, tempo reale)'))]
        if len(arg) != 1:
            raise Errore('formato atteso: processi NUMERO (da 1 a %d; 1 = in sequenza)' % PROCESSI_MASSIMI)
        n = numero(arg[0])
        if n != int(n) or not 1 <= n <= PROCESSI_MASSIMI:
            raise Errore('processi: un intero fra 1 e %d (1 = in sequenza)' % PROCESSI_MASSIMI)
        self.processi = int(n)
        return [dict(tipo='ok', messaggio='processi per la ricerca di usa automatico: %d%s' % (
            self.processi, ' (in sequenza)' if self.processi == 1 else ' (in parallelo: il tempo è tempo reale)'))]

    def c_studia(self, arg):
        """Dalla 0.7.7: lo studente prova N regolazioni nuove (una per giro) e tiene quella migliore (studente.py)."""
        giri = intero(arg[0], 1, 100, 'giri') if arg else 1
        import studente
        righe = []
        voci = studente.Studente(scrivi=righe.append).studia(giri)
        for v in voci:
            if v.get('cambio'):
                righe.append('giro: %s -> %s' % (v['cambio'], v['esito']))
        righe.append('regolazioni attive: %s' % (json.dumps(studente.attiva(), sort_keys=True) if studente.attiva()
                                                  else 'quelle del codice'))
        righe.append('le regolazioni nuove valgono dal prossimo avvio di Skynet')
        return [dict(tipo='elenco', titolo='studente (%d giri)' % len(voci), righe=righe)]

    def c_regolazioni(self, arg):
        """Dalla 0.7.7: mostra le manopole regolate dallo studente in uso in questa sessione."""
        att = regolazioni.attive()
        righe = ['%s.%s = %s' % (m, n, v) for m in sorted(att) for n, v in sorted(att[m].items())]
        if regolazioni.problema():
            righe.append('file ignorato: %s' % regolazioni.problema())
        return [dict(tipo='elenco', titolo='regolazioni (%s)' % regolazioni.percorso().name,
                     righe=righe or ['nessuna: valgono i valori del codice'])]

    def c_scomponi(self, arg):
        c = self.serve_compito()
        if len(arg) != 1 or arg[0].lower() not in ('sì', 'si', 'no'):
            raise Errore('formato atteso: scomponi sì | no')
        c.scomponi = arg[0].lower() != 'no'
        c.azzera()
        return [dict(tipo='ok', messaggio='scomposizione a gradini: %s' % (
            'sì (solo con un controllo con equazione; se non riesce, ricerca normale)' if c.scomponi else 'no'))]

    def c_polinomi(self, arg):
        c = self.serve_compito()
        if len(arg) != 1 or arg[0].lower() not in ('sì', 'si', 'no'):
            raise Errore('formato atteso: polinomi sì | no')
        c.polinomi = arg[0].lower() != 'no'
        c.azzera()
        return [dict(tipo='ok', messaggio='polinomi: %s' % (
            'sì (con un controllo prima delle altre strade; senza, se la ricerca normale fallisce)' if c.polinomi
            else 'no'))]

    def c_inverti(self, arg):
        c = self.serve_compito()
        if len(arg) != 1 or arg[0].lower() not in ('sì', 'si', 'no'):
            raise Errore('formato atteso: inverti sì | no')
        c.inverti = arg[0].lower() != 'no'
        c.azzera()
        return [dict(tipo='ok', messaggio='inverse: %s' % (
            'sì (se tutte le altre strade falliscono, Skynet prova a isolare il risultato con una funzione che conosce)'
            if c.inverti else 'no'))]

    def c_assiomi(self, arg):
        c = self.serve_compito()
        if len(arg) != 1 or arg[0].lower() not in ('sì', 'si', 'no'):
            raise Errore('formato atteso: assiomi sì | no')
        c.assiomi = arg[0].lower() != 'no'
        c.azzera()
        if self.assiomi is None:
            return [dict(tipo='ok', messaggio='assiomi: spenti per tutta la sessione (--senza-assiomi)')]
        return [dict(tipo='ok', messaggio='assiomi: %s' % (
            'sì (%d voci certe: riconoscimento diretto e pezzi)' % len(self.assiomi.certe()) if c.assiomi else 'no'))]

    def c_costante(self, arg):
        c = self.serve_compito()
        if not arg:
            raise Errore('formato atteso: costante VALORE [VALORE ...]')
        nuove = [numero(a) for a in arg]
        c.costanti += [v for v in nuove if v not in c.costanti]
        c.azzera()
        return [dict(tipo='ok', messaggio='costanti: ' + ' '.join(fmt(v) for v in c.costanti))]

    def c_tempo(self, arg):
        c = self.serve_compito()
        if len(arg) == 2 and arg[0].lower() == 'domanda':
            v = numero(arg[1])
            if not 0.1 <= v <= 600:
                raise Errore('tempo domanda: fra 0.1 e 600 secondi')
            c.tempo_domanda = v
            return [dict(tipo='ok', messaggio='tempo per cercare un\'alternativa: %s s' % fmt(v))]
        if len(arg) != 1:
            raise Errore('formato atteso: tempo SECONDI oppure tempo domanda SECONDI')
        v = numero(arg[0])
        if not 0.1 <= v <= 3600:
            raise Errore('tempo: fra 0.1 e 3600 secondi')
        c.tempo = v
        return [dict(tipo='ok', messaggio='tempo di ricerca: %s s CPU' % fmt(v))]

    def c_domande(self, arg):
        c = self.serve_compito()
        if len(arg) != 1:
            raise Errore('formato atteso: domande N')
        c.domande = intero(arg[0], 0, 50, 'domande')
        return [dict(tipo='ok', messaggio='domande massime: %d' % c.domande)]

    def c_memoria(self, arg):
        c = self.serve_compito()
        if len(arg) != 1 or arg[0].lower() not in MODI:
            raise Errore('formato atteso: memoria mista | base | spenta')
        c.modo = arg[0].lower()
        c.azzera()
        return [dict(tipo='ok', messaggio='memoria: %s' % c.modo)]

    def c_controllo(self, arg):
        c = self.serve_compito()
        if not c.nomi:
            raise Errore('prima dichiara gli ingressi: compito NOME ingressi A B ...')
        if len(arg) == 1 and arg[0].lower() == 'nessuno':
            c.controlli = []
            c.azzera()
            return [dict(tipo='ok', messaggio='controlli cancellati')]
        if not arg:
            raise Errore('formato atteso: controllo ESPRESSIONE = ESPRESSIONE (con %s)' % RISULTATO)
        try:
            k = Controllo(' '.join(arg), c.nomi)
        except ErroreControllo as e:
            raise Errore('controllo non valido: %s' % e)
        c.controlli.append(k)
        c.azzera()
        return [dict(tipo='ok', messaggio='controllo %s: %s (controlli: %d)'
                     % ('aggiunto' if k.equazione else 'aggiunto, condizione', k.testo, len(c.controlli)))]

    def c_intervallo(self, arg):
        c = self.serve_compito()
        if len(arg) != 2:
            raise Errore('formato atteso: intervallo MINIMO MASSIMO')
        a, b = numero(arg[0]), numero(arg[1])
        if not a < b:
            raise Errore('serve MINIMO < MASSIMO')
        c.intervallo = (a, b)
        c.azzera()
        return [dict(tipo='ok', messaggio='intervallo degli ingressi generati: da %s a %s' % (fmt(a), fmt(b)))]

    def voce_pezzo(self, nome):
        """Formula usabile come pezzo: prima la memoria, poi (dalla 0.7.9) gli assiomi certi."""
        v = next((s for s in self.memoria.soluzioni if s['nome'] == nome), None)
        if v is None and self.assiomi is not None:
            v = next((a for a in self.assiomi.certe() if a['nome'] == nome), None)
        return v

    def pezzi_di(self, c):
        """(nome, arità, albero) per la grammatica e dict completi per il codice."""
        voci = []
        for nome in c.usati:
            v = self.voce_pezzo(nome)
            if v is None:
                raise Errore('il pezzo %s non è più in memoria: usa nessuno, poi usa i pezzi esistenti' % nome)
            voci.append(v)
        return [(v['nome'], v['arita'], v['albero']) for v in voci], voci

    def grammatica_di(self, c):
        return grammatica(c.n, c.costanti, self.memoria.libreria(c.modo), c.esteso, self.pezzi_di(c)[0])

    def vista(self, c, g, path, albero):
        """Formula da mostrare: composta se usa pezzi, altrimenti quella espansa."""
        if c.usati and path:
            comp = semplifica(g.nominato(path))
            if chiamati(comp):
                return c.formula_vista(comp)
        return c.formula_vista(semplifica(albero))

    def c_usa(self, arg):
        c = self.serve_compito()
        if not c.nomi:
            raise Errore('prima dichiara gli ingressi: compito NOME ingressi A B ...')
        if len(arg) == 1 and arg[0].lower() == 'nessuno':
            c.pezzi = []
            c.scuola = c.scuola_diretta = False
            c.azzera()
            return [dict(tipo='ok', messaggio='nessun pezzo in uso')]
        if arg and arg[0].lower() == 'automatico' and len(arg) <= 2 and (len(arg) == 1 or arg[1].lower() in ('accanto', 'diretto')):
            c.scuola = True
            c.scuola_diretta = len(arg) == 2 and arg[1].lower() == 'diretto'      # 'accanto' è il comportamento predefinito
            c.azzera()
            return [dict(tipo='ok', messaggio='pezzi automatici%s: se la ricerca senza pezzi non trova nulla, '
                         'Skynet prova i pezzi della memoria più promettenti (fino a %d in tutto)'
                         % (' (ordine diretto, senza i pezzi usati insieme a un ingresso)' if c.scuola_diretta else '',
                            MAX_PEZZI))]
        if not arg:
            raise Errore('formato atteso: usa NOME [NOME ...]  oppure  usa automatico [diretto]  oppure  usa nessuno')
        nuovi = []
        for nome in arg:
            v = self.voce_pezzo(nome)
            if v is None:
                raise Errore('nessuna formula in memoria o fra gli assiomi con nome %s (vedi mostra memoria, '
                             'mostra assiomi)' % nome)
            if nome == c.nome or nome in c.nomi:
                raise Errore('il pezzo %s ha lo stesso nome del compito o di un ingresso' % nome)
            if nome not in c.pezzi and nome not in nuovi:
                nuovi.append(nome)
        if len(c.pezzi) + len(nuovi) > MAX_PEZZI:
            raise Errore('al massimo %d pezzi per compito: ogni pezzo in più allarga la ricerca' % MAX_PEZZI)
        c.pezzi += nuovi
        c.azzera()
        descr = []
        for nome in c.pezzi:
            v = self.voce_pezzo(nome)
            descr.append('%s(%s) = %s' % (nome, ', '.join(v['ingressi']), scrivi(rinomina(v['albero'], v['ingressi']))))
        return [dict(tipo='ok', messaggio='pezzi in uso: ' + '; '.join(descr))]

    def c_operazioni(self, arg):
        c = self.serve_compito()
        if len(arg) != 1 or arg[0].lower() not in ('base', 'estese'):
            raise Errore('formato atteso: operazioni base | estese')
        c.esteso = arg[0].lower() == 'estese'
        c.azzera()
        return [dict(tipo='ok', messaggio='operazioni: %s' % ('estese (+ - * min max abs floor sin < ?: e anche / sqrt)'
                     if c.esteso else 'base (come GENESI 1.9)'))]

    def c_cerca(self, arg):
        c = self.serve_compito()
        c.azzera()
        out = self.prepara_controllo(c) if c.controlli else []
        if not c.dati['esempio'] and not c.auto['esempio']:
            raise Errore('servono almeno un esempio oppure un controllo con un\'equazione')
        return out + self.risolvi(c)

    def c_risposta(self, arg):
        c = self.serve_compito()
        if c.attesa is None:
            raise Errore('nessuna domanda in sospeso')
        p = c.attesa['punto']
        if '->' in ' '.join(arg):
            x, y = self.riga_dati(arg)
            if x != p:
                raise Errore('la domanda riguarda %s' % c.punto(p))
        elif len(arg) == 1:
            y = numero(arg[0])
        else:
            raise Errore('formato atteso: risposta VALORE')
        if c.controlli:
            ok, definito = c.proprieta.rispetta(np.array(p)[:, None], [y])
            if definito[0] and not ok[0]:
                raise Errore('la risposta %s non rispetta il controllo: ricontrolla il valore' % fmt(y))
        f = c.formula
        c.aggiungi('esempio', p, y)
        c.attesa = None
        c.fatte += 1
        out = [dict(tipo='ok', messaggio='aggiunto esempio %s -> %s' % (c.punto(p), fmt(y)))]
        if uguali(valori(f, np.array(p)[:, None], c.n), y).all():
            out.append(dict(tipo='ok', messaggio='la risposta conferma la formula attuale: cerco altre alternative'))
            return out + self.chiedi_o_concludi(c)
        out.append(dict(tipo='ok', messaggio='la risposta esclude la formula attuale: riprendo la ricerca'))
        c.ricomincia()
        return out + self.risolvi(c)

    def c_conferma(self, arg):
        c = self.serve_compito()
        if c.esito is None:
            raise Errore('nessuna soluzione da confermare: usa cerca e rispondi alle domande')
        if c.esito['stato'].startswith('respinta'):
            raise Errore('la soluzione è %s: non entra in memoria' % c.esito['stato'])
        nome = arg[0] if arg else c.nome
        if len(arg) > 1 or not nome_valido(nome):
            raise Errore('formato atteso: conferma [NOME]')
        if nome in c.usati:
            raise Errore('%s è un pezzo usato da questa formula: scegli un altro nome' % nome)
        prima = {m['formula'] for m in self.memoria.appresi()}
        X, y = c.matrici()[0]
        sost = self.memoria.salva(nome, c.n, c.formula, c.nomi, len(y), c.composta)
        nuovi = [m for m in self.memoria.appresi() if m['formula'] not in prima]
        return [dict(tipo='memoria', azione='salvata', nome=nome, sostituita=sost,
                     formula=c.formula_vista(c.composta or c.formula), soluzioni=len(self.memoria.soluzioni),
                     nuovi_moduli=[m['formula'] for m in nuovi])] + self.promuovi_assioma(c, nome)

    def c_dimentica(self, arg):
        if len(arg) != 1:
            raise Errore('formato atteso: dimentica NOME')
        if not self.memoria.dimentica(arg[0]):
            raise Errore('nessuna soluzione in memoria con nome %s' % arg[0])
        return [dict(tipo='memoria', azione='cancellata', nome=arg[0], soluzioni=len(self.memoria.soluzioni))]

    def c_mostra(self, arg):
        cosa = arg[0].lower() if arg else ''
        if cosa == 'memoria':
            return [dict(tipo='elenco', titolo='soluzioni in memoria',
                         righe=['%s (%d ingressi): %s | %s' % (s['nome'], s['arita'],
                                scrivi(rinomina(s.get('composta') or s['albero'], s['ingressi'])), s['data'])
                                for s in self.memoria.soluzioni] or ['(vuota)'])]
        if cosa == 'assiomi':
            if self.assiomi is None:
                return [dict(tipo='elenco', titolo='assiomi', righe=['(spenti per questa sessione)'])]
            return [dict(tipo='elenco', titolo='assiomi (cose certe)',
                         righe=['%s (%s) %s: %s | %s' % (v['nome'], ', '.join(v['ingressi']), v['stato'],
                                scrivi(rinomina(v['albero'], v['ingressi'])), v.get('fonte', ''))
                                for v in self.assiomi.voci] or ['(vuota)'])]
        if cosa == 'moduli':
            righe = ['base: ' + scrivi(t) for t in self.memoria.base_unari + self.memoria.base_multi]
            righe += ['appreso: %s (in %d soluzioni)' % (m['formula'], m['fonti']) for m in self.memoria.appresi()]
            return [dict(tipo='elenco', titolo='moduli (@ = argomento dei moduli unari)', righe=righe)]
        if cosa == 'compito':
            c = self.serve_compito()
            righe = ['nome: %s | ingressi: %s' % (c.nome, ', '.join(c.nomi) if c.nomi else 'da definire')]
            for s in SEZIONI:
                righe += ['%s: %s -> %s' % (s, c.punto(x), fmt(y)) for x, y in c.dati[s].items()]
            righe += ['controllo: %s' % k.testo for k in c.controlli]
            if c.pezzi:
                righe.append('pezzi in uso: ' + ', '.join(c.pezzi))
            if c.scuola:
                righe.append('pezzi automatici: sì' + (' (ordine diretto)' if c.scuola_diretta else '')
                             + (' (scelti: %s)' % ', '.join(c.pezzi_scelti) if c.pezzi_scelti else ''))
            if c.controlli:
                righe.append('intervallo degli ingressi generati: da %s a %s' % tuple(map(fmt, c.intervallo)))
            righe.append('costanti: %s' % (' '.join(map(fmt, c.costanti)) or 'nessuna'))
            righe.append('tempo %s s | tempo domanda %s s | domande %d | memoria %s | operazioni %s'
                         % (fmt(c.tempo), fmt(c.tempo_domanda), c.domande, c.modo,
                            'estese' if c.esteso else 'base'))
            if c.scuola:
                righe.append('ricerca con pezzi automatici: %s' % (
                    'in sequenza' if self.processi == 1 else 'su %d processi in parallelo (il tempo è tempo reale)' % self.processi))
            if c.attesa:
                righe.append('domanda in sospeso su %s' % c.punto(c.attesa['punto']))
            return [dict(tipo='elenco', titolo='compito', righe=righe)]
        raise Errore('formato atteso: mostra compito | memoria | moduli | assiomi')

    # ---------------------------------------------------------------- ricerca e dialogo
    def risolvi(self, c):
        (X, y), (V, w), _ = c.matrici()
        lib = self.memoria.libreria(c.modo)
        out = []
        if c.modo == 'mista':
            s = self.memoria.riuso(c.n, [(X, y), (V, w)])
            if s is not None:
                c.formula, c.origine = semplifica(s['albero']), 'memoria: ' + s['nome']
                out.append(dict(tipo='tentativo', numero=1, esempi=len(y), formula=c.formula_vista(c.formula),
                                errori=0 if len(w) else None, aggiunti=[], origine=c.origine))
                return out + self.chiedi_o_concludi(c)
        if c.assiomi and self.assiomi is not None and not c.pezzi:
            out += self.prova_assiomi(c, X, y, V, w)
            if c.formula is not None:
                return out + self.chiedi_o_concludi(c)
        if c.polinomi and not c.polinomiato and c.controlli and c.proprieta.equazioni and not c.pezzi:
            # Dalla 0.7.8: con un controllo, prima i polinomi (millisecondi; esatti o niente, poi controprova interna).
            # Se l'utente ha chiesto dei pezzi per nome (usa NOME) vuole la formula con quei pezzi: polinomi solo dopo.
            c.polinomiato = True
            out += self.prova_polinomi(c, X, y, V, w)
            if c.formula is not None:
                return out + self.chiedi_o_concludi(c)
        if c.scomponi and not c.scomposto and c.controlli and c.proprieta.equazioni:
            c.scomposto = True
            out += self.prova_scomposizione(c)
            if c.formula is not None:
                return out + self.chiedi_o_concludi(c)
        pezzi = self.pezzi_di(c)[0]
        if c.scuola:
            nomi_vietati = set(c.pezzi) | {c.nome} | set(c.nomi or [])
            candidati = [(s['nome'], s['arita'], s['albero']) for s in self.memoria.soluzioni
                         if s['nome'] not in nomi_vietati]
            if c.assiomi and self.assiomi is not None:     # dalla 0.7.9: anche gli assiomi certi, dopo la memoria
                gia = nomi_vietati | {k[0] for k in candidati}
                # dalla 0.7.10 in testa alla lista: la classifica, a pari punteggio, preferisce i candidati più in fondo
                # (i pezzi imparati più di recente), quindi così gli assiomi vengono davvero dopo la memoria
                candidati = [k for k in self.assiomi.pezzi() if k[0] not in gia] + candidati
            r = correggi_scuola_parallelo(X, y, V, w, lib, self.rete, c.tempo, c.costanti, esteso=c.esteso,
                                          pezzi=pezzi, candidati=candidati, preferiti=c.scelti_prima,
                                          accanto=not c.scuola_diretta, processi=self.processi)
            c.processi_usati = r.get('processi', 1)
            c.pezzi_scelti = list(r['pezzi_scelti'])
            c.diario = dict(fasi=r['fasi'], classifica=r['classifica'])
            if 'albero' in r:
                c.scelti_prima = list(c.pezzi_scelti)
        else:
            c.processi_usati = 1
            r = correggi(X, y, V, w, lib, self.rete, c.tempo, c.costanti, esteso=c.esteso, pezzi=pezzi)
        g = self.grammatica_di(c)       # dopo la ricerca: comprende anche i pezzi scelti da Skynet
        c.cpu += r['cpu']
        r['cpu'] = 0.
        for i, p in enumerate(r['passi'], 1):
            if 'albero' not in p:
                continue
            out.append(dict(tipo='tentativo', numero=i, esempi=p['esempi'],
                            formula=self.vista(c, g, p.get('path'), p['albero']),
                            errori=p.get('errori'), origine='ricerca',
                            aggiunti=[dict(ingresso=c.punto(a['x']), atteso=a['atteso'], ottenuto=a['ottenuto'])
                                      for a in p['aggiunti']]))
        if 'albero' not in r and c.polinomi and not c.polinomiato:
            # Dalla 0.7.8: senza controllo (o con pezzi chiesti per nome), se la ricerca normale fallisce, i polinomi
            # (senza controllo sui soli esempi: la verifica resta fuori)
            c.polinomiato = True
            c.cpu += r['cpu']
            r['cpu'] = 0.
            altro = self.prova_polinomi(c, X, y, V, w)
            if c.formula is not None:
                return out + altro + self.chiedi_o_concludi(c)
            out += altro
        if 'albero' not in r and c.scomponi and not c.scomposto and not c.controlli and len(y) >= 2 * TRATTI_ESEMPI:
            # Dalla 0.7.6: senza controllo, se la ricerca normale fallisce prova una soglia ricavata dagli esempi.
            c.scomposto = True
            c.cpu += r['cpu']
            altro = self.prova_tratti_esempi(c, X, y, V, w)
            if c.formula is not None:
                return out + altro + self.chiedi_o_concludi(c)
            out += altro
            r['cpu'] = 0.
        if 'albero' not in r and c.inverti and not c.invertito:
            # Dalla 0.7.10: se tutto è fallito, Skynet applica al risultato le funzioni che conosce e cerca y con g(y) = F
            c.invertito = True
            c.cpu += r['cpu']
            r['cpu'] = 0.
            altro = self.prova_inverse(c, X, y, V, w)
            if c.formula is not None:
                return out + altro + self.chiedi_o_concludi(c)
            out += altro
        if 'albero' not in r:
            motivo = r['stop']
            if motivo == 'limite correzioni':
                motivo += ' (%d ripartenze)' % RIPARTENZE
            if c.scuola and r.get('fasi'):
                motivo += ' | fasi: ' + '; '.join('%s: %s' % (', '.join(f['pezzi']) or 'senza pezzi scelti', f['stop'])
                                                   for f in r['fasi'])
            out.append(dict(tipo='nessuna_soluzione', motivo=motivo, cpu=round(c.cpu, 3), processi=c.processi_usati,
                            stati=r['stati'], completamenti=r['completamenti']))
            return out
        c.formula, c.origine = semplifica(r['albero']), 'ricerca'
        if c.pezzi_scelti:
            c.origine = 'ricerca con pezzi scelti da Skynet: ' + ', '.join(c.pezzi_scelti)
        path = r['passi'][-1].get('path')
        if c.usati and path:
            comp = semplifica(g.nominato(path))
            c.composta = comp if chiamati(comp) else None
        return out + self.chiedi_o_concludi(c)

    # ---------------------------------------------------------------- assiomi (0.7.9)
    def prova_assiomi(self, c, X, y, V, w):
        """Riconoscimento diretto: una voce certa della libreria che spiega gli esempi (qualunque ordine degli ingressi,
        a meno di un fattore costante, 1 per i monomi; vedi assiomi.spiega) e anche la verifica. Con un controllo la
        formula deve passare la controprova. Se riesce imposta c.formula; altrimenti la lascia a None."""
        t0 = perf_counter()
        r = self.assiomi.riconosci(X, y, c.n)
        c.cpu += perf_counter() - t0
        if r is None:
            return []
        voce, ordine, fattore = r
        f = sostituisci(voce['albero'], {'x%d' % i: 'x%d' % j for i, j in enumerate(ordine)})
        if fattore != 1.:
            # il decimale più corto che spiega ancora gli esempi (0.99999915534 invece di 0.9999991553361349)
            for d in range(1, 16):
                k = round(fattore, d)
                if k and uguali(k * valori(f, X, c.n), y).all():
                    fattore = k
                    break
        if fattore != 1.:
            f = ['*', repr(float(fattore)), f]
        f = semplifica(f)
        vista = c.formula_vista(f)
        nome = '%s(%s)' % (voce['nome'], ', '.join(c.nomi[j] if c.nomi else 'x%d' % j for j in ordine))
        if fattore != 1.:
            nome = '%s * %s' % (fmt(fattore), nome)
        if len(w) and not uguali(valori(f, V, c.n), w).all():
            return [dict(tipo='ok', messaggio='assiomi: %s torna sugli esempi ma non sulla verifica' % nome)]
        c.formula = f
        if c.controlli:
            falliti, _, _ = self.controprova(c)
            if falliti.any():
                c.formula = None
                return [dict(tipo='ok', messaggio='assiomi: %s torna sugli esempi ma non nella controprova' % nome)]
        c.composta, c.pezzi_scelti = None, []
        c.origine = 'assioma: ' + voce['nome']
        return [dict(tipo='ok', messaggio='assiomi: riconosciuto %s = %s (%.3f s)' % (nome, vista, perf_counter() - t0))]

    def promuovi_assioma(self, c, nome):
        """Dalla 0.7.9, alla conferma: la formula entra da sola fra gli assiomi se viene da un solo controllo
        'risultato = ...', supera la prova esatta e vale su tutto l'intervallo (decisione dell'utente, 18/12/2026)."""
        if self.assiomi is None or not self.scrivi_assiomi:
            return []
        if c.esito is None or c.esito['stato'] != 'superata':
            return [dict(tipo='ok', messaggio='assiomi: non entra (serve stato superata)')]
        if len(c.controlli) != 1 or c.usati:
            return [dict(tipo='ok', messaggio='assiomi: non entra (serve un solo controllo e nessun pezzo chiesto)')]
        if self.assiomi.cerca_nome(nome):
            return [dict(tipo='ok', messaggio='assiomi: c\'è già un assioma con nome %s' % nome)]
        try:
            v = self.assiomi.promuovi(nome, c.formula, list(c.nomi), c.controlli[0].testo, [list(c.intervallo)] * c.n)
        except libreria_assiomi.ErroreAssiomi as e:
            return [dict(tipo='ok', messaggio='assiomi: non entra (%s)' % e)]
        return [dict(tipo='ok', messaggio='assiomi: %s entra come %s (%s)' % (nome, v['stato'],
                'prova esatta superata' if v['stato'] == 'certa' else 'prova esatta impossibile: serve l\'ok dell\'utente'))]

    # ---------------------------------------------------------------- polinomi (0.7.8)
    def prova_polinomi(self, c, X, y, V, w):
        """Polinomi, rapporti di polinomi e loro radici ricavati dai punti (vedi polinomi.py). Con un controllo i punti
        sono gli esempi più altri calcolati dal controllo, e la formula deve passare la controprova (gli stessi punti di
        quella finale); senza controllo solo gli esempi, e la formula deve tornare anche sulla verifica.
        Se riesce imposta c.formula; altrimenti la lascia a None e si passa alle strade di prima."""
        t0 = perf_counter()
        altri = None
        if c.controlli and c.proprieta.equazioni:
            prop, (lo, hi), rng = c.proprieta, c.intervallo, np.random.default_rng(78)

            def altri(k):
                P, v = [], []
                for _ in range(3 * k):
                    if len(v) >= k:
                        break
                    p = tuple(float(a) + 0. for a in rng.uniform(lo, hi, c.n))
                    s, _ = prop.soluzione(p)
                    if s is not None:
                        P.append(p)
                        v.append(s)
                return np.array(P, dtype=float).reshape(-1, c.n).T, np.array(v, dtype=float)
        r = polinomi.trova(X, y, c.costanti, c.esteso, altri, valuta=lambda f, Z: valori(f, Z, c.n))
        c.cpu += perf_counter() - t0
        if 'albero' not in r:
            return [dict(tipo='ok', messaggio='polinomi: nessuna famiglia torna esatta (%d provate, %d punti, %.2f s)'
                         % (r['provate'], r['punti'], perf_counter() - t0))]
        f = semplifica(r['albero'])
        vista = c.formula_vista(f)
        if len(w) and not uguali(valori(f, V, c.n), w).all():
            return [dict(tipo='ok', messaggio='polinomi: %s torna sugli esempi ma non sulla verifica, si passa '
                                              'alle altre strade' % vista)]
        c.formula = f
        if c.controlli:
            t1 = perf_counter()
            falliti, _, _ = self.controprova(c)
            c.cpu += perf_counter() - t1
            if falliti.any():
                c.formula = None
                return [dict(tipo='ok', messaggio='polinomi: %s torna sui punti ma non nella controprova (%d punti '
                                                  'su %d), si passa alle altre strade'
                             % (vista, int(falliti.sum()), CONTROPROVA))]
        c.composta, c.pezzi_scelti = None, []
        c.origine = 'polinomi: ' + r['descrizione']
        return [dict(tipo='ok', messaggio='polinomi: %s (%s; %.2f s)' % (vista, r['descrizione'],
                                                                          perf_counter() - t0))]

    # ---------------------------------------------------------------- funzioni inverse (0.7.10)
    def _altri_dal_controllo(self, c, seme):
        """Con un controllo con equazione: funzione che dà fino a k punti nuovi (X, y) calcolati dal controllo."""
        if not (c.controlli and c.proprieta.equazioni):
            return None
        prop, (lo, hi), rng = c.proprieta, c.intervallo, np.random.default_rng(seme)

        def altri(k):
            P, v = [], []
            for _ in range(3 * k):
                if len(v) >= k:
                    break
                p = tuple(float(a) + 0. for a in rng.uniform(lo, hi, c.n))
                s, _ = prop.soluzione(p)
                if s is not None:
                    P.append(p)
                    v.append(s)
            return np.array(P, dtype=float).reshape(-1, c.n).T, np.array(v, dtype=float)
        return altri

    def prova_inverse(self, c, X, y, V, w):
        """Il passo «cerco y tale che g(y) = F»: applica al risultato le funzioni g che Skynet conosce (vedi inverse.py);
        dove g è monotona sui risultati e g(risultato) si spiega con gli ingressi (prima i polinomi, poi una ricerca breve
        per ogni g), la formula è inversa_g(F). Deve tornare su esempi e verifica e, con un controllo, passare la
        controprova. Al massimo c.tempo secondi. Se riesce imposta c.formula; altrimenti la lascia a None."""
        t0 = perf_counter()
        pezzi1 = [(s['nome'], s['albero']) for s in self.memoria.soluzioni if s['arita'] == 1 and s['nome'] != c.nome]
        if c.assiomi and self.assiomi is not None:
            pezzi1 += [(n, t) for n, k, t in self.assiomi.pezzi() if k == 1]
        candidati = []
        for nome, testo in inverse.trasformazioni(pezzi1):
            g = inverse.funzione(testo)
            r = inverse.ramo(g, np.r_[y, w])
            if r is None:
                continue
            z, zw = g(y), g(w)
            if not (np.isfinite(z).all() and np.isfinite(zw).all()) or inverse.lineare(np.r_[y, w], np.r_[z, zw]):
                continue
            candidati.append((nome, testo, g, r, z, zw))
        if not candidati:
            return [dict(tipo='ok', messaggio='inverse: nessuna funzione nota è monotona sui risultati (%.2f s)'
                         % (perf_counter() - t0))]
        provate = ', '.join(n for n, *_ in candidati)
        altri0 = self._altri_dal_controllo(c, 710)

        def prova(nome, testo, g, ramo, F, composta, come):
            k = inverse.chiave(nome, testo, *ramo)
            f = semplifica((k, F))
            if not uguali(valori(f, X, c.n), y).all() or (len(w) and not uguali(valori(f, V, c.n), w).all()):
                return None
            c.formula = f
            if c.controlli:
                t1 = perf_counter()
                falliti, _, _ = self.controprova(c)
                c.cpu += perf_counter() - t1
                if falliti.any():
                    c.formula = None
                    return dict(tipo='ok', messaggio='inverse: %s torna sui punti ma non nella controprova (%d punti '
                                                     'su %d)' % (c.formula_vista(f), int(falliti.sum()), CONTROPROVA))
            c.composta = semplifica((k, composta)) if composta is not None else None
            c.origine = 'inversa: %s(risultato) = %s, %s; %s' % (
                nome, c.formula_vista(F), inverse.descrivi(k).replace('valore', 'quel valore'), come)
            return dict(tipo='ok', messaggio='inverse: %s(risultato) = %s (%s), quindi risultato = %s, dove %s è %s '
                                             '(%.2f s)' % (nome, c.formula_vista(F), come, c.formula_vista(f),
                                                           inverse.nome(k), inverse.descrivi(k), perf_counter() - t0))
        out = []
        # 1. polinomi su g(risultato): millisecondi per ogni g
        for nome, testo, g, ramo, z, zw in candidati:
            altri = None
            if altri0 is not None:
                def altri(k, g=g, ramo=ramo):
                    Xa, ya = altri0(k)
                    dentro = (ya >= ramo[0]) & (ya <= ramo[1])
                    return Xa[:, dentro], g(ya[dentro])
            r = polinomi.trova(X, z, c.costanti, c.esteso, altri, valuta=lambda f, Z: valori(f, Z, c.n),
                               scadenza=t0 + c.tempo)
            if 'albero' not in r:
                continue
            e = prova(nome, testo, g, ramo, semplifica(r['albero']), None, 'polinomi: ' + r['descrizione'])
            if e is not None:
                out.append(e)
                if c.formula is not None:
                    c.pezzi_scelti = []
                    return out
        # 2. una ricerca breve su g(risultato) per ogni g, con il tempo che resta diviso fra le g
        for i, (nome, testo, g, ramo, z, zw) in enumerate(candidati):
            resto = c.tempo - (perf_counter() - t0)
            if resto <= .2:
                break
            s = Compito('%s_del_risultato' % nome, list(c.nomi))
            s.costanti, s.esteso, s.modo, s.pezzi = list(c.costanti), c.esteso, c.modo, list(c.pezzi)
            s.scuola, s.scuola_diretta, s.domande = c.scuola, c.scuola_diretta, 0
            s.scomponi = s.polinomi = s.inverti = False
            s.assiomi = c.assiomi
            s.tempo = max(resto / (len(candidati) - i), .2)
            for q in range(len(y)):
                s.aggiungi('esempio', tuple(float(v) for v in X[:, q]), float(z[q]))
            for q in range(len(w)):
                p = tuple(float(v) for v in V[:, q])
                if p not in s.noti():
                    s.aggiungi('verifica', p, float(zw[q]))
            self.risolvi(s)
            c.cpu += s.cpu
            if s.formula is None or s.esito is None or s.esito['stato'].startswith('respinta'):
                continue
            e = prova(nome, testo, g, ramo, s.formula, s.composta, 'ricerca: ' + (s.origine or 'ricerca'))
            if e is not None:
                out.append(e)
                if c.formula is not None:
                    c.pezzi_scelti = list(s.pezzi_scelti)
                    return out
        out.append(dict(tipo='ok', messaggio='inverse: nessuna funzione nota isola il risultato (provate %s; %.2f s)'
                        % (provate, perf_counter() - t0)))
        return out

    # ---------------------------------------------------------------- scomposizione a gradini (0.7.3)
    def prova_scomposizione(self, c):
        """Spezza il compito in gradini (vedi scomposizione.py) e cerca ogni gradino come compito normale.
        Se riesce imposta c.formula (la controprova finale resta quella di sempre); altrimenti lascia c.formula a None
        e la ricerca normale riparte da zero con tutto il suo tempo."""
        t0 = perf_counter()
        F = scomposizione.oracolo(c.proprieta, c.n)
        albero = scomposizione.scomponi(F, np.random.default_rng(1), c.intervallo, diviso=c.esteso)
        if albero[0] == 'gradino':
            return [dict(tipo='ok', messaggio='scomposizione: nessuna forma riconosciuta, ricerca normale')]
        out = []
        if any(n[0] == 'tratti' for n in self._nodi(albero)):
            # Dalla 0.7.5: con una soglia, prima un tentativo breve sul compito intero, senza soglie: una formula corta
            # come fabs(x) è a tratti ma si scrive meglio senza se. (Non la scomposizione senza soglie: le sue prove di
            # forma su pochi punti casuali possono non vedere la soglia, per esempio |x| preso per x.)
            prima = ('gradino', F)
            out.append(dict(tipo='ok', messaggio='scomposizione: trovata una soglia; prima %.3g s sul compito intero '
                                                 'senza soglie' % min(PROVA_SENZA_SOGLIE, c.tempo)))
            if self._risolvi_albero(c, prima, min(PROVA_SENZA_SOGLIE, c.tempo), out, minimo=.2):
                # La scomposizione senza soglie prova le forme su pochi punti casuali: può non vedere un tratto stretto.
                # La formula vale solo se torna anche da entrambi i lati di ogni soglia trovata.
                P = scomposizione.punti_ai_lati(albero, np.random.default_rng(4), c.intervallo)
                if all(scomposizione._uguale(F(p), self._valuta(c, c.formula, p)) for p in P):
                    return out
                out.append(dict(tipo='ok', messaggio='scomposizione: la formula senza soglie non torna vicino alla '
                                                     'soglia, si passa alle soglie'))
                c.formula = c.composta = c.origine = None
                c.pezzi_scelti = []
        self._risolvi_albero(c, albero, max(c.tempo - (perf_counter() - t0), 1.), out)
        return out

    def _risolvi_albero(self, c, albero, tempo, out, minimo=1.):
        """Cerca i gradini dell'albero (tempo diviso fra loro) e, se tutti riescono, ricompone la formula in c.
        Restituisce True se c.formula è stata impostata."""
        t0 = perf_counter()
        descr = scomposizione.descrivi(albero, c.nomi)
        if albero[0] != 'gradino':
            out.append(dict(tipo='ok', messaggio='scomposizione: %s' % descr))
        gradi = scomposizione.gradini(albero)
        if any(not G.ingressi for G in gradi):
            out.append(dict(tipo='ok', messaggio='scomposizione: una parte non si calcola, ricerca normale'))
            return False
        formule, composte, scelti, cpu = {}, {}, [], 0.
        for i, G in enumerate(gradi):
            nomi = [c.nomi[j] for j in G.ingressi]
            s = Compito('gradino%d' % (i + 1), nomi)
            s.costanti, s.esteso, s.modo, s.pezzi = list(c.costanti), c.esteso, c.modo, list(c.pezzi)
            s.scuola, s.scuola_diretta, s.domande = c.scuola, c.scuola_diretta, 0
            s.inverti = False         # dalla 0.7.10: i gradini restano come prima
            s.tempo = max((tempo - (perf_counter() - t0)) / (len(gradi) - i), minimo)
            # dalla 0.7.5 un gradino può essere ristretto a un lato di una soglia: punti solo nel suo dominio
            dom = [G.limiti(j, c.intervallo) for j in G.ingressi]
            dentro = lambda p: all(lo <= v <= hi for v, (lo, hi) in zip(p, dom))
            S = sonde(len(nomi), set(), massimo=4000 if G.ristretta else 200, limiti=c.intervallo)
            rng = np.random.default_rng(i + 7)
            casuali = [tuple(float(np.round(rng.uniform(lo, hi), 2)) + 0. for lo, hi in dom) for _ in range(30)]
            casuali = [p for p in casuali if dentro(p)]
            semplici = [p for p in (tuple(float(v) for v in S[:, j]) for j in range(S.shape[1])) if dentro(p)]
            for sez, lista_p, quanti in (('esempio', semplici, AUTO_ESEMPI), ('verifica', semplici[AUTO_ESEMPI:], 10),
                                         ('verifica', casuali, 10)):
                n = 0
                for p in lista_p:
                    if n >= quanti:
                        break
                    v = G(dict(zip(G.ingressi, p)))
                    if v is None or p in s.noti():
                        continue
                    s.aggiungi(sez, p, v)
                    n += 1
            if not s.dati['esempio']:
                out.append(dict(tipo='ok', messaggio='gradino %d (%s): nessun punto calcolabile, ricerca normale'
                                % (i + 1, ', '.join(nomi))))
                return False
            self.risolvi(s)
            cpu += s.cpu
            e = s.esito
            if e is None or s.formula is None or e['stato'].startswith('respinta'):
                c.cpu += cpu
                out.append(dict(tipo='ok', messaggio='gradino %d (%s) non risolto: %s'
                                % (i + 1, ', '.join(nomi), 'ricerca normale sul compito intero'
                                   if minimo >= 1. else 'si passa alle soglie')))
                return False
            mappa = {'x%d' % k: 'x%d' % j for k, j in enumerate(G.ingressi)}
            formule[id(G)] = sostituisci(s.formula, mappa)
            composte[id(G)] = sostituisci(s.composta or s.formula, mappa)
            scelti += [p for p in s.pezzi_scelti if p not in scelti and p not in c.pezzi]
            out.append(dict(tipo='ok', messaggio='gradino %d (%s): %s' % (i + 1, ', '.join(nomi), e['formula'])))
        c.cpu += cpu
        if any(n[0] == 'tratti' for n in self._nodi(albero)):
            valuta = lambda f, env: self._valuta(c, f, env)
            if not scomposizione.fissa_soglie(albero, formule, valuta, np.random.default_rng(3), c.intervallo):
                out.append(dict(tipo='ok', messaggio='scomposizione: una soglia non torna con i rami trovati, '
                                                     'ricerca normale sul compito intero'))
                return False
            descr = scomposizione.descrivi(albero, c.nomi)
            out.append(dict(tipo='ok', messaggio='scomposizione con le soglie: %s' % descr))
        c.formula = semplifica(scomposizione.ricomponi(albero, formule))
        c.pezzi_scelti = scelti
        comp = semplifica(scomposizione.ricomponi(albero, composte))
        c.composta = comp if chiamati(comp) else None
        c.origine = 'scomposizione a gradini: ' + descr
        return True

    # ---------------------------------------------------------------- soglie dagli esempi (0.7.6)
    def prova_tratti_esempi(self, c, X, y, V, w):
        """Senza controllo: ordina gli esempi per un ingresso (o per la differenza fra due), cerca una formula sui primi
        TRATTI_ESEMPI e una sugli ultimi, e conta quanti esempi consecutivi spiegano dai due capi. Se insieme li coprono
        tutti, la soglia sta nel buco fra i due gruppi: si sceglie il decimale più corto nel buco, con l'uguale a sinistra.
        Se riesce imposta c.formula (poi i controlli di sempre su verifica e prova)."""
        out, t0, N = [], perf_counter(), len(y)
        ordini = [(i, None) for i in range(c.n)] + [(i, j) for i in range(c.n) for j in range(i + 1, c.n)]
        ricerche = 4 * len(ordini)
        nome = lambda i, j: c.nomi[i] if j is None else '%s - %s' % (c.nomi[i], c.nomi[j])
        for i, j in ordini:
            chiave = X[i] - (X[j] if j is not None else 0.)
            ordine = np.argsort(chiave, kind='stable')
            k, yy, XX = chiave[ordine], y[ordine], X[:, ordine]
            for m in (TRATTI_ESEMPI, TRATTI_ESEMPI + 1):
                if 2 * m > N:
                    break
                formule = []
                if perf_counter() - t0 >= c.tempo:
                    break                     # il tempo della soglia è finito (vale tempo, come la ricerca normale)
                for lato, idx in (('sotto', range(m)), ('sopra', range(N - m, N))):
                    s = Compito('lato_%s' % lato, list(c.nomi))
                    s.costanti, s.esteso, s.modo, s.pezzi = list(c.costanti), c.esteso, c.modo, list(c.pezzi)
                    s.scuola, s.scuola_diretta, s.domande, s.scomponi = c.scuola, c.scuola_diretta, 0, False
                    s.polinomi = False        # dalla 0.7.8: i lati restano come nella 0.7.6 (pochi esempi)
                    s.inverti = False         # dalla 0.7.10: idem
                    s.tempo = max((c.tempo - (perf_counter() - t0)) / max(ricerche, 1), .1)
                    ricerche -= 1
                    for q in idx:
                        s.aggiungi('esempio', tuple(float(v) for v in XX[:, q]), float(yy[q]))
                    self.risolvi(s)
                    c.cpu += s.cpu
                    formule.append(s.formula if s.formula is not None and s.esito is not None
                                   and not s.esito['stato'].startswith('respinta') else None)
                if None in formule:
                    continue
                fs, fd = formule
                ok_s = uguali(valori(fs, XX, c.n), yy)
                ok_d = uguali(valori(fd, XX, c.n), yy)
                L = int(np.argmin(ok_s)) if not ok_s.all() else N      # esempi spiegati dal basso
                R = int(np.argmin(ok_d[::-1])) if not ok_d.all() else N
                if L >= N or R >= N:
                    continue                  # una formula li spiega tutti: non è una soglia (la ricerca normale non l'ha vista)
                if L + R < N:
                    continue
                lo, hi = k[N - R - 1], k[L]
                if not lo < hi:
                    continue
                soglia = None
                for cifre in range(-6, 18):   # decimale più corto nel buco [lo, hi)
                    v = float(round(.5 * (lo + hi), cifre)) + 0.
                    if lo <= v < hi:
                        soglia = v
                        break
                if soglia is None:
                    continue
                xi = 'x%d' % i
                rif = str(soglia) if j is None else ('x%d' % j if soglia == 0 else ('+', 'x%d' % j, str(soglia)))
                f = ('if', ('<', rif, xi), fd, fs)            # x <= soglia: la formula di sotto
                if not uguali(valori(f, X, c.n), y).all() or (len(w) and not uguali(valori(f, V, c.n), w).all()):
                    continue
                cond = '%s <= %s' % (c.nomi[i], ('%.12g' % soglia) if j is None else
                                     (c.nomi[j] if soglia == 0 else '%s + %.12g' % (c.nomi[j], soglia)))
                out.append(dict(tipo='ok', messaggio='soglia dagli esempi: %s fra %.12g e %.12g, scelta %.12g (%s); '
                                'per fissarla meglio aggiungi esempi in quel tratto'
                                % (nome(i, j), lo, hi, soglia, cond)))
                c.formula, c.composta, c.pezzi_scelti = semplifica(f), None, []
                c.origine = 'se/allora dagli esempi: se(%s, sotto, sopra), soglia fra %.12g e %.12g' % (cond, lo, hi)
                return out
        out.append(dict(tipo='ok', messaggio='soglia dagli esempi: nessuna trovata'))
        return out

    @staticmethod
    def _valuta(c, f, env):
        """Valore della formula f (variabili del compito c) nel punto {indice: valore}."""
        X = np.zeros((c.n, 1))
        for j, v in env.items():
            X[j, 0] = v
        return float(valori(f, X, c.n)[0])

    @staticmethod
    def _nodi(albero):
        yield albero
        figli = {'somma': (1, 2), 'misto': (1, 2), 'tratti': (4, 5), 'per': (2,), 'diviso': (2,), 'piu': (2,),
                 'meno': (2,)}.get(albero[0], ())
        for k in figli:
            yield from Sessione._nodi(albero[k])

    # ---------------------------------------------------------------- controllo
    def punti_generati(self, c, quanti_semplici, quanti_casuali, seme=0):
        lo, hi = c.intervallo
        S = sonde(c.n, c.noti(), massimo=4000, limiti=(lo, hi))
        semplici = [tuple(float(v) for v in S[:, j]) for j in range(S.shape[1])][:quanti_semplici]
        rng = np.random.default_rng(seme)
        casuali = [tuple(float(v) for v in np.round(rng.uniform(lo, hi, c.n), 2) + 0.) for _ in range(quanti_casuali)]
        return semplici, [p for p in casuali if p not in c.noti()]

    def prepara_controllo(self, c):
        prop = c.proprieta
        contrari = []
        for s in SEZIONI:
            for x, y in c.dati[s].items():
                ok, definito = prop.rispetta(np.array(x)[:, None], [y])
                if definito[0] and not ok[0]:
                    contrari.append('%s %s -> %s' % (s, c.punto(x), fmt(y)))
        if contrari:
            raise Errore('dati in contrasto con il controllo: ' + '; '.join(contrari[:3])
                         + (' e altri %d' % (len(contrari) - 3) if len(contrari) > 3 else ''))
        if not prop.equazioni:
            return [dict(tipo='controllo', esempi=0, verifica=0, scartati={},
                         messaggio='solo condizioni, nessuna equazione: il controllo serve per la controprova')]
        semplici, casuali = self.punti_generati(c, 400, 60)
        scartati = {}

        def raccogli(punti, quanti):
            presi = []
            for q in punti:
                if len(presi) >= quanti:
                    break
                y, motivo = prop.soluzione(q)
                if y is None:
                    chiave = motivo.split(' (')[0]
                    scartati[chiave] = scartati.get(chiave, 0) + 1
                else:
                    presi.append((q, y))
            return presi
        es = raccogli(semplici, AUTO_ESEMPI + AUTO_VERIFICA // 2)
        ca = raccogli(casuali, AUTO_VERIFICA // 2)
        if len(es) + len(ca) < MIN_GENERATI:
            motivo = max(scartati, key=scartati.get) if scartati else 'nessun punto disponibile'
            consiglio = ('aggiungi una condizione che scelga la soluzione, per esempio controllo %s >= 0'
                         % RISULTATO if motivo.startswith('più soluzioni')
                         else 'cambia intervallo o controlla l\'equazione')
            raise Errore('il controllo dà un risultato unico solo in %d punti su %d provati (%s %d): %s'
                         % (len(es) + len(ca), len(es) + len(ca) + sum(scartati.values()), motivo,
                            scartati.get(motivo, 0), consiglio))
        tutti = es[:AUTO_ESEMPI] + es[AUTO_ESEMPI:] + ca
        for q, y in tutti[:AUTO_ESEMPI]:
            c.auto['esempio'][q] = y
        for q, y in tutti[AUTO_ESEMPI:]:
            c.auto['verifica'][q] = y
        return [dict(tipo='controllo', esempi=len(c.auto['esempio']), verifica=len(c.auto['verifica']),
                     scartati=scartati, messaggio='; '.join(k.testo for k in c.controlli))]

    def chiedi_o_concludi(self, c):
        out = []
        while True:
            puo_auto = bool(c.controlli) and bool(c.proprieta.equazioni) and c.auto_fatte < MAX_AUTO
            puo_utente = c.fatte < c.domande
            if not puo_auto and not puo_utente:
                if c.controlli and c.auto_fatte >= MAX_AUTO:
                    nota = 'raggiunto il limite di %d verifiche automatiche: un\'alternativa potrebbe esistere' % MAX_AUTO
                elif c.domande == 0:
                    nota = 'domande disattivate: nessun controllo di alternative'
                else:
                    nota = 'domande esaurite: un\'alternativa diversa potrebbe esistere ancora'
                return out + self.concludi(c, nota)
            (X, y), (V, w), _ = c.matrici()
            XA, yA = np.column_stack((X, V)), np.r_[y, w]
            g = self.grammatica_di(c)
            S = sonde(c.n, c.noti(), limiti=c.intervallo if c.controlli else None)
            t0 = process_time()
            r = cerca_diversa(g, XA, yA, self.rete, c.formula, S, c.tempo_domanda)
            c.cpu += process_time() - t0
            if 'albero' not in r:
                return out + self.concludi(c, 'nessuna alternativa trovata entro il budget (%s)' % r['stop'])
            p = tuple(float(v) for v in S[:, r['punto']])
            a = float(valori(c.formula, S[:, [r['punto']]], c.n)[0])
            b = float(valori(r['albero'], S[:, [r['punto']]], c.n)[0])
            ipotesi = [dict(formula=c.formula_vista(c.composta or c.formula), valore=a),
                       dict(formula=self.vista(c, g, r.get('path'), r['albero']), valore=b)]
            motivo = None
            if puo_auto:
                v, motivo = c.proprieta.soluzione(p)
                if v is not None:
                    c.auto_fatte += 1
                    resta = 'A' if uguali(a, v) else ('B' if uguali(b, v) else None)
                    out.append(dict(tipo='autorisposta', numero=c.auto_fatte, ingresso=c.punto(p), valori=list(p),
                                    ipotesi=ipotesi, valore=v, resta=resta))
                    c.auto['esempio'][p] = v
                    if resta == 'A':
                        continue
                    c.ricomincia()
                    return out + self.risolvi(c)
            if puo_utente:
                c.attesa = dict(punto=p, alternativa=r['albero'])
                return out + [dict(tipo='domanda', numero=c.fatte + 1, ingresso=c.punto(p), valori=list(p),
                                   ipotesi=ipotesi, motivo_controllo=motivo)]
            return out + self.concludi(c, 'il controllo non decide su %s (%s) e le domande sono esaurite o disattivate'
                                       % (c.punto(p), motivo))

    def controprova(self, c):
        """Prova la formula su punti casuali usando solo i controlli. Restituisce (falliti, saltati, P)."""
        lo, hi = c.intervallo
        P = np.random.default_rng(2026).uniform(lo, hi, (c.n, CONTROPROVA))
        Y = valori(c.formula, P, c.n)
        ok, definito = c.proprieta.rispetta(P, Y)
        finito = np.isfinite(Y)
        falliti = finito & definito & ~ok
        saltati = finito & ~definito
        # Un risultato non numerico è giusto dove l'equazione non ha soluzione (per esempio una radice
        # di un numero negativo) ed è un errore dove la soluzione esiste. Lo si decide punto per punto.
        nonfiniti = np.flatnonzero(~finito)
        for j in nonfiniti[:MAX_NONFINITI]:
            v, _ = c.proprieta.soluzione(tuple(float(a) for a in P[:, j]))
            if v is None:
                saltati[j] = True
            else:
                falliti[j] = True
        falliti[nonfiniti[MAX_NONFINITI:]] = True      # oltre il limite: per prudenza contano come errori
        return falliti, saltati, P

    def concludi(self, c, nota):
        controprova = None
        if c.controlli:
            falliti, saltati, P = self.controprova(c)
            if falliti.any() and c.giri < MAX_GIRI and c.proprieta.equazioni:
                aggiunti = []
                for j in np.flatnonzero(falliti)[:12]:
                    q = tuple(round(float(v), 6) + 0. for v in P[:, j])
                    v, _ = c.proprieta.soluzione(q)
                    if v is not None and q not in c.noti():
                        c.auto['esempio'][q] = v
                        aggiunti.append(q)
                    if len(aggiunti) == 4:
                        break
                if aggiunti:
                    c.giri += 1
                    evento = dict(tipo='controprova', esito='fallita', punti=CONTROPROVA,
                                  falliti=int(falliti.sum()), aggiunti=[c.punto(q) for q in aggiunti])
                    c.ricomincia()
                    return [evento] + self.risolvi(c)
            controprova = dict(punti=CONTROPROVA, falliti=int(falliti.sum()), saltati=int(saltati.sum()),
                               intervallo=list(c.intervallo))
        (X, y), (V, w), (P, z) = c.matrici()
        cs, py = sorgenti(c.formula, c.nomi, c.nome, c.composta, self.pezzi_di(c)[1])
        esiti = controlla(cs, py, c.nome, c.n, [(X, y), (V, w), (P, z)])
        stato = 'superata' if len(z) or (controprova and not controprova['falliti']) else 'senza prova finale'
        for nome, (ok_py, ok_c) in zip(SEZIONI, esiti):
            if not ok_py or ok_c is False:
                stato = 'respinta ' + nome
                break
        if controprova and controprova['falliti'] and not stato.startswith('respinta'):
            stato = 'respinta controllo'
        c.esito = dict(tipo='soluzione', formula=c.formula_vista(c.composta or c.formula), stato=stato,
                       espansa=c.formula_vista(c.formula) if c.composta else None, origine=c.origine,
                       domande=c.fatte, automatiche=c.auto_fatte, nota=nota, cpu=round(c.cpu, 3), processi=c.processi_usati,
                       controllo_c='eseguito' if gcc() else 'non eseguito (gcc assente)',
                       esempi=len(y), verifica=len(w), prova=len(z), controprova=controprova,
                       C='#include <math.h>\n' + cs, Python=py)
        return [c.esito]


# -------------------------------------------------------------------- uscita testuale
def testo(e):
    t = e['tipo']
    if t == 'ok':
        return 'OK ' + e['messaggio']
    if t == 'errore':
        return 'ERRORE ' + e['messaggio']
    if t == 'tentativo':
        s = 'TENTATIVO %d | esempi %d | %s | origine %s' % (e['numero'], e['esempi'], e['formula'], e['origine'])
        if e.get('errori') is not None:
            s += ' | errori in verifica %d' % e['errori']
        for a in e['aggiunti']:
            s += '\n  controesempio %s: atteso %s, ottenuto %s' % (a['ingresso'], fmt(a['atteso']), fmt(a['ottenuto']))
        return s
    if t == 'domanda':
        a, b = e['ipotesi']
        s = ('DOMANDA %d | quanto deve valere il risultato per %s ?\n  ipotesi A: %s -> %s\n'
             '  ipotesi B: %s -> %s\n  rispondi: risposta VALORE'
             % (e['numero'], e['ingresso'], a['formula'], fmt(a['valore']), b['formula'], fmt(b['valore'])))
        if e.get('motivo_controllo'):
            s += '\n  il controllo non decide qui: %s' % e['motivo_controllo']
        return s
    if t == 'controllo':
        s = 'CONTROLLO %s | esempi generati %d | punti di verifica generati %d' % (
            e['messaggio'], e['esempi'], e['verifica'])
        if e['scartati']:
            s += '\n  punti scartati: ' + ', '.join('%s %d' % (k, v) for k, v in e['scartati'].items())
        return s
    if t == 'autorisposta':
        a, b = e['ipotesi']
        esito = {'A': 'resta A', 'B': 'vale B: riprendo la ricerca', None: 'esclude entrambe: riprendo la ricerca'}[e['resta']]
        return ('VERIFICA AUTOMATICA %d | per %s due formule danno risultati diversi\n  ipotesi A: %s -> %s\n'
                '  ipotesi B: %s -> %s\n  il controllo dà %s: %s'
                % (e['numero'], e['ingresso'], a['formula'], fmt(a['valore']), b['formula'], fmt(b['valore']),
                   fmt(e['valore']), esito))
    if t == 'controprova':
        return ('CONTROPROVA fallita su %d punti di %d: aggiungo agli esempi %s e riparto'
                % (e['falliti'], e['punti'], '; '.join(e['aggiunti'])))
    if t == 'soluzione':
        cp = e.get('controprova')
        riga_cp = ''
        if cp:
            riga_cp = ('\n  controprova: %s su %d punti casuali fra %s e %s%s' % (
                'superata' if not cp['falliti'] else 'fallita in %d punti' % cp['falliti'], cp['punti'],
                fmt(cp['intervallo'][0]), fmt(cp['intervallo'][1]),
                ' (%d punti senza soluzione o dove il controllo non è calcolabile)' % cp['saltati'] if cp['saltati'] else ''))
        espansa = '\n  formula espansa: %s' % e['espansa'] if e.get('espansa') else ''
        return ('SOLUZIONE %s | stato %s | origine %s | domande %d | verifiche automatiche %d | %s%s'
                '\n  dati: esempi %d, verifica %d, prova %d | controllo C %s%s\n  nota: %s\n  C:\n%s  Python:\n%s'
                % (e['formula'], e['stato'], e['origine'], e['domande'], e.get('automatiche', 0), tempo_testo(e), espansa,
                   e['esempi'], e['verifica'], e['prova'], e['controllo_c'], riga_cp, e['nota'],
                   ''.join('    ' + r + '\n' for r in e['C'].splitlines()),
                   ''.join('    ' + r + '\n' for r in e['Python'].splitlines()))).rstrip()
    if t == 'nessuna_soluzione':
        return 'NESSUNA SOLUZIONE | motivo %s | %s | stati %d | completamenti %d' % (
            e['motivo'], tempo_testo(e), e['stati'], e['completamenti'])
    if t == 'memoria':
        if e['azione'] == 'salvata':
            s = 'MEMORIA salvata %s: %s | soluzioni %d' % (e['nome'], e['formula'], e['soluzioni'])
            if e['sostituita']:
                s += ' | sostituisce la precedente con lo stesso nome'
            if e['nuovi_moduli']:
                s += '\n  nuovi moduli appresi: ' + '; '.join(e['nuovi_moduli'])
            return s
        return 'MEMORIA cancellata %s | soluzioni %d' % (e['nome'], e['soluzioni'])
    if t == 'elenco':
        return e['titolo'].upper() + '\n' + '\n'.join('  ' + r for r in e['righe'])
    if t == 'aiuto':
        return e['testo']
    return json.dumps(e, ensure_ascii=False)


def tempo_testo(e):
    """'cpu X s' per la ricerca in sequenza; con più processi il tempo è tempo reale."""
    if e.get('processi', 1) > 1:
        return 'tempo reale %s s (ricerca su %d processi)' % (e['cpu'], e['processi'])
    return 'cpu %s s' % e['cpu']


def crea_sessione(memoria=None, rete=None, assiomi=None, senza_assiomi=False):
    """Dalla 0.7.9: assiomi letti da assiomi_skynet.json (o dal file dato); si scrivono solo con la memoria vera
    o con un file di assiomi dato a mano; senza_assiomi li spegne per tutta la sessione."""
    with np.load(rete or QUI / 'dati' / 'rete13.npz') as z:
        r = dict(z)
    mem = Path(memoria or QUI / 'memoria_skynet.json')
    lib = None if senza_assiomi else libreria_assiomi.Assiomi(assiomi or libreria_assiomi.FILE)
    scrivibile = not senza_assiomi and (assiomi is not None or mem.resolve() == (QUI / 'memoria_skynet.json').resolve())
    return Sessione(Memoria(mem), r, lib, scrivibile)


def principale(argv=None):
    ap = argparse.ArgumentParser(description='Skynet %s: sintesi di formule da esempi (motore GENESI 1.9)' % VERSIONE)
    ap.add_argument('file', nargs='?', type=Path, help='file di comandi .sky (senza: dialogo interattivo)')
    ap.add_argument('--json', action='store_true', help='una risposta JSON per riga')
    ap.add_argument('--memoria', type=Path, default=QUI / 'memoria_skynet.json')
    ap.add_argument('--rete', type=Path, default=QUI / 'dati' / 'rete13.npz')
    ap.add_argument('--assiomi', type=Path, default=None, help='libreria degli assiomi (default assiomi_skynet.json)')
    ap.add_argument('--senza-assiomi', action='store_true', help='niente assiomi in questa sessione')
    a = ap.parse_args(argv)
    s = crea_sessione(a.memoria, a.rete, a.assiomi, a.senza_assiomi)
    for flusso in (sys.stdout,):
        if hasattr(flusso, 'reconfigure'):
            flusso.reconfigure(encoding='utf-8')
    interattivo = a.file is None and sys.stdin.isatty()
    righe = a.file.read_text(encoding='utf-8').splitlines() if a.file else None
    if interattivo:
        print('Skynet %s. Scrivi aiuto per i comandi, esci per terminare.' % VERSIONE)
    errori = 0
    sorgente = iter(righe) if righe is not None else sys.stdin
    while True:
        if interattivo:
            try:
                riga = input('skynet> ')
            except EOFError:
                break
        else:
            riga = next(sorgente, None)
            if riga is None:
                break
        if riga.strip().lower() == 'esci':
            break
        if not interattivo and not a.json and riga.split('#', 1)[0].strip():
            print('> ' + riga.strip())
        for e in s.esegui(riga):
            errori += e['tipo'] == 'errore'
            print(json.dumps(e, ensure_ascii=False) if a.json else testo(e), flush=True)
    s.chiudi()
    return 1 if errori and not interattivo else 0


if __name__ == '__main__':
    sys.exit(principale())
