# Condizioni se/allora: progetto e criteri (17/12/2026, scritti PRIMA delle prove)

Richiesta dell'utente: aggiungere formule a tratti (se x > soglia allora f1 altrimenti f2), primo passo verso la logica.
Scelte dell'utente (17/12/2026): solo con i controlli (non dagli esempi), soglia su un solo ingresso (non fra due ingressi).

## Cosa c'è già (dal codice 0.7.4)
- nucleo13 ha le operazioni `<` e `if`: la grammatica sa scrivere `(x < s ? A : B)`, ma la condizione costa almeno 6 delle
  9 mosse, quindi i rami possono essere solo formule minuscole.
- I controlli non accettano confronti dentro le espressioni.

## Progetto
1. `controllo.py`: funzione `se(condizione, A, B)` nelle espressioni; condizione = un solo confronto `< > <= >=`.
2. `scomposizione.py`: prima delle altre forme, cerca una soglia su un ingresso: scorre l'ingresso su una griglia fitta
   per alcuni punti di base degli altri ingressi e cerca un gomito o un salto (differenze terze); la soglia deve cadere
   nello stesso posto per tutti i punti di base. I due lati diventano funzioni con dominio ristretto e si scompongono
   ancora (quindi anche 3 tratti).
3. `skynet.py`: i gradini dei due lati si cercano come sempre (punti presi solo nel loro dominio); trovati i rami, la
   soglia esatta si trova per bisezione confrontando il controllo con i due rami, si arrotonda al decimale più corto che
   resta coerente, e il lato del punto esatto (`>` o `>=`) si decide calcolando il controllo proprio sulla soglia.
   Se un ramo spiega anche l'altro lato, la soglia era finta e si tiene solo quel ramo.
4. La formula ricomposta passa la controprova normale (2000 punti).

## Compiti di prova (registro\2026-12-17_1800_condizioni_075.sky, copia della memoria, tempo 60)
1. sconto_scaglioni: se(q > 100, 0.8*q*p, q*p)
2. franchigia: se(r > 1000, 0.2*(r - 1000), 0)
3. gomito: se(x > 2, 3*x - 2, x*x)  (continua, cambia solo la pendenza)
4. soglia_con_uguale: se(n >= 50, n*t + 30, 1.5*n*t)
5. tre_tratti: se(x > 10, 2*x + 5, se(x > 0, x*x - 5, 3 - x))
6. soglia_al_bordo: se(a > 9.5, a*b, a + b) con intervallo 0 10

## Criteri
- K1: almeno 5 dei 6 compiti `superata`, ognuno con una formula a tratti (origine «scomposizione a gradini» con la soglia).
- K2: per i compiti superati, la formula dà il valore del controllo anche sulla soglia esatta e a ±1e-6 da essa
  (controllo a parte con lo script della prova).
- K3: la serie della 0.7.4 (registro\2026-12-17_1800_regressione_075.sky, uguale alla 1700_scomposizione_074) resta 7/8,
  con le stesse scomposizioni e nessuna soglia trovata nei suoi compiti.
- K4: tutti i test vecchi passano; test nuovi per `se` nei controlli, per la soglia e per un compito senza soglia.
- Sempre: memoria vera invariata (MD5 D5A9A9724C5D05739EC99C0086B52154), file GENESI invariati, niente rete,
  nessuna libreria nuova. Copia di sicurezza: .copie\skynet_0.7.4_prima_di_condizioni.zip.

## Aggiunta prima delle serie (17/12/2026)
Provando il codice, il test esistente `test_modulo_con_condizione` (|x| da risultato^2 = x^2) avrebbe dato
`se(x < 0, -x, x)` invece di `fabs(x)`: anche fabs, fmin, fmax sono a tratti. Quindi, quando la scomposizione trova una
soglia, Skynet prova prima per 2 s (`skynet.PROVA_SENZA_SOGLIE`) la scomposizione senza soglie; solo se non riesce usa
le soglie. Una prima esecuzione della serie con il codice senza questo passo è stata interrotta e non conta.
I criteri restano quelli sopra.

## Dopo la prima serie (17/12/2026)
Prima serie completa: 4/6 superati (sconto, franchigia, gomito, soglia con uguale; K2 ok su tutti e 4); K3 ok (7/8, stesse
formule, nessuna soglia); 77 test superati. Falliti: tre_tratti (soglia 0 arrotondata a -4e-61, respinta dal controllo
degli esempi) e soglia_al_bordo (la scomposizione senza soglie ha accettato a + b perché i suoi punti casuali non cadevano
sopra 9.5). Corretti guardando questi due compiti: arrotondamento per decimali (prima 0, 100, 9.5) e la formula senza
soglie vale solo se torna da entrambi i lati di ogni soglia. Quindi i 6 compiti sono ora casi di sviluppo.
K5 (aggiunto ora, prima di provarli): 4 compiti nuovi in registro\2026-12-17_1830_condizioni_nuovi_075.sky; atteso
almeno 3/4 `superata` con K2 ok; si riporta il risultato com'è.

## Dopo i 4 compiti nuovi (17/12/2026)
Prima esecuzione: 3/4 superati con K2 ok (spedizione risolta come fmax(75, ...) dal tentativo senza soglie, giusta
nell'intervallo; provvigione e salto con la soglia); sovrapprezzo con errore interno (una parte con x = 1 fuori dal suo
dominio diventava un gradino senza ingressi). In più il test vecchio test_modulo_con_condizione dava se(x < 0, -x, x):
la scomposizione senza soglie aveva preso |x| per x (punti casuali tutti positivi); prima della correzione precedente lo
salvava la ricerca normale dopo la controprova fallita. Correzioni: nella forma per/più/meno il punto di riferimento
x = 1 si sposta dentro il dominio; il tentativo breve senza soglie è la ricerca sul compito intero, non la
scomposizione senza soglie. Si rifanno tutte e tre le serie e i test; i compiti nuovi diventano anch'essi casi di sviluppo.

## Esito finale (17/12/2026, codice 0.7.5)
- K1: 6/6 superati, tutti con la soglia (registro\2026-12-17_1800_condizioni_075). Al primo giro 4/6.
- K2: valori sulla soglia e a ±1e-6 giusti su tutti i superati (script a parte, 5 punti di base per soglia).
- K3: serie 0.7.4 7/8, stesse formule, nessuna soglia trovata (registro\2026-12-17_1800_regressione_075).
- K4: 77 test superati (4 nuovi), 138,6 s.
- K5: 4/4 sui compiti nuovi dopo la correzione (3/4 al primo giro); spedizione risolta senza se, come fmax(...), giusta
  nell'intervallo 1..60 ma non per pesi negativi.
- Memoria vera MD5 D5A9A9724C5D05739EC99C0086B52154 invariato; SHA-256 dei file GENESI invariati; nessun import di rete.
Tutti i compiti sono ormai casi di sviluppo: la prova che conta è su formule vere dell'utente.
