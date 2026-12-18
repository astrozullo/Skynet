# Prova vera su formule di officina: esiti (Skynet 0.7.10, 18/12/2026)

Criteri scritti prima: `CRITERI_PROVA_VERA.md`. Compiti e uscita: `registro\2026-12-18_1641_prova_vera_officina_0710.sky/.jsonl`.
Verifica a parte: `prova_vera_verifica.py` (esegue il Python consegnato da Skynet, 2000 punti nel campo fisico e 2000 nell'intervallo di Skynet).
Eseguita una volta, su copie di memoria e assiomi (MD5 invariati dopo: memoria FAEA233D..., assiomi 793A24F6...). Nessuna conferma, nessuna modifica al codice.

**Risultato: 11/12 risolte, nessuna formula falsa.** Tutte le 11 tornano nel campo fisico (errore massimo 4,8e-11).

| # | compito | esito | tempo (s) | strada | note |
|---|---|---|---|---|---|
| 1 | avanzamento_tavola | risolta | 3,7 | assioma volume_parallelepipedo | riconosciuta come prodotto di tre |
| 2 | interasse_ingranaggi | risolta | 5,0 | assioma area_trapezio | stessa forma (a+b)*h/2 |
| 3 | rugosita_teorica | risolta | 5,0 | polinomi P/Q | 125*f*f/re |
| 4 | freccia_mensola | risolta | 5,1 | polinomi P/Q | F*L^3/3/(E*I) |
| 5 | arco_neutro_piega | risolta | 5,0 | polinomi | pi riconosciuto |
| 6 | spessore_truciolo | risolta | 5,0 | polinomi sqrt(P/Q) | sqrt(fz^2*ae/Dc) |
| 7 | diametro_effettivo_sfera | risolta | 5,0 | polinomi sqrt(P) | sqrt(4*ap*Dc - 4*ap^2) |
| 8 | peso_barra_esagonale | risolta | 5,1 | polinomi | coefficiente decimale 0.8660254038 (sqrt(3)/2 non riconosciuto), errore 1,8e-11 |
| 9 | modulo_resistenza_tubo | risolta | 5,0 | polinomi P/Q | coefficiente decimale 0.09817477042 (pi/32 non riconosciuto: denominatore oltre 24), errore 4,8e-11 |
| 10 | angolo_impegno | risolta | 45,7 | inversa_cos | inversa_cos((Dc - 2*ae)/Dc) |
| 11 | angolo_elica_filetto | risolta | 48,0 | inversa_sin | scritta come asin(sqrt(P^2/(P^2 + pi^2*d2^2))), equivale ad atan |
| 12 | durata_taylor | non risolta | 80,8 | - | tetto dei completamenti in tutte le fasi; l'inversa cerca g(risultato) = F(ingressi) con g fissa, qui g dipende da un ingresso (risultato^n) |

Limiti della prova: compiti scelti da Claude (fonti di manuale, non formule dell'utente); un solo esito per compito;
un solo intervallo per tutti gli ingressi (limite del linguaggio); le formule 10-12 date come equazione da risolvere.
Il tempo di 5 s anche per i polinomi (che costano centesimi) viene dalle verifiche e dalla ricerca di alternative dopo la soluzione.
