"""Esperimento «officina»: la scuola aiuta su formule da manuale che non ho scelto per far funzionare Skynet?

Stesso banco di prova di `esperimento_scuola.py` (condizioni, memoria temporanea, rapporto), ma con un corso e
dei compiti diversi: formule di lavorazioni meccaniche e di fisica elementare.

PROTOCOLLO (scritto il 16/12/2026 PRIMA di qualsiasi prova su questi compiti)
- Le formule sono da manuale (taglio, volumi, energia, resistenze), scelte da Claude su richiesta dell'utente, che non
  aveva formule sue da dare. Non sono formule dell'utente, e non sono indipendenti da chi ha scritto il
  programma: non è la prova su compiti «non scritti da noi» che resta da fare.
- Corso (impara): 10 formule, le prime 7 corte, le ultime 3 costruite sulle precedenti. Con 10 distrattori generici
  di `esperimento_scuola.py` la memoria ha 20 pezzi. Il corso si può correggere se non riesce a impararsi (per
  esempio una costante); i compiti di prova non si correggono dopo averli provati.
- Compiti di prova: 10 «officina» (di cui 5 a 3 ingressi, vedi sotto) e 3 «controllo» (si risolvono anche senza pezzi). Non so quali dei 10 richiedono
  davvero i pezzi: lo dice la condizione `base`. Contano come prova della scuola solo quelli che `base` non risolve.
- Condizioni: base, scuola (predefinito 0.6.2), scuola_diretta (ordine 0.6.1), oracolo (pezzi scelti a mano),
  scuola_casuale1 e 2 (ordine casuale). Un solo esito per condizione e compito.
- Errore di progetto (stesso giorno, dopo il primo giro): Skynet accetta da 1 a 3 ingressi (limite del nucleo GENESI)
  e 5 compiti ne avevano 4 (`distanza_punti`, `volume_tubo_pesante`, `tempo_taglio_foro`, `energia_due_corpi`,
  `portata_truciolo`). Hanno dato «errore» senza cercare: nessun esito di ricerca li riguarda. Sono stati sostituiti da
  versioni a 3 ingressi (`distanza_su_asse`, `peso_corona`, `tempo_foro`, `energia_due_velocita`,
  `portata_vf`), scritte prima di provarle. `distanza_su_asse` è stato poi rinominato negli ingressi (`x1` è un nome riservato) e rilanciato: secondo errore di progetto, senza esiti di ricerca. Gli esiti del primo giro sono in `risultati/officina_esiti_1.jsonl`.
- Nessuna modifica a `motore.py` o `skynet.py` in conseguenza dei risultati di questa prova.
- Tutti gli ingressi hanno lo stesso intervallo (1, 10): Skynet ne accetta uno solo per compito. Le unità sono
  quindi «scalate», non quelle reali.

Uso: py strumenti\\esperimento_officina.py impara  MEMORIA.json ampia
     py strumenti\\esperimento_officina.py prova   MEMORIA.json ESITI.jsonl [--condizioni a,b] [--compiti x,y] [--lavori N]
     py strumenti\\esperimento_officina.py rapporto ESITI.jsonl
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import esperimento_scuola as E

I = (1, 10)
corso = E.corso

# ----------------------------------------------------------------------------- corso
E.PROGRAMMA = [
    # formule corte
    corso('area_cerchio', ['d'], ['risultato = 0.785398*d*d'], I, costanti=[0.785398]),
    corso('velocita_taglio', ['d', 'n'], ['risultato = 0.00314159*d*n'], I, costanti=[0.00314159]),
    corso('avanzamento', ['n', 'fz', 'z'], ['risultato = n*fz*z'], I),
    corso('energia_cinetica', ['m', 'v'], ['risultato = 0.5*m*v*v'], I),
    corso('area_trapezio', ['a', 'b', 'h'], ['2*risultato = (a + b)*h'], I),
    corso('parallelo', ['r1', 'r2'], ['risultato*(r1 + r2) = r1*r2'], I, True),
    corso('distanza', ['dx', 'dy'], ['risultato^2 = dx^2 + dy^2', 'risultato >= 0'], I, True),
    # costruite sulle precedenti
    corso('volume_cilindro', ['d', 'h'], ['risultato = 0.785398*d*d*h'], I, costanti=[0.785398], usa=['area_cerchio']),
    corso('giri_mandrino', ['vc', 'd'], ['risultato*d = 318.31*vc'], I, True, costanti=[318.31]),
    corso('tempo_taglio', ['L', 'vf'], ['risultato*vf = L'], I, True),
]

# ----------------------------------------------------------------------------- compiti di prova
E.COMPITI[:] = [
    dict(nome='volume_tubo', genere='officina', ingressi=['D', 'd', 'h'],
         controlli=['risultato = 0.785398*(D*D - d*d)*h'], intervallo=I, costanti=[0.785398],
         oracolo=['volume_cilindro']),
    dict(nome='peso_cilindro', genere='officina', ingressi=['d', 'h', 'rho'],
         controlli=['risultato = 0.785398*d*d*h*rho'], intervallo=I, costanti=[0.785398],
         oracolo=['volume_cilindro']),
    dict(nome='area_corona', genere='officina', ingressi=['D', 'd'],
         controlli=['risultato = 0.785398*(D*D - d*d)'], intervallo=I, costanti=[0.785398],
         oracolo=['area_cerchio']),
    dict(nome='tempo_foratura', genere='officina', ingressi=['L', 'n', 'fz'],
         controlli=['risultato*n*fz = L'], intervallo=I, estese=True, oracolo=['tempo_taglio']),
    dict(nome='energia_variazione', genere='officina', ingressi=['m', 'v1', 'v2'],
         controlli=['risultato = 0.5*m*(v1*v1 - v2*v2)'], intervallo=I, oracolo=['energia_cinetica']),
    dict(nome='parallelo_tre', genere='officina', ingressi=['r1', 'r2', 'r3'],
         controlli=['risultato*(r2*r3 + r1*r3 + r1*r2) = r1*r2*r3'], intervallo=I, estese=True,
         oracolo=['parallelo']),
    dict(nome='distanza_su_asse', genere='officina', ingressi=['xa', 'xb', 'yd'],
         controlli=['risultato^2 = (xa - xb)^2 + yd*yd', 'risultato >= 0'], intervallo=I, estese=True,
         oracolo=['distanza']),
    dict(nome='peso_corona', genere='officina', ingressi=['D', 'd', 'rho'],
         controlli=['risultato = 0.785398*(D*D - d*d)*rho'], intervallo=I, costanti=[0.785398],
         oracolo=['area_cerchio']),
    dict(nome='tempo_foro', genere='officina', ingressi=['L', 'vc', 'd'],
         controlli=['risultato*318.31*vc = L*d'], intervallo=I, estese=True, costanti=[318.31],
         oracolo=['giri_mandrino', 'tempo_taglio']),
    dict(nome='energia_due_velocita', genere='officina', ingressi=['m', 'v1', 'v2'],
         controlli=['risultato = 0.5*m*v1*v1 + 0.5*m*v2*v2'], intervallo=I, oracolo=['energia_cinetica']),
    dict(nome='portata_vf', genere='controllo', ingressi=['ap', 'ae', 'vf'],
         controlli=['risultato = ap*ae*vf'], intervallo=I),
    dict(nome='somma_diametri', genere='controllo', ingressi=['D', 'd'], controlli=['risultato = D + d'],
         intervallo=I),
    dict(nome='diametro_medio', genere='controllo', ingressi=['D', 'd'], controlli=['2*risultato = D + d'],
         intervallo=I),
]

# Seconda serie «officina2» (scritta il 16/12/2026 PRIMA di correggere la classifica per i pezzi usati due volte e
# annidati, e prima di provarla): stessa forma dei 4 fallimenti della prima serie, ma istanze nuove. I 4 compiti
# falliti (volume_tubo, energia_variazione, parallelo_tre, peso_corona) sono ora casi di sviluppo; questi no.
# Include un controllo di non-peggioramento (pezzo usato una volta, accanto a un ingresso).
E.COMPITI += [
    dict(nome='lavoro_cinetico', genere='officina2', ingressi=['m', 'v1', 'v2'],
         controlli=['risultato = 0.5*m*(v2*v2 - v1*v1)'], intervallo=I, oracolo=['energia_cinetica']),
    dict(nome='somma_aree_cerchi', genere='officina2', ingressi=['d1', 'd2'],
         controlli=['risultato = 0.785398*(d1*d1 + d2*d2)'], intervallo=I, costanti=[0.785398],
         oracolo=['area_cerchio']),
    dict(nome='volume_due_cilindri', genere='officina2', ingressi=['D', 'd', 'h'],
         controlli=['risultato = 0.785398*(D*D + d*d)*h'], intervallo=I, costanti=[0.785398],
         oracolo=['volume_cilindro']),
    dict(nome='diagonale_scatola', genere='officina2', ingressi=['a', 'b', 'c'],
         controlli=['risultato^2 = a*a + b*b + c*c', 'risultato >= 0'], intervallo=I, estese=True,
         oracolo=['distanza']),
    dict(nome='serie_parallelo', genere='officina2', ingressi=['r1', 'r2', 'r3'],
         controlli=['(risultato - r1)*(r2 + r3) = r2*r3'], intervallo=I, estese=True, oracolo=['parallelo']),
    dict(nome='energia_per_k', genere='officina2', ingressi=['m', 'v', 'k'],
         controlli=['risultato = 0.5*m*v*v*k'], intervallo=I, oracolo=['energia_cinetica']),
]

# Serie «coppie» (17/12/2026), scritta PRIMA di cambiare la classifica e di provarla: ogni compito è la somma o la
# differenza di due pezzi DIVERSI della memoria (vedi ESPERIMENTO-OFFICINA.md, sezione sulle coppie di pezzi).
E.COMPITI += [
    dict(nome='area_piu_cerchio', genere='coppie', ingressi=['a', 'b', 'h'],
         controlli=['risultato = (a + b)*h/2 + 0.785398*h*h'], intervallo=I, costanti=[0.785398],
         oracolo=['area_trapezio', 'area_cerchio']),
    dict(nome='tempo_totale_foro', genere='coppie', ingressi=['L', 'vf', 'vc'],
         controlli=['risultato = L/vf + 318.31*vc/vf'], intervallo=I, estese=True, costanti=[318.31],
         oracolo=['tempo_taglio', 'giri_mandrino']),
    dict(nome='distanza_meno_parallelo', genere='coppie', ingressi=['a', 'b', 'c'],
         controlli=['risultato = sqrt(a*a + b*b) - b*c/(b + c)'], intervallo=I, estese=True,
         oracolo=['distanza', 'parallelo']),
    dict(nome='cilindro_piu_avanzamento', genere='coppie', ingressi=['d', 'h', 'n'],
         controlli=['risultato = 0.785398*d*d*h + n*h*d'], intervallo=I, costanti=[0.785398],
         oracolo=['volume_cilindro', 'avanzamento']),
    dict(nome='energia_meno_velocita', genere='coppie', ingressi=['m', 'v', 'd'],
         controlli=['risultato = 0.5*m*v*v - 0.00314159*d*v'], intervallo=I, costanti=[0.00314159],
         oracolo=['energia_cinetica', 'velocita_taglio']),
]

if __name__ == '__main__':
    E.principale(sys.argv[1:])
