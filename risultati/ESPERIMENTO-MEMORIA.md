# Esperimento: la memoria serve davvero? (Skynet 0.5, 14/12/2026)

## Domanda

I moduli di memoria aiutano la ricerca su compiti nuovi, cioè compiti **non** costruiti con quei moduli?

Il dubbio nasce dal banco di GENESI 1.9. Lì la memoria aiutava solo nei gruppi di esercizi generati usando la memoria stessa (unaria2: 46 contro 20; multi3: 54 contro 23), mentre nei gruppi neutri non cambiava nulla (base2: 52 contro 52; base3: 55 contro 54).

## Protocollo (fissato prima di eseguire; dettagli in `strumenti/esperimento_memoria.py`)

- **Compiti.** Generati con il generatore di GENESI usando la grammatica senza moduli, a 2 e 3 ingressi. Sono esclusi, per comportamento, tutti i compiti già usati da GENESI (3420 impronte). I compiti di addestramento sono 60, quelli di prova 100, diversi dai primi.
- **Memoria appresa.** I compiti di addestramento si risolvono con la memoria di base, e quelli giusti si confermano. Skynet ha estratto 6 moduli appresi: `fabs(floor(@)) * @`, `fabs(floor(x0)) * x1`, `floor(x0 + x1)`, `(x0 - x1) * x2`, `fmin(x0, x1) - x2`, `fmax(x0 + x1, x2)`.
- **Condizioni.** Spenta (nessun modulo), base (i 12 moduli di GENESI), solo appresi, mista (base + appresi). In tutte: stessa rete, operazioni base, 10 s di CPU, correzione con controesempi.
- **Ripetizioni.** 3 per compito, ognuna con esempi e punti di verifica estratti di nuovo. In tutto 1200 ricerche.
- **Giudizio.** 580 punti mai usati nella ricerca, compresi valori vicinissimi a 0, ±0,5, ±1, ±2.
- **Misure.** Successi, e numero di formule provate (deterministico).
- **Analisi.** Differenze appaiate per compito, con intervallo al 95% ottenuto con bootstrap.
- **Regole di decisione.**
  - *serve*: più successi, oppure almeno il 10% di formule in meno a parità di successi;
  - *peggiora*: meno successi;
  - *rallenta*: almeno il 10% di formule in più a parità di successi;
  - altrimenti: *nessun effetto dimostrato*.
- **Modifica dichiarata.** Una prova rapida su 6 compiti, fatta prima dell'esecuzione vera, ha mostrato che il tempo CPU (la misura iniziale) è troppo rumoroso per ricerche di pochi millisecondi. Per questo si è passati al numero di formule provate e si è aggiunta la categoria "rallenta".

## Risultati

| Condizione | Risolti | Formule provate (mediana) | CPU totale |
|---|---|---|---|
| spenta | 282/300 (94,0%) | 11.906 | 13,6 s |
| base | 278/300 (92,7%) | 28.677 | 71,3 s |
| solo appresi | 282/300 (94,0%) | 21.854 | 32,0 s |
| mista | 275/300 (91,7%) | 35.263 | 105,1 s |

| Confronto | Successi (punti %) | Formule provate (rapporto) | Verdetto |
|---|---|---|---|
| base contro spenta | −1,3 [IC95 −3,7; 0,0] | 2,72 [2,33; 3,17] | **rallenta** |
| mista contro base | −1,0 [−2,7; 0,0] | 1,11 [0,92; 1,31] | nessun effetto dimostrato |
| solo appresi contro spenta | 0,0 [0,0; 0,0] | 1,74 [1,45; 2,06] | **rallenta** |

Solo 3 compiti su 100 hanno dato esiti diversi fra le condizioni, e in tutti e 3 i casi a favore della memoria spenta. Gli errori sono quasi tutti formule che superano i 768 punti di verifica ma sbagliano su quelli del giudice (generalizzazione sbagliata). Le ricerche fermate per tempo sono solo 5.

## Conclusione

Su compiti nuovi di questo tipo **la memoria non aiuta**. Né i moduli di GENESI né quelli appresi da Skynet aumentano i successi. Entrambi allargano la ricerca: con la memoria di base le formule provate sono 2,7 volte quelle senza memoria, con quella appresa 1,7 volte. Il vantaggio misurato in GENESI dipendeva quindi dal fatto che quei compiti erano costruiti con la memoria stessa.

## Limiti

- I compiti sono facili: senza memoria se ne risolve già il 94%, quindi c'è poco margine per migliorare. Su compiti più lunghi l'effetto potrebbe essere diverso, e questo esperimento non lo misura.
- I compiti nascono dallo stesso generatore di GENESI, quindi non sono compiti reali.
- La ricerca è deterministica: a dare variabilità sono solo i dati estratti di nuovo nelle 3 ripetizioni.
- Il riuso diretto di formule già confermate e i pezzi (`usa`) sono meccanismi diversi e non sono stati misurati qui. I pezzi permettono formule altrimenti irraggiungibili (ipotenusa e secondo grado: nessuna soluzione in 10 s senza pezzi, 1,1 s con il pezzo), ma è una prova su 2 casi, non un esperimento.
