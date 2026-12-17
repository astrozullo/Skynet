"""Ricerca per strutture tipizzate, completamento vettoriale delle foglie."""
from nucleo13 import *
from time import process_time
from functools import lru_cache

@lru_cache(maxsize=256)
def combinazioni(n,slots,pairs):
    idx=np.indices((n,)*slots,dtype=np.int16).reshape(slots,-1)
    if pairs:
        idx=idx[:,np.logical_and.reduce([idx[a]<=idx[b] for a,b in pairs])]
    return idx

def forma(g,path):
    it=iter(path);i=0;pairs=[];ordine=[]
    def visita():
        nonlocal i
        k=next(it)
        if k=='?':
            i+=1
            return i-1
        args=tuple(visita() for _ in g.sig[k][1])
        if k in ('+','*','min','max'):
            a,b=args
            if isinstance(a,int) and isinstance(b,int):pairs.append((a,b))
        return (k,*args)
    t=visita()
    def firma(a):
        if isinstance(a,int):return '?'
        k=a[0];v=[firma(x) for x in a[1:]]
        if k in ('+','*','min','max'):v.sort()
        return k+'('+','.join(v)+')'
    return t,i,tuple(pairs),firma(t)

def valuta(t,leaves,g):
    if isinstance(t,int):return leaves[t]
    k=t[0];a=[valuta(x,leaves,g) for x in t[1:]]
    if k in g.lib:return g.applica(k,a)
    return OPS[k][2](*a)

def cerca14(g,X,y,rete,budget=120,maxlen=7,limite=120000,scadenza=None):
    st=Stato(g,X,y)
    # La sonda di una foglia ancora libera prova più terminali.
    st.v['?']=st.probe
    Q=[(0,0,(),'R',0.,())]
    n=serial=tot=skip=0;viste=set()
    ind=np.unique(np.r_[np.argmin(y),np.argmax(y),np.linspace(0,len(y)-1,min(6,len(y)),dtype=int)])
    piccolo=st.probe[:,ind]
    tol=1e-9*(1+abs(y))
    def info():return dict(stati=n,mosse=serial,completamenti=tot,forme=len(viste),ripetizioni=skip)
    while Q and n<budget and tot<limite:
        if scadenza is not None and process_time()>=scadenza:break
        _,_,path,h,costo,tr=heapq.heappop(Q);n+=1
        mosse,F,_=st.espandi(path,h,maxlen)
        if rete is None:probs=np.ones(len(mosse))/len(mosse)
        else:
            logits=np.tanh(((F-rete['mu'])/rete['sd'])@rete['A']+rete['b'])@rete['B']
            probs=np.exp(logits-logits.max());probs/=probs.sum()
        candidati=[];foglie=[]
        for (k,resto),p,f in zip(mosse,probs,F):
            if k in g.leaves:foglie.append((p,f))
            else:candidati.append((k,resto,p,f))
        if foglie:
            candidati.insert(0,('?',h[1:],sum(p for p,f in foglie),min(foglie,key=lambda z:z[1][10])[1]))
        for k,r,p,f in candidati:
            serial+=1
            q=path+(k,);tr2=tr+((h,k,round(float(p),6)),)
            # La grammatica ha una sola produzione booleana.
            full=q+tuple(z for a in r for z in (('?',) if a=='R' else ('<','?','?')))
            t,num,pairs,key=forma(g,full)
            if key not in viste:
                viste.add(key)
                N=len(g.leaves)
                for start in range(0,N**num,2048):
                    if tot>=limite or (scadenza is not None and process_time()>=scadenza):break
                    if N**num<=2048:ix=combinazioni(N,num,pairs)
                    else:
                        ix=np.array(np.unravel_index(np.arange(start,min(start+2048,N**num)),(N,)*num))
                        for a,b in pairs:ix=ix[:,ix[a]<=ix[b]]
                    ix=ix[:,:limite-tot];tot+=ix.shape[1]
                    z=valuta(t,piccolo[ix],g)
                    poss=np.flatnonzero(np.all(np.abs(z-y[ind])<=tol[ind],axis=1))
                    if len(poss):
                        allz=valuta(t,st.probe[ix[:,poss]],g)
                        buoni=np.flatnonzero(np.all(np.abs(allz-y)<=tol,axis=1))
                        if len(buoni):
                            v=iter(g.leaves[j] for j in ix[:,poss[buoni[0]]])
                            seq=tuple(next(v) if a=='?' else a for a in full)
                            return dict(path=seq,albero=g.albero(seq),traccia=tr2,**info())
            else:skip+=1
            if not r or len(full)>=maxlen:continue
            # Non espandere prefissi con soli terminali obbligati.
            nc=costo-math.log(max(float(p),1.e-9))
            priorita=nc/(len(q)**.45)+.25*len(r)+.5*f[10]-.8*f[13]
            heapq.heappush(Q,(priorita,serial,q,r,nc,tr2))
    return info()
