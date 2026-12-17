"""Alberi tipizzati in notazione prefissa. Una mossa chiude il primo foro."""
import numpy as np, heapq, itertools, json, math
from pathlib import Path
from collections import Counter
# Risultato, argomenti, interprete
OPS={
 '+':('R','RR',np.add),'-':('R','RR',np.subtract),'*':('R','RR',np.multiply),
 'min':('R','RR',np.minimum),'max':('R','RR',np.maximum),
 'abs':('R','R',np.abs),'floor':('R','R',np.floor),'sin':('R','R',np.sin),
 '<':('B','RR',np.less),'if':('R','BRR',np.where)}
def codice(t,py=False):
    if isinstance(t,str):return t
    k,*args=t
    a=[codice(v,py) for v in args]
    if k in '+-*<':return f'({a[0]} {k} {a[1]})'
    if k=='if':return f'({a[1]} if {a[0]} else {a[2]})' if py else f'({a[0]} ? {a[1]} : {a[2]})'
    n=({'sin':'math.sin','floor':'math.floor'} if py else {'abs':'fabs','min':'fmin','max':'fmax'}).get(k,k)
    return n+'('+','.join(a)+')'
def sost(t,z):
    if isinstance(t,str):return z if t=='@' else t
    return (t[0],*(sost(a,z) for a in t[1:]))
def esegui(t,env):
    if isinstance(t,str):return env[t] if t in env else float(t)
    return OPS[t[0]][2](*(esegui(a,env) for a in t[1:]))
def tipo(t):
    if isinstance(t,str):
        if t!='@' and not (t.startswith('x') and t[1:].isdigit()):
            assert math.isfinite(float(t))
        return 'R'
    k=t[0];o,s,_=OPS[k]
    assert ''.join(tipo(a) for a in t[1:])==s
    return o

class Grammatica:
    def __init__(self,n,cost,lib):
        self.var=['x'+str(i) for i in range(n)]
        self.leaves=self.var+[str(float(v)) for v in sorted(set([0.,1.,2.,.5]+list(cost))) if math.isfinite(v)]
        self.lib={'M'+str(i):t for i,t in enumerate(lib)}
        for t in lib:assert tipo(t)=='R'
        self.sig={k:(o,s) for k,(o,s,_) in OPS.items()}
        self.sig.update({k:('R','') for k in self.leaves})
        self.sig.update({k:('R','R') for k in self.lib})
    def applica(self,k,a,simbolico=False):
        return sost(self.lib[k],a[0]) if simbolico else esegui(self.lib[k],{'@':a[0]})
    def mosse(self,holes,resto):
        return [(k,s+holes[1:]) for k,(o,s) in self.sig.items()
                if o==holes[0] and len(holes)-1+len(s)+2*(s+holes[1:]).count('B')<=resto]
    def albero(self,path):
        it=iter(path)
        def rec(tipo):
            k=next(it);o,s=self.sig[k]
            assert o==tipo
            a=[rec(t) for t in s]
            if k in self.lib:return self.applica(k,a,True)
            return (k,*a) if s else k
        t=rec('R')
        assert next(it,None) is None
        return t

class Stato:
    def __init__(self,g,X,y):
        self.g=g;self.y=y
        self.env=dict(zip(g.var,X))
        self.v={**self.env,**{k:np.full(len(y),float(k)) for k in g.leaves if k not in g.var}}
        self.probe=np.stack([self.v[k] for k in g.leaves])
        self.bool=self.probe<0
        self.scale=np.maximum(1,abs(y))
    def stima(self,path):
        # Completa provvisoriamente i fori con più valori. Nessuna sonda vale come soluzione.
        it=iter(path);indice=0
        def rec(t):
            nonlocal indice
            k=next(it,None)
            if k is None:
                z=self.probe if t=='R' else self.bool
                indice+=1
                return z if indice==1 else np.roll(z,indice-1,axis=0)
            if k in self.v:return self.v[k]
            a=[rec(u) for u in self.g.sig[k][1]]
            if k in self.g.lib:return self.g.applica(k,a)
            return OPS[k][2](*a)
        return rec('R')
    def espandi(self,path,holes,maxlen):
        mosse=self.g.mosse(holes,maxlen-len(path)-1)
        shape=self.probe.shape
        a=np.stack([np.broadcast_to(self.stima(path+(k,)),shape) for k,h in mosse])
        diff=abs(a-self.y)/self.scale
        err=np.log1p(np.minimum(diff,1e12)).mean(2)
        fit=(diff<1e-9).mean(2)
        same=(a==0).mean(2)
        feat=np.array([[len(path)/8,len(h)/5,len(holes)/5,float(not h),float(k in self.g.leaves),
                        float(k in self.g.lib),float(k in self.g.var),float(holes[0]=='B'),
                        len(self.g.sig[k][1])/3,float(k==path[-1]) if path else 0] for k,h in mosse])
        return mosse,np.column_stack([feat,err.min(1),err.mean(1),err.std(1),fit.max(1),fit.mean(1),
                      same.mean(1),np.log1p(abs(a).mean((1,2))),np.log1p(self.scale.mean())*np.ones(len(mosse))]),a[:,0]

def cerca(g,X,y,rete,budget=150,maxlen=7):
    st=Stato(g,X,y)
    queue=[(0,0,(),'R',())];serial=0;viste=set()
    for passo in range(1,budget+1):
        if not queue:break
        costo,_,path,holes,trace=heapq.heappop(queue)
        mosse,F,vals=st.espandi(path,holes,maxlen)
        if rete is None:probs=np.ones(len(mosse))/len(mosse)
        else:
            logits=np.tanh(((F-rete['mu'])/rete['sd'])@rete['A']+rete['b'])@rete['B']
            probs=np.exp(logits-logits.max());probs/=probs.sum()
        for (k,h),p,z in zip(mosse,probs,vals):
            serial+=1
            q=path+(k,);tr=trace+((holes,k,round(float(p),6)),)
            if not h:
                if np.allclose(z,y,atol=1e-9,rtol=1e-9):
                    return dict(path=q,albero=g.albero(q),traccia=tr,stati=passo,mosse=serial)
                viste.add(z.tobytes())
            else:
                heapq.heappush(queue,(costo-math.log(max(float(p),1e-6)),serial,q,h,tr))
    return dict(stati=passo,mosse=serial)
