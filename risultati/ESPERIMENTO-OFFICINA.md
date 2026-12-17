# Esperimento «officina»: la scuola aiuta su formule da manuale? (Skynet 0.6.2, 16/12/2026)

## Domanda e limiti di partenza

Finora tutti i compiti di prova li avevo scritti io pensando ai pezzi in memoria. L'utente non aveva formule sue da dare, quindi le formule le ha create Claude, **da manuale** (lavorazioni meccaniche e fisica elementare). Non sono formule dell'utente e **non sono indipendenti da chi ha scritto il programma**: è un passo verso la prova su compiti non scritti da noi, non la prova.

Il protocollo era scritto in `strumenti/esperimento_officina.py` prima delle prove: corso e compiti fissati, nessuna modifica a `motore.py` o `skynet.py` dopo i risultati (e infatti non ce ne sono state).

## Cosa è stato fatto

- **Corso** (10 formule, la memoria temporanea ha 20 pezzi con i 10 distrattori generici dell'esperimento precedente): `area_cerchio`, `velocita_taglio`, `avanzamento`, `energia_cinetica`, `area_trapezio`, `parallelo`, `distanza`, poi `volume_cilindro`, `giri_mandrino`, `tempo_taglio`. Imparato tutto al primo tentativo (`risultati/officina_memoria_20_pezzi.json`).
- **Compiti di prova**: 10 «officina» (formule nuove che si costruiscono con i pezzi) e 3 «controllo» (si risolvono anche senza pezzi). Gli ingressi hanno tutti lo stesso intervallo (1, 10): le unità sono scalate, non reali.
- **Condizioni**: `base` (nessun pezzo), `scuola` (`usa automatico`, predefinito 0.6.2), `scuola_diretta` (ordine 0.6.1), `oracolo` (pezzi scelti a mano), due ordini casuali. Un solo esito per compito e condizione.

### Errori miei di progetto (da dichiarare)

1. Skynet accetta da 1 a 3 ingressi (limite del nucleo GENESI). 5 compiti ne avevano 4: hanno dato errore senza cercare. Sostituiti con versioni a 3 ingressi, scritte prima di provarle (`risultati/officina_esiti_1.jsonl` contiene anche quegli errori).
2. Nella sostituzione, `x1` e `x2` come nomi di ingresso sono riservati: `distanza_su_asse` ha dato errore, è stato rinominato (`xa`, `xb`, `yd`) e rilanciato (`officina_esiti_3.jsonl`). Nessun esito di ricerca aveva guidato le sostituzioni.

I 10 compiti «officina» valutati sono quindi 6 del primo giro + 4 sostitutivi.

## Risultati

| Riusciti | base | scuola | scuola_diretta | oracolo | casuale 1 | casuale 2 |
|---|---|---|---|---|---|---|
| 10 compiti «officina» | 4 | **6** | 5 | 10 | 5 | 5 |
| solo i 6 che `base` non risolve | 0 | **2** | 1 | 6 | 1 | 1 |
| 3 controllo | 3 | 3 | 3 | – | – | – |

Compito per compito (`scuola`; posto del pezzo giusto dato da Skynet su 20):

| Compito | base | scuola | posto del pezzo giusto | note |
|---|---|---|---|---|
| peso_cilindro, area_corona, tempo_foratura, tempo_foro | sì | sì | 1, 19, 1, 3 | si risolvono anche senza pezzi |
| distanza_su_asse | no | **sì** | `distanza` 1 | `distanza((xa - xb), yd)` (argomento composto) |
| energia_due_velocita | no | **sì** | `energia_cinetica` 5 | `fmax(energia_cinetica(m, distanza(v1, v2)), m)`, valida solo nell'intervallo (1, 10) |
| volume_tubo | no | no | `volume_cilindro` 8 | l'oracolo la risolve con `volume_cilindro(D, h) - volume_cilindro(d, h)` |
| energia_variazione | no | no | `energia_cinetica` 8 | oracolo: `energia_cinetica(m, v1) - energia_cinetica(m, v2)` |
| parallelo_tre | no | no | `parallelo` 13 | oracolo: `parallelo(parallelo(r1, r2), r3)` |
| peso_corona | no | no | `area_cerchio` 19 | oracolo: `(area_cerchio(D) - area_cerchio(d)) * rho` |

## Cosa dicono (e cosa no)

- Sui 6 compiti che richiedevano pezzi, la scuola ne risolve 2, il caso e la versione 0.6.1 1, nessun pezzo 0, i pezzi scelti a mano tutti e 6. Il vantaggio rispetto all'ordine casuale è di **un compito**: con questi numeri non si distingue dal caso.
- **Il risultato netto è un fallimento della scuola nella forma attuale**: con i pezzi giusti disponibili (l'oracolo li risolve tutti) Skynet ne trova 2 su 6.
- **I 4 fallimenti hanno la stessa forma**: il pezzo giusto deve comparire **due volte con argomenti diversi** (`volume_cilindro(D, h) - volume_cilindro(d, h)`, `energia_cinetica(m, v1) - energia_cinetica(m, v2)`, `area_cerchio(D) - area_cerchio(d)`) oppure dentro se stesso (`parallelo(parallelo(r1, r2), r3)`). La classifica valuta un solo uso del pezzo per volta e lo mette basso (posti 8, 8, 13, 19 su 20, con 6 posti utili). È lo stesso difetto di `differenza_ipotenuse` (`sqrt(a² + b²) - sqrt(a² + c²)`) dell'esperimento precedente, anch'esso mai risolto: ora ci sono 5 casi su 5 con la stessa forma.
- Le due riuscite sono casi con un solo uso del pezzo (con un argomento composto o nidificato nel risultato).
- Le soluzioni valgono nell'intervallo dichiarato: per esempio `fmin(((L / n) / fz), L)` (base, `tempo_foratura`) coincide con `L / (n * fz)` solo se `n * fz >= 1`, vero in (1, 10).

## Correzione: pezzo usato due volte e pezzo annidato (0.6.3)

**Cosa è stato cambiato** (richiesto dall'utente dopo il primo giro): la classifica di `usa automatico` controlla anche, come **identità esatte sui valori**, se il risultato (o il risultato tolto/combinato con un ingresso) è il valore del pezzo, la somma o la differenza di due suoi usi con argomenti diversi, oppure il pezzo con se stesso come argomento. I 4 compiti falliti del primo giro sono quindi ora **casi di sviluppo**; la serie `officina2` (6 compiti: `lavoro_cinetico`, `somma_aree_cerchi`, `volume_due_cilindri`, `diagonale_scatola`, `serie_parallelo`, `energia_per_k`) è stata scritta **prima** di correggere e non ha guidato nulla.

**Un errore mio, prima dei risultati.** La prima versione usava il punteggio di dipendenza (come per «accanto») anche per i due usi, con la soglia «quasi perfetta». Sui dati veri dava 0,889 a pezzi sbagliati: `giri_mandrino(a, b)` e `giri_mandrino(b, a)` valgono centinaia, il bersaglio poche decine, e la differenza segue quasi solo uno dei due valori, funzione monotona dell'altro (uno è la costante² diviso l'altro). «È una funzione di» non basta per un'affermazione esatta, quindi il controllo è ora sull'**uguaglianza dei valori** (tolleranza relativa 1e-9). Un secondo problema: con valori ripetuti fra i controesempi il massimo del punteggio di rango scende (0,844 invece di 0,889), e `serie_parallelo` non scattava per questo; per questo esiste anche il controllo di identità semplice.

### Risultati (memoria da 20 pezzi, un esito per compito e condizione)

| Riusciti | base | scuola (0.6.3) | senza ipotesi nuove (0.6.2) | ordine 0.6.1 | pezzi a mano | casuale 1 / 2 / 3 |
|---|---|---|---|---|---|---|
| officina, 10 compiti (casi di sviluppo) | 4 | **8** | 6 | 5 | 10 | 6 / 4 / 4 |
| officina2, 6 compiti (nuovi) | 2 | **5** | 3 | 4 | 6 | 5 / 2 / 2 |
| i 10 che richiedono pezzi (base non li risolve) | 0 | **7** | 3 | 3 | 10 | 5 / 0 / 0 |
| di cui officina2 (4) | 0 | **3** | 1 | 2 | 4 | 3 / 0 / 0 |
| controllo (3) | 3 | 3 | – | 3 | – | – |

- Sui compiti che richiedono pezzi la scuola ne risolve 7 su 10, contro 3 su 10 senza le ipotesi nuove (e con l'ordine della 0.6.1). Gli ordini casuali ne risolvono 5, 0 e 0: il primo era fortuna, gli altri due non fanno meglio di nessun pezzo.
- **I 3 compiti non risolti** (`volume_tubo`, `peso_corona`, `lavoro_cinetico`) hanno il pezzo giusto fra i primi 3 (posti 2, 1, 2) ma **il tempo non basta**: la fase da 3 pezzi dispone del 30% di 10 s, la soluzione ne richiede circa 3-5 (la CPU riportata per i compiti riusciti include 2 s di ricerca di alternative). Con le stesse impostazioni e **25 secondi** si risolvono tutti e tre, nella fase da 3 pezzi (prova fatta dopo aver visto il fallimento, una volta). Con i 3 pezzi dati a mano si risolvono anche a 10 s: il problema non è la classifica.
- Posto del pezzo giusto, prima → dopo (memoria da 20 pezzi): `volume_tubo` 8 → 2, `energia_variazione` 8 → 2, `parallelo_tre` 13 → 1, `peso_corona` 19 → 1, `lavoro_cinetico` 8 → 2, `somma_aree_cerchi` 14 → 4, `volume_due_cilindri` 3 → 2, `diagonale_scatola` 8 → 1, `serie_parallelo` 11 → 1 (i primi cinque dalle fasi registrate negli esiti, gli altri dalla classifica ricalcolata sugli stessi dati).
- Regressione sulla matematica (memorie da 11 e 21 pezzi, tutte le serie precedenti, `scuola_esiti_11_ripetuti_*`): nessuna serie peggiora. Con 21 pezzi `riserva3` passa da 4/5 a 5/5 (`differenza_ipotenuse`, mai risolto prima, ora sì, per il pezzo usato due volte); `riserva4` 4/5 (`norma_con_scarto` resta non risolto); le altre serie invariate (8/8, 7/7, 5/5, controllo 4/4). Con 11 pezzi: 8/8, 7/7, 5/5, 4/5, 5/5, 4/4.
- **Costo:** la classifica ora richiede circa 1 s (0,3-1,6 s a seconda del compito) e si calcola anche quando la ricerca semplice avrebbe trovato subito: per esempio `tempo_foro` 2,5 s con base e 4,2 s con la scuola, `peso_cilindro` 2,2 e 3,2.

### Cosa non è provato

- Sono ancora formule scelte da me e un solo esito per compito e condizione.
- Le identità valgono con dati esatti: con esempi rumorosi (misure) non scattano, e la classifica resta quella di prima.
- Due usi solo per pezzi fino a 100 assegnazioni di argomenti (non per quelli a 3 argomenti con molte foglie) e solo somma e differenza (non prodotto o rapporto di due usi).
- Pezzi correlati si scambiano il primo posto (per `volume_tubo` `area_cerchio` e `volume_cilindro` hanno la stessa identità): l'ordine fra pari merito non è significativo.
- Il rumore delle identità: per costruzione nessun falso positivo se i valori non sono identici (c'è un test su 12 casi casuali), ma un pezzo non utile può avere un'identità vera per caso, per esempio con due ingressi uguali; non l'ho visto nelle prove.

## Classifica pigra e fase del pezzo esatto (0.6.4)

**Cosa è stato fatto.** (1) La classifica dei pezzi si calcola solo dopo il fallimento della ricerca semplice, e il suo tempo non si toglie dal tempo di ricerca. (2) Provata una fase in più: quando la classifica trova un'identità esatta si prova prima quel pezzo da solo (fino al 55% del tempo; poi 3 pezzi fino al 75%).

**Risultati** (memoria da 20 pezzi; matematica con 21 pezzi; un esito per compito):

| Versione | officina + officina2 (16 compiti, senza i 3 controlli) | matematica 21 pezzi (30 compiti, senza i 4 controlli) |
|---|---|---|
| 0.6.3 | 13 | 29 (`norma_con_scarto` non risolto) |
| 0.6.4 con fase del pezzo esatto | 13 (stessi falliti) | 28 (perde `differenza_ipotenuse`) |
| **0.6.4 solo classifica pigra** | **13 (stessi falliti)** | **29** |

- La fase del pezzo esatto non risolve nessuno dei 3 compiti di officina falliti (`volume_tubo`, `peso_corona`, `lavoro_cinetico`): fra più pezzi con la stessa identità (`area_cerchio` e `volume_cilindro` per `volume_tubo`) ne prova uno solo, ed è quello sbagliato, e spende 1,5 s. Perde invece `differenza_ipotenuse` a 21 pezzi, che la fase da 3 pezzi risolveva (un solo esito, ma con 3 processi in parallelo il tempo varia: non escludo un po' di rumore). Resta nel codice (`motore.FASE_PEZZO_ESATTO = False`) per chi vuole rifare la prova.
- I tre compiti falliti restano un problema di tempo nella fase da 3 pezzi (con 25 s si risolvono), non di ordine.
- **Costo:** sui compiti che la ricerca semplice risolve la CPU mediana scende da 3,2 a 2,4 s (officina, 6 compiti) e da 2,9 a 2,3 s (matematica, 6 compiti). Sui compiti che richiedono pezzi non cambia: la classifica si calcola comunque, ma dopo la ricerca semplice.
- Il tempo totale può superare `tempo` di circa 1 s (il tempo della classifica non si toglie dalla ricerca): scelto perché la fase da 3 pezzi è quella che ha meno tempo.

**Limiti.** Stessi di prima (compiti scritti da me, un esito per condizione, 3 processi in parallelo). Nel calcolo dei tempi la classifica pigra si confronta con la 0.6.3 su serie eseguite in momenti diversi.

## Ridistribuzione delle quote di tempo (dopo la 0.6.4, predefiniti invariati): protocollo scritto PRIMA delle prove (16/12/2026)

**Domanda.** Dando più tempo alla fase da 3 pezzi si risolvono `volume_tubo`, `peso_corona`, `lavoro_cinetico` senza perdere altri compiti?

**Cosa cambia nel codice.** Solo due costanti in `motore.py` (`QUOTA_SENZA_PEZZI` = .4, `QUOTA_TRE_PEZZI` = .7: sono quote **cumulative** del tempo, 40% senza pezzi, 30% per i 3 pezzi, 30% per fino a 6), lette da `piano_scuola` e da `correggi_scuola`; valori predefiniti invariati. L'harness `strumenti/esperimento_scuola.py` ha le condizioni `scuola_quote_A_B` (A e B in percentuale) per cambiarle senza toccare i valori predefiniti.

**Dati già noti prima di scegliere** (esiti 0.6.4 `officina_esiti_7_064_pigra.jsonl`, `scuola_esiti_13_064_pigra_memoria21.jsonl`): i compiti risolti dalla fase senza pezzi la chiudono in al massimo 2,7 s (`area_corona`); la fase da 3 pezzi risolve in 0-1,7 s, tranne `differenza_ipotenuse` (3,0 s, cioè al limite della sua fase di 3 s); due compiti di matematica (`norma3_doppia`, `media_scarto`) si risolvono solo nella fase da 6 pezzi, in 0,4 e 0,8 s. Quindi: la fase senza pezzi non si può tagliare molto sotto 3 s e l'ultima fase non scendere molto sotto 1-1,5 s.

**Condizioni** (a 10 s: senza pezzi / 3 pezzi / 6 pezzi): `40_70` = predefinita (4 / 3 / 3 s), `30_75` (3 / 4,5 / 2,5), `30_85` (3 / 5,5 / 1,5), `40_85` (4 / 4,5 / 1,5), `30_90` (3 / 6 / 1). Scelte guardando i tempi qui sopra e il fatto che i 3 compiti falliti vogliono 3-5 s nella fase da 3 pezzi; **i tre compiti falliti sono quindi casi di sviluppo**.

**Serie**: officina + officina2 + 3 controlli (`officina_memoria_20_pezzi.json`) e matematica (`scuola_memoria_21_pezzi.json`, 34 compiti con 4 controlli), `--lavori 3`, un esito per compito e condizione, stessa macchina e stesso momento per tutte le condizioni.

**Criterio** (fissato prima): una condizione è accettabile se risolve almeno uno dei 3 compiti falliti e **non perde nessun compito** rispetto a `40_70` nella stessa serie (officina 13/16, matematica 29/30 come riferimento da 0.6.4). Un compito perso in una sola prova al limite del tempo si ripete 3 volte prima di giudicare (il tempo di CPU con 3 processi in parallelo varia). La CPU sui controlli non deve salire.

### Risultati (16/12/2026; un esito per compito e condizione, 3 processi in parallelo)

Tutte le condizioni nella stessa serie e nello stesso momento (`officina_esiti_8_065_quote.jsonl`, `scuola_esiti_14_065_quote_memoria21.jsonl`). La base `40_70` riproduce gli esiti della 0.6.4 (13/16 e 29/30).

| Quote (senza pezzi / 3 pezzi / 6 pezzi, a 10 s) | officina + officina2 (16) | di cui i 3 falliti | matematica 21 pezzi (30) | controlli (3 + 4) |
|---|---|---|---|---|
| `40_70` predefinita (4 / 3 / 3 s) | 13 | 0 | 29 | 7/7 |
| `30_75` (3 / 4,5 / 2,5) | 15 | `volume_tubo`, `peso_corona` | 29 | 7/7 |
| `30_85` (3 / 5,5 / 1,5) | 15 | `volume_tubo`, `peso_corona` | 29 | 7/7 |
| `40_85` (4 / 4,5 / 1,5) | 15 | `volume_tubo`, `peso_corona` | 29 | 7/7 |
| `30_90` (3 / 6 / 1) | **16** | tutti e 3 | 29 | 7/7 |

- Nessuna condizione perde un compito in nessuna serie; `norma_con_scarto` resta non risolto ovunque.
- Tempo che la fase da 3 pezzi usa per risolvere (CPU della fase, dai diari): `peso_corona` 3,8-4,2 s, `volume_tubo` 4,3-4,8 s, `lavoro_cinetico` **5,66-5,75 s**. Con 5,5 s (`30_85`) `lavoro_cinetico` non si risolve (0 su 4 prove), con 6 s (`30_90`) sì (4 su 4).
- Ripetizioni (3 prove per `30_85` e `30_90`, `officina_esiti_9_065_ripetuti.jsonl`, `scuola_esiti_15_065_ripetuti_memoria21.jsonl`): esiti uguali alla prima prova su tutti i compiti ripetuti (`volume_tubo`, `peso_corona`, `lavoro_cinetico`, `area_corona`, `energia_variazione`, `norma3_doppia`, `media_scarto`, `differenza_ipotenuse`).
- I margini nelle ripetizioni (tempo che serve / tempo che la fase offre in `30_90`): `lavoro_cinetico` 5,7 su 6 s (**circa 4%**, il più stretto), `area_corona` (fase senza pezzi) 2,4 su 3 s, `media_scarto` (fase da 6 pezzi) 0,7 su 1 s, `norma3_doppia` 0,4 su 1 s, `differenza_ipotenuse` 2,9-3,4 su 6 s. Con la quota predefinita `differenza_ipotenuse` aveva 3 s e ne usava 2,8 (prima prova) e fino a 3,6 s nelle ripetizioni di `30_85`: la quota di 3 s era al limite anche per lei, quindi allargare la fase da 3 pezzi la rende più sicura.
- Costo: i compiti risolti dalla fase da 6 pezzi (`norma3_doppia`, `media_scarto`) hanno la CPU totale più alta di circa 0,5-2 s (la fase da 3 pezzi dura di più prima di arrivare alla fase da 6); tutti gli altri compiti riusciti non cambiano o scendono (officina: CPU totale 62,7 s con `40_70`, 56,7 s con `30_90`, perché i tre falliti ora finiscono prima). Nessun compito che la fase senza pezzi risolve in 3 s o meno cambia.

**Cosa NON è provato.**
- Nessuna prova su formule vere dell'utente: i tre compiti sono quelli che ho guardato per scegliere le quote (casi di sviluppo) e li ho scritti io. Il risultato dice che la ridistribuzione toglie i fallimenti per tempo visti in queste due serie, non che aiuti in generale.
- Il margine di `lavoro_cinetico` in `30_90` è stretto (circa 4%): su un'altra macchina, o con altri processi in parallelo, può non bastare. Allo stesso modo la fase da 6 pezzi con 1 s è al margine di circa 30% per `media_scarto`. Compiti che la fase da 6 pezzi risolve in più di 1 s si perdono con `30_90` (e con più di 1,5 s con `30_85`): in queste serie non ce ne sono, ma ci sono solo 2 compiti che la usano.
- La fase senza pezzi a 3 s: un compito che la risolve in 3-4 s (nessuno nelle serie, il più lungo è `area_corona` con 2,7 s) passerebbe alla fase da 3 pezzi, dove probabilmente si risolve lo stesso, ma non l'ho provato.
- Le quote sono frazioni di `tempo`: con un tempo diverso da 10 s (per esempio `tempo 5`) le soglie in secondi si dimezzano e il margine di `lavoro_cinetico` non c'è più. Provato solo con `tempo 10`.
- Un solo valore di memoria per serie (20 e 21 pezzi); la serie matematica ha solo 2 compiti che usano la fase da 6 pezzi.
- **Spiegata il 16/12/2026** (`distanza_da_dieci`, CPU 2,0 s o circa 9,6 s a parità di condizione): non dipende dal richiamo dalla memoria né dalle quote. Dopo aver trovato la formula (qui `fabs((a - b))`, già giusta) Skynet cerca formule alternative con `tempo domanda` (2 s per ricerca) e le confuta con i controlli, fino a `MAX_AUTO` volte; il tempo di queste ricerche entra nella CPU riportata. Misurato su 10 esecuzioni identiche: la prima ricerca trova subito (0,05 s) un'alternativa falsa, e nelle ricerche successive trova un'altra alternativa falsa a circa 1,8-1,95 s dei 2,0 s di budget in 3 esecuzioni su 10 (4 alternative di fila, poi l'ultima ricerca esaurisce i 2 s), nelle altre 7 non fa in tempo: CPU circa 2,05 s con 1 alternativa, fino a circa 9,9 s con 5 (visto in una serie precedente di 8 esecuzioni). La formula finale è la stessa in tutti i casi. È un effetto di bordo del budget di tempo (nessun errore nel richiamo), ma vuol dire che la CPU dei compiti riusciti ha un rumore a gradini di circa 2 s: i confronti di CPU fatti finora (per esempio 3,2 → 2,4 s della 0.6.4) vanno letti con questo limite, non l'ho rimisurato.
- **Correzione dell'harness (16/12/2026, su richiesta dell'utente):** da ora gli esiti di `esperimento_scuola.py` / `esperimento_officina.py` riportano in `cpu` la CPU **senza** le ricerche di alternative (si misura `skynet.cerca_diversa` dall'esterno, senza toccare `skynet.py`), e in `cpu_con_verifica` il valore di Skynet. Provato su 10 esecuzioni di `distanza_da_dieci` (`cpu_con_verifica` da 2,06 a 9,84 s, `cpu` sempre 0,0) e `prodotto3` (2,84-3,14 s con verifica, 0,0 senza): sui compiti facili la CPU di ricerca è trascurabile e il resto era verifica. **Gli esiti precedenti (file `*_esiti_*.jsonl` fino al 15) hanno la CPU con le verifiche e non sono confrontabili con i nuovi**, comprese le CPU totali delle tabelle qui sopra: gli esiti riusciti/falliti non cambiano, i tempi sì. Il calo 3,2 → 2,4 s della 0.6.4 va ricontrollato con la nuova misura: vedi sotto.

### Serie rifatte con la CPU senza verifiche (16/12/2026)

`officina_esiti_10_cpu_senza_verifica.jsonl` (officina + officina2 + 3 controlli, memoria da 20 pezzi) e `scuola_esiti_16_cpu_senza_verifica_memoria21.jsonl` (matematica, 34 compiti, memoria da 21 pezzi), `--lavori 3`, un esito per compito e condizione. Condizioni: `base` (nessun pezzo), `scuola_quote_40_70` (0.6.4, classifica pigra), `scuola_classifica_subito` (nuova, solo per questo confronto: la classifica si calcola **prima** della ricerca semplice e il suo tempo si somma alla CPU; **non è la 0.6.3**, che toglieva il tempo della classifica dal tempo di ricerca e non è più eseguibile qui).

«Compiti facili» = quelli che `40_70` risolve nella sola fase senza pezzi (officina 9, tra cui i 3 controlli; matematica 10, tra cui i 4 controlli). Mediana della CPU per compito:

| Serie | `base` | `40_70` (pigra) | classifica subito | differenza (subito − pigra, mediana; min-max) |
|---|---|---|---|---|
| officina, `cpu` senza verifiche | 0,14 s | 0,14 s | 0,72 s | 0,44 s (0,00-1,72) |
| officina, `cpu_con_verifica` | 2,17 s | 2,16 s | 2,94 s | – |
| matematica 21 pezzi, `cpu` senza verifiche | 0,09 s | 0,09 s | 0,74 s | 0,48 s (0,00-0,97) |
| matematica 21 pezzi, `cpu_con_verifica` | 2,28 s | 2,26 s | 2,81 s | – |

- Sui compiti facili la classifica pigra costa come non avere pezzi (`base` = pigra), mentre calcolarla subito costa circa 0,5 s in più (mediana; con il valore con verifiche 0,8 s in officina e 0,55 s in matematica). **Il vantaggio della classifica pigra c'è, ed è dello stesso ordine di quanto scritto per la 0.6.4 (da 0,6 a 0,8 s); le CPU assolute di allora (3,2 → 2,4 s, 2,9 → 2,3 s) erano dominate dalle verifiche, circa 2 s.** Non è il confronto con la 0.6.3: è con una versione che calcola la classifica subito e basta.
- Esiti riusciti: `base` 6/16 in officina (3 controlli 3/3) e 6/30 in matematica (4/4); `40_70` 13/16 e 29/30 come prima. Riusciti non uguali per `scuola_classifica_subito` (13/16 e 28/30, perde `differenza_ipotenuse`): **errore mio**, in quella condizione l'harness lasciava accesa la fase del pezzo esatto (già provata e spenta nella 0.6.4, vedi sopra, e già nota per far perdere proprio quel compito). Sistemato nell'harness per le prove future; per la CPU dei compiti facili non cambia nulla (si risolvono nella prima fase) e i riusciti di quella condizione non vanno letti.
- Un solo esito per compito e condizione, 9-10 compiti facili per serie, compiti scritti da noi.

**Decisione** (l'utente, 16/12/2026: si lasciano 40/70): i valori predefiniti in `motore.py` restano `QUOTA_SENZA_PEZZI = .4` e `QUOTA_TRE_PEZZI = .7`. Le scelte possibili sono lasciare così, `30_85` (15/16, margini più larghi, non risolve `lavoro_cinetico`) o `30_90` (16/16, margine stretto su `lavoro_cinetico`). Per provarle: `py strumenti\esperimento_officina.py prova risultati\officina_memoria_20_pezzi.json NUOVI.jsonl --lavori 3 --condizioni scuola_quote_30_90`.

## Ricerca su 4 processori (prova a parte, 16/12/2026): protocollo scritto PRIMA delle serie

**Domanda.** Se la ricerca di `usa automatico` prova insieme, su 4 processi, le strade che oggi prova una dopo l'altra, si risolvono più compiti o prima, a parità di tempo reale?

**Cosa è stato fatto.** Un file nuovo `parallelo.py` (Skynet non lo usa) e una condizione dell'harness `scuola_parallela4`; `skynet.py` e `motore.py` non cambiano. Quattro processi: senza pezzi, i 3 pezzi più promettenti, i 6 più promettenti, i 2 più promettenti. Ognuno ha quasi tutto il tempo (10 s di tempo reale per l'insieme, non per ciascuno). La classifica si calcola dopo 0,5 s se la ricerca senza pezzi non ha ancora risolto. Vince la prima formula che passa i controlli e gli altri processi si fermano. Nessuna libreria nuova (solo `multiprocessing` della libreria standard, tubi locali del sistema: nessuna rete). Il confronto è fra tempi reali (orologio) di `correggi_scuola`, campo `tempo_ricerca` degli esiti.

**Prova di funzionamento prima delle serie** (7 esecuzioni sull'officina, solo per vedere che il codice gira): `volume_tubo` e `lavoro_cinetico` si risolvono, e a vincere è il processo da 2 pezzi, non quello da 3. Questa scelta (i 2 più promettenti) la avevo fatta prima di provare, e i due compiti sono i casi di sviluppo.

**Serie e criterio (fissati qui, prima di lanciarle):** officina + officina2 + 3 controlli (memoria da 20 pezzi) e matematica (34 compiti, memoria da 21), `--lavori 1` per non far gareggiare fra loro i compiti, condizioni `scuola_quote_40_70` (in sequenza, predefinita) e `scuola_parallela4`, un esito per compito e condizione, poi 2 ripetizioni della parallela. Accettabile se: (1) i riusciti non scendono rispetto alla sequenza (13/16 in officina, 29/30 in matematica); (2) il tempo reale di ricerca sui compiti riusciti non peggiora in mediana. Da riferire in ogni caso: quanti compiti in più, formule diverse da quelle della sequenza, quanti processori in più si usano (4 processi per ogni ricerca).

### Risultati (16/12/2026; 4 processi per ricerca, `--lavori 1`)

Esiti: `officina_esiti_11_parallela4.jsonl` e `scuola_esiti_17_parallela4_memoria21.jsonl` (sequenza e parallela a confronto), poi `officina_esiti_12_parallela4_ripetuti.jsonl` e `scuola_esiti_18_parallela4_ripetuti_memoria21.jsonl` (altre 2 prove della sola parallela). `tempo_ricerca` = tempo reale di `correggi_scuola` (sequenza: comprende la classifica; parallela: comprende l'attesa e la classifica).

| | sequenza 40/70 | parallela, 3 prove |
|---|---|---|
| officina + officina2 (16 compiti) | 13 | **16, 16, 16** (risolve `volume_tubo`, `peso_corona`, `lavoro_cinetico`) |
| controlli officina (3) | 3 | 3, 3, 3 |
| matematica 21 pezzi (30 compiti) | 29 | 29, 29, 29 (`norma_con_scarto` mai risolto) |
| controlli matematica (4) | 4 | 4, 4, 4 |
| tempo reale di ricerca, mediana sui compiti riusciti, officina | 1,42 s | 1,24 s (1,46 s sui 19 compiti in tutte e 3 le prove) |
| idem, matematica | 4,70 s | 1,22 s |
| tempo reale di ricerca, totale sui compiti riusciti in entrambe, officina (16) / matematica (33) | 39,8 s / 124,8 s | 17,4 s / 42,1 s |

- **Criterio rispettato**: i riusciti non scendono in nessuna serie e il tempo reale mediano non peggiora (in matematica scende da 4,7 a 1,2 s). I compiti che la sequenza risolve dopo la fase senza pezzi (4 s) passano da circa 4-5 s a circa 1-2 s, perché la ricerca con i pezzi parte subito invece di aspettare i 4 s.
- **I 3 compiti di officina prima falliti** si risolvono tutti, in 6,1, 6,1 e 7,9 s di tempo reale, tutti e tre con la ricerca da **2 pezzi** (4,3, 4,3 e 6,7 s di lavoro sua), non con quella da 3 pezzi: ha meno strade da provare. Sui 52 compiti riusciti della prima prova (officina + matematica) ha vinto la ricerca da 2 pezzi 25 volte, quella senza pezzi 14, da 6 pezzi 6, da 3 pezzi 5, la memoria 2.
- **Stabilità**: nelle 3 prove, 0 compiti su 19 (officina) e 0 su 34 (matematica) hanno cambiato formula, e nessuno ha cambiato esito. Non me lo aspettavo, perché la formula vincente dipende da chi arriva per primo: nelle serie provate la gara è sempre stata vinta dalla stessa strada.
- **Formule diverse dalla sequenza** (prima prova): 2 compiti in officina e 1 in matematica fra quelli che anche la sequenza risolve, tutte e tre superano i controlli. Esempio: `somma_aree_cerchi` diventa `volume_cilindro(distanza(d1, d2), 1.0)` invece di `(((d1 * d1) + (d2 * d2)) * 0.785398)`: vale lo stesso ma si legge peggio. Chi arriva per primo non è chi trova la formula più leggibile.
- **Verifica di rete** (una sola misura, durante una ricerca di `volume_tubo` con 4 processi di lavoro): 0 connessioni TCP e 0 punti UDP per il processo principale e i 4 di lavoro; `parallelo.py` non importa moduli di rete (usa `multiprocessing`, tubi locali).
- Test: 56 superati; `skynet.py` e `motore.py` non toccati in questa prova, file GENESI e `memoria_skynet.json` invariati.

**Cosa NON è provato / costi.**
- **Si usano 4 processori per ogni ricerca**, e altri 4 processi restano accesi in attesa. La CPU totale consumata non l'ho misurata: nel caso peggiore è fino a 4 volte il tempo reale della ricerca, quindi su un PC con meno di 5 processori logici il vantaggio potrebbe sparire. Il PC dell'utente ne ha 12; provato solo qui.
- Il primo uso dopo l'avvio costa 1-2 s in più (si avviano i processi); nelle serie il costo c'è solo sul primo compito. In un uso reale (finestra aperta e un compito ogni tanto) i processi vanno tenuti vivi e chiusi all'uscita: non l'ho costruito per la finestra di Skynet.
- Quando una ricerca si ferma perché ha vinto un'altra strada, i processi fermati si sostituiscono subito con nuovi processi; non ho misurato quanta memoria usano in tutto.
- Gli stessi limiti di prima: compiti scritti da noi, i tre di officina sono casi di sviluppo (e la strada «2 pezzi» è stata scelta guardando la prova di funzionamento su di loro), un solo esito per compito e condizione nella prima serie, poi 2 ripetizioni uguali. Nessuna prova su formule vere dell'utente.
- Nella ricerca in parallelo `cpu` del risultato è il tempo reale, non la CPU di un processo.

**Decisione** (l'utente, 16/12/2026; integrata il 17/12/2026): integrata in Skynet 0.7.0 (comando `processi`, predefinito 4 con almeno 5 processori logici, altrimenti in sequenza; ritorno automatico alla sequenza se i processi non partono; chiusura all'uscita). Provata integrata il 17/12/2026 (`officina_esiti_13_integrata.jsonl`, `scuola_esiti_19_integrata_memoria21.jsonl`, condizione `scuola_predefinita`, un esito per compito, `--lavori 1`): officina 16/16 (controlli 3/3), matematica 29/30 (controlli 4/4, `norma_con_scarto` non risolto), tempo reale di ricerca mediano 1,47 s e 1,23 s, totale sui compiti riusciti 37,9 s e 41,6 s: come nella prova a parte. Nell'harness, dalla 0.7 le condizioni `scuola*` usano la ricerca in sequenza (`processi 1`) tranne `scuola_parallelaN` e `scuola_predefinita`, così le serie vecchie restano confrontabili.

## Studenti «girovaghi» (prova a parte, 17/12/2026): protocollo scritto PRIMA delle serie

**Idea dell'utente.** Più «studenti» che lavorano per conto loro, diretti da Skynet, che non restano fermi su un solo insieme di pezzi.

**Dato che l'ha motivata.** `norma_con_scarto` (l'unico compito mai risolto) non si risolve nemmeno con 60 s e 4 processi (tutti e 4 vanno a tempo): non è mancanza di potenza ma di scelta dei pezzi. I pezzi che servono (`ipotenusa`, `scostamento`) sono al 10° e all'8° posto su 21, e i processi ne provano al massimo 6. Con i due pezzi dati a mano il compito si risolve in 0,5 s (CPU senza verifica).

**Cosa è stato fatto** (solo `parallelo.py`, spento di default, e una condizione dell'harness): `GIROVAGHI = N` aggiunge N processi oltre ai 4 di prima. Un girovago non ha un insieme di pezzi fisso: prova una dopo l'altra coppie di pezzi dei primi 10 della classifica (ordine: somma dei posti, escluse le coppie già provate dagli altri), ognuna per 1 s; il processo principale gli dà la coppia successiva quando ha finito. Condizione `scuola_girovaghi4` (4 processi di prima + 4 girovaghi = 8 processi). Le coppie dei primi 10 sono 45; la coppia che serve a `norma_con_scarto` (8° e 10°) è la 44ª su 45 in quell'ordine; con 4 girovaghi a 1 s si provano circa 14 coppie in 10 s (visto in una prova rapida).

**Criterio** (fissato prima): utile se risolve più compiti di `scuola_parallela4` (16/16 officina, 29/30 matematica) senza perderne e senza peggiorare in mediana il tempo reale; atteso: nessun vantaggio su `norma_con_scarto`, perché la coppia è la 44ª. Stesse serie, `--lavori 1`, un esito per compito, condizioni `scuola_parallela4` e `scuola_girovaghi4`.

### Risultati (17/12/2026; `officina_esiti_14_girovaghi.jsonl`, `scuola_esiti_20_girovaghi_memoria21.jsonl`, `--lavori 1`, un esito per compito e condizione)

| | `scuola_parallela4` (4 processi) | `scuola_girovaghi4` (4 + 4 girovaghi = 8 processi) |
|---|---|---|
| officina + officina2 + controlli (19) | 19/19 | 19/19 |
| matematica 21 pezzi + controlli (34) | 33/34 (`norma_con_scarto` no) | 33/34 (`norma_con_scarto` no) |
| tempo reale di ricerca, mediana sui riusciti (officina / matematica) | 1,45 s / 1,21 s | 1,49 s / 1,24 s |
| tempo reale di ricerca, totale sui riusciti (officina / matematica) | 36,6 s / 41,4 s | 40,1 s / 44,9 s |

- **Nessun vantaggio**: stessi compiti risolti, `norma_con_scarto` non risolto, tempi uguali o poco peggiori (totale +3,5 s in entrambe le serie). Come atteso dal criterio scritto prima.
- Nei compiti dove i girovaghi lavorano (quelli che non risolve la ricerca semplice) hanno provato 4-14 coppie in 10 s (soprattutto 4: i compiti si risolvono prima); la coppia di `norma_con_scarto` è la 44ª su 45 e non viene raggiunta.
- **Conclusione**: la ricerca di coppie «in ordine di posto» non serve, perché il problema di `norma_con_scarto` non è la copertura ma la classifica (il risultato è la **somma di due pezzi diversi**, `ipotenusa(a, b) + scostamento(a, c)`, un'identità che la classifica non cerca: è come l'identità «pezzo usato due volte» della 0.6.3, ma con due pezzi diversi). Non provato: aggiungere quell'identità alla classifica. `GIROVAGHI` resta in `parallelo.py` spento (0) e non è usato da Skynet; non è stato rimosso per poter rifare la prova.
- Test dopo la modifica: 62 superati; file GENESI e `memoria_skynet.json` invariati; nessun codice di rete scritto da noi.

## Classifica: somma o differenza di due pezzi diversi (17/12/2026): protocollo scritto PRIMA di scrivere il codice e di provare

**STATO: ESEGUITO il 17/12/2026 (Skynet 0.7.1).** Il protocollo qui sotto è rimasto com'era, con un'aggiunta decisa prima di lanciare le serie (un test esistente falliva, nessun risultato visto): le assegnazioni di un pezzo che valgono esattamente un ingresso (per esempio `somma3(a, 0, 0) = a`) non contano come pezzo della coppia, perché `y = pezzo ± ingresso` è già l'ipotesi «accanto». Inoltre le coppie valgono solo con `accanto` acceso, come i due usi. Prima delle serie il codice è stato provato solo su `norma_con_scarto` (caso di sviluppo). Risultati nella sezione seguente.

**Domanda.** Se la classifica riconosce, come identità esatta sui valori, che il risultato è la somma o la differenza di due pezzi **diversi** (`ipotenusa(a, b) + scostamento(a, c)`), come già fa per lo stesso pezzo usato due volte (0.6.3), si risolvono i compiti di questa forma, e `norma_con_scarto` in particolare, senza perderne altri?

**Cosa verrà fatto.** In `motore.classifica_pezzi` (parametro nuovo `coppie`, acceso di default): per ogni coppia di pezzi, se il risultato `y` è uguale (tolleranza relativa 1e-9, su tutti i punti) a `v_P + v_Q`, `v_P - v_Q` o `v_Q - v_P`, con `v_P` e `v_Q` valori dei due pezzi per una qualche assegnazione di ingressi o costanti ai loro argomenti, entrambi i pezzi ottengono il punteggio massimo (come le altre identità esatte) e `con` dice `due pezzi: v_P + v_Q`. Solo sul risultato `y` (non sui bersagli «accanto a un ingresso»), solo per pezzi con al più 100 assegnazioni (come i due usi), solo somma e differenza (non prodotto o rapporto di due pezzi).

**Compiti nuovi, scritti qui prima di provare qualunque cosa** (serie `coppie`; ognuno è la somma o la differenza di due pezzi diversi della memoria; con i pezzi dati a mano, `oracolo`, si risolvono quasi certamente, ma non l'ho provato):
- officina (memoria da 20 pezzi, intervallo 1-10): `area_piu_cerchio` = `(a + b)*h/2 + 0.785398*h*h` (`area_trapezio` + `area_cerchio`); `tempo_totale_foro` = `L/vf + 318.31*vc/vf` (`tempo_taglio` + `giri_mandrino`); `distanza_meno_parallelo` = `sqrt(a*a + b*b) - b*c/(b + c)` (`distanza` − `parallelo`); `cilindro_piu_avanzamento` = `0.785398*d*d*h + n*h*d` (`volume_cilindro` + `avanzamento`); `energia_meno_velocita` = `0.5*m*v*v - 0.00314159*d*v` (`energia_cinetica` − `velocita_taglio`).
- matematica (memoria da 21 pezzi, intervallo 0-10): `ipotenusa_piu_media` = `sqrt(a*a + b*b) + (a + c)/2` (`ipotenusa` + `media`); `delta_meno_scarto` = `b*b - 4*a*c - abs(a - c)` (`delta` − `scostamento`, intervallo -10 10); `ipotenusa_meno_scarto` = `sqrt(a*a + b*b) - abs(b - c)`; `ipotenusa_piu_quadrati` = `sqrt(a*a + b*b) + a*a + c*c` (`ipotenusa` + `somma_quadrati`); `media_piu_scarto` = `(a + b)/2 + abs(b - c)` (`media` + `scostamento`). Più il caso già noto `norma_con_scarto`, che è di sviluppo.
Alcuni potrebbero risolversi anche senza pezzi (allora contano come controllo: si vede dalla condizione `base`, che non è una scelta mia). I compiti sono scritti da Claude, non dell'utente.

**Condizioni** (4 processi, come la 0.7.0; `--lavori 1`; un esito per compito e condizione): `base` (nessun pezzo), `scuola_parallela4` (classifica nuova), `scuola_parallela4_senza_coppie` (classifica di prima, per confronto), `oracolo` (pezzi a mano) sui compiti nuovi. Le serie vecchie (officina 19 compiti, matematica 34) si rilanciano con `scuola_parallela4` e `scuola_parallela4_senza_coppie` per controllare le regressioni.

**Criterio** (fissato prima):
1. Sui compiti nuovi che `base` non risolve: la classifica nuova ne risolve **più** di quella senza coppie.
2. Sulle serie vecchie: nessun compito risolto prima viene perso.
3. Il tempo reale mediano di ricerca delle serie vecchie non peggiora di più di 0,15 s.
4. Da riferire in ogni caso: il posto dei pezzi giusti prima/dopo, quante volte l'identità compare su compiti dove i pezzi promossi non sono quelli giusti (falsi positivi), e il costo in secondi della classifica.

### Risultati (17/12/2026; `officina_esiti_15_coppie.jsonl`, `scuola_esiti_21_coppie_memoria21.jsonl`, `--lavori 1`, un esito per compito e condizione, PC dell'utente)

Compiti nuovi (tempo reale di ricerca, s; `par4` = `scuola_parallela4`, `senza` = `scuola_parallela4_senza_coppie`):

| Compito | base | oracolo | par4 | senza | posti dei pezzi giusti par4 / senza |
|---|---|---|---|---|---|
| `area_piu_cerchio` | no | OK 0,1 | no | no | 3, 16 / 3, 16 |
| `tempo_totale_foro` | no | OK 2,5 | OK 3,9 | OK 4,2 | 4, 5 / 4, 5 |
| `distanza_meno_parallelo` | no | OK 1,2 | OK 2,9 | no | 1, 2 / 8, 15 |
| `cilindro_piu_avanzamento` | no | no | OK 3,0 | OK 3,1 | 7, 6 / 7, 6 |
| `energia_meno_velocita` | no | OK 2,2 | OK 4,8 | no | 3, 1 / 2, 9 |
| `ipotenusa_piu_media` | no | OK 0,4 | OK 1,8 | OK 2,0 | 1, 2 / 4, 6 |
| `delta_meno_scarto` | no | no | no | no | 1, 5 / 1, 5 |
| `ipotenusa_meno_scarto` | no | no | no | no | 1, 2 / 6, 13 |
| `ipotenusa_piu_quadrati` | no | OK 0,3 | OK 1,7 | OK 1,8 | 1, 2 / 1, 2 |
| `media_piu_scarto` | no | OK 1,1 | OK 3,2 | no | 1, 2 / 11, 6 |
| `norma_con_scarto` (sviluppo) | no | OK 0,5 | OK 2,1 | no | 1, 2 / 10, 8 |

Criteri:
1. Compiti nuovi non risolti da `base` (tutti e 10): con le coppie 7, senza 4. **Soddisfatto.**
2. Serie vecchie (officina 19 compiti, matematica 34): nessun compito perso. Con le coppie in più `lavoro_cinetico` (9,4 s su 10, al limite) e `norma_con_scarto`. **Soddisfatto.**
3. Tempo reale mediano di ricerca delle serie vecchie risolte in entrambe le condizioni: officina 1,675 contro 1,716 s (17 compiti), matematica 1,249 contro 1,250 s (32 compiti). **Soddisfatto** (soglia +0,15 s).
4. Costo della classifica (tempo reale, mediana): officina 1,120 contro 1,073 s (massimo 2,05 s), matematica 0,805 contro 0,820 s. Identità «due pezzi» trovate fuori dai compiti nuovi: `serie_parallelo` (`parallelo - opposto_somma`), `ipotenusa_piu_c` e `ipotenusa_meno_cateto` (`ipotenusa ∓ opposto_somma`): identità vere ma banali, con `opposto_somma(x, 0)` = −ingresso; `somma_tre_quadrati` (`somma_quadrati` più `quadrato`, `prodotto2` o `differenza_quadrati`): scomposizioni vere. Nessuna identità falsa; nessun compito perso per questo.

Cosa non dicono: compiti scritti da Claude, un solo esito per condizione, nessuna statistica. Coppie riconosciute: 7 su 11; lì i pezzi giusti salgono ai primi 2 posti (ai posti 1 e 3 in `energia_meno_velocita`). Non riconosciute: `area_piu_cerchio`, `cilindro_piu_avanzamento` (risolto comunque) e `delta_meno_scarto`, dove uno dei due pezzi ha 3 argomenti (`area_trapezio`, `avanzamento`, `delta`: con ogni probabilità oltre il limite di 100 assegnazioni, non verificato); `tempo_totale_foro`, con due pezzi a 2 argomenti (`tempo_taglio` + `giri_mandrino`): causa non verificata, da capire. `delta_meno_scarto` e `ipotenusa_meno_scarto` non li risolve nemmeno l'oracolo: lì il limite è la ricerca, non la classifica. `cilindro_piu_avanzamento` è risolto da `par4` e non dall'oracolo: la ricerca con altri pezzi ha trovato un'altra strada.

## Limiti

- 10 compiti scritti da Claude, un solo esito per condizione, 6 che richiedevano davvero pezzi: nessuna statistica.
- Un solo corso e una sola memoria.
- L'intervallo comune (1, 10) rende le formule meno realistiche (le formule vere hanno ingressi con scale diverse).
- Questa prova non misura quanto Skynet servirebbe all'utente nel lavoro: lo farebbero formule sue.

## Come rifarlo

```
py strumenti\esperimento_officina.py impara MEMORIA.json ampia
py strumenti\esperimento_officina.py prova MEMORIA.json ESITI.jsonl --lavori 3 --condizioni base,scuola,scuola_diretta,oracolo,scuola_casuale1
py strumenti\esperimento_officina.py rapporto ESITI.jsonl
```
