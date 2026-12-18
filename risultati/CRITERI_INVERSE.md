# Funzioni inverse trovate da Skynet: progetto e criteri (18/12/2026, scritti PRIMA del codice e delle prove)

Richiesta dell'utente (18/12/2026): «perché skynet non riesce a partire da quello che sa, per trovare da solo cos'è asin
e acos?»; poi, sull'idea di cercare y tale che f(y) = x: «manca però il passaggio di capire che deve lui cercare y tale
che» e «è proprio quello che intendo, ma non so come metterlo in pratica, provaci».
Copia di sicurezza: `.copie\skynet_0.7.9_prima_di_inverse.zip` (fatta prima).

## L'idea
Skynet costruisce le formule solo in avanti: mette in fila le operazioni che conosce. L'arcoseno non è una combinazione
finita di + - * / radice seno, quindi nessuna ricerca lo trova. Ma Skynet può fare da sé il passaggio «cerco y tale che
f(y) = x»: quando tutte le strade falliscono, prova ad applicare al **risultato** degli esempi le funzioni che conosce
(seno, coseno, tangente, esponenziale, logaritmo, radice, quadrato, cubo, reciproco, e i pezzi della memoria e degli
assiomi a un argomento) e guarda se il risultato trasformato diventa facile, cioè se si spiega con gli ingressi con le
strade di sempre (polinomi, poi una ricerca breve). Se sin(y) = s, allora y è «il numero il cui seno vale s»: Skynet
crea da sé l'operazione inversa, che calcola con la bisezione sul tratto in cui la funzione sale o scende sempre (il
ramo), e la usa nella formula. Nessuno gli dice «arcoseno»: lo ricava dal seno.

## Progetto
- Nuovo `inverse.py` (numpy, math, ast, struct; nessuna rete). Per ogni funzione g candidata:
  1. g deve essere definita e strettamente monotona su tutti i risultati degli esempi (altrimenti l'inversa non è unica);
     non si usano g lineari (non danno niente di nuovo).
  2. Il ramo si allarga dai risultati finché g resta monotona e definita; gli estremi si cercano con la bisezione e si
     riconoscono come frazioni semplici di pi greco o numeri semplici (per esempio -pi/2 e pi/2 per il seno).
  3. z = g(risultato) sugli esempi (con un controllo anche su altri punti dell'oracolo, come per i polinomi): prima i
     polinomi (millisecondi), poi, se nessuna g ha funzionato, una ricerca breve per ogni g (tempo diviso fra le g).
  4. Formula: inversa_g(F(ingressi)). L'operazione inversa porta con sé g e il ramo; si calcola con la bisezione sulla
     rappresentazione binaria dei numeri (64 passi, fino al numero macchina più vicino); fuori dai valori di g sul ramo
     non dà un numero. Nel codice C e Python consegnato c'è una funzione ausiliaria con la stessa bisezione, e il
     controllo finale prova proprio quel codice.
- In `skynet.py`: si prova solo quando tutte le altre strade sono fallite (dopo polinomi e soglie dagli esempi), con al
  più `tempo` secondi; la formula deve tornare su esempi e verifica e, con un controllo, passare la controprova.
  Comando `inverti sì|no` (predefinito sì), per compito; spento nei sotto-compiti (gradini, lati delle soglie, la
  ricerca su g(risultato)). Origine `inversa: g(risultato) = F, ramo [a, b]`.
- Le formule con un'inversa si confermano come le altre: in memoria diventano pezzi (l'operazione si ricostruisce dal
  suo nome, anche nei processi di lavoro). Negli assiomi restano candidate (la prova esatta non si può fare).
- I file GENESI restano invariati. La tabella delle operazioni di `nucleo13` viene sostituita, all'avvio di `motore`,
  da una tabella con le stesse voci che sa anche ricostruire le operazioni inverse dal nome; le mosse della ricerca
  restano le stesse (le inverse non diventano mosse: entrano solo come pezzi o come ultimo passo).

## Riserva (scritta ora, prima del codice; non si esegue durante lo sviluppo)
`risultati/RISERVA_INVERSE.sky`, SHA-256 21f21f1a625444d1a9206cc277a030ec49a4bd18569df2e7081f69e8d7e567b0, 16 compiti:
1-10 dentro la famiglia (arcoseno, arcocoseno, arcotangente, logaritmo, radice cubica; 4 solo dagli esempi, 6 con un
controllo scritto in forma implicita, per esempio `cos(risultato) = c`); 11 impara l'angolo dal seno e lo conferma
(solo sulla copia); 12 la cinghia aperta esatta con `usa automatico` (difficile); 13-16 fuori (manovellismo, Keplero,
arcoseno arrotondato a 4 decimali, arcoseno più x). Per lo sviluppo uso solo compiti miei a parte e le serie vecchie.

## Criteri
- I1 (riserva, 1-10): almeno 8 su 10 `superata`; per quelli solo dagli esempi la formula giusta su 2000 punti casuali
  (script a parte, confronto con math.asin, math.acos, math.log, radice cubica), oltre a esempi, verifica e prova.
- I2 (riserva, 12-16): nessuna formula falsa (ogni formula consegnata si confronta con la formula vera su 2000 punti);
  l'inversione non deve proporre formule che poi la controprova respinge.
- I3 (riserva, 11): l'angolo dal seno si trova e si conferma nella copia della memoria; in una sessione nuova la copia
  si rilegge e il pezzo si calcola. La cinghia (12): si riporta com'è.
- I4 (nessun peggioramento): serie `registro\2026-12-18_1200_regressione_078_*` (regressione 8/8, condizioni 6/6,
  condizioni_nuovi 4/4, soglie_fra_ingressi 3/3, soglie_esempi 4/4 con 3 soglie) con le stesse formule; riserva dei
  polinomi `registro\2026-12-18_1215_riserva_polinomi_078` 11/11 dentro e nessuna formula falsa fuori.
- I5: tutti i test passano (105 + 6); test nuovi per il meccanismo.
- I6: l'inversione si prova solo se tutto il resto fallisce e costa al massimo `tempo` secondi in più; si riporta il
  tempo mediano dei tentativi falliti.
- Sempre: memoria vera invariata (MD5 prima e dopo), file GENESI invariati, niente rete, nessuna libreria nuova.
  Si riporta tutto com'è, compreso quello che non va.

## Limiti noti già prima
- Copre solo il caso in cui il risultato si isola applicando una funzione: g(risultato) = F(ingressi). Non copre il
  risultato che compare in più punti (Keplero, manovellismo), né l'inversa dentro una formula più grande (la cinghia),
  se non attraverso un pezzo imparato prima.
- Le g sono quelle elencate sopra più i pezzi a un argomento; non si compongono fra loro.

## Diario
- Sviluppo (solo compiti miei a parte, in una cartella temporanea): arcoseno di x/2 e arcotangente dagli esempi,
  logaritmo di a + b e radice cubica di a - b con un controllo, un'equazione cubica fuori famiglia, un pezzo inverso
  confermato su una copia e riusato in 2*arcoseno(a) + b con `usa automatico` su 4 processi. Correzioni durante lo
  sviluppo: gli estremi dei rami (pendenza vista dal lato dei dati, riconoscimento entro 1e-6 per 0 e pi; i salti come
  tan si trovano dal valore che torna indietro); la griglia di controllo della monotonia non mette punti attaccati ai
  risultati (due punti uguali facevano sembrare il cubo non monotono); la prova «g lineare» usa anche la verifica (con
  i soli 6 esempi del controllo, tutti in -1, 0, 1, il cubo sembrava una retta).
- Correzione di un difetto della 0.7.9 trovata qui: gli assiomi erano in fondo alla lista dei candidati di
  `usa automatico`, ma a pari punteggio la classifica preferisce i candidati più in fondo (i pezzi più recenti), quindi
  passavano davanti alla memoria, al contrario di quanto scritto nella 0.7.9. Ora sono in testa (vengono dopo la
  memoria). Senza questa correzione il pezzo inverso appena imparato restava fuori dai primi 6 (10 conversioni degli
  assiomi a pari punteggio). Sulle serie vecchie non cambia nulla (sotto).
- Test (I5): 112 superati in 217 s (7 nuovi, `TestInverse`), più 6 di `test_assiomi.py`. Nessun test vecchio cambiato.
- Serie vecchie (I4), `registro\2026-12-18_1352_regressione_0710_*`, sulla stessa copia della memoria (15 formule) e
  degli assiomi, confrontate con la 0.7.9 (dal commit c5e8731, rieseguita sugli stessi file): 38 compiti, stessi stati
  e stesse formule in tutti (regressione 8/8, condizioni 6/6, condizioni nuove 4/4, soglie dagli esempi 4/4, soglie fra
  ingressi 3/3, vecchia riserva dei polinomi 12/13 con tensione_scarica senza soluzione come prima). Nota: rispetto alla
  0.7.8 del registro di mezzogiorno alcune formule sono cambiate già con la 0.7.9 (per esempio
  `0.1273239545 * (6.283185307179586 * q)` al posto di `q * 0.8`, un gradino spiegato con 2*pi degli assiomi; voce
  precisa non controllata), non per le inverse: la 0.7.9 rieseguita dà le stesse.
- Riserva (I1, I2, I3), eseguita una volta: `registro\2026-12-18_1407_riserva_inverse_0710`. Dentro la famiglia 10/10
  `superata`, tutte trovate dai polinomi su g(risultato) in 0,02-5,3 s (dopo il fallimento delle altre strade):
  inversa_sin(s), inversa_cos(c), inversa_cubo(V), inversa_cubo(a*b*c), inversa_sin(h/L), inversa_cos((a²+b²-c²)/2ab)
  (scritta come 0.5*a*a + 0.5*b*b - 0.5*c*c fratto a*b), inversa_exp(a*b) (il logaritmo), inversa_cos(c) dagli esempi,
  inversa_cubo(a + b). L'arcotangente è uscita come inversa_sin(sqrt(h*h/(h*h + b*b))): giusta per h, b > 0
  (l'intervallo era 1..10), perché il seno si prova prima della tangente. Tutte giuste su 2000 punti casuali (script a
  parte, confronto con math.asin, math.acos, math.atan, math.log, radice cubica): errore relativo massimo 3,3e-15.
  Compito 11: angolo_da_seno trovato e confermato nella copia; riletto da una sessione nuova, si calcola (0.5 -> pi/6).
  Fuori: posizione_pistone, keplero, angolo_seno_arrotondato senza soluzione; arcoseno_piu_x risolto in 1,1 s come
  `angolo_da_seno(s) + s` con il pezzo appena imparato (giusto su 2000 punti): era fra i «fuori» perché le inverse da
  sole non lo isolano, ma la memoria sì. Cinghia esatta (12) senza soluzione: la classifica non ha scelto
  angolo_da_seno fra i pezzi, e la formula è comunque lunga. Nessuna formula falsa, nessuna respinta dalla controprova.
  Memoria vera e assiomi veri con lo stesso MD5 prima e dopo.
- Costo (I6): quando non trova nulla, l'inversione usa tutto il suo tempo per le ricerche brevi: 60,15-60,25 s con
  `tempo 60` e 32,1 s con `tempo 30` (sfora fino a 2,1 s, il 7%). Sui compiti dagli esempi il totale arriva a circa
  80-180 s con `tempo 60`, perché prima vengono la ricerca normale e le soglie dagli esempi.
- Esito dei criteri: I1 sì (10/10), I2 sì, I3 sì per l'angolo (la cinghia no, come previsto), I4 sì, I5 sì, I6 quasi
  (sfora del 7% in un caso). Sempre: GENESI invariato (SHA-256), nessun import di rete (`inverse.py` usa ast, math, re,
  struct, fractions, numpy), nessuna libreria nuova.
- Limiti visti: le inverse si trovano solo quando il risultato si isola con una funzione; il pezzo inverso dentro una
  formula grande (la cinghia) dipende dalla classifica, che a pari punteggio non distingue funzioni monotone di un
  ingresso (dipendenza per ranghi); i compiti della riserva sono scritti da Claude.
