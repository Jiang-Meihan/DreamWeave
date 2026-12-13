"""SA + MLP: neural-network guided neighbour selection."""
import numpy as np

class Network:
    def __init__(self,model): self.w=model.coefs_; self.b=model.intercepts_
    def score(self,X):
        a=np.asarray(X,dtype=float)
        for w,b in zip(self.w[:-1],self.b[:-1]): a=np.maximum(0,a@w+b)
        return (a@self.w[-1]+self.b[-1]).ravel()


import random
import math
from algorithms.simulated_annealing import initial, neighbour

class Features:
    def __init__(self,p,curve):
        self.p=p; self.walk=p.park.walk.tolist(); self.dur=p.park.duration.tolist()
        self.wait=curve[:,p.now-600:p.end-599].mean(axis=1).tolist()
        self.shows=[[s['startMinute'] for s in a] for a in p.park.shows]; self.cache={}
    def stats(self,r):
        if r in self.cache: return self.cache[r]
        p=self.p; t=p.now; origin=p.origin; rest=p.first_rest
        walk=queue=duration=late=showwait=optional=0.
        for i in r:
            w=self.walk[origin][i]; walk+=w; t+=rest+w
            if i<14:
                q=self.wait[i]
                if i not in p.req: optional+=max(0,q-20)
            else:
                s=next((s for s in self.shows[i] if s>=t+10),None)
                if s is None: late+=1; q=30.
                else: q=s-t
                showwait+=q
            queue+=q; duration+=self.dur[i]; t+=q+self.dur[i]; rest=p.rest; origin=i
        result=(walk/100,queue/600,duration/600,(t-p.now)/600,late/3,showwait/600,optional/100)
        self.cache[r]=result; return result
    def vector(self,c,r,t):
        p=self.p; a,b=self.stats(c),self.stats(r)
        return [int(p.mode=='relaxed'),(p.end-p.now)/600,(t-p.now)/600,len(c)/17,len(r)-len(c),len(p.req)/17,(p.end-t)/600,p.now/1200,int(c==r),*b,*[y-x for x,y in zip(a,b)]]

def guided_search(p,curve,seed,model=None,iterations=240,pool=4,explore=.25,collect=None):
    rng=random.Random(seed); proposals=random.Random(seed+91823)
    current=initial(p,rng)
    if current is None: return None,0
    t=p.evaluate(current); ce=p.energy(current,t); best=current; be=ce
    f=Features(p,curve) if model is not None or collect is not None else None
    temperature=50.; cooling=(.05/temperature)**(1/iterations)
    for _ in range(iterations):
        candidate=neighbour(current,p,rng)
        if (model is not None) and proposals.random()>=explore:
            choices=list(dict.fromkeys([candidate]+[neighbour(current,p,proposals) for _ in range(pool-1)]))
            X=[f.vector(current,r,t) for r in choices]
            scores=model.score(X)
            candidate=choices[int(np.argmax(scores))]
        nt=p.evaluate(candidate); e=p.energy(candidate,nt) if nt is not None else math.inf
        if collect is not None: collect.append((f.vector(current,candidate,t),int(e<ce)))
        if nt is not None:
            delta=e-ce
            if delta<=0 or rng.random()<math.exp(-delta/temperature): current,t,ce=candidate,nt,e
            if e<be: best,be=candidate,e
        temperature*=cooling
    return best,iterations


def search(p, curve, seed, model, iterations=240):
    return guided_search(p, curve, seed, model=model, iterations=iterations)[0]


def train_model(X, y, V, z):
    from sklearn.neural_network import MLPClassifier
    from sklearn.metrics import roc_auc_score, average_precision_score
    from threadpoolctl import threadpool_limits
    model = MLPClassifier(hidden_layer_sizes=(24, 12), activation='relu',
                          solver='adam', max_iter=100, random_state=31)
    with threadpool_limits(limits=1):
        model.fit(X, y)
        scores = model.predict_proba(V)[:, 1]
    return model, dict(model='MLP', depth=2,
                       validation_roc_auc=roc_auc_score(z, scores),
                       validation_average_precision=average_precision_score(z, scores),
                       epochs=model.n_iter_, converged=model.n_iter_ < model.max_iter)
