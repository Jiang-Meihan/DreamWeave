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

ZONE_TIME_TOLERANCE = 20
ZONE_PROPOSAL_INTERVAL = 5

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

def group_zone_stops(route, zones, rng):
    """Regroup a split zone at one of its existing visits."""
    positions_by_zone = {}
    for index, stop in enumerate(route):
        zone = zones[stop]
        if zone is not None:
            positions_by_zone.setdefault(zone, []).append(index)

    split_zones = [
        positions for positions in positions_by_zone.values()
        if positions[-1] - positions[0] + 1 > len(positions)
    ]
    if not split_zones:
        return None

    positions = rng.choice(split_zones)
    anchor = rng.choice(positions)
    insert_at = anchor - positions.index(anchor)
    grouped = tuple(route[index] for index in positions)
    moved = set(positions)
    remaining = tuple(stop for index, stop in enumerate(route) if index not in moved)
    return remaining[:insert_at] + grouped + remaining[insert_at:]


def preferred_route(p, feasible, tolerance):
    """Keep the most stops, then limit the trade-off against the best mode cost."""
    most_stops = max(map(len, feasible))
    costs = {
        route: p.key(route, finish)[1]
        for route, finish in feasible.items()
        if len(route) == most_stops
    }
    cutoff = min(costs.values()) + tolerance
    return min(
        (route for route, cost in costs.items() if cost <= cutoff),
        key=lambda route: (
            p.park.zone_reentries(route),
            p.walking_minutes(route),
            costs[route],
            route,
        ),
    )


def guided_search(p, curve, seed, model=None, iterations=240, pool=4,
                  explore=.25, collect=None, zone_tolerance=None):
    rng = random.Random(seed)
    proposals = random.Random(seed + 91823)
    current = initial(p, rng)
    if current is None:
        return None, 0

    t = p.evaluate(current)
    ce = p.energy(current, t)
    best, be = current, ce
    feasible = {current: t} if zone_tolerance is not None else None
    features = Features(p, curve) if model is not None or collect is not None else None
    temperature = 50.
    cooling = (.05 / temperature) ** (1 / max(iterations, 1))
    for iteration in range(iterations):
        candidate = None
        if feasible is not None and (iteration + 1) % ZONE_PROPOSAL_INTERVAL == 0:
            candidate = group_zone_stops(current, p.park.zones, proposals)
        if candidate is None:
            candidate = neighbour(current, p, rng)
            if model is not None and proposals.random() >= explore:
                choices = list(dict.fromkeys(
                    [candidate] + [neighbour(current, p, proposals) for _ in range(pool - 1)]
                ))
                vectors = [features.vector(current, route, t) for route in choices]
                candidate = choices[int(np.argmax(model.score(vectors)))]

        nt = p.evaluate(candidate)
        e = p.energy(candidate, nt) if nt is not None else math.inf
        if collect is not None:
            collect.append((features.vector(current, candidate, t), int(e < ce)))
        if nt is not None:
            if feasible is not None:
                feasible[candidate] = nt
            delta = e - ce
            if delta <= 0 or rng.random() < math.exp(-delta / temperature):
                current, t, ce = candidate, nt, e
            if e < be:
                best, be = candidate, e
        temperature *= cooling

    if feasible is not None:
        best = preferred_route(p, feasible, zone_tolerance)
    return best, iterations


def search(p, curve, seed, model, iterations=240):
    return guided_search(
        p, curve, seed, model=model, iterations=iterations, zone_tolerance=ZONE_TIME_TOLERANCE
    )[0]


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
