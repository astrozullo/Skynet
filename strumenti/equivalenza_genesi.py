"""Controlla che il motore di Skynet dia gli stessi risultati di GENESI 1.9 (motore19.correggi).
Uso: python strumenti/equivalenza_genesi.py CARTELLA_FASE0_DI_GENESI [N_CASI]
Richiede la cartella fase0 completa di GENESI 1.9 (con impronte13.json, memoria13.json, ecc.)."""
import os, sys, json, importlib.util
from pathlib import Path
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
SKY = Path(__file__).resolve().parent.parent
GEN = Path(sys.argv[1]).resolve()
N = int(sys.argv[2]) if len(sys.argv) > 2 else 24
os.chdir(GEN)
sys.path.insert(0, str(GEN))
from banco17 import esempi
from banco19 import intermedi
import motore19
from prova13 import carica
from memoria16 import leggi
u, rete = carica()
casi = [c for k, c in enumerate(esempi()) if k % 10 == 0][:N]
chiave = lambda r: (r['stop'], json.dumps(r.get('albero')), [p.get('formula') for p in r['passi']],
                    r['stati'], r['completamenti'])
# Fase 1: GENESI da solo. Skynet non è ancora importato, quindi la tabella OPS condivisa
# di nucleo13 è quella originale.
genesi = []
for i, gr, x, y, t in casi:
    v, w = intermedi(i, x, t)
    genesi.append(chiave(motore19.correggi(x, y, v, w, secondi=10., modo='mista')))
lib_genesi = json.dumps(u + leggi())
# Fase 2: Skynet (che aggiunge in coda a OPS le operazioni estese, tolte dalla grammatica base).
spec = importlib.util.spec_from_file_location('sky_motore', SKY / 'motore.py')
sm = importlib.util.module_from_spec(spec)
sys.modules['motore'] = sm
spec.loader.exec_module(sm)
spec = importlib.util.spec_from_file_location('sky_memoria', SKY / 'memoria.py')
smem = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smem)
lib = smem.Memoria(Path(os.devnull + '_inesistente.json')).libreria('base')
assert lib_genesi == json.dumps(lib), 'le librerie di base non coincidono'
diversi = 0
for (i, gr, x, y, t), a in zip(casi, genesi):
    v, w = intermedi(i, x, t)
    b = chiave(sm.correggi(x, y, v, w, lib, rete, 10.))
    if a != b:
        diversi += 1
        print('DIVERSO', i, gr, a, b)
print('casi %d | identici %d | diversi %d' % (len(casi), len(casi) - diversi, diversi))
sys.exit(1 if diversi else 0)
