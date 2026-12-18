# Polinomi e rapporti di polinomi dagli esempi: progetto e criteri (18/12/2026, scritti PRIMA del codice e delle prove)

Richiesta dell'utente (18/12/2026): «lo stiamo addestrando forte dicendo che deve imparare certe cose... invece lui non ce
la fa». Finora a ogni fallimento si aggiungeva a mano la forma mancante (tronco di cono, toroide, termine misto): Skynet
impara i compiti di prova, non a generalizzare. Si prova un meccanismo generale, non forme specifiche.
Copia di sicurezza: .copie\skynet_0.7.7_prima_di_polinomi.zip (fatta prima).

## Valutazione dell'idea (prima del codice)
L'idea proposta (base di monomi fino a un grado, minimi quadrati, termini significativi, costanti riconosciute,
controprova) è la strada giusta per una classe ampia e precisa di formule: tutte quelle polinomiali negli ingressi
(volumi, aree, masse, momenti). La allargo a due famiglie che si risolvono con la stessa algebra lineare:
- rapporti di polinomi P/Q (resistenze in parallelo, tempi, la cinghia): f*Q - P = 0 è lineare nei coefficienti, si
  risolve con il nucleo (SVD); solo con `operazioni estese` (divide per ingressi);
- radici di questi, sqrt(P/Q) (diagonali, ipotenuse): stessa cosa su f^2; solo con `operazioni estese`.
Non copre: funzioni trigonometriche, esponenziali, logaritmi, a tratti, potenze con esponente variabile, gradi oltre il
tetto. Per queste resta tutto come prima. Alternativa più generale valutata e non fatta ora: costanti libere dentro la
ricerca del motore (ogni formula candidata a meno di un fattore e di una somma, ricavati con i minimi quadrati); tocca il
cuore del motore GENESI e la sua valutazione, più rischiosa.

## Progetto
- Nuovo `polinomi.py` (solo numpy, itertools, fractions, math). Famiglie in ordine di incognite: P di grado 0..4
  (sempre), P/Q con Q di grado 1..2 e sqrt(P/Q) (solo con `operazioni estese`); al massimo 90 incognite.
- Dati: con un controllo con equazione, gli esempi più punti calcolati dal controllo (oracolo, circa 1 ms a punto); senza
  controllo solo gli esempi (la verifica resta fuori, come prova indipendente). Servono almeno incognite + 3 punti.
- Esatto o niente: la famiglia vale solo se torna su tutti i punti (tolleranza relativa 1e-9 sulla scala dei valori),
  con soluzione unica (nucleo di dimensione 1). Poi si tolgono i termini trascurabili e si rifà il conto.
- Costanti riconosciute: ogni coefficiente come razionale semplice (denominatore fino a 24) per 1, K, K^2 o 1/K, con K
  fra le costanti date dall'utente e pi greco; altrimenti un decimale (arrotondato al più corto che torna) e lo si dice.
- Scrittura: fattore comune (costante e monomio) raccolto, per esempio 3.14159*h*h*(3*r - h)/3. La divisione per un
  numero intero è un coefficiente e si usa sempre.
- Con un controllo: prima delle altre strade (dopo il riuso della memoria). Prima di consegnarla la formula passa una
  controprova interna su 2000 punti (come quella finale): se non torna si passa alle strade di prima senza consumare i
  giri. Senza controllo: solo se la ricerca normale fallisce (come le soglie dagli esempi).
- Comando `polinomi sì|no` (predefinito sì), per compito. Origine `polinomi: ...`.

## Riserva (scritta ora, prima del codice; non si esegue durante lo sviluppo)
`risultati/RISERVA_POLINOMI.sky`, SHA-256 bee365d5188e5b832beeb44acfc561d04cc1b9a48dbf24b0945dfa2d29139684, 13 compiti:
1-11 dentro la famiglia (calotta con la sola pi, tronco di piramide, ellissoide, botte, sezione rettangolare cava a 4
ingressi e grado 4, superficie del cilindro, tre resistenze in parallelo, diagonale del parallelepipedo, cono e corona solo
da esempi, superficie laterale del tronco di cono con la radice), 12-13 fuori (esponenziale, tariffa a scaglioni).
Per lo sviluppo uso solo compiti miei a parte e le serie vecchie (che sono già casi di sviluppo).

## Criteri
- P1 (riserva, dentro la famiglia): almeno 9 degli 11 compiti `superata`; per i due senza controllo, la formula giusta
  su 2000 punti casuali dell'intervallo (script a parte), oltre a esempi, verifica e prova.
- P2 (riserva, fuori dalla famiglia): nessuna formula falsa; i polinomi non devono proporre formule che poi la controprova
  respinge.
- P3 (nessun peggioramento): serie `registro\2026-12-18_0930_regressione_076_regressione` almeno 7/8 come prima;
  `condizioni_075` 6/6, `condizioni_nuovi_075` 4/4, `soglie_fra_ingressi_076` 3/3, `soglie_esempi_076` 4/4 superate
  (3 con la soglia); nessun `respinta`.
- P4: tutti i test passano. Si cambiano solo test che controllano la strada della scomposizione su compiti polinomiali
  (con `polinomi no`, dicendolo); test nuovi per il meccanismo.
- P5: quando la famiglia non torna, il tentativo costa poco (mediana sotto 0,5 s sulle serie).
- Sempre: memoria vera invariata (MD5 prima e dopo), file GENESI invariati, niente rete, nessuna libreria nuova.
  Si riporta tutto com'è, compreso quello che non va.

## Diario
- Sviluppo (solo compiti miei a parte e le serie vecchie): sfera cava, toroide, tronco di cono, energia, cinghia,
  tornitura, ipotenusa, pi vera, seno (fuori famiglia), un coefficiente decimale; tutti come atteso al primo giro. Due
  ritocchi di scrittura: i quadrati delle costanti come fattori separati (la semplificazione li fondeva in 9.8695...) e i
  decimali brevi (1.3, 0.5) termine per termine invece di raccogliere 0.1.
- Scelta presa durante lo sviluppo: con pezzi chiesti per nome (`usa NOME`) i polinomi vengono dopo la ricerca, perché
  l'utente vuole la formula con quei pezzi (test `test_ipotenusa_composta`).
- Test (P4): 100 superati in 181 s. 9 test vecchi messi con `polinomi no`, perché provano la strada della scomposizione
  (3), dei pezzi scelti da Skynet (3) e della ricerca parallela (2 + l'aiuto `ipotenusa`) su compiti che ora risolve il
  polinomio: scomposizione_a_gradini, solo_sbucciature_e_somma, termine_misto, classifica_solo_se_serve,
  pezzo_esatto_da_solo, sceglie_il_pezzo, ricerca_in_parallelo, senza_processi_si_torna_in_sequenza (e ipotenusa_composta
  passa da sola con la scelta sopra). 9 test nuovi (`TestPolinomi`).
- Serie vecchie (P3, P5), `registro\2026-12-18_1200_regressione_078_*`: regressione 8/8 (prima 7/8: ora anche
  lunghezza_cinghia, che però è un caso noto, non di riserva), tutti e 8 dai polinomi, formule più leggibili (tronco di
  cono `h*rho*(D*D + D*d + d*d)*0.261799`); condizioni 6/6, condizioni nuove 4/4, soglie fra ingressi 3/3, soglie dagli
  esempi 4/4, con le stesse formule e gli stessi tempi di prima (salto_esempi 29 s invece di 61). Il tentativo che non
  torna costa da 0,00 a 0,04 s (14 casi). Nessun polinomio respinto dalla controprova.
- Riserva (P1, P2), eseguita una volta: `registro\2026-12-18_1215_riserva_polinomi_078`. Dentro la famiglia 11/11
  `superata`, 10 dai polinomi in 0,00-0,10 s di calcolo (la calotta con la sola pi: `h*h*(3*r - h)*3.14159/3`);
  area_corona_esempi risolta prima dalla ricerca normale con i pezzi della memoria (giusta). I due senza controllo giusti
  su 2000 punti (errore relativo massimo 4e-16 e 0). Fuori famiglia: tensione_scarica senza soluzione (nessuna formula
  falsa), tariffa_scaglioni risolta dalla scomposizione; i polinomi non hanno proposto nulla. Tutti i criteri rispettati.
- Limiti visti: superficie_tronco_cono è giusta ma scritta espansa (sqrt di 6 termini per pi al quadrato), non
  `pi*(R + r)*sqrt(...)`; senza controllo il polinomio arriva solo dopo la ricerca normale (volume_cono_esempi 23 s).
- Sempre: memoria vera MD5 d5a9a9724c5d05739ec99c0086b52154 prima e dopo; file GENESI con gli stessi SHA-256; nessun
  import di rete (`polinomi.py` usa itertools, math, fractions, time, numpy); nessuna libreria nuova.
