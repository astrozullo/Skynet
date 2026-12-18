# Prova vera su formule di officina (Skynet 0.7.10, 18/12/2026)

Scritto PRIMA di lanciare, da Claude, dopo l'ok di Andrea all'elenco (18/12/2026, «VAI»).
Nessuna modifica al codice. Si esegue una volta sola, su copie della memoria (15 formule) e degli assiomi (32 voci).

## Scopo
Misurare quanto vale Skynet su formule reali di officina mai viste: nessuna di queste è nella memoria, negli assiomi,
nei compiti del registro, delle riserve, del banco dello studente o degli harness (controllato sui nomi e sulle formule).

## Elenco (fonte, unità, campo fisico usato nella verifica a parte)
| # | compito | formula | fonte | campo fisico |
|---|---|---|---|---|
| 1 | avanzamento_tavola | vf = fz*z*n [mm/min] | Sandvik Coromant, formule fresatura | fz 0,02-0,3; z 2-8; n 500-10000 |
| 2 | interasse_ingranaggi | a = m*(z1+z2)/2 [mm] | UNI/ISO, Manuale di Meccanica Hoepli | m 1-6; z1, z2 12-100 |
| 3 | rugosita_teorica | Rt = 1000*f^2/(8*re) [um] | Sandvik, Machinery's Handbook | f 0,05-0,5; re 0,2-1,6 |
| 4 | freccia_mensola | f = F*L^3/(3*E*I) [mm] | Hoepli | F 100-5000; L 100-1000; E 70000-210000; I 1e4-1e6 |
| 5 | arco_neutro_piega | B = pi/2*(r + k*s) [mm] | DIN 6935 | r 0,5-20; s 0,5-10; k 0,3-0,5 |
| 6 | spessore_truciolo | hex = fz*sqrt(ae/Dc) [mm] | Sandvik | fz 0,03-0,3; ae 0,5-5; Dc 10-50 |
| 7 | diametro_effettivo_sfera | De = 2*sqrt(ap*(Dc - ap)) [mm] | Sandvik | ap 0,1-3; Dc 6-25 |
| 8 | peso_barra_esagonale | m = sqrt(3)/2*s^2*L*rho [kg] | Hoepli | s 0,01-0,1; L 0,1-3; rho 2700-8900 |
| 9 | modulo_resistenza_tubo | W = pi*(D^4 - d^4)/(32*D) [mm^3] | Hoepli | D 20-200; d 5-15 |
| 10 | angolo_impegno | phi = acos(1 - 2*ae/Dc) [rad] | Sandvik | ae 0,5-10; Dc 20-50 |
| 11 | angolo_elica_filetto | lambda = atan(P/(pi*d2)) [rad] | ISO 68, Hoepli | P 0,5-6; d2 3-60 |
| 12 | durata_taylor | T = (C/vc)^(1/n) [min] | Taylor, Machinery's Handbook | C 200-600; vc 50-150; n 0,1-0,4 |

## Come si lancia (fissato prima)
- Ogni formula come controllo; 10, 11, 12 come equazione da risolvere (il linguaggio non ha acos, atan, potenza a esponente variabile come risultato):
  `cos(risultato) = 1 - 2*ae/Dc` con 0 <= risultato <= 3.1416; `tan(risultato) = P/(pi*d2)` con 0 <= risultato <= 1.5708; `risultato^n = C/vc` con risultato >= 0.
- `tempo 60`, `domande 0`, `usa automatico`, nessuna `costante` (pi è già nel linguaggio dei controlli e i polinomi lo riconoscono da soli).
- `operazioni estese` solo dove la formula ha una divisione per un ingresso o una radice (3, 4, 6, 7, 9, 10, 11, 12); non in 1, 2, 5, 8.
- `intervallo`: Skynet ne accetta uno solo per tutti gli ingressi, quindi non coincide con il campo fisico. Scelto per compito (vedi il file .sky): 1-10, 1-50, 0.1-2, 1-10, 0.1-10, 0.1-50, 0.1-25, 1-10, 1-100, 0.5-50, 0.5-60, 0.1-10. Dove una parte dell'intervallo non ha soluzione (ap > Dc, ae > Dc) Skynet scarta quei punti.
- Copia della memoria e degli assiomi in una cartella temporanea; nessuna `conferma`.
- Uscita salvata in `registro\` (coppia .sky e .jsonl) come da regola del cruscotto.

## Giudizio (fissato prima)
- **Risolta**: stato `superata` e, nella verifica a parte, il codice Python consegnato da Skynet torna con la formula vera su 2000 punti casuali del **campo fisico** (tabella sopra), errore relativo <= 1e-9 (1e-6 per le formule con bisezione, 10-12).
- **Giusta solo nell'intervallo di Skynet**: superata, ma sbaglia nel campo fisico. Conta come non risolta ai fini del punteggio e si riporta a parte.
- **Formula falsa**: stato `superata` ma sbaglia sui punti a parte anche dentro l'intervallo di Skynet. È il risultato peggiore e va riportato per primo.
- **Non risolta**: `nessuna_soluzione`, `respinta`, `senza prova finale`.
- Si riportano: risolte / 12, tempo per compito (`cpu`, tempo reale), strada che ha trovato la formula (origine), motivo dei fallimenti.
- Aspettativa scritta prima (non un criterio): 1-5, 9 dentro i polinomi; 6, 7 radici di rapporti di polinomi; 8 difficile (sqrt(3) non è fra le costanti riconosciute, al più un decimale); 10, 11 inverse di funzioni note; 12 probabilmente fuori portata.
