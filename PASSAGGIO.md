# Skynet 0.7.5: note di passaggio (17/12/2026)

Per chi riprende il lavoro in un altro progetto. Qui sta quello che serve per capire dove siamo, cosa funziona, cosa è a metà e cosa fare attenzione. I dettagli sono in `CLAUDE.md` (stato e regole), `LEGGIMI.md` (descrizione), `LINGUAGGIO.md` (comandi) e `risultati/` (esperimenti).

## Cos'è
Prototipo che trova formule a partire da esempi o da regole (controlli), dialogando con un piccolo linguaggio a comandi. Motore preso da GENESI 1.9. Non è un modello linguistico. Limiti principali: da 1 a 4 ingressi (dalla 0.7.1), formule fino a 9 mosse senza aiuto (dalla 0.7.2, prima 7); con i «pezzi» (formule già imparate usate come mosse) le combina. Testato su compiti scritti da Claude, non su formule vere dell'utente.

## Struttura
- `skynet.py` (sessione e comandi), `finestra.py` / `Skynet.pyw` (finestra), `motore.py` (ricerca, classifica dei pezzi), `parallelo.py` (ricerca su più processi, nuovo nella 0.7), `scomposizione.py` (scomposizione a gradini, nuovo nella 0.7.3), `memoria.py`, `controllo.py`, `verifica.py`.
- File GENESI **da non modificare**: `nucleo13.py`, `nucleo14.py`, `memoria16.py`, `dati/rete13.npz` (SHA-256 nel LEGGIMI).
- `memoria_skynet.json`: **la memoria vera dell'utente** (dal 17/12/2026 ci entrano le formule confermate, con le regole di `CLAUDE.md`: copia di sicurezza prima, solo `stato superata`, prova prima su una copia); non svuotare né sovrascrivere; una sola sessione per file (nessun blocco).
- `test_skynet.py` (77 test, circa 139 s), `strumenti/` (harness degli esperimenti), `risultati/` (esiti `.jsonl` e relazioni), `esempi/`.
- Cartelle nascoste: `.librerie_terze\ELENCO_LIBRERIE.md` (registro librerie: l'unica di terzi è `numpy` 2.4.6) e `.copie\` (copie di sicurezza: 0.5.1, 0.6.4, 0.7.0, 0.7.1 e la memoria prima del 17/12/2026).

## Regole che valgono (dal CLAUDE.md globale dell'utente e dal progetto)
- **Niente rete.** Nessuna connessione a internet o servizi esterni. Controllato il 17/12/2026: nessun `socket`, `urllib`, `requests`, `http`, `smtp`, `ftplib` importati da file nostri (il modulo standard `multiprocessing` importa `socket` al suo interno, non usato; una misura: 0 connessioni TCP/UDP durante una ricerca a 4 processi).
- **Librerie di terzi:** niente slopsquatting/typosquatting; verificare il nome sul sito ufficiale, versione esplicita, dire all'utente cosa entra, aggiornare il registro in `.librerie_terze`.
- Non scrivere come verificato ciò che non lo è stato. Rispondere in italiano.

## Stato (cosa funziona, provato)
- **0.7.5**: condizioni se/allora: `se(condizione, A, B)` nei controlli; la scomposizione trova la soglia su un ingresso e cerca i rami a parte; formula `(x < s) ? A : B`. Prove: sui 6 compiti scritti prima 4/6 al primo giro, 6/6 dopo due correzioni; sui 4 compiti nuovi scritti dopo 3/4 al primo giro (un errore interno), 4/4 dopo la correzione; circa 7 s a compito con `tempo 60`; la serie della 0.7.4 resta 7/8 con le stesse formule e nessuna soglia trovata. 77 test. Limiti: solo con un controllo, soglia su un solo ingresso, una condizione semplice; i compiti di prova sono diventati casi di sviluppo (servono compiti veri dell'utente).
- **0.7.4**: scomposizione con termine misto (f = G(a) + H(b) + k*a*b, 2 ingressi) e motivo «completamenti» corretto nella ricerca parallela. Serie sul PC (7 compiti + toroide, 60 s, copia della memoria, `registro\2026-12-17_1700_scomposizione_074`): 7/8 superati; massa_tronco_cono ora risolto in 5,3 s come (((gradino(D) + gradino(d) + 0.261799*D*d) * rho) * h); lunghezza_cinghia resta senza soluzione, senza falsi successi. Tetto dei completamenti a 300M provato e scartato.
- **0.7.3**: scomposizione a gradini con un controllo (comando `scomponi`, predefinito sì; se non riesce, ricerca normale). 7 compiti della prova del 17/12 più il toroide, 60 s, copia della memoria a 12 formule (`registro\2026-12-17_1600_scomposizione_073`): 6/8 superati (potenza_taglio, tempo_tornitura, energia_totale chiusi in 5,0 s compresa la ricerca di alternative; volume_sfera_cava 7,4 s; momento_inerzia_tubo 15,6 s; volume_toroide 5,0 s), non risolti massa_tronco_cono (scomposto in ((gradino(D, d) * rho) * h), il gradino non si trova, poi ricerca normale ferma a 44,9 s) e lunghezza_cinghia (nessuna forma, ricerca normale, 21,5 s). Prima, nella prova a parte (`prova_scomposizione.py`, condizioni senza/fila): senza scomposizione 3/7, a gradini 5/7, nessun compito perso. Il parallelo a sotto-Skynet è stato provato e scartato.
- **0.7.2**: 9 mosse di serie (scelta dell'utente: sulle serie 4 compiti persi e 1 guadagnato, ricerca più lenta; in cambio formule fino a 9 mosse senza pezzi), limite al controllo «annidato» (con pezzi a 4 argomenti costava minuti), memoria vera con 5 formule nuove (12 in tutto). 67 test superati sul PC dell'utente. Dettagli in `CLAUDE.md`.
- **0.7.1**: la classifica riconosce la somma o differenza di due pezzi diversi (`motore.ipotesi_coppie`, parametro `coppie` di `classifica_pezzi`, solo con `accanto`); officina 4/5 contro 2/5 senza coppie, matematica 3/5 contro 2/5 (nessuno risolto da `base`), più `norma_con_scarto` risolto (2,1 s; prima mai); nessuna regressione; tempi uguali. Fino a 4 ingressi (`skynet.MAX_INGRESSI`). 66 test superati sul PC dell'utente il 17/12/2026. Dettagli in `CLAUDE.md` e `risultati/ESPERIMENTO-OFFICINA.md`.
- **0.7.0**: la ricerca di `usa automatico` va su 4 processi (senza pezzi / 3 / 6 / 2 pezzi più promettenti, vince la prima formula che passa i controlli). Attiva da sola con almeno 5 processori logici; comando `processi N` (1 = in sequenza); se i processi non partono torna da sola alla sequenza. `tempo` è tempo reale; negli esiti `cpu` è tempo reale e c'è `processi`.
- Risultati (compiti scritti da Claude, un esito per compito e condizione, ripetuti 3 volte per la parallela): officina 16/16 (la sequenza 13/16), matematica a 21 pezzi 29/30 (`norma_con_scarto` mai risolto); tempo reale mediano di ricerca da 4,7 a 1,2 s in matematica, circa uguale in officina.
- 62 test superati (Python 3.14.5, NumPy 2.4.6, Tk 8.6, senza gcc, Windows) il 17/12/2026.
- Altre prove fatte e **non adottate**: ridistribuire le quote di tempo (30/90 risolve i 3 compiti di officina ma con margine del 4%; il predefinito resta 40/70 per scelta dell'utente); fase «pezzo con identità esatta da solo» (`motore.FASE_PEZZO_ESATTO = False`); «girovaghi» (`parallelo.GIROVAGHI`, spento: 8 processi invece di 4 non danno vantaggi).
- Misura dei tempi: nell'harness `cpu` esclude le ricerche di alternative dopo la soluzione (rumore a gradini di ~2 s); gli esiti vecchi (`*_esiti_*` fino al 15) hanno la CPU con le verifiche e non sono confrontabili sui tempi.

## A metà (non fatto)
Niente a metà. La «somma o differenza di due pezzi diversi» è fatta (0.7.1).

## Attenzione in un progetto con più thread o processi
- **Avvio protetto.** Su Windows i processi di lavoro (`multiprocessing`, `spawn`) riimportano il programma principale: chi avvia Skynet **deve** avere `if __name__ == '__main__':` (come `Skynet.pyw`, `skynet.py`, `finestra.py`), altrimenti ogni processo di lavoro rilancia il programma (e aprirebbe una finestra). Non si può avviare la ricerca parallela da `python -` / script da standard input (errore `Invalid argument: '<stdin>'`; Skynet torna alla sequenza ma lo segnala solo nel `processi: 1` del risultato).
- **I processi di lavoro sono globali al processo Python** (`parallelo._squadre`, uno per numero di processi): **non c'è un blocco**, quindi due ricerche `usa automatico` contemporanee da thread diversi nello stesso processo si contenderebbero i processi (`Squadra.libero` non è thread-safe). Una ricerca alla volta per processo, oppure aggiungere un blocco (`threading.Lock`) intorno a `_parallela`. La finestra fa una ricerca alla volta (lavora in un thread solo).
- Chiusura: i processi di lavoro sono demoniaci e si fermano con l'uscita (`atexit` + `Sessione.chiudi()` / `parallelo.chiudi()`); se il programma viene ucciso brutalmente il comportamento dei processi di lavoro **non è stato provato** (dovrebbero uscire quando il tubo si chiude o finito il loro tempo): da controllare in Gestione attività.
- Il tempo reale vale per tutta la ricerca; con thread o processi già occupati la CPU libera può essere meno di 4 processori e il vantaggio sparire (provato solo su un PC da 12 processori logici, ricerca alla volta).
- La formula trovata dipende da chi arriva per primo: nelle prove stabile, ma 3 formule su 53 erano diverse (corrette) da quelle della sequenza.

## Come rifare le prove (dalla cartella del progetto, PowerShell)
```
py test_skynet.py
py strumenti\esperimento_officina.py prova risultati\officina_memoria_20_pezzi.json NUOVI.jsonl --lavori 1 --condizioni scuola_parallela4
py strumenti\esperimento_scuola.py prova risultati\scuola_memoria_21_pezzi.json NUOVI.jsonl --lavori 1 --condizioni scuola_parallela4
py strumenti\esperimento_scuola.py rapporto NUOVI.jsonl
```
Condizioni dell'harness: `base`, `scuola_quote_A_B` (sequenza con quote), `scuola_parallelaN` (N processi), `scuola_predefinita` (il predefinito di Skynet), `scuola_classifica_subito`, `scuola_girovaghiN`, `oracolo`. Con `--lavori 1` per misurare il tempo reale della parallela (più lavori fanno gareggiare i processi fra loro).

## Idee non fatte
Prodotto o rapporto di due pezzi; coppie con pezzi a 3 argomenti (oggi esclusi oltre 100 assegnazioni: probabile causa per `area_piu_cerchio`, da verificare); capire perché `tempo_totale_foro` (`tempo_taglio` + `giri_mandrino`, due pezzi a 2 argomenti) non è riconosciuto; escludere dalle coppie anche le assegnazioni che valgono −ingresso (`opposto_somma(x, 0)`); `delta_meno_scarto` e `ipotenusa_meno_scarto` non li risolvono nemmeno i pezzi scelti a mano (non è la classifica); provare su formule vere dell'utente, anche a 4 ingressi (la prova che conta di più: gli esercizi li abbiamo scritti noi); PC con meno di 5 processori; CPU e memoria totali con 4 processi (non misurate); provare il doppio clic su `Skynet.pyw` con una ricerca parallela (provato con script equivalenti e con la finestra in un test).
