"""SA + MLP: train a 7–16–1 network, classify risk and run full SA search."""
import math
import random
import itertools
import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, recall_score, precision_score
from algorithms.greedy import greedy


def train(X, y, V, z):
    # Same model as before: ReLU, Adam, one hidden layer of 16 nodes.
    mlp = MLPClassifier(hidden_layer_sizes=(16,), activation='relu',
                        solver='adam', max_iter=300, random_state=31,
                        early_stopping=False)
    mlp.fit(X, y)  # forward propagation, loss, backpropagation, weight update
    p = predict(mlp, V)
    row = dict(model='MLP 7–16–1', training=len(X), validation=len(z),
               accuracy=accuracy_score(z, p), balanced_accuracy=balanced_accuracy_score(z, p),
               risk_recall=recall_score(z, p, zero_division=0),
               risk_precision=precision_score(z, p, zero_division=0))
    return mlp, row


def predict(mlp, X):
    """Binary route risk: 0 = No Risk, 1 = Risk."""
    return mlp.predict(X)


def prediction_table(mlp):
    # Precompute the same 25,000 discrete inputs for efficient prediction lookup.
    keys = list(itertools.product(range(5), range(5), range(4), range(5), range(5), range(2), range(5)))
    return dict(zip(keys, predict(mlp, np.array(keys)).astype(int)))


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
