"""SA + Decision Tree: categorical ID3, training, prediction and full SA search."""
import random
import itertools
import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, recall_score, precision_score
from algorithms.greedy import greedy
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

def predict(tree, row):
    while 'attribute' in tree:
        child = tree['branches'].get(row[tree['attribute']])
        if child is None:
            break
        tree = child
    return tree['label']


def predict_batch(tree, X):
    return np.array([predict(tree, tuple(x)) for x in X])


def train(X, y, V, z):
    """Choose ID3 depth on validation data, then return the selected tree."""
    rows = []
    trees = []
    for depth in [2, 3, 4, 5]:
        tr = induce_tree([tuple(map(int, x)) for x in X], y.tolist(),
                         max_depth=depth, min_samples=30, min_gain=0.002)
        p = predict_batch(tr, V)
        score = balanced_accuracy_score(z, p)
        trees.append((score, tr, depth))
        rows.append(dict(model='ID3 depth ' + str(depth), training=len(X),
                         validation=len(z), accuracy=accuracy_score(z, p),
                         balanced_accuracy=score, risk_recall=recall_score(z, p, zero_division=0),
                         risk_precision=precision_score(z, p, zero_division=0)))
    _, tree, depth = max(trees, key=lambda t: t[0])
    return tree, depth, rows


def prediction_table(tree):
    # All 25,000 possible combinations of the seven discrete features.
    keys = itertools.product(range(5), range(5), range(4), range(5), range(5), range(2), range(5))
    return {k: predict(tree, k) for k in keys}


# Simulated Annealing: initial route, neighbourhood, risk energy, acceptance, cooling.
def initial(p, rng):
    r = greedy(p)
    if r is not None:
        return r
    required = sorted(p.req)
    for _ in range(40):
        rng.shuffle(required)
        r = tuple(required)
        if p.evaluate(r) is not None:
            return r
    return None

def neighbour(route, p, rng):
    r = list(route)
    unused = [i for i in p.candidates if i not in r]
    optional = [i for i in r if i not in p.req]
    action = rng.randrange(5)
    if action == 0 and len(r) > 1:
        a, b = rng.sample(range(len(r)), 2)
        r[a], r[b] = (r[b], r[a])
    elif action == 1 and len(r) > 1:
        a, b = rng.sample(range(len(r)), 2)
        r.insert(b, r.pop(a))
    elif action == 2 and unused:
        r.insert(rng.randrange(len(r) + 1), rng.choice(unused))
    elif action == 3 and optional:
        r.remove(rng.choice(optional))
    elif action == 4 and optional and unused:
        r[r.index(rng.choice(optional))] = rng.choice(unused)
    return tuple(r)

def search(p, seed, model, iterations=240):
    weight = 40 if p.mode == 'relaxed' else 120
    risk = model.get  # Lookup table of predictions from the trained classifier.
    rng = random.Random(seed)
    current = initial(p, rng)
    if current is None:
        return None
    cache = {}

    def energy(route, t):
        if route not in cache:
            cache[route] = p.energy(route, t) + (weight * risk(p.features(route, t)) if p.req else 0)
        return cache[route]
    t = p.evaluate(current)
    ce = energy(current, t)
    best = current
    be = ce
    temperature = 50.0
    cooling = (0.05 / temperature) ** (1 / iterations)
    for _ in range(iterations):
        candidate = neighbour(current, p, rng)
        nt = p.evaluate(candidate)
        if nt is not None:
            e = energy(candidate, nt)
            delta = e - ce
            if delta <= 0 or rng.random() < math.exp(-delta / temperature):
                current, ce = (candidate, e)
            if e < be:
                best, be = (candidate, e)
        temperature *= cooling
    return best
