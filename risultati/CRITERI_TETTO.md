# Tetto dei completamenti: diagnosi e criteri (17/12/2026, scritti PRIMA delle prove)

## Diagnosi (dal codice 0.7.3, verificata leggendo motore.py e parallelo.py)
- motore.COMPLETAMENTI = 100.000.000 vale per ogni chiamata di correggi, cioè per ogni fase e per ogni processo.
  Con 4 processi le ricerche fallite si fermano quando ognuno arriva a 100M (400M in tutto), dopo circa 20-26 s sul PC,
  prima dei 60 s di `tempo`.
- Il motivo scritto è «tempo» per un difetto di etichetta in parallelo._parallela: se non tutte le fasi finiscono con
  «coda vuota», il motivo complessivo diventa sempre «tempo», anche quando tutte si sono fermate per «completamenti».
- Il gradino del tronco di cono, 0.261799*(D*D + D*d + d*d), è di 13 mosse: senza pezzi non sta nelle 9 mosse,
  qualunque sia il tetto. Si trova solo con un pezzo adatto (somma_quadrati) o spezzandolo ancora.

## Interventi da provare (su copia)
1. Etichetta: il motivo complessivo dice «completamenti» quando tutte le fasi si sono fermate per quel tetto.
2. Tetto: COMPLETAMENTI più alto (per esempio 300M per fase) così le ricerche usano tutto il tempo.
3. Scomposizione «termine misto»: f(a,b) = G(a) + H(b) + k*a*b (riconosciuta se f(a,b)-f(a,0)-f(0,b)+f(0,0) = k*a*b
   su punti casuali); G e H diventano gradini, k una costante.

## Criteri
- C1 (etichetta): un test che fa fallire una ricerca per tetto e verifica il motivo «completamenti».
- C2 (tetto): adottato solo se risolve almeno un compito in più sulla serie 0.7.3 (7 compiti + toroide, 60 s, copia
  della memoria) senza perderne nessuno; altrimenti si riporta e non si adotta.
- C3 (termine misto): adottato solo se risolve massa_tronco_cono, non perde nessuno dei 6 compiti risolti dalla 0.7.3,
  lunghezza_cinghia resta senza falsi successi (ogni formula «superata» deve passare la controprova su 2000 punti),
  e tutti i test passano.
- Sempre: memoria vera invariata (MD5), file GENESI invariati, niente rete, nessuna libreria nuova, backup prima.
