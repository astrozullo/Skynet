# Skynet 0.7.9

Prototipo che trova formule a partire da esempi, dialogando tramite un piccolo linguaggio a righe (vedi `LINGUAGGIO.md`), da terminale o da una finestra minima. Il motore è quello di GENESI 1.9. L'italiano resta fuori dal programma: lo traduce Claude in comandi Skynet, e poi traduce le risposte.

## Cosa viene da GENESI 1.9

Copiati senza modifiche (SHA-256 uguali agli originali del pacchetto GENESI-1.9-Gemini.zip):

| File | SHA-256 (inizio) |
|---|---|
| `nucleo13.py` | f61657d515df6e59 |
| `nucleo14.py` | 98ff67da5f471006 |
| `memoria16.py` | 7cdd97762dccea17 |
| `dati/rete13.npz` | 07cba4ad41ca59cb |

- `motore.correggi` è `motore19.correggi` con un solo cambiamento: libreria e rete arrivano come parametri invece di essere lette da file fissi.
- `dati/moduli_base.json` contiene i 6 moduli unari di `memoria13.json` e i 6 a più argomenti di `memoria16.json`.
- Con `memoria base` Skynet usa esattamente la libreria della modalità "mista" di GENESI 1.9.

## Cosa è nuovo

1. **Linguaggio a comandi** (`skynet.py`): compiti, esempi, verifica, prova, impostazioni, uscita testuale o JSON.
2. **Domande all'utente** (`motore.cerca_diversa`, `motore.sonde`): trovata una formula, Skynet cerca una seconda formula che spieghi gli stessi dati ma dia un risultato diverso su un punto semplice (interi, metà, quarti). Se la trova, chiede il risultato giusto in quel punto. La risposta diventa un esempio. È la stessa ricerca di `nucleo14.cerca14`, con un criterio di accettazione diverso.
3. **Memoria che cresce** (`memoria.py`): solo le formule confermate con `conferma` entrano in `memoria_skynet.json`. Ci sono tre livelli:
   - riuso diretto di una formula confermata che supera tutti i dati;
   - moduli di base di GENESI;
   - moduli appresi, cioè frammenti presenti in almeno 2 soluzioni confermate, estratti con le regole di `sonno13.frammenti` e `memoria16.schemi`, fino a 6 unari e 3 per arità.
4. **Semplificazione esatta** delle formule (x+0, x-0, x*1, operazioni fra costanti), sempre ricontrollata su tutti i dati.
5. **Controllo finale** in Python e, se `gcc` è presente, in C compilato, come `risolvi19.verifica`.
6. **Finestra minima** (`finestra.py`, `Skynet.pyw`): casella per i comandi, risposte colorate, campo per rispondere alle domande, pulsante per copiare tutto. Usa tkinter, che fa parte della libreria standard di Python. La ricerca gira in un thread separato, quindi la finestra resta reattiva.
7. **Controlli al posto delle soluzioni** (`controllo.py`, comandi `controllo` e `intervallo`): si scrive la regola che il risultato deve rispettare (per esempio `2*risultato + a = b`). Skynet ricava da solo esempi e verifiche risolvendo l'equazione numericamente, decide da solo fra le alternative e prima di rispondere fa una controprova su 2000 punti casuali. È l'idea "proprietà al posto di esempi" della sezione 12 dell'ipotesi iniziale di GENESI. Le espressioni sono lette con il modulo `ast` di Python e una lista bianca: non si può eseguire codice.
8. **Operazioni estese facoltative** (dalla 0.4, comando `operazioni estese`): divisione `/` e radice `sqrt`. I file di GENESI restano invariati: le due operazioni si aggiungono in coda alla tabella delle operazioni di `nucleo13`, e la grammatica base (`motore.MultiBase`) le toglie, così le mosse e il loro ordine restano quelli di GENESI. La modalità estesa usa una copia generica di `cerca14` (`motore.cerca`, verificata identica all'originale su 30 casi) con uno stato che tollera divisioni per zero e radici di negativi nelle sonde (`motore.StatoEsteso`).
9. **Pezzi** (dalla 0.5, comando `usa`): una formula confermata diventa una mossa sola nei compiti successivi, anche se ripete gli argomenti o contiene costanti (i moduli di GENESI non lo permettono). È il principio "ogni routine verificata diventa una nuova mossa" della sezione 2 dell'ipotesi iniziale. La formula si mostra in forma composta e il codice C/Python contiene le funzioni dei pezzi; il controllo finale prova il codice così com'è consegnato. Senza `usa` la grammatica non cambia.
10. **Scuola: pezzi scelti da Skynet** (dalla 0.6, comando `usa automatico`): se la ricerca senza pezzi non trova nulla, Skynet ordina i pezzi della memoria per quanto il risultato dipende da loro e riprova con i 3 migliori, poi con fino a 6. Non serve dire quale pezzo usare. Dove la ricerca semplice basta, non cambia nulla. Misure e limiti in `risultati/ESPERIMENTO-SCUOLA.md`.
11. **Ricerca su più processori** (dalla 0.7, `parallelo.py`, comando `processi`): la ricerca di `usa automatico` prova insieme, in 4 processi, senza pezzi / 3 pezzi / 6 pezzi / 2 pezzi, e vince la prima formula che passa i controlli. Si attiva da sola se il PC ha almeno 5 processori logici; `processi 1` torna alla ricerca in sequenza. Il tempo è tempo reale. I processi di lavoro sono processi Python locali (nessuna rete) e finiscono quando finisce Skynet. Misure in `risultati/ESPERIMENTO-OFFICINA.md` (officina 16/16 contro 13/16, matematica 29/30 uguale; tempo mediano della ricerca in matematica da 4,7 a 1,2 s). Compiti scritti da chi ha scritto il programma, un solo corso per serie.
12. **Coppie di pezzi e 4 ingressi** (dalla 0.7.1): la classifica di `usa automatico` riconosce il risultato uguale alla somma o differenza di due pezzi diversi (per esempio `ipotenusa(a, b) + scostamento(a, c)`) e li mette in cima; un compito può avere fino a 4 ingressi. Misure in `risultati/ESPERIMENTO-OFFICINA.md`.
13. **9 mosse e memoria vera** (dalla 0.7.2): una formula può avere fino a 9 mosse senza pezzi (prima 7, come GENESI). `memoria_skynet.json` è la memoria vera: le formule confermate ci entrano e diventano pezzi per i compiti dopo (per esempio la massa di un anello, circa 13 mosse, si trova in 13 s con due pezzi imparati prima).
14. **Scomposizione a gradini** (dalla 0.7.3, `scomposizione.py`, comando `scomponi`): con un controllo Skynet prova da solo a spezzare il problema in parti più piccole (per esempio il volume del toroide in R per un gradino in r) e cerca ogni parte da sola; se non ci riesce fa la ricerca normale. Sui 7 compiti di prova più il toroide: 6/8 nella 0.7.3 (senza scomposizione 3/7 sui 7); dalla 0.7.4 riconosce anche il termine misto (f = G(a) + H(b) + k*a*b con 2 ingressi) e arriva a 7/8, compreso il tronco di cono.
15. **Condizioni se/allora** (dalla 0.7.5): nei controlli si può scrivere `se(condizione, A, B)` (per esempio `se(q > 100, 0.8*q*p, q*p)`); la scomposizione trova da sola la soglia su un ingresso, cerca i due rami a parte e scrive la formula a tratti `(q < 100) ? A : B`. Primo passo verso la logica. Solo con un controllo e solo soglie su un ingresso (non `a > b`, non dagli esempi). Prove: sui 6 compiti scritti prima 4/6 al primo giro, 6/6 dopo due correzioni; sui 4 compiti nuovi scritti dopo 3/4 al primo giro (un errore interno), 4/4 dopo la correzione; circa 7 s a compito con `tempo 60`; la serie della 0.7.4 resta 7/8 con le stesse formule e nessuna soglia trovata (`risultati/CRITERI_CONDIZIONI.md`, compiti scritti da Claude).
16. **Soglie fra due ingressi e dagli esempi** (dalla 0.7.6): con un controllo la soglia può essere fra due ingressi (`se(p > q + 2, ...)` diventa `((q + 2) < p) ? ... : ...`); senza controllo, se la ricerca normale fallisce, Skynet ricava la soglia dagli esempi (ordinati per un ingresso o per la differenza fra due), dice fra quali valori sta e sceglie il decimale più corto. Prove: fra due ingressi con un controllo 3/3 (al primo giro 0/3, corretto un difetto); dagli esempi 3/4 con la soglia e il quarto (franchigia) risolto dalla ricerca normale senza se, giusto per r >= 0; serie vecchie invariate (`risultati/CRITERI_SOGLIE_076.md`, compiti scritti da Claude).
17. **Lo studente** (dalla 0.7.7, `studente.py`, `regolazioni.py`, comandi `studia` e `regolazioni`): Skynet prova da solo a cambiare alcune sue manopole (quote di tempo, mosse, tetto dei completamenti, margini della classifica, parametri della soglia, ricetta della ricerca parallela), una per giro e dentro limiti fissi. Misura la candidata sul banco (25 compiti già salvati, copia della memoria) e la tiene solo se è migliore secondo criteri scritti prima (`risultati/CRITERI_STUDENTE.md`), senza perdere compiti sulla riserva (`studente/riserva.sky`, 12 compiti mai usati per sviluppare) e con tutti i test superati; la vecchia va in archivio (le ultime 5) e torna da sola se la nuova peggiora. Non tocca il codice, i file GENESI né la memoria vera. Primi 3 giri di prova (in una cartella a parte): nessuna candidata adottata (nessun guadagno), circa 5 minuti a giro dopo il primo.

18. **Polinomi dagli esempi** (dalla 0.7.8, `polinomi.py`, comando `polinomi`): un meccanismo generale invece di una forma per volta. Skynet prova se il risultato è un polinomio degli ingressi (fino al grado 4) o, con `operazioni estese`, un rapporto di polinomi o una radice; ricava i coefficienti con i minimi quadrati, li tiene solo se tornano esatti e li riconosce come frazioni semplici delle costanti date o di pi greco (con la sola 3.14159 trova il volume della calotta `h*h*(3*r - h)*3.14159/3`). Con un controllo viene per primo (centesimi di secondo); senza, solo se la ricerca normale fallisce. Sulla riserva scritta prima (`risultati/RISERVA_POLINOMI.sky`): 11/11 dentro la famiglia, nessuna formula falsa fuori. Dettagli in `risultati/CRITERI_POLINOMI.md`.

19. **Assiomi, la libreria delle cose certe** (dalla 0.7.9, `assiomi.py`, `assiomi_skynet.json`, comando `assiomi`): separata dai moduli di GENESI e dalla memoria. 30 voci iniziali (aree e volumi classici, identità, fisica, officina, conversioni), ognuna con fonte, unità, campo valido e valori noti; `py assiomi.py` le ricontrolla tutte (formula contro un testo scritto a parte, con prova esatta dove si può e pi trattato come simbolo, unità, valori noti, nessuna coincidenza con i compiti di prova). Skynet le usa per riconoscere subito un compito (qualunque ordine degli ingressi, a meno di un fattore costante; 1 per i prodotti semplici) e come pezzi. Alla `conferma` una formula entra da sola come certa se viene da un controllo `risultato = ...` e supera la prova esatta con frazioni; con radici o pi greco entra come candidata. Dettagli in `LINGUAGGIO.md`, «Assiomi».

## Requisiti

- Python 3.10 o successivo.
- NumPy. Verificato su PyPI il 14/12/2026: pacchetto `numpy`, 154 release dal 2006-12-02, ultima 2.5.5, sorgente github.com/numpy/numpy.
- Facoltativo: `gcc` per il controllo in C. Su Windows serve MinGW-w64 nel PATH; senza, il controllo C viene saltato e la soluzione lo dichiara.

Installazione su Windows: `py -m pip install numpy`

## Uso

```
doppio clic su Skynet.pyw         # finestra (oppure: py finestra.py)
py skynet.py                      # dialogo nel terminale: incolla i comandi, copia le risposte
py skynet.py esempi\modulo.sky    # esegue un file di comandi
py skynet.py --json ...           # una risposta JSON per riga
py skynet.py --memoria altra.json # file di memoria diverso
```

Flusso con Claude: descrivi a Claude in italiano cosa vuoi, lui ti dà le righe da incollare, tu gli incolli l'uscita di Skynet e lui te la spiega.

## Verifiche eseguite (14/12/2026)

Ambiente: Linux x86_64, Python 3.13.18, NumPy 2.5.3, gcc 13.3.0.

Prova su Windows fatta dall'utente il 14/12/2026 (Python 3.14.5, NumPy 2.4.6, PowerShell 5.1, senza gcc): 14 test superati, compreso quello della finestra. Il dialogo sullo scostamento ha dato le stesse 3 domande e la stessa soluzione che su Linux; `conferma` e `mostra memoria` funzionano, e una seconda `conferma` con lo stesso nome sostituisce la precedente.

- `python test_skynet.py`: 33 test superati con Python 3.12.3, Tk 8.6 e NumPy 2.5.5 sotto display virtuale, compreso il test della finestra. Con Python 3.13.18 (senza tkinter) passano i 32 test non grafici, anche simulando un orologio CPU a scatti.
- Operazioni estese, compiti nuovi (con controllo, senza domande): a·x = b → `b / a`; a·x + b = c → `(c - b) / a`; x² = a con x ≥ 0 → `sqrt(a)`; resistenze in parallelo 1/R = 1/r1 + 1/r2 → `r1 / ((r1 / r2) + 1)`. Tutti con controprova superata, 3-4 s ciascuno. Con operazioni base a·x = b non si risolve.
- Pezzi (0.5), con `memoria base` per escludere il riuso: ipotenusa senza pezzi nessuna soluzione in 10 s, con il pezzo `somma_quadrati` trovata in 1,1 s (`sqrt(somma_quadrati(p, q))`); secondo grado x² + bx + c = 0 senza pezzi nessuna soluzione in 10 s, con la catena discriminante, numeratore trovata in 1,1 s (`numeratore(b, c) * 0.5`, cioè (√(b² − 4c) − b) / 2).
- Formula risolutiva generale a·x² + b·x + c = 0 (0.5.1, `esempi/secondo_grado_generale.sky`): costruita in 6 pezzi trovati da Skynet (quattro_ac, delta, radice_delta, numeratore, mezzo_numeratore, radice), circa 2-3 s ciascuno, 15 s in tutto; risultato `mezzo_numeratore(a, b, c) / a`, cioè (−b + √(b² − 4ac)) / (2a), controprova superata. Con un passo da 7 mosse (`sqrt(delta(a, b, c)) - b`) la ricerca non ci arriva in 10 s: spezzato in due passi da 5 e 6 mosse, sì.
- Scuola (0.6, 16/12/2026), Windows, Python 3.14.5, NumPy 2.4.6, senza gcc: `test_skynet.py` 41 test superati (8 nuovi). Esperimento `risultati/ESPERIMENTO-SCUOLA.md`: su 8 compiti nuovi che richiedono pezzi, senza `usa automatico` 1 riuscito, con `usa automatico` 8 con 11 pezzi in memoria e 7 con 21, con i pezzi scelti a mano 8; con ordine casuale dei pezzi 24 su 48 in tutto. I 4 compiti che non richiedono pezzi non cambiano. Un solo esito per condizione, compiti scritti da chi ha scritto anche il programma: non è una prova statistica. Il compito fallito richiede un argomento composto (`somma_quadrati(p + p, q)`) che la classifica non prova.
- Pezzo accanto a un ingresso (0.6.2, 16/12/2026): `test_skynet.py` 49 test superati. `usa automatico` (con la classifica «accanto», predefinita) risolve `ipotenusa(a, b) - a` e i casi simili: su 5 compiti scritti per questo caso 5/5 (senza: 2/5 con 11 pezzi, 1/5 con 21). Una prima versione peggiorava altri casi (con 21 pezzi 2/5 contro 4/5 su 5 compiti scritti dopo l'idea): il motivo era il rumore, perché le ipotesi provate sono molte di più. Con la soglia «dipendenza quasi perfetta» non è peggiore in nessuna serie, ma su 5 compiti nuovi scritti prima di provarla pareggia (4/5 e 5/5), quindi non è provato che aiuti fuori dai casi per cui è stato scritto. Reso predefinito il 16/12/2026 su richiesta dell'utente, perché non peggiora in nessuna serie. Un solo esito per compito, compiti scritti da chi ha scritto il programma: non è una prova statistica.
- Scuola con argomenti composti (0.6.1, 16/12/2026): `test_skynet.py` 44 test superati. Sui compiti di sviluppo `usa automatico` risolve 8/8 con 11 pezzi e 8/8 con 21 (prima 8/8 e 7/8), ma la modifica è stata decisa dopo aver visto un fallimento, quindi non è una prova pulita. Su 7 compiti di riserva (tre si risolvono anche senza pezzi, quindi contano 4): senza pezzi 0/4, `usa automatico` 3/4, pezzi scelti a mano 4/4, ordine casuale 0/4 e 1/4.
- Esperimento sulla memoria (0.5): vedi `risultati/ESPERIMENTO-MEMORIA.md`. Su 100 compiti nuovi con 3 ripetizioni, la memoria non aumenta i successi; i moduli di base fanno provare 2,7 volte le formule, quelli appresi 1,7 volte.
- Costo delle operazioni estese sul banco storico GENESI (48 casi, uno ogni 5, budget 10 s, una esecuzione): base 47 risolti, CPU totale 17,2 s; estese 46 risolti, CPU totale 34,9 s. Perso il caso 205 (risolto in 6,5 s con le base, tempo esaurito con le estese), nessun guadagno: quei compiti non usano divisione né radice.
- Finestra provata sotto display virtuale: stesso dialogo del terminale (3 domande, soluzione, salvataggio), finestra mai bloccata oltre 0,06 s durante 3 s di ricerca. Coprono correzione, domande, isolamento della prova, budget, conflitti, formati, nomi nel codice, memoria e semplificazione.
- `python strumenti/equivalenza_genesi.py CARTELLA_FASE0 24` (rieseguito sulla 0.5.1): su 24 casi del banco storico di GENESI 1.9 (uno ogni 10), Skynet con `memoria base` e `motore19.correggi` danno risultati identici in formula, passi, motivo di arresto, stati e completamenti. Serve la cartella `fase0` completa di GENESI.

## Modifiche

- 0.6.3: la classifica di `usa automatico` riconosce anche il pezzo usato due volte con argomenti diversi (somma o differenza) e il pezzo annidato in sé, con identità esatte sui valori (`motore.ipotesi_ripetute`); 4 test nuovi (53 in tutto). Esperimento `risultati/ESPERIMENTO-OFFICINA.md`: sui compiti di officina che richiedono pezzi 7 su 10 contro 0/10, 5/10, 0/10, 0/10 con ordini casuali. Costa circa 1 s in più per compito. Nessuna libreria aggiunta, nessun codice di rete.
- 0.7.0 (17/12/2026): la ricerca di `usa automatico` va su più processori (`parallelo.py`, comando `processi`; vedi punto 11 sopra e `LINGUAGGIO.md`). `Skynet.pyw` ha la protezione `__main__`. 62 test (6 nuovi in `TestParallelo`). Provata integrata: officina 16/16, matematica a 21 pezzi 29/30, come nella prova a parte. Nessuna libreria aggiunta; `multiprocessing` standard, nessuna connessione di rete scritta da noi (il modulo importa `socket` al suo interno, non usato). Copia di sicurezza della 0.6.4 in `.copie\skynet_0.6.4_prima_di_parallelo.zip`.
- 0.7.1 (17/12/2026): coppie di pezzi diversi nella classifica (`motore.ipotesi_coppie`, punto 12) e fino a 4 ingressi (`skynet.MAX_INGRESSI`). 66 test (4 nuovi). Serie: officina 4/5 contro 2/5 senza coppie, matematica 3/5 contro 2/5 (nessuno risolto da `base`), più `norma_con_scarto` risolto (2,1 s; prima mai), nessuna regressione. Nessuna libreria aggiunta, nessun codice di rete. Copia di sicurezza della 0.7.0 in `.copie\skynet_0.7.0_prima_di_coppie.zip`.
- 0.7.6 (18/12/2026): soglie fra due ingressi (`scomposizione.soglia_relativa`, vincoli delle parti) e dagli esempi (`Sessione.prova_tratti_esempi`, `skynet.TRATTI_ESEMPI`); punto 16. 81 test (4 nuovi). Copia di sicurezza della 0.7.5 in `.copie\skynet_0.7.5_prima_di_soglie_esempi.zip`. Nessuna libreria aggiunta, nessun codice di rete.
- 0.7.5 (17/12/2026): condizioni se/allora (`se(...)` in `controllo.py`; `scomposizione.trova_soglia`, `fissa_soglie`, dominio delle parti; `Sessione._risolvi_albero`; punto 15). 77 test (4 nuovi). Copia di sicurezza della 0.7.4 in `.copie\skynet_0.7.4_prima_di_condizioni.zip`. Nessuna libreria aggiunta, nessun codice di rete.
- 0.7.4 (17/12/2026): termine misto nella scomposizione; motivo «completamenti» corretto (`parallelo.motivo_complessivo`); tetto dei completamenti a 300M provato e non adottato. 73 test (2 nuovi). Copia di sicurezza della 0.7.3 in `.copie\skynet_0.7.3_prima_di_misto.zip`.
- 0.7.3 (17/12/2026): scomposizione a gradini (`scomposizione.py`, `Sessione.prova_scomposizione`, comando `scomponi`; punto 14 e `LINGUAGGIO.md`). 71 test (4 nuovi). Copia di sicurezza della 0.7.2 in `.copie\skynet_0.7.2_prima_di_scomposizione.zip`.
- 0.7.2 (17/12/2026): `motore.MOSSE = 9` (sulle serie di prova 4 compiti persi e 1 guadagnato rispetto a 7, ricerca più lenta: scelta dell'utente per avere formule più lunghe senza pezzi); `motore.MAX_COMBINAZIONI_ANNIDATO` (la classifica con pezzi a 4 argomenti passava da 217 a 4,6 s); 67 test. Memoria vera con 5 formule nuove. Nessuna libreria aggiunta, nessun import nuovo. Copia di sicurezza della 0.7.1 in `.copie\skynet_0.7.1_prima_di_mosse9.zip`.
- 0.6.4: la classifica di `usa automatico` si calcola solo dopo il fallimento della ricerca semplice (prima costava circa 1 s a ogni ricerca); il tempo della classifica non si toglie dal tempo di ricerca. Provata e lasciata spenta (`motore.FASE_PEZZO_ESATTO`) una fase che prova da solo il pezzo con identità esatta: nessun compito in più e una regressione. 56 test. Nessuna libreria aggiunta, nessun codice di rete.
- 0.6.2: `usa automatico` considera anche i pezzi «accanto a un ingresso» (predefinito; `usa automatico diretto` dà l'ordine della 0.6.1): la classifica prova anche l'ipotesi «risultato = pezzo + - * / un ingresso» (`motore.bersagli_accanto`), e conta solo se l'ipotesi è quasi perfetta (dipendenza a meno di 0,02 dal massimo possibile), altrimenti l'ordine è quello della 0.6.1. 5 test nuovi (49 in tutto), `usa automatico diretto` e il predefinito nuovo coperti da `test_comandi`, nessuna libreria aggiunta, nessun codice di rete. Risultati misti, vedi sotto e `risultati/ESPERIMENTO-SCUOLA.md`.
- 0.6.1: la classifica dei pezzi di `usa automatico` prova anche un argomento composto per pezzo (foglia op foglia con `+ - *`, per esempio `p + p`), con calcolo vettoriale (21 pezzi in circa 0,05 s); a parità di punteggio vengono prima gli argomenti semplici. 3 test nuovi (44 in tutto). Prova su 7 compiti di riserva scritti prima: vedi `risultati/ESPERIMENTO-SCUOLA.md`.
- 0.6: `usa automatico` (pezzi scelti da Skynet: `motore.dipendenza`, `classifica_pezzi`, `piano_scuola`, `correggi_scuola`); `usa nessuno` lo spegne; `mostra compito` lo indica; il compito ricorda i pezzi che avevano funzionato e li riprova per primi se la ricerca riparte; esperimento `strumenti/esperimento_scuola.py` (non richiede GENESI); 8 test nuovi; esempio `esempi/scuola.sky`. Nessuna libreria aggiunta. Senza `usa automatico` il comportamento è quello della 0.5.1.
- 0.5.1: corretto un difetto dei pezzi: un pezzo con radice o divisione, usato in un compito con operazioni base, guastava l'ordine della ricerca (valori non numerici nelle stime); ora in quel caso si usa lo stato robusto. La controprova controlla tutti i punti senza risultato numerico (prima solo i primi 1000).
- 0.5: pezzi (`usa`); controprova che riconosce i punti senza soluzione; semplificazioni dei valori assoluti inutili; codice C su più righe; esperimento sulla memoria (`strumenti/esperimento_memoria.py`).
- 0.4: operazioni estese facoltative (`operazioni estese`: divisione e radice quadrata); scrittura C/Python che le comprende; controllo Python con numeri Python veri; semplificazioni dei segni.
- 0.3: controlli (`controllo`, `intervallo`), esempi generati, verifiche automatiche, controprova con ripartenza; corretto "errori in verifica 0" mostrato nel riuso senza dati di verifica.
- 0.2: finestra minima (`finestra.py`, `Skynet.pyw`); un errore imprevisto viene mostrato come ERRORE senza chiudere la sessione.
- 0.1.1: `tempo` e `tempo domanda` accettano da 0.1 s in su; il test del budget usa un compito lungo. Su Windows il test con 1 microsecondo falliva perché il tempo CPU avanza a scatti e la ricerca finiva prima del primo scatto.

## Limiti

- Sono gli stessi di GENESI 1.9 (una sola espressione, nessun ciclo; al massimo 9 mosse dalla 0.7.2, GENESI ne prevedeva 7; divisione solo con `operazioni estese`), ma con da 1 a 4 double dalla 0.7.1 (GENESI ne prevedeva da 1 a 3). Ogni ingresso usato costa almeno una mossa, quindi con 4 ingressi resta poco spazio senza pezzi. Con 4 ingressi le domande costano circa 0,8 s in più.
- Le domande controllano solo punti semplici e una coda di punti casuali. Un'alternativa che differisce altrove non viene trovata. "Nessuna alternativa entro il budget" non dimostra che la formula sia unica.
- La memoria aiuta sui compiti costruiti con frammenti già confermati. È lo stesso effetto circolare visto nel banco GENESI, quindi non è ancora una prova dell'utilità della memoria su problemi nuovi.
- Operazioni estese: con 9 mosse al massimo (dalla 0.7.2) restano fuori formule più lunghe, per esempio la formula delle equazioni di secondo grado; con 9 mosse la ricerca è più lenta e nelle serie di prova alcuni compiti risolti a 7 mosse finiscono il tempo. La rete guida è quella di GENESI, addestrata senza divisione e radice.
- Controlli: l'equazione deve avere una sola soluzione in ogni punto (altrimenti serve una condizione) e Skynet la cerca fra -1000000 e 1000000. Le soluzioni doppie che toccano lo zero senza attraversarlo vengono trovate solo se cadono sui punti della griglia. La controprova su 2000 punti casuali riduce il rischio, ma non è una dimostrazione. Con molte verifiche automatiche una ricerca può durare diverse decine di secondi.
- Scuola (`usa automatico`): la classifica prova ingressi, costanti e un solo argomento composto per pezzo (foglia op foglia con `+ - *`); argomenti più complessi, divisioni, radici o più composti insieme non sono provati. Un pezzo che serve accanto ad altri ingressi (per esempio `ipotenusa(a, b) - a`) finisce in basso nella classifica (posto 11 su 21): `usa automatico` lo risolve dalla 0.6.2 (ipotesi «pezzo ⊕ ingresso» solo se quasi perfetta; `usa automatico diretto` dà l'ordine vecchio). Se la ricerca semplice è l'unica a poter riuscire ma richiede più del 40% del tempo, la scuola la interrompe: non è successo nei compiti provati, ma questo caso non è stato misurato. Provata solo con 11 e 21 pezzi in memoria. Coppie di pezzi (0.7.1): solo somma e differenza, solo pezzi con al più 100 assegnazioni di argomenti (i pezzi a 3 argomenti di solito sono esclusi), solo argomenti semplici.
- Polinomi (0.7.8): solo polinomi fino al grado 4, rapporti con denominatore fino al grado 2 e loro radici; niente funzioni trigonometriche, esponenziali o tratti. Senza controllo servono più esempi delle incognite (13 per il grado 3 in 2 ingressi). Una formula vera fatta di un prodotto per una radice viene scritta espansa. Le formule trovate così non usano i pezzi della memoria.
- Assiomi (0.7.9): la prova esatta vale solo per `+ - * /` e potenze intere; «certa» vuol dire uguale alla regola data, non che la regola sia giusta. Un fattore costante lungo (3.14159 al posto di pi) dà formule meno leggibili (`0.999999155 * superficie_cilindro(r, h)`). La libreria non ha blocchi, come la memoria.
- Il file di memoria non ha blocchi: va usata una sola sessione Skynet alla volta per file.

## File

| File | Ruolo |
|---|---|
| `skynet.py` | Interprete dei comandi, dialogo, uscita |
| `finestra.py`, `Skynet.pyw` | Finestra minima e avvio con doppio clic |
| `controllo.py` | Lettore sicuro dei controlli, soluzione numerica, controprova |
| `motore.py` | Ricerca con correzione, ricerca dell'alternativa, sonde, semplificazione |
| `memoria.py` | Memoria che cresce |
| `assiomi.py`, `assiomi_skynet.json` | Libreria degli assiomi (cose certe), verifica e promozione |
| `test_assiomi.py` | Test della libreria degli assiomi |
| `verifica.py` | Codice C/Python e controllo finale |
| `nucleo13.py`, `nucleo14.py`, `memoria16.py` | Nucleo GENESI 1.9, invariato |
| `dati/rete13.npz`, `dati/moduli_base.json` | Rete guida e moduli di GENESI |
| `test_skynet.py` | Test |
| `strumenti/equivalenza_genesi.py` | Confronto con GENESI 1.9 |
| `strumenti/esperimento_memoria.py` | Esperimento: la memoria serve su compiti nuovi? |
| `strumenti/esperimento_scuola.py` | Esperimento: i pezzi scelti da Skynet servono su compiti nuovi? (senza GENESI) |
| `risultati/` | Rapporti e dati degli esperimenti sulla memoria e sulla scuola, memorie temporanee usate |
| `esempi/*.sky` | File di comandi di esempio |
