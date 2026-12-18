# Soglie fra due ingressi e soglie dagli esempi: progetto e criteri (18/12/2026, scritti PRIMA delle prove)

Richiesta dell'utente (18/12/2026): potenziare le condizioni se/allora della 0.7.5 con (1) soglie ricavate dagli esempi,
senza controllo, e (2) soglie fra due ingressi (se a > b ...), insieme.
Copia di sicurezza: .copie\skynet_0.7.5_prima_di_soglie_esempi.zip.

## Progetto
1. Fra due ingressi, con un controllo (`scomposizione.trova_soglia`): se il picco lungo x non cade allo stesso valore per
   tutte le basi, ma cade a x_j + c con lo stesso c per tutte le basi (3 basi), la soglia è x < x_j + c. Le parti hanno,
   oltre agli intervalli, vincoli x_i - x_j < c o > c (fuori valgono None); i punti dei gradini si prendono solo dove i
   vincoli valgono. `fissa_soglie` trova c per bisezione lungo x_i, lo arrotonda ai decimali più corti che tornano per
   tutte le basi e decide il lato dell'uguale. Formula: (x_i < x_j + c) ? A : B (con c = 0: x_i < x_j).
2. Dagli esempi (nessun controllo; solo se la ricerca normale fallisce; comando `scomponi` come per i controlli):
   per ogni ordinamento degli esempi (per un ingresso, o per la differenza fra due ingressi) cerca una formula sui primi 4
   e una sugli ultimi 4 (ricerca breve), e conta quanti esempi consecutivi spiega ciascuna dai due capi. Se insieme
   coprono tutti gli esempi con almeno 3 per lato, la soglia sta nel buco [ultimo a sinistra, primo a destra): si prende
   il decimale più corto nel buco, con l'uguale a sinistra (x <= c). Poi la formula passa i controlli di sempre
   (verifica, prova). La soluzione dice fra quali valori poteva stare la soglia (nota).

## Compiti (scritti ora, prima del codice)
- registro\2026-12-18_0915_soglie_fra_ingressi_076.sky (controllo, tempo 60): prodotto_o_somma se(a > b, a*b, a + b);
  scarto_due se(p > q + 2, p - q, p*q); tre_ingressi se(x > y, x*z, y + z).
- registro\2026-12-18_0915_soglie_esempi_076.sky (solo esempi, verifica e prova fuori dal buco, tempo 60): sconto_esempi
  (soglia 100), franchigia_esempi (1000), salto_esempi (-3), fra_ingressi_esempi (a > b, 12 esempi con due a = b).

## Criteri
- S1: almeno 2 dei 3 compiti con controllo `superata` con la soglia fra due ingressi; valori giusti anche sulla
  soglia e a ±1e-6 (script a parte).
- S2: almeno 3 dei 4 compiti dagli esempi `superata` (esempi, verifica e prova), con una formula a tratti e un buco della
  soglia che contiene la soglia vera.
- S3: nessuna regressione: serie 0.7.4 (7/8, stesse formule, nessuna soglia), le due serie della 0.7.5 (6/6 e 4/4).
- S4: tutti i test vecchi passano; test nuovi per le due cose e per un compito di soli esempi che non ha soglie.
- Sempre: memoria vera invariata (MD5 D5A9A9724C5D05739EC99C0086B52154), file GENESI invariati, niente rete, nessuna
  libreria nuova. Si riporta tutto com'è, compreso il primo giro.

## Diario
- Fra due ingressi, primo giro (prova di sviluppo, copia della memoria): 0/3. La soglia era trovata giusta in tutti e
  tre (a - b fra -0.32 e 0.32, p - q fra 1.68 e 2.32, x - y fra -0.27 e 0.29), ma le forme per/più e la somma
  separavano i due ingressi legati dalla soglia (dominio non a prodotto: gradini senza punti). Correzione: con un
  vincolo x_i - x_j niente forme che separano x_i da x_j. Secondo giro: 3/3 superati (9,2 s, 8,9 s, 7,1 s).
- Dagli esempi, primo giro (prova di sviluppo): 3/4 con la soglia; franchigia risolta prima dalla ricerca normale.
- Giro ufficiale (registro\2026-12-18_*): vedi l'esito sotto. Dopo il giro ufficiale un test vecchio (test_budget) è
  fallito: la soglia dagli esempi trovava |a - b|*3 + 0.5 come formula a tratti. Correzioni: il test usa `scomponi no`;
  la ricerca della soglia dagli esempi si ferma a `tempo` e le ricerche brevi hanno almeno 0,1 s (prima 1 s). La serie
  dagli esempi è stata rifatta dopo la correzione con gli stessi esiti.

## Esito (18/12/2026, codice 0.7.6)
- S1: 3/3 superati con la soglia fra due ingressi; valori sulla soglia e a ±1e-6 giusti (prodotto_o_somma 9,5 s,
  scarto_due 9,1 s, tre_ingressi 7,1 s). scarto_due dà fabs(p - q) nel ramo alto, giusto perché lì p > q.
- S2: 3/4 con la soglia e il buco giusto (sconto 100 in [100, 130); salto -3 in [-4, -2); a <= b, a - b in [0, 3));
  franchigia risolta dalla ricerca normale senza se, fmin(fmax(0.2*r - 200, 0), r): passa esempi, verifica e prova,
  giusta per r >= 0, non per r negativi. Criterio (almeno 3/4) raggiunto. Tempi 22 - 60 s (prima fallisce la ricerca
  normale).
- S3: serie 0.7.4 7/8 con le stesse formule; serie 0.7.5 6/6 e 4/4 con le stesse formule (soglia_al_bordo scritta
  (gradino(a) + b) invece di ((1 * b) + a), stessa formula).
- S4: 81 test superati (4 nuovi), 183 s.
- Memoria vera MD5 invariato; SHA-256 GENESI invariati; nessun import nuovo (scomposizione: itertools, numpy).
