# Cruscotto Skynet (sola lettura)

File: `cruscotto.py` e `Cruscotto.pyw`, da copiare nella cartella di Skynet (accanto a `skynet.py`).
Solo libreria standard di Python (tkinter, json, re, pathlib, datetime): nessun pacchetto da installare, nessuna connessione di rete, nessuna scrittura su file. Non importa `skynet.py` né `motore.py`.

## Avvio
Doppio clic su `Cruscotto.pyw`, oppure `py cruscotto.py [--registro CARTELLA] [--memoria FILE]`.
Predefiniti: `registro\` e `memoria_skynet.json` accanto al file. Ricontrolla la cartella ogni 3 s.

## Regola per Claude: come salvare un lavoro nel registro
Per ogni lavoro, due file con lo stesso nome nella cartella `registro\`:

1. `registro\AAAA-MM-GG_HHMM_nome.sky`: i comandi. Prima di ogni `compito` scrivere la richiesta dell'utente:
   ```
   # richiesta: Trovami la diagonale di un rettangolo dati i due lati.
   compito diagonale ingressi a b
   ...
   cerca
   ```
2. L'uscita JSON, dalla cartella di Skynet:
   ```
   py skynet.py --json registro\AAAA-MM-GG_HHMM_nome.sky > registro\AAAA-MM-GG_HHMM_nome.jsonl
   ```
   Il cruscotto legge sia UTF-8 sia UTF-16 (quello che scrive `>` in PowerShell 5.1).

Più compiti nello stesso file diventano più righe del cruscotto. Nel lavoro a file Skynet non può ricevere risposte: usare `domande 0`, altrimenti il lavoro resta «Domanda aperta» e Claude deve rilanciarlo aggiungendo l'esempio con la risposta dell'utente.

## Bollini
- Verde, FORMULA CONTROLLATA: `stato superata`.
- Arancio, DA RICONTROLLARE: `senza prova finale`.
- Arancio, DOMANDA APERTA: l'ultimo evento è una domanda senza risposta.
- Rosso, NON USARE: `nessuna soluzione` o `respinta ...`.
- Grigio, INCOMPLETO: nessun esito nel file (ricerca in corso, interrotta o file vuoto).
