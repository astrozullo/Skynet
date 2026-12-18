# Criteri dello studente (Skynet 0.7.7, fissati con Andrea il 18/12/2026)

Decisioni di Andrea (18/12/2026): soglie del giudizio 15% e 20% approvate; la riserva la scrive Claude (Andrea non ha formule sue); lo studente gira al comando `studia`; si conservano le ultime 5 versioni. Lo studente applica questi criteri (`studente.py`) ma non può modificarli: criteri, banco (`studente/banco.json`) e riserva (`studente/riserva.sky`) li cambia solo Andrea.

## Cosa può cambiare
Solo il file delle regolazioni (`regolazioni_skynet.json`, non c'è finché lo studente non adotta qualcosa), letto all'avvio. I `.py`, i file GENESI e `memoria_skynet.json` restano intoccabili. Un cambio per giro, dentro questi limiti:

| Manopola | Oggi | Limiti ammessi |
|---|---|---|
| `motore.QUOTA_SENZA_PEZZI` | 0,4 | 0,2 a 0,6 |
| `motore.QUOTA_TRE_PEZZI` | 0,7 | 0,3 a 0,85, e almeno quota senza pezzi + 0,1 (con pezzi preferiti Skynet aggiunge fino a 0,1) |
| `motore.MOSSE` | 9 | 7 a 11 |
| `motore.COMPLETAMENTI` | 100M | 50M a 300M |
| `motore.MARGINE_COMPOSTI`, `MARGINE_ACCANTO` | 0,02 | 0,005 a 0,05 |
| `scomposizione.PICCO` | 50 | 10 a 200 |
| `scomposizione.GRIGLIA` | 121 | 61 a 241 |
| `scomposizione.PROVE` | 6 | 4 a 12 |
| `skynet.TRATTI_ESEMPI` | 3 | 3 a 5 |
| `skynet.PROVA_SENZA_SOGLIE` | 2 s | 1 a 5 s |
| `parallelo.RICETTA` (pezzi dei processi dopo quello senza pezzi) | 3 / 6 / 2 | ognuno 0 a 6, non tutti 0 |

## Banco di prova (sviluppo)
Sempre con una copia della memoria (12 formule), `domande 0`, `tempo 60`:
- `registro\2026-12-17_1700_scomposizione_074` (8 compiti, oggi 7/8)
- `registro\2026-12-17_1800_condizioni_075` (6, oggi 6/6)
- `registro\2026-12-17_1830_condizioni_nuovi_075` (4, oggi 4/4)
- `registro\2026-12-18_0915_soglie_fra_ingressi_076` (3, oggi 3/3)
- `registro\2026-12-18_0915_soglie_esempi_076` (4, oggi 4/4 contando la franchigia)
- i test di `test_skynet.py` con le regolazioni candidate (solo se banco e riserva passano)

Nella 0.7.7 l'harness di officina e matematica NON è nel banco: richiede file di `risultati/` e condizioni a parte; da aggiungere se Andrea lo vuole.

Passo di ogni manopola: quote ±0,1; mosse ±1; completamenti ×/÷1,5; margini e picco ×/÷2; griglia ±30; prove ±2; tratti ±1; prova senza soglie ±1 s; ricetta ±1 su un numero.

## Riserva (giudizio finale)
`studente/riserva.sky`: 12 compiti scritti da Claude il 18/12/2026 prima di scrivere lo studente, mai eseguiti durante lo sviluppo (solo un controllo di sintassi senza `cerca`). Dopo 20 usi lo studente non adotta più nulla finché la riserva non viene rinnovata, perché a forza di usarla diventa anch'essa sviluppo.

## Giudizio (tutte le condizioni)
1. Nessun compito perso: ogni compito superato dalla versione attiva è superato anche dalla candidata, sul banco e sulla riserva.
2. Nessun falso successo: ogni formula accettata passa la controprova di sempre.
3. Tutti i test superati.
4. Un guadagno vero, ripetuto in 3 prove su 3: almeno un compito in più (superato in tutte e 3 le prove), oppure a parità di compiti un tempo mediano di ricerca (sui compiti superati da entrambe) più basso di almeno il 15% in ogni prova.
5. Il tempo totale (media delle 3 prove) non cresce di oltre il 20%.

Un compito conta come superato da una versione solo se è superato in tutte e 3 le prove. Le misure dell'attiva si conservano e si riusano finché codice, memoria e file del banco non cambiano: il confronto dei tempi può quindi mettere insieme misure fatte in momenti diversi.

## Adozione e ritorno indietro
- Se passa: la candidata diventa attiva (file scritto a parte e poi rinominato), la vecchia va in `.copie\studente\`; si conservano le ultime 5 (decisione di Andrea, 18/12/2026).
- Ogni giro ricontrolla prima la versione attiva contro l'ultima archiviata: se la attiva perde un compito, torna la vecchia.
- Ogni giro lascia una riga in `.studente\diario.jsonl` (cambio, esito, giudizio). Il cruscotto NON lo mostra ancora.
- Niente rete e nessuna libreria nuova, ricontrollato a ogni versione del codice.

## Ritorno indietro
A ogni giro, prima della candidata: se l'archivio non è vuoto, l'attiva si rimisura contro l'ultima archiviata sul banco; se l'attiva perde un compito (per esempio dopo un cambio del codice o della memoria), l'archiviata torna attiva ed esce dall'archivio, e l'attiva va in `.studente\scartate\`.
