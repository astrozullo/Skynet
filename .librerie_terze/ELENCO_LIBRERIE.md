# Registro delle librerie esterne di Skynet

Creato il 16/12/2026 per Skynet 0.5.1. Verificato di nuovo il 16/12/2026 per la 0.7.0 (ricerca su più processi, nuovo `parallelo.py`): nessuna libreria di terzi aggiunta, tolta o aggiornata; `parallelo.py` importa solo `os`, `atexit`, `multiprocessing` (con `multiprocessing.connection.wait`) e `time` (standard), più `numpy` e `motore` già presenti; i processi di lavoro sono processi Python locali che parlano con il principale con tubi del sistema (su Windows named pipe locali): nessun codice di rete scritto da noi (ricerca di `socket`, `urllib`, `requests`, `http`, `smtp`, `ftplib` in tutti i `.py`: nessuna occorrenza; il modulo standard `multiprocessing` importa però `socket` al suo interno, che Skynet non usa) e una misura con 4 processi di lavoro durante una ricerca ha mostrato 0 connessioni TCP/UDP (una sola misura). Prima: Verificato di nuovo il 16/12/2026 per la 0.6.2 (nuovo `usa automatico accanto`: nessuna libreria aggiunta, tolta o aggiornata, nessun codice di rete, hash GENESI invariati) e prima per la 0.6: nessuna libreria aggiunta, tolta o aggiornata; il nuovo file `strumenti/esperimento_scuola.py` importa solo `skynet`, `motore` (del progetto) e moduli standard (`json`, `os`, `sys`, `pathlib`, `concurrent.futures`, `tempfile`, `shutil`, `random`); `random` è nuovo nell'elenco standard; nessun codice di rete (ricerca di `socket`, `urllib`, `requests`, `http`, `smtp`, `ftplib` in tutti i `.py`: nessuna occorrenza). Va aggiornato a ogni libreria aggiunta, tolta o aggiornata (regola nel CLAUDE.md del progetto).
Cartella nascosta (attributo "nascosto") accanto al programma.

## 1. Librerie di terzi installate con pip

| Campo | Valore |
|---|---|
| Nome esatto | `numpy` |
| Versione in uso | 2.4.6 (installata sul PC dell'utente, Python 3.14.5, `%LOCALAPPDATA%\Programs\Python\Python314`) |
| Versioni provate | 2.4.6 (Windows, 14/12/2026, dall'utente), 2.5.3 e 2.5.5 (Linux, sandbox) |
| A cosa serve | Calcolo numerico: matrici e vettori della rete guida, valutazione delle formule, soluzione numerica dei controlli |
| Dove è usata | `nucleo13.py`, `motore.py`, `memoria.py`, `controllo.py`, `verifica.py`, `skynet.py`, `test_skynet.py`, `strumenti/esperimento_memoria.py` |
| Portata da altre | Nessuna: `pip show numpy` indica che NumPy non richiede altri pacchetti (`Requires:` vuoto) |
| Primo rilascio su PyPI | 1.0, 02/12/2006 |
| Numero di rilasci su PyPI | 154 voci (140 con file caricati, 9 prerelease), controllato il 16/12/2026. Ultima versione stabile 2.5.5; esiste la prerelease 2.6.0rc1 dell'08/12/2026, non usata |
| Autori | Travis E. Oliphant et al. (come da metadati PyPI e da quelli installati) |
| Repository | https://github.com/numpy/numpy (dai `project_urls` di PyPI); sito https://numpy.org |
| Licenza | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| Requisito dichiarato nel LEGGIMI | Python 3.10 o successivo |

### Controlli fatti
- **Nome:** `numpy` confrontato lettera per lettera con quello del sito ufficiale (numpy.org) e con la pagina PyPI https://pypi.org/pypi/numpy/json: identico. Nessuna variante con trattino, underscore, suffissi (`-utils`, `-lib`, `-python`) o "0" al posto di "o".
- **Autore e repository:** l'autore e `github.com/numpy/numpy` nei metadati PyPI coincidono con quelli dei metadati installati sul PC (`pip show numpy`, home page numpy.org).
- **Storia:** primo rilascio nel 2006, 154 voci, nessuna ritirata ("yanked") fra quelle controllate (ultima versione e 2.4.6). Coerente con un pacchetto molto diffuso: è richiesto da altri pacchetti già installati sul PC (astropy, scipy, scikit-learn, opencv-python-headless, …).
- **Rete nel codice di Skynet:** ricerca in tutti i `.py`/`.pyw` di `socket`, `urllib`, `requests`, `http`, `smtp`, `ftplib`: nessuna occorrenza. Skynet non contatta internet.

### Limiti dei controlli (cosa NON è stato verificato)
- Non è stato confrontato l'hash dei file di NumPy installati con quelli pubblicati su PyPI.
- Non è stato letto il codice di NumPy né i suoi script di installazione: NumPy era già installato e oggi non è stato installato né aggiornato.
- Non ho controllato il numero di download né la storia dei commit su GitHub.
- Non ho verificato che la versione 2.4.6 installata sul PC provenga da PyPI (la data di caricamento su PyPI, 18/05/2026, esiste, ma l'installazione locale non è stata confrontata).
- Il controllo di rete riguarda solo il codice di Skynet, non quello di NumPy.

## 2. Librerie standard di Python (nessuna installazione, parte di Python)

`argparse`, `ast`, `atexit`, `collections`, `concurrent.futures`, `ctypes`, `datetime`, `functools`, `hashlib`, `heapq`, `importlib`, `itertools`, `json`, `math`, `multiprocessing`, `os`, `pathlib`, `queue`, `random`, `re`, `shutil`, `subprocess`, `sys`, `tempfile`, `threading`, `time`, `tkinter`, `traceback`, `unittest`.

Attenzione a due:
- `subprocess` (`verifica.py:93`) lancia solo `gcc` in locale per il controllo in C; non apre connessioni.
- `tkinter` (Tk 8.6 sul PC) serve solo per la finestra.

Elenco ricavato leggendo gli `import` con il modulo `ast` di Python; non vede eventuali importazioni costruite a runtime.

## 3. Programmi esterni facoltativi (non sono librerie Python)

| Programma | Uso | Stato |
|---|---|---|
| `gcc` (MinGW-w64) | Controllo finale del codice in C | **Non installato sul PC** il 16/12/2026: il controllo in C viene saltato e la soluzione lo dichiara |

## 4. Codice di altri portato nel progetto (non è una libreria installata)

Dal pacchetto **GENESI 1.9** (`GENESI-1.9-Gemini.zip`), copiati senza modifiche. SHA-256 dei file in `F:\skynet` ricalcolato il 16/12/2026: coincide con l'inizio dichiarato nel LEGGIMI. Gli originali non sono qui, quindi il confronto è con quanto scritto nel LEGGIMI, non con i file di origine.

| File | SHA-256 (inizio) |
|---|---|
| `nucleo13.py` | f61657d515df6e59 |
| `nucleo14.py` | 98ff67da5f471006 |
| `memoria16.py` | 7cdd97762dccea17 |
| `dati/rete13.npz` | 07cba4ad41ca59cb |

Gli strumenti in `strumenti/` importano inoltre moduli GENESI che **non sono nella cartella**: `banco16`, `banco17`, `banco19`, `lezioni15`, `motore19`, `prova13`, `sonno13`. Servono la cartella `fase0` completa di GENESI; senza, questi due script non partono. Questi moduli non sono stati esaminati.

**0.6.4 (16/12/2026):** nessuna libreria aggiunta, tolta o aggiornata (solo numpy 2.4.6). Nessun codice di rete aggiunto (controllo: nessun import di socket, urllib, requests, http, smtplib, ftplib, ssl, asyncio, xmlrpc, telnetlib).
