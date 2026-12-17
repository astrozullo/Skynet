"""Estrazione di schemi da soluzioni già verificate, senza leggere il banco finale."""
from collections import defaultdict
from pathlib import Path
import json
from nucleo13 import tipo, codice, Grammatica, esegui

def schemi(t):
    if isinstance(t,str):
        return
    if tipo(t)=='R' and any(not isinstance(a,str) for a in t[1:]):
        foglie=[]
        def visita(v):
            if isinstance(v,str):
                foglie.append(v)
                return 'x'+str(len(foglie)-1)
            return (v[0],*(visita(a) for a in v[1:]))
        m=visita(t)
        if len(foglie) in (2,3):
            yield len(foglie),m
    for v in t[1:]:
        yield from schemi(v)

def estrai():
    fonti=defaultdict(set)
    for i,t in enumerate(json.loads(Path('memoria13.json').read_text())['soluzioni']):
        for k in schemi(t):
            fonti[k].add(i)
    moduli=[]
    for n in (2,3):
        candidati=[(m,ids) for (a,m),ids in fonti.items() if a==n and len(ids)>=2]
        candidati.sort(key=lambda z:(-len(z[1]),codice(z[0])))
        for m,ids in candidati[:3]:
            moduli.append(dict(arita=n,albero=m,fonti=sorted(ids),formula=codice(m)))
    return moduli

def leggi():
    return [r['albero'] for r in json.loads(Path('memoria16.json').read_text())]

class Multi(Grammatica):
    def __init__(self,n,cost,lib):
        super().__init__(n,cost,lib)
        for k,t in self.lib.items():
            if '@' in codice(t):
                continue
            def nomi(a):
                if isinstance(a,str):
                    yield a
                else:
                    for b in a[1:]:
                        yield from nomi(b)
            v=list(nomi(t))
            if len(v) not in (2,3) or v!=['x'+str(i) for i in range(len(v))]:
                raise ValueError('Firma di modulo non valida')
            self.sig[k]=('R','R'*len(v))

    def applica(self,k,a,simbolico=False):
        if len(a)==1:
            return super().applica(k,a,simbolico)
        env={'x'+str(i):v for i,v in enumerate(a)}
        def espandi(t):
            if isinstance(t,str):
                return env[t]
            return (t[0],*(espandi(v) for v in t[1:]))
        return espandi(self.lib[k]) if simbolico else esegui(self.lib[k],env)

if __name__=='__main__':
    Path('memoria16.json').write_text(json.dumps(estrai(),indent=2)+'\n')
