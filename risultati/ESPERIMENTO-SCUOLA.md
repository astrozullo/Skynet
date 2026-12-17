# Esperimento: la scuola aiuta sui compiti nuovi? (Skynet 0.6, 0.6.1 e 0.6.2, 16/12/2026)

Sezioni: protocollo e risultati della 0.6; poi **0.6.1 (argomenti composti)** con la prova su compiti di riserva, e **0.6.2 (pezzo accanto a un ingresso, facoltativo)**, in fondo alle conclusioni.

## Domanda

L'esperimento sulla memoria (`ESPERIMENTO-MEMORIA.md`, 14/12/2026) aveva trovato che moduli fissi in memoria non aiutano sui compiti nuovi: allargano la ricerca senza aumentare i successi. Se invece Skynet **sceglie da solo, per ogni compito, quali pezzi imparati usare**, la memoria aiuta?

## Cosa è stato fatto (0.6, `usa automatico`)

Skynet cerca prima come sempre (40% del tempo). Se non trova nulla, ordina i pezzi della memoria per quanto il risultato cercato dipende dal loro valore (coefficiente xi di Chatterjee, provando tutte le assegnazioni di ingressi e costanti agli argomenti) e riprova con i 3 pezzi migliori, poi con fino a 6. Descrizione completa in `LINGUAGGIO.md`.

## Protocollo (`strumenti/esperimento_scuola.py`)

- **Scuola.** Una sessione Skynet con memoria temporanea segue un programma di 11 formule: 6 semplici (somma_quadrati, scostamento, quattro_ac, media, differenza_quadrati, somma3) e 5 costruite con i pezzi precedenti (ipotenusa, delta, radice_delta, numeratore, mezzo_numeratore). Tutte arrivano a `superata` e vengono confermate. Nella versione "ampia" ci sono 10 pezzi in più che non servono a nessun compito di prova (prodotto2, quadrato, cubo, triplo, somma_prodotto, differenza3, max3, min3, opposto_somma, doppio_prodotto), metà imparati prima e metà dopo, in tutto 21 pezzi.
- **Compiti di prova (12).** I compiti "serve" non hanno la stessa formula di nessun pezzo in memoria. Fra i "controllo", `distanza_da_dieci` (|a − b|) ha invece la stessa formula del pezzo `scostamento`: con memoria mista è risolto dal riuso diretto (origine "memoria: scostamento", confermato negli esiti) e in memoria spenta dalla ricerca; non è un compito nuovo e non entra nelle conclusioni sui compiti nuovi.
  - 8 "serve": 7 hanno una formula troppo lunga per 7 mosse senza pezzi (diagonale3d, cateto, ipotenusa_doppia, mezza_ipotenusa, ipotenusa_piu_c, radice_monica, altra_radice); delta_monico è invece risolvibile anche senza pezzi.
  - 4 "controllo": risolvibili senza pezzi (prodotto3, max_meno_c, quadrato_somma, distanza_da_dieci). Misurano se la scuola costa qualcosa quando non serve.
- **Condizioni.** base (0.5.1, nessun pezzo), spenta (memoria spenta), scuola (memoria mista + `usa automatico`), scuola_spenta, oracolo (pezzi scelti a mano da chi ha scritto il compito). Controlli sull'ordine dei pezzi, stesse fasi e stessi tempi: ordine per recenza (`scuola_recente`) e ordine casuale con 3 semi (`scuola_casuale1-3`).
- **Esito riuscito.** Stato `superata` e controprova su 2000 punti senza fallimenti. Tempo massimo 10 s di CPU per compito.
- **Una sola esecuzione per condizione.** La ricerca è deterministica nel numero di formule provate; a variare è solo il tempo.

## Risultati

### Memoria da 11 pezzi (`scuola_esiti_1_*` e `scuola_esiti_2_*`)

| Compiti "serve" (8) | base | spenta | scuola | scuola_spenta | oracolo | recente | casuale 1 / 2 / 3 |
|---|---|---|---|---|---|---|---|
| Riusciti | 1/8 | 1/8 | **8/8** | 8/8 | 8/8 | 7/8 | 4/8, 4/8, 7/8 |
| CPU totale | 72 s | 41 s | 48 s | 44 s | 20 s | 64 s | 68 s, 64 s, 58 s |

### Memoria da 21 pezzi (`scuola_esiti_3_*`)

| Compiti "serve" (8) | base | scuola | oracolo | recente | casuale 1 / 2 / 3 |
|---|---|---|---|---|---|
| Riusciti | 1/8 | **7/8** | 8/8 | 3/8 | 4/8, 2/8, 3/8 |
| CPU totale | 72 s | 58 s | 20 s | 75 s | 73 s, 69 s, 69 s |

### Compiti "controllo" (4)

Tutti riusciti, con la stessa CPU totale, sia con 11 che con 21 pezzi: base 17,1 s contro scuola 17,1 s e 17,0 s. Quando la ricerca semplice basta, la scuola non fa nulla di diverso. (Uno dei 4, `distanza_da_dieci`, è risolto dal riuso diretto di `scostamento`: vedi sopra.)

### Dove finiscono i pezzi giusti nella classifica (scuola)

| Compito | Pezzo che serve | Posto con 11 pezzi | Posto con 21 pezzi |
|---|---|---|---|
| cateto | differenza_quadrati | 1 | 1 |
| mezza_ipotenusa | ipotenusa | 1 | 1 |
| radice_monica, altra_radice | mezzo_numeratore | 1 | 1 |
| delta_monico | delta | 1 | 1 |
| diagonale3d | ipotenusa | 2 | 4 |
| ipotenusa_piu_c | ipotenusa | 3 | 6 |
| ipotenusa_doppia | somma_quadrati | 9 | 14 (fallito) |

## Conclusione

Su questi 8 compiti, scegliere i pezzi con la classifica di Skynet porta i successi da 1 su 8 a 8 su 8 (11 pezzi) e 7 su 8 (21 pezzi), contro 8 su 8 con i pezzi scelti a mano. Con un ordine casuale le riuscite scendono a circa la metà (24/48 in tutto, contro 15/16 con la classifica), e con la memoria grande l'ordine per recenza (3/8) non fa meglio del caso: l'ordine dei pezzi conta, non basta provarne alcuni. Sui compiti che non hanno bisogno di pezzi la scuola non cambia nulla.

Questo corregge in parte la conclusione dell'esperimento del 14/12: la memoria non aiuta quando entra **tutta** nella grammatica, ma aiuta quando i pezzi sono scelti compito per compito.

## 0.6.1: argomenti composti nella classifica

**Cosa cambia.** La classifica prova ora, oltre a ingressi e costanti, anche **un argomento composto** per pezzo: due foglie unite da `+`, `-` o `*` (per esempio `p + p`, `a * b`, `p * 3`). Un composto sostituisce la scelta semplice solo se la batte di almeno 0,02; a parità di punteggio vengono prima i pezzi con argomenti semplici. Il calcolo è vettoriale: 21 pezzi si ordinano in circa 0,05 s.

**Cosa non è una prova pulita.** Questa modifica è stata decisa **dopo** aver visto fallire `ipotenusa_doppia` con 21 pezzi, quindi i risultati sui compiti di sviluppo (tabella sotto) non dicono se la modifica generalizza. Il margine 0,02 e il criterio di parità sono stati fissati prima di rilanciare l'esperimento e non sono stati regolati dopo.

### Sui compiti usati per lo sviluppo (stessa memoria, solo `usa automatico`)

| | 0.6 | 0.6.1 |
|---|---|---|
| Memoria da 11 pezzi, 8 compiti "serve" | 8/8 | 8/8 |
| Memoria da 21 pezzi, 8 compiti "serve" | 7/8 | 8/8 |
| Posto di `somma_quadrati` in `ipotenusa_doppia` | 9 (11 pezzi), 14 (21 pezzi) | 4 e 4 |
| Posto di `ipotenusa` in `ipotenusa_piu_c` | 3 e 6 | 1 e 1 |
| Posto di `ipotenusa` in `diagonale3d` | 2 e 4 | 3 e 6 (risolto lo stesso, nella fase da 6 pezzi) |

La soluzione trovata per `ipotenusa_doppia` non usa `somma_quadrati`: è `ipotenusa((p + p), q)`, con i pezzi `radice_delta, delta, ipotenusa` scelti dalla classifica.

### Compiti di riserva (7, scritti prima di provarli, memoria da 21 pezzi, `scuola_esiti_6_*`)

Tre di questi, `scarto_dalla_media`, `ipotenusa_doppia_lati` e `cubo_piu_quadrato`, **si risolvono anche senza pezzi** (la mia stima delle mosse era sbagliata): non provano nulla sulla scuola. Restano 4 compiti che richiedono davvero pezzi.

| 4 compiti che richiedono pezzi | base | scuola | oracolo | ordine casuale (2 prove) |
|---|---|---|---|---|
| Riusciti | 0/4 | **3/4** | 4/4 | 0/4 e 1/4 |

| Compito | Esito `usa automatico` | Posto del pezzo giusto |
|---|---|---|
| ipotenusa_tripla (sqrt(9p² + q²)) | riuscito: `ipotenusa((p * 3.0), q)` | `somma_quadrati` 2 |
| somma_tre_quadrati | riuscito: `somma_quadrati(ipotenusa(a, b), c)` | `somma_quadrati` 2 |
| radice_con_a_due | riuscito: `mezzo_numeratore(c, b, 2.0) * 0.5` | `mezzo_numeratore` 1 |
| ipotenusa_meno_cateto (sqrt(a² + b²) − a) | **fallito** | `ipotenusa` 11 di 21 |

Nei 3 compiti risolvibili senza pezzi la scuola dà lo stesso esito e lo stesso tempo di base.

**Cosa dice la prova di riserva.** Su 4 compiti nuovi che richiedono pezzi, la classifica ne risolve 3. Il fallito è il caso già previsto fra i limiti: il risultato dipende dal pezzo **e da un altro ingresso insieme** (`ipotenusa(a, b) - a`), quindi il valore del solo pezzo spiega poco il risultato e il pezzo resta in basso. Sono 4 compiti: nessuna stima statistica, solo la conferma che il metodo non funziona soltanto sui compiti su cui è stato sviluppato.

## 0.6.2: pezzo accanto a un ingresso (`usa automatico accanto`, facoltativo)

**Cosa cambia.** Per il caso che la 0.6.1 sbagliava (`ipotenusa(a, b) - a`) la classifica può provare, per ogni ingresso `u`, anche l'ipotesi «risultato = pezzo ⊕ u» con ⊕ fra `+`, `-`, `*` (con le operazioni estese anche `/`). Se vale, allora `y - u`, `y + u`, `u - y`, `y / u`… dipende dal valore del pezzo e il punteggio lo vede. L'ipotesi sostituisce il punteggio diretto solo se lo batte di almeno 0,02 (`MARGINE_ACCANTO`) **e** spiega il bersaglio meglio del solo ingresso `u` di almeno 0,02. Questa seconda regola è stata aggiunta dopo una prova su dati casuali (nessun pezzo utile): quando `y` ha una scala molto più piccola degli ingressi, `y - u` è quasi solo `-u` e qualunque pezzo che dipende da `u` sembrava promettente per caso (scarto mediano accanto − diretto 0,56 con `y` in [0, 1]). Il margine 0,02 è lo stesso di `MARGINE_COMPOSTI` e non è stato regolato guardando i risultati; la regola del solo ingresso è stata aggiunta dopo la prova su dati casuali e **prima** di rilanciare l'esperimento finale.

È **spento di default**: si attiva con `usa automatico accanto` (motivi sotto).

### Cosa è e cosa non è una prova pulita

- `serve` (8) e `riserva` (7) sono compiti su cui il metodo è stato sviluppato (`ipotenusa_meno_cateto` è diventato un caso di sviluppo dopo il fallimento della 0.6.1).
- `riserva2` (5 compiti: `cateto_piu_a`, `ipotenusa_per_c`, `delta_meno_b`, `ipotenusa_diviso_c`, `c_meno_ipotenusa`) è stata scritta **prima** di scrivere il codice, ma pensando proprio al caso da risolvere: serve a vedere se il codice lo risolve, non a dimostrare che generalizzi.
- `riserva3` (5 compiti, scritti dopo aver deciso l'idea e prima di provarla, per vedere se **peggiora** altri casi): `norma3_doppia`, `differenza_ipotenuse`, `media_scarto`, `ipotenusa_scarti`, `triplo_ipotenusa`. È l'unica serie che non ha guidato lo sviluppo.
- Un solo esito per compito e condizione. La CPU dei riusciti varia di qualche secondo da una prova all'altra.

### Risultati (`scuola_esiti_8_062_memoria11.jsonl`, `scuola_esiti_8_062_memoria21.jsonl`)

| Riusciti | memoria 11 pezzi: `usa automatico` | 11: `accanto` | memoria 21 pezzi: `usa automatico` | 21: `accanto` |
|---|---|---|---|---|
| serve (8) | 8 | 8 | 8 | 7 (`diagonale3d`) |
| riserva (7) | 7 | 7 | 6 (`ipotenusa_meno_cateto`) | 7 |
| riserva2 (5) | 2 | 5 | 1 | 5 |
| riserva3 (5) | 4 | 4 | 4 | **2** |
| controllo (4, non servono pezzi) | 4 | 4 | 4 | 4 |

Riferimenti sulla stessa memoria da 21 pezzi: `riserva2` base 0/5, oracolo 5/5, ordine casuale 3/5 e 2/5 (con la classifica 0.6.1 è peggiore del caso: posti del pezzo giusto 12, 11, 19, 14; file `scuola_esiti_5_riserva2_v061.jsonl`). `riserva3` base 1/5, oracolo 5/5, un ordine casuale 1/5 (`scuola_esiti_7_riserva3_base_oracolo_casuale.jsonl`).

Con `accanto` il pezzo giusto è al primo posto in 4 compiti di `riserva2` su 5 e al secondo nel quinto (`cateto_piu_a`), con la classifica definitiva su 21 pezzi (`scuola_esiti_7_062_memoria21_diario.jsonl`, prova con accanto acceso di default, stessa classifica). Con 21 pezzi `accanto` fa fallire `diagonale3d`, `norma3_doppia` e `media_scarto`, che l'ordine diretto risolveva. Misurato (file `scuola_esiti_8_062_memoria21.jsonl`): il posto del pezzo giusto passa da 6 a 9 (`ipotenusa` in `diagonale3d` e in `norma3_doppia`) e da 6 a 8 (`media` in `media_scarto`), fuori dai 6 pezzi della fase 3. La causa non è stata verificata: è plausibile che altri pezzi ricevano per caso un punteggio «accanto» alto e scavalchino quello giusto, ma non l'ho controllato pezzo per pezzo. `differenza_ipotenuse` (`sqrt(a² + b²) - sqrt(a² + c²)`, due volte lo stesso pezzo con ingressi diversi) non è risolto da nessuna delle due varianti.

### Perché era spento di default (misure con la regola del solo ingresso, prima della soglia)

Sommando tutto, `accanto` risolve più compiti (11 pezzi: 24 su 25 contro 21; 21 pezzi: 21 su 25 contro 19), ma la somma è dominata da `riserva2`, scritta apposta per questo caso. Sull'unica serie non usata per svilupparlo, `riserva3`, con 21 pezzi è peggio (2/5 contro 4/5) e con 11 pezzi pari (4/5). Con questi numeri non si può dire quale sia meglio in generale; il comportamento di default resta quello della 0.6.1, già misurato, e `accanto` si attiva quando il compito ha la forma «pezzo ⊕ ingresso». Spostare il default è una decisione facile da prendere in seguito con più compiti.

### Indagine sul peggioramento e correzione: soglia «dipendenza quasi perfetta»

**Cosa è stato misurato** (compiti `diagonale3d`, `norma3_doppia`, `media_scarto`, memoria da 21 pezzi, con i dati veri che la classifica riceve):
- Con `accanto` il pezzo giusto passa dal posto 6 al 9, 9 e 8. Chi lo scavalca (`doppio_prodotto`, `quattro_ac`, `prodotto2`, `somma3`, `somma_prodotto`, `delta`) non c'entra con il compito, ma ottiene 0,84-0,86 grazie a un'ipotesi «accanto» (`v / x1`, `v - x0`, `v - x2`).
- Il pezzo giusto in quei compiti vale 0,81 (`ipotenusa`) e 0,66 (`media`), perché i compiti sono annidati (`sqrt(a² + b² + c²)` non è `ipotenusa(a + b, c)`): il punteggio diretto è già un'approssimazione grezza.
- Il rumore di fondo sale. Rimescolando il risultato (40 volte, nessun pezzo può servire) il punteggio mediano di un pezzo passa da 0,26 senza `accanto` a 0,58 con `accanto` (`diagonale3d`; 0,26 → 0,45 per `media_scarto`). `accanto` prova per ogni pezzo molte più ipotesi (3 ingressi × fino a 6 operazioni × argomenti) e prende il massimo: il margine di 0,02 non compensa un aumento di 0,3.
- È plausibile che per questo con 11 pezzi il peggioramento non comparisse (meno concorrenti, meno probabilità che uno ottenga un punteggio alto): non l'ho verificato.
- I confronti con il rimescolamento sono ricavati con script usati una volta e non conservati nel progetto; i numeri sono quelli stampati in quella sessione. Il rimescolamento non è un'ipotesi nulla perfetta (nei compiti reali il risultato dipende dagli ingressi, e un pezzo calcolato dagli stessi ingressi ne cattura una parte legittimamente), quindi è un indizio sul rumore, non una prova della causa.

**Correzione.** «y = pezzo ⊕ ingresso» è un'affermazione esatta: se vale, il bersaglio trasformato **è** il valore del pezzo, e la dipendenza è la massima possibile con n punti, (n − 2) / (n + 1) (0,889 con 26 punti). Ora un'ipotesi «accanto» conta solo se arriva a meno di 0,02 da quel massimo. Altrimenti il punteggio e l'ordine sono quelli della 0.6.1. Il margine 0,02 è lo stesso degli altri e l'ho scelto **dopo** aver visto i punteggi dei pezzi sbagliati (0,84-0,86 sono sotto 0,869): le serie già usate non sono quindi più prove pulite per questa regola. Un'ipotesi parziale, per esempio «y = g(v) ⊕ u» con g non monotona, non viene più riconosciuta: è la sensibilità persa per avere precisione.

**Prova.** `riserva4` (5 compiti nuovi, scritti **prima** di provare la regola, `scuola_esiti_9_062soglia_*`) e le serie precedenti rilanciate con `accanto`:

| Riusciti | 11 pezzi: `usa automatico` | 11: `accanto` | 21 pezzi: `usa automatico` | 21: `accanto` |
|---|---|---|---|---|
| serve (8) | 8 | 8 | 8 | 8 |
| riserva (7) | 7 | 7 | 6 | 7 |
| riserva2 (5) | 2 | 5 | 1 | 5 |
| riserva3 (5) | 4 | 4 | 4 | 4 |
| **riserva4 (5, nuova)** | 5 | 5 | 4 | 4 |
| controllo (4) | 4 | 4 | 4 | 4 |

Riferimenti di `riserva4` con 21 pezzi: base 1/5, oracolo 5/5, un ordine casuale 1/5. Con la soglia, `accanto` non è peggiore di `usa automatico` in nessuna serie, con 11 o con 21 pezzi, ed è migliore in `riserva` (21 pezzi) e `riserva2`, serie su cui il metodo è stato sviluppato. Sulla serie davvero nuova, `riserva4`, **pareggia**: non c'è prova che migliori fuori dai casi per cui è stato scritto, solo che non peggiora. Non riesce `norma_con_scarto` con 21 pezzi (due pezzi insieme, `sqrt(a² + b²) + abs(a − c)`). Per costruzione la soglia non può peggiorare l'ordine rispetto alla 0.6.1 se nessuna ipotesi è quasi perfetta (c'è un test), quindi i rischi sono quando un pezzo sbagliato ha per caso un'ipotesi quasi perfetta.

### Reso predefinito (16/12/2026)

Su richiesta dell'utente `usa automatico` usa ora la classifica con le ipotesi «pezzo ⊕ ingresso» (con la soglia), e `usa automatico diretto` dà l'ordine della 0.6.1. Nei file `scuola_esiti_8_*` e `scuola_esiti_9_*` le etichette sono quelle di prima del cambio: **lì `scuola` è l'ordine diretto e `scuola_accanto` è quello di oggi**. Prova di conferma con il predefinito nuovo (memoria da 21 pezzi, 11 compiti scelti fra quelli dove le due versioni potevano differire, `scuola_esiti_10_predefinito_memoria21.jsonl`, etichette già quelle nuove): predefinito 11/11 contro 6/11 con l'ordine diretto; i 5 compiti in cui differiscono sono `ipotenusa_meno_cateto`, `cateto_piu_a`, `ipotenusa_per_c`, `ipotenusa_diviso_c` e `c_meno_ipotenusa`, tutti scritti o riletti per questo caso. Nessun compito in cui il predefinito perda. La scelta resta fondata su pochi compiti scritti da chi ha scritto il programma: sulla serie nuova (`riserva4`) i due ordini pareggiano.

## Limiti

- **Pochi compiti, scritti da chi ha scritto anche il programma.** 8 compiti "serve", un solo esito ciascuno. Le differenze fra condizioni sono grandi (15/16 contro 24/48) ma con questi numeri non si può escludere che una parte dipenda dalla scelta dei compiti. Nessun intervallo di confidenza, nessun test statistico.
- **I compiti sono costruiti per usare pezzi in memoria.** Misurano se Skynet trova il pezzo giusto fra i pezzi disponibili, non se il pezzo giusto esiste per un problema qualsiasi. Su problemi senza pezzi utili non c'è alcun guadagno (e nessuna perdita).
- **La classifica funziona meglio quando il risultato è funzione diretta del pezzo.** Con altri ingressi accanto (ipotenusa(a, b) + c) il pezzo scende nella classifica (posto 3-6) e serve la fase da 6 pezzi. Nella 0.6 gli argomenti composti (somma_quadrati(p + p, q)) non erano provati (posto 9-14, unico fallimento); nella 0.6.1 sì, ma **solo uno per pezzo**, e solo nella forma foglia op foglia con `+ - *`. Restano fuori argomenti più complessi, divisioni, radici, composti in più posti.
- **Resta il limite dell'"ingresso accanto":** senza `accanto`, `ipotenusa(a, b) - a` (compito di riserva) fallisce, con `ipotenusa` al posto 11 su 21. Con `accanto` (0.6.2) è risolto, ma `accanto` non è provato fuori da questi compiti e peggiora altri casi (sezione 0.6.2). Restano fuori ipotesi con due ingressi accanto o con lo stesso pezzo usato due volte con ingressi diversi.
- **Costo.** Quando la ricerca semplice fallisce, 4 s su 10 vanno in una fase che non trova nulla. Se la ricerca semplice avrebbe avuto bisogno di più del 40% del tempo, la scuola potrebbe farla fallire: nei 3 compiti "controllo" davvero nuovi non è successo (si risolvono in 2-3 s), ma non è un test di questo caso: nessun compito di prova richiedeva più del 40% del tempo alla ricerca semplice.
- **La CPU dei compiti riusciti include la ricerca di alternative dopo la soluzione** (`tempo domanda`, fino a 2 s per verifica), uguale in tutte le condizioni. Per questo l'oracolo, che trova subito, fa circa 2 s. Per `distanza_da_dieci` con memoria mista le alternative occupano quasi tutti i 9,5 s.
- **Memoria di soli 11 o 21 pezzi.** Con centinaia di pezzi il tempo per ordinarli e la probabilità di errore nella classifica crescono; non è stato provato.
- Le memorie temporanee usate (`scuola_memoria_11_pezzi.json`, `scuola_memoria_21_pezzi.json`) sono in questa cartella per rifare le prove; il file `memoria_skynet.json` dell'utente non è stato toccato.

## Come rifarlo

```
py strumenti\esperimento_scuola.py impara MEMORIA.json [ampia]
py strumenti\esperimento_scuola.py prova MEMORIA.json ESITI.jsonl --condizioni base,scuola,oracolo,scuola_recente,scuola_casuale1
py strumenti\esperimento_scuola.py rapporto ESITI.jsonl
```
