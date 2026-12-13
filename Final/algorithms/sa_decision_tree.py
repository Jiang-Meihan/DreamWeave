"""SA + Decision Tree: categorical ID3 and neighbour-improvement guidance."""
import numpy as np
import math
from collections import Counter, defaultdict

def entropy(labels):
    n = len(labels)
    return -sum((c / n * math.log2(c / n) for c in Counter(labels).values())) if n else 0.0

def induce_tree(X, y, attributes=None, depth=0, max_depth=5, min_samples=80, min_gain=0.002, default=0):
    if not y:
        return {'label': default}
    majority = int(sum(y) * 2 >= len(y))
    leaf = {'label': majority, 'n': len(y), 'yes': sum(y)}
    if attributes is None:
        attributes = list(range(len(X[0])))
    if not attributes or len(set(y)) == 1 or depth >= max_depth or (len(y) < min_samples):
        return leaf
    h = entropy(y)
    best = None
    best_gain = 0.0
    best_parts = None
    for a in attributes:
        parts = defaultdict(list)
        for i, row in enumerate(X):
            parts[row[a]].append(i)
        gain = h - sum((len(ix) / len(y) * entropy([y[i] for i in ix]) for ix in parts.values()))
        if gain > best_gain:
            best, best_gain, best_parts = (a, gain, parts)
    if best is None or best_gain < min_gain:
        return leaf
    remaining = [a for a in attributes if a != best]
    leaf.update(attribute=best, gain=best_gain, branches={v: induce_tree([X[i] for i in ix], [y[i] for i in ix], remaining, depth + 1, max_depth, min_samples, min_gain, majority) for v, ix in best_parts.items()})
    return leaf

class DT:
    def __init__(self, tree):
        self.tree = tree

    @staticmethod
    def bins(X):
        return np.floor(np.asarray(X)*10+1e-8).astype(int)

    def score(self, X):
        out = []
        for row in self.bins(X):
            node = self.tree
            while 'attribute' in node:
                child = node['branches'].get(row[node['attribute']])
                if child is None:
                    break
                node = child
            out.append(node.get('yes', 0)/max(1,node.get('n',1)))
        return out


import random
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
    from sklearn.metrics import roc_auc_score, average_precision_score
    choices = []
    for depth in [2, 3, 4, 5]:
        tree = induce_tree(DT.bins(X).tolist(), list(y), max_depth=depth,
                           min_samples=30, min_gain=.002)
        dt = DT(tree)
        scores = dt.score(V)
        choices.append((roc_auc_score(z, scores), depth, dt,
                        average_precision_score(z, scores)))
    auc, depth, model, ap = max(choices, key=lambda x: x[0])
    return model, dict(model='ID3', depth=depth, validation_roc_auc=auc,
                       validation_average_precision=ap)
