# Linguaggio Skynet (versione 0.7.8)

Un comando per riga. Il testo dopo `#` è un commento. I numeri usano il punto decimale; i valori sono separati da spazi.

## Compito

| Comando | Effetto |
|---|---|
| `compito NOME` | Apre un nuovo compito. NOME diventa il nome della funzione C/Python. |
| `compito NOME ingressi N` | Come sopra, con N ingressi (da 1 a 4) chiamati x0, x1, x2, x3. |
| `compito NOME ingressi A B C` | Come sopra, con ingressi nominati (da 1 a 4 nomi). |

Senza `ingressi` il numero di ingressi si ricava dal primo esempio.
I nomi accettano lettere, cifre e `_`. Sono vietate le parole riservate di C e Python, i nomi delle funzioni matematiche e la forma `x0`, `x1`, ecc.

## Dati

| Comando | Uso |
|---|---|
| `esempio V1 [V2 V3] -> R` | Dato usato dalla ricerca. |
| `verifica V1 [V2 V3] -> R` | Dato di controllo. La ricerca lo vede solo quando la formula sbaglia: allora aggiunge fino a 4 errori come esempi e riparte (al massimo 8 volte). |
| `prova V1 [V2 V3] -> R` | Prova finale. Non entra mai nella ricerca e non viene mai usata per le domande. |
| `costante V [V ...]` | Costanti disponibili alla ricerca, oltre a 0, 0.5, 1, 2. |

Se lo stesso ingresso compare in più sezioni con lo stesso risultato, vale la prima sezione nell'ordine esempio, verifica, prova. Se compare con risultati diversi, Skynet dà errore.

## Controlli: la regola al posto delle soluzioni

Invece di calcolare a mano i risultati, si può dare a Skynet la regola che il risultato deve rispettare. Skynet si genera da solo esempi e verifiche, decide da solo fra le alternative e prima di rispondere fa una controprova.

| Comando | Effetto |
|---|---|
| `controllo ESPRESSIONE = ESPRESSIONE` | Equazione che il risultato deve soddisfare. `risultato` indica il valore cercato; gli altri nomi sono gli ingressi. Esempio: `controllo 2*risultato + a = b`. |
| `controllo ESPRESSIONE >= ESPRESSIONE` | Condizione (anche `<=`, `<`, `>`). Serve a scegliere fra più soluzioni. Esempio: `controllo risultato >= 0`. |
| `controllo nessuno` | Cancella tutti i controlli del compito. |
| `intervallo MIN MAX` | Valori degli ingressi usati per generare esempi, domande e controprova (default da -10 a 10). |

Gli ingressi vanno dichiarati prima (`compito NOME ingressi A B`). Si possono dare più controlli: devono valere tutti.

Nelle espressioni sono ammessi: numeri con il punto, `+ - * /`, potenza `^` (o `**`), parentesi, `abs sqrt sin cos tan exp log floor min max`, la costante `pi`. Qualsiasi altra cosa viene rifiutata.

**Condizioni se/allora (dalla 0.7.5).** `se(condizione, A, B)` vale A dove la condizione è vera e B altrove. La condizione è un solo confronto fra due espressioni con `< > <= >=` (niente `e`, `o`, `==`); i confronti sono ammessi solo lì. Si possono annidare per avere più tratti. Esempio: `controllo risultato = se(q > 100, 0.8*q*p, q*p)` (sconto oltre 100 pezzi). Le espressioni possono usare divisione e radice anche se la formula cercata non può usarle.

Cosa succede con `cerca` quando ci sono controlli:
1. Gli esempi, le verifiche e le prove scritti a mano vengono controllati: se uno non rispetta la regola, Skynet dà errore e lo indica.
2. Skynet risolve numericamente l'equazione in punti semplici e casuali dell'intervallo, e tiene solo i punti con una soluzione unica fra -1000000 e 1000000. Ne ricava 6 esempi e 20 punti di verifica. Se i punti utili sono meno di 6, si ferma e spiega perché, per esempio suggerendo una condizione quando l'equazione ha più soluzioni.
1 bis. **Assiomi** (dalla 0.7.9, `assiomi sì`, predefinito): prima dei polinomi Skynet guarda se una voce certa della libreria degli assiomi spiega già gli esempi, in qualunque ordine degli ingressi e a meno di un fattore costante (per esempio 3.14159 al posto di pi greco; per i prodotti semplici come `pi*r*r*h` il fattore deve essere 1). Se torna anche sulla verifica e sulla controprova la usa subito (origine `assioma: NOME`). Vale anche senza controllo. Vedi «Assiomi» sotto.
2 bis. **Polinomi** (dalla 0.7.8, `polinomi sì`, predefinito): prima di tutto il resto Skynet prova se il risultato è un polinomio degli ingressi (fino al grado 4), oppure, con `operazioni estese`, un rapporto di polinomi o la radice di uno dei due. Usa gli esempi più altri punti calcolati dal controllo e ricava i coefficienti con i minimi quadrati; vale solo se torna esatto su tutti i punti. Poi riconosce i coefficienti come frazioni semplici di 1, di una costante data o di pi greco (o del loro quadrato): così con la sola costante 3.14159 trova anche 3.14159/3. Prima di consegnarla fa la stessa controprova del punto 5; se non torna passa al punto 3. Mostra `polinomi: formula (famiglia, termini, punti, costanti riconosciute)`, origine `polinomi: ...`. Costa centesimi di secondo. Se l'utente ha chiesto dei pezzi per nome (`usa NOME`) i polinomi si provano solo dopo la ricerca, se questa fallisce. Vedi «Polinomi dagli esempi» sotto.
3. **Scomposizione a gradini** (dalla 0.7.3, `scomponi sì`, predefinita): prima della ricerca Skynet prova a spezzare il compito usando i valori del controllo. Riconosce: risultato proporzionale o inversamente proporzionale a un ingresso (la divisione solo con `operazioni estese`), risultato più o meno un ingresso, somma di due parti con ingressi separati; con 2 ingressi anche il termine misto (parte(a) + parte(b) + k*a*b, dalla 0.7.4); poi ripete sulle parti. Le parti che non si spezzano più («gradini») le cerca come compiti normali, con esempi e verifiche calcolati dal controllo e lo stesso tempo diviso fra i gradini. Mostra `scomposizione: ...` e `gradino N (ingressi): formula`; la formula ricomposta passa dai punti 4 e 5 come ogni altra (origine `scomposizione a gradini: ...`). Se non trova una forma, o se un gradino non si risolve, fa la ricerca normale del punto 3 bis con tutto il suo tempo (quindi il tempo totale può arrivare quasi al doppio). Senza controllo con equazione non fa nulla.
   **Soglie (dalla 0.7.5).** Prima delle altre forme Skynet cerca una soglia su un solo ingresso: scorre quell'ingresso e cerca un gomito o un salto che cade allo stesso valore qualunque siano gli altri ingressi. Se la trova, i due lati diventano due parti separate (ognuna si spezza ancora, quindi anche più tratti); trovati i rami, fissa la soglia esatta, la arrotonda al decimale più corto che torna e decide da che parte sta il punto della soglia (`<` o `<=`). La formula è scritta come `(x < s) ? A : B`. Mostra `scomposizione con le soglie: se(x < s, ..., ...)`. Prima di usare le soglie prova per 2 s la ricerca sul compito intero senza soglie, perché formule corte come `fabs(x)` sono a tratti ma si scrivono meglio così (una formula trovata così può essere giusta solo nell'intervallo: per esempio `fmax(75, fabs(2*(peso + 15)) - 15)` per `se(peso > 30, 2*peso + 15, 75)` con pesi da 1 a 60). **Soglie fra due ingressi (dalla 0.7.6):** se il salto si sposta insieme a un altro ingresso, la soglia è `a < b + c` (per esempio `se(p > q + 2, ...)` dà `((q + 2) < p) ? ... : ...`); le parti ai due lati non si spezzano in forme che separano `a` da `b`. Per le soglie dagli esempi, senza controllo, vedi «Soglie dagli esempi» sotto.
3 bis. Cerca la formula come sempre, con correzione sui punti di verifica.
4. Quando trova un'alternativa che dà risultati diversi in un punto, risolve l'equazione in quel punto e tiene la formula giusta (VERIFICA AUTOMATICA, al massimo 10 per ricerca). Chiede all'utente solo se il controllo non decide in quel punto e se `domande` lo permette.
5. Prova la formula su 2000 punti casuali dell'intervallo usando solo i controlli (controprova). Se fallisce, aggiunge fino a 4 punti falliti agli esempi e riparte, al massimo 3 volte; poi la soluzione risulta `respinta controllo`. Dove la formula non dà un numero (per esempio la radice di un negativo) il punto conta come errore solo se l'equazione lì ha una soluzione; altrimenti è contato fra i punti senza soluzione.

Le risposte alle domande vengono controllate anch'esse: una risposta contraria ai controlli viene rifiutata.


## Assiomi (dalla 0.7.9)

La libreria delle cose certe, separata dai moduli di GENESI (forme utili per cercare) e dalla memoria (formule confermate, verificate sugli esempi). Sta in `assiomi_skynet.json` e si controlla tutta con `py assiomi.py`. Ogni voce ha formula, testo di riferimento scritto a parte, ingressi con unità, campo valido, fonte, valori noti e stato (`certa` o `candidata`). All'inizio 30 voci (aree e volumi classici, identità algebriche, fisica, officina, conversioni) e 4 costanti.

Come le usa Skynet (solo le voci certe):
- riconoscimento diretto prima di cercare (punto 1 bis dei controlli; vale anche con i soli esempi);
- con `usa automatico` le voci certe si aggiungono ai pezzi candidati, dopo quelli della memoria; un assioma si può anche chiedere per nome con `usa NOME`.

Come cresce: alla `conferma` di una formula Skynet prova da solo a metterla fra gli assiomi (decisione dell'utente, 18/12/2026). Entra come `certa` solo se lo stato è `superata`, viene da un solo controllo `risultato = ...` senza se/allora, è definita e uguale alla regola su tutto l'intervallo (bordi compresi) e supera la **prova esatta**: formula e regola calcolate con frazioni esatte su 24 punti razionali a caso, possibile solo con `+ - * /` e potenze intere. Con radici, seni o pi greco la prova esatta non si può fare e la formula entra come `candidata` (non usata) finché l'utente non la approva. Non entra se è un doppione di una voce certa (a meno di ordine e fattore) o se risponde a un compito del banco o della riserva dello studente. Mostra `assiomi: NOME entra come certa (...)` o `assiomi: non entra (motivo)`.

«Certa» vuol dire che la formula calcola esattamente la regola data: se la regola è sbagliata, la prova non può accorgersene.

La libreria si scrive solo con la memoria vera (`memoria_skynet.json`) o con un file dato a mano (`--assiomi FILE`): le prove su una copia della memoria la leggono ma non la cambiano. Lo studente misura banco e riserva con `--senza-assiomi`.
## Polinomi dagli esempi (dalla 0.7.8)

Un meccanismo generale per una classe intera di formule, invece di una forma per volta: polinomi negli ingressi fino al grado 4 (volumi, aree, masse, momenti, energie), e con `operazioni estese` anche rapporti di polinomi (con denominatore fino al grado 2: resistenze in parallelo, tempi, la cinghia) e radici di questi (diagonali, ipotenuse). Le famiglie si provano dalla più piccola; per ognuna i coefficienti vengono dai minimi quadrati e la famiglia vale solo se torna esatta su tutti i punti, con almeno 3 punti in più delle incognite e una soluzione unica. I termini trascurabili si tolgono e il conto si rifà su quelli rimasti.

I coefficienti si riconoscono come frazioni semplici (denominatore fino a 24) di 1, di una costante data, di pi greco, o del loro quadrato; i fattori comuni si raccolgono, per esempio `(((h * h) * ((3.0 * r) - h)) * 3.14159) / 3.0`. Un coefficiente non riconosciuto resta un decimale (il più corto che torna) e l'origine lo dice. La divisione per un numero intero si usa sempre (è un coefficiente); la divisione per gli ingressi e la radice solo con `operazioni estese`.

- Con un controllo: prima delle altre strade (dopo il riuso della memoria), con punti calcolati dal controllo; la formula passa la controprova prima di essere proposta.
- Senza controllo: solo se la ricerca normale fallisce, e solo con gli esempi (la verifica resta fuori, come controllo indipendente: se la formula non torna sulla verifica non viene proposta). Servono abbastanza esempi: per esempio 9 per un polinomio di grado 2 in 2 ingressi, 13 per il grado 3.
- Non copre funzioni trigonometriche, esponenziali, logaritmi, formule a tratti, gradi più alti: per queste restano le strade di prima.
- `polinomi no` lo spegne per il compito. Una formula trovata così non usa i pezzi della memoria (è scritta con gli ingressi).

## Funzioni inverse (dalla 0.7.10)

Skynet costruisce le formule in avanti, con le operazioni che conosce; alcune risposte non si possono scrivere così, per esempio l'angolo il cui seno vale s (l'arcoseno). Quando tutte le altre strade falliscono (ricerca, polinomi, soglie, scomposizione), Skynet fa da sé il passaggio «cerco y tale che g(y) = ...»: applica al **risultato** degli esempi le funzioni che conosce, cioè `sin cos tan exp log`, il quadrato, il cubo, il reciproco, la radice, e i pezzi a un argomento della memoria e degli assiomi scritti con `+ - * / sqrt sin`. Per ogni funzione g:
1. g deve essere definita e sempre crescente o sempre decrescente su tutti i risultati (altrimenti la risposta non sarebbe unica); le g che danno una retta del risultato si saltano;
2. il tratto («ramo») si allarga finché g resta così; gli estremi si riconoscono come numeri semplici o frazioni di pi greco (per il seno da -pi/2 a pi/2);
3. Skynet guarda se g(risultato) si spiega con gli ingressi: prima con i polinomi, poi con una ricerca breve per ogni g (con un controllo usa anche altri punti del controllo).
Se sin(risultato) = x/2, la formula è `inversa_sin((x * 0.5))`: `inversa_sin` è un'operazione nuova, «il numero y fra -pi/2 e pi/2 con sin(y) = valore», che Skynet calcola con la bisezione (fino al numero macchina più vicino) e che fuori dai valori del seno non dà un numero. Mostra `inverse: sin(risultato) = ..., quindi risultato = ..., dove inversa_sin è ...`, origine `inversa: ...`. La formula deve tornare su esempi e verifica e, con un controllo, passare la controprova. Il codice C e Python consegnato contiene una funzione ausiliaria per ogni inversa, e il controllo finale prova quel codice.

Per dare un controllo con l'angolo si scrive la regola in forma implicita, con le condizioni che scelgono il ramo: `controllo sin(risultato) = h/L`, `controllo risultato >= 0`, `controllo risultato <= 1.5708`.

Una formula con un'inversa si conferma come le altre e diventa un pezzo (per esempio `conferma arco`, poi `usa arco` o `usa automatico` in un compito più grande). Fra gli assiomi resta candidata (la prova esatta non si può fare). Costa al massimo `tempo` secondi in più, solo quando tutto il resto è già fallito. `inverti no` la spegne per il compito. Non copre il risultato che compare in più punti (per esempio E + 0.5*sin(E) = M) né le inverse di composizioni di funzioni.

## Soglie dagli esempi (dalla 0.7.6)

Senza controllo, se la ricerca normale non trova una formula (e `scomponi sì`, il predefinito), Skynet prova una formula a tratti ricavata dagli esempi. Ordina gli esempi per un ingresso, o per la differenza fra due ingressi; cerca una formula sui 3 (poi 4) esempi più bassi e una sui più alti, con una ricerca breve; se insieme spiegano tutti gli esempi, la soglia sta nel buco fra i due gruppi. Sceglie il decimale più corto nel buco, con l'uguale dalla parte bassa (`x <= soglia`), e lo dice: `soglia dagli esempi: q fra 100 e 130, scelta 100 (q <= 100); per fissarla meglio aggiungi esempi in quel tratto`. La formula deve spiegare anche la verifica; poi passa i controlli di sempre. Servono almeno 6 esempi, 3 per parte. Se gli esempi non coprono bene il tratto vicino alla soglia, la soglia scelta può essere sbagliata dentro il buco: conviene dare esempi vicini alla soglia vera. Il tempo totale può arrivare a circa il doppio di `tempo`.

## Pezzi: formule confermate usate come mattoni

Una formula salvata con `conferma NOME` può diventare un pezzo dei compiti successivi: nella ricerca conta come una mossa sola, qualunque sia la sua lunghezza. Così una formula troppo lunga per le 7 mosse si costruisce a passi.

| Comando | Effetto |
|---|---|
| `usa NOME [NOME ...]` | Rende disponibili come mosse le formule in memoria con quei nomi (al massimo 6 per compito). |
| `usa nessuno` | Toglie tutti i pezzi dal compito e spegne `usa automatico`. |
| `usa automatico` | Pezzi scelti da Skynet (dalla 0.6, vedi sotto). Dalla 0.6.2 la classifica considera anche i pezzi usati insieme a un ingresso. |
| `usa automatico diretto` | Come `usa automatico`, ma senza le ipotesi esatte nella classifica («pezzo ⊕ ingresso», pezzo usato due volte, pezzo annidato, coppie di pezzi): ordine della 0.6.1, vedi sotto. `usa automatico accanto` è accettato e vale come `usa automatico`. |

Il pezzo si usa con i suoi argomenti nell'ordine dei suoi ingressi, per esempio `somma_quadrati(p, q)`. La soluzione viene mostrata in forma composta (`sqrt(somma_quadrati(p, q))`) insieme alla `formula espansa`. Il codice C e Python contiene una funzione per ogni pezzo usato, scritta prima della funzione principale, e il controllo finale prova proprio quel codice.

### Pezzi scelti da Skynet (`usa automatico`, dalla 0.6)

Con `usa automatico` non serve dire quali pezzi usare. Skynet cerca prima come sempre, senza pezzi scelti da lui, per il 40% del tempo. Se non trova nulla:
1. ordina i pezzi della memoria dal più al meno promettente. Per ogni pezzo prova tutti i modi di dargli come argomenti ingressi o costanti del compito (dalla 0.6.1 anche, in un solo argomento per volta, due foglie unite da `+`, `-` o `*`, per esempio `p + p` o `p * 3`; un argomento composto vale solo se batte nettamente quello semplice), e misura quanto il risultato cercato dipende dal valore del pezzo (coefficiente xi di Chatterjee, che non richiede una relazione lineare o crescente). Con pochi punti il punteggio è rumoroso e un pezzo che serve ma ha bisogno di altri ingressi accanto (per esempio `ipotenusa(a, b) - a`) può avere un punteggio basso: l'ordine è un'euristica;
2. riprova con i 3 pezzi più promettenti (fino al 70% del tempo);
3. se ancora nulla, con fino a 6 pezzi in tutto (fino al 100%).

**Su più processori (dalla 0.7).** Se il PC ha almeno 5 processori logici, questa ricerca non prova le fasi una dopo l'altra: le prova insieme, in 4 processi: senza pezzi scelti, i 3 pezzi più promettenti, i 6 più promettenti e i 2 più promettenti. Dopo mezzo secondo senza risultato si calcola la classifica e partono gli altri. Vince la prima formula che passa i controlli; gli altri processi si fermano. Il tempo (`tempo S`) è tempo reale, non CPU di un processo, e vale per tutta la ricerca. La formula trovata può essere diversa da quella della ricerca in sequenza (tutte superano i controlli, ma la prima ad arrivare non è per forza la più leggibile). Con meno di 5 processori logici, o con `processi 1`, la ricerca è quella in sequenza descritta sopra. Se i processi non si riescono ad avviare, Skynet torna da solo alla ricerca in sequenza. La ricerca senza `usa automatico` non cambia.

**Pezzi usati insieme a un ingresso (dalla 0.6.2, predefinito; `usa automatico diretto` li esclude).** Aggiunge alla classifica un'ipotesi: il risultato è il valore del pezzo più, meno, per (con le operazioni estese anche diviso) un solo ingresso, per esempio `ipotenusa(a, b) - a`. In quel caso il risultato meno l'ingresso (o la sua combinazione) dipende dal pezzo, e il punteggio lo vede. Poiché l'ipotesi è esatta, conta solo se la dipendenza è quasi la massima possibile con quei punti (a meno di 0,02 da (n − 2) / (n + 1)), batte il punteggio diretto di almeno 0,02 e spiega il risultato meglio del solo ingresso. Altrimenti la classifica è identica a quella di `usa automatico`. È acceso di default perché nelle prove non è peggiore dell'ordine diretto in nessuna serie e risolve i casi come `ipotenusa(a, b) - a`; fuori dai compiti su cui è stato sviluppato non ha dimostrato un vantaggio, solo di non peggiorare (vedi `risultati/ESPERIMENTO-SCUOLA.md`). Costa circa 0,4 s in più per ordinare 21 pezzi.

**Coppie di pezzi (dalla 0.7.1, predefinito; `usa automatico diretto` le esclude).** Se il risultato è esattamente la somma o la differenza di due pezzi diversi, per esempio `ipotenusa(a, b) + scostamento(a, c)`, i due pezzi vanno in cima alla classifica. Il controllo è un'identità sui valori (tolleranza relativa 1e-9 su tutti i punti), non un punteggio. Vale solo per pezzi con al più 100 modi di assegnare ingressi e costanti agli argomenti (i pezzi a 3 argomenti di solito no) e solo per somma e differenza.

**Pezzo usato due volte o dentro se stesso (dalla 0.6.3, predefinito).** La classifica controlla anche, come identità esatte sui valori, se il risultato (o il risultato tolto o combinato con un ingresso) è il valore del pezzo, la somma o la differenza di due suoi usi con argomenti diversi (`volume_cilindro(D, h) - volume_cilindro(d, h)`), o il pezzo con se stesso come argomento (`parallelo(parallelo(a, b), c)`). Vale solo con valori identici (tolleranza relativa 1e-9) e solo per pezzi con al massimo 100 assegnazioni di argomenti (in pratica fino a 2 argomenti per i due usi; l'annidamento anche a 3). Con dati con rumore l'identità non scatta e la classifica resta quella di prima. Costa circa 1 s in più per ordinare 20 pezzi, anche quando la ricerca semplice trova subito.

I pezzi dati con `usa NOME` restano sempre in uso e contano nei 6. La soluzione dice quali pezzi sono stati scelti (`origine`), e se la ricerca fallisce il motivo elenca le fasi tentate. Se una ricerca viene ripetuta sullo stesso compito (nuovo esempio o risposta a una domanda), i pezzi che avevano funzionato si provano per primi.

Il pezzo non può avere lo stesso nome del compito o di un suo ingresso, e `conferma` non può salvare una formula con il nome di un pezzo che usa. Se un pezzo viene cancellato con `dimentica`, i compiti che lo usano danno errore finché non si fa `usa nessuno`.

Esempio: ipotenusa in due passi.

```
compito somma_quadrati ingressi a b
controllo risultato = a*a + b*b
domande 0
cerca
conferma
compito ipotenusa ingressi cateto1 cateto2
controllo risultato^2 = cateto1^2 + cateto2^2
controllo risultato >= 0
intervallo 0 10
operazioni estese
usa somma_quadrati
domande 0
cerca
```

## Impostazioni

| Comando | Default | Effetto |
|---|---|---|
| `tempo S` | 10 | Secondi CPU per la ricerca, comprese le ripartenze (da 0.1 a 3600). Su Windows il tempo CPU avanza a scatti di circa 16 ms, quindi il limite può essere superato di poco. |
| `tempo domanda S` | 5 | Secondi CPU per cercare una formula alternativa (da 0.1 a 600). |
| `processi N` | 4 (1 se il PC ha meno di 5 processori logici) | Processi per la ricerca di `usa automatico` (da 1 a 8; 1 = in sequenza). Vale per la sessione, non per il compito. `processi` da solo mostra il valore. Vedi «Su più processori». |
| `scomponi sì` / `scomponi no` | sì | Scomposizione a gradini prima della ricerca, solo con un controllo con equazione (vedi «Controlli», punto 3). Vale per il compito. |
| `polinomi sì` / `polinomi no` | sì | Polinomi e rapporti di polinomi ricavati dai punti (vedi «Polinomi dagli esempi»). Vale per il compito. |
| `inverti sì` / `inverti no` | sì | Funzioni inverse trovate da Skynet quando tutte le altre strade falliscono (vedi «Funzioni inverse»). Vale per il compito. |
| `assiomi sì` / `assiomi no` | sì | Riconoscimento diretto e pezzi dalla libreria degli assiomi (vedi «Assiomi»). Vale per il compito. Con `--senza-assiomi` all'avvio sono spenti per tutta la sessione. |
| `domande N` | 3 | Numero massimo di domande all'utente per compito (0 = nessuna). |
| `memoria mista` | sì | Moduli di base GENESI + moduli appresi + riuso delle formule confermate. |
| `memoria base` | | Solo i 12 moduli di GENESI 1.9 (equivale alla memoria "mista" di GENESI). |
| `memoria spenta` | | Nessun modulo e nessun riuso. La rete guida resta attiva. |
| `operazioni base` | sì | Le operazioni di GENESI 1.9. Ricerca identica a GENESI. |
| `operazioni estese` | | Aggiunge divisione `/` e radice quadrata `sqrt`. Serve per formule come b/a o √a, ma rende la ricerca più lenta: sul banco storico di GENESI il tempo totale raddoppia. Da usare solo quando servono. |

## Azioni

| Comando | Effetto |
|---|---|
| `cerca` | Avvia la ricerca. |
| `risposta R` | Risponde all'ultima DOMANDA: R è il risultato giusto per l'ingresso chiesto. Il punto entra fra gli esempi e il dialogo prosegue. |
| `risposta V1 [V2 V3] -> R` | Come sopra, con l'ingresso ripetuto per controllo. |
| `conferma [NOME]` | Salva in memoria l'ultima soluzione (non se è respinta). |
| `dimentica NOME` | Toglie una soluzione dalla memoria. |
| `mostra compito` / `mostra memoria` / `mostra moduli` / `mostra assiomi` | Elenchi. |
| `studia [N]` | Dalla 0.7.7: lo studente fa N giri (default 1, al massimo 100). In ogni giro prova una regolazione nuova (un cambio solo), la misura sul banco e sulla riserva con una copia della memoria e la tiene solo se è migliore secondo `risultati/CRITERI_STUDENTE.md`; la vecchia va in archivio (le ultime 5). Un giro dura da qualche minuto a circa un'ora. Le regolazioni nuove valgono dal prossimo avvio. Vedi «Lo studente». |
| `regolazioni` | Mostra le manopole regolate dallo studente in uso in questa sessione. |
| `aiuto` | Questo testo. |
| `esci` | Termina. |

Ogni nuovo dato o impostazione annulla la soluzione e la domanda in corso: serve un nuovo `cerca`.

## Lo studente (dalla 0.7.7)

Lo studente cambia da solo alcune «manopole» di Skynet (quote di tempo della scuola, mosse, tetto dei completamenti, margini della classifica, parametri della soglia, ricetta della ricerca parallela), mai il codice. Le manopole stanno in `regolazioni_skynet.json`; se il file non c'è valgono i valori del codice; un file con valori fuori dai limiti viene ignorato tutto. Un giro (`studia`, oppure `py studente.py --giri N`):
1. se c'è una regolazione archiviata, rimisura l'attiva contro l'ultima archiviata e, se l'attiva perde un compito, torna indietro;
2. prende l'attiva con un solo cambio, mai provato con lo stesso codice;
3. la prova 3 volte sul banco (`studente/banco.json`), ognuna con una copia nuova della memoria; si ferma appena perde un compito;
4. la tiene solo se non perde compiti, guadagna un compito (superato in 3 prove su 3) o è almeno il 15% più veloce in ogni prova, e il tempo totale non cresce oltre il 20%; poi non deve perdere compiti sulla riserva (`studente/riserva.sky`) e deve passare tutti i test;
5. se la tiene: la nuova diventa `regolazioni_skynet.json`, la vecchia va in `.copie\studente\` (si tengono le ultime 5).
Il diario è in `.studente\diario.jsonl`; le misure in `.studente\misure\` (non si rimisura la stessa regolazione con lo stesso codice e la stessa memoria). Banco, riserva e criteri li cambia solo l'utente.

## Risposte di Skynet

| Riga | Significato |
|---|---|
| `OK ...` | Comando accettato. |
| `ERRORE ...` | Comando rifiutato, con il motivo. |
| `TENTATIVO n \| esempi k \| formula \| origine ... \| errori in verifica e` | Un'ipotesi della ricerca. Le righe `controesempio` indicano i punti di verifica aggiunti agli esempi prima di ripartire. |
| `DOMANDA n \| quanto deve valere il risultato per ...` | Due formule spiegano tutti i dati ma divergono su quell'ingresso. Le righe `ipotesi A/B` mostrano cosa darebbe ciascuna. Si risponde con `risposta`. |
| `SOLUZIONE formula \| stato ...` | Esito, con codice C e Python. |
| `CONTROLLO ... \| esempi generati k \| punti di verifica generati m` | Esempi e verifiche ricavati dai controlli; `punti scartati` indica quanti punti non avevano una soluzione unica. |
| `VERIFICA AUTOMATICA n \| per ...` | Due formule divergono in un punto: il controllo dà il valore giusto e Skynet tiene A, passa a B o le esclude entrambe. |
| `CONTROPROVA fallita ...` | La formula viola i controlli in alcuni punti casuali: quei punti diventano esempi e la ricerca riparte. |
| `NESSUNA SOLUZIONE \| motivo ...` | Budget esaurito (`tempo`, `stati`, `completamenti`), `coda vuota` (nessuna formula entro 9 mosse) o `limite correzioni`. |
| `MEMORIA ...` | Salvataggi, cancellazioni, nuovi moduli appresi. |

Stati della soluzione: `superata` (passa esempi, verifica e prova, oppure la controprova dei controlli), `senza prova finale` (nessun dato di prova e nessun controllo), `respinta esempi|verifica|prova` (fallisce in Python o in C su quella sezione), `respinta controllo` (la controprova fallisce anche dopo le ripartenze).

Con i controlli la riga `controprova` della soluzione dice su quanti punti casuali è stata provata e se è stata superata.

La nota della soluzione dice se sono state escluse alternative: `nessuna alternativa trovata entro il budget`, `domande esaurite` oppure `domande disattivate`.

Con `--json` ogni risposta è un oggetto JSON su una riga, con il campo `tipo` uguale a ok, errore, controllo, tentativo, autorisposta, domanda, controprova, soluzione, nessuna_soluzione, memoria, elenco.

## Cosa sa scrivere

Una sola espressione con da 1 a 4 ingressi double e risultato double. Le operazioni sono `+ - *`, `fmin`, `fmax`, `fabs`, `floor`, `sin`, il confronto `<` e la scelta `c ? a : b`; con `operazioni estese` anche `/` e `sqrt`. Non sa scrivere cicli, variabili locali, vettori, testo o strutture.

Divisione per zero e radice di un negativo: in C danno infinito o nan, mentre in Python sollevano un errore. Il controllo finale prova il codice Python con numeri Python veri, quindi un punto del genere fa respingere la soluzione. Al massimo 9 mosse per espressione (dalla 0.7.2; prima 7): ogni operazione, ingresso o costante è una mossa, e un modulo della memoria è una mossa sola più i suoi argomenti.

## Esempio con controllo

```
compito soluzione_x ingressi a b
controllo 2*risultato + a = b
domande 0
cerca
```

## Esempio con divisione

```
compito rapporto ingressi a b
controllo a*risultato = b
intervallo 1 10
operazioni estese
domande 0
cerca
```

## Esempio con domande

```
compito modulo ingressi x
esempio 0 -> 0
esempio 1 -> 1
esempio 2 -> 2
esempio 3 -> 3
domande 3
cerca
# Skynet: DOMANDA 1 | quanto deve valere il risultato per x=-1 ?
risposta 1
# ... altre domande ...
conferma
```
