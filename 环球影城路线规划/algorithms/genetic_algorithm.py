"""Genetic Algorithm for the USS route planner."""
import random
from algorithms.greedy import search as greedy
from rules.route_rules import is_goal
from rules.route_cost import initial_state, extend, route_key, better, result


def decode(chromosome, request, data):
    """Visit attractions in gene order, skipping infeasible extensions."""
    state = initial_state(request)
    for node_id in chromosome:
        child = extend(state, node_id, request, data)
        if child is not None:
            state = child
            # In relaxed mode, the first feasible prefix is best for
            # this ordering: appending any attraction increases time.
            if request['mode'] == 'relaxed' and is_goal(state, request):
                break
    return state


def fitness(state, request):
    # Smaller fitness is better. Feasible routes always rank first.
    if is_goal(state, request):
        return (0,) + route_key(state, request)
    # Keep some guidance for chromosomes that miss required attractions.
    missing = len(request['required'] - set(state['route']))
    return (1, missing, state['total'])


def selection(population, scores, rng):
    # Tournament selection: choose the best of three random individuals.
    indexes = rng.sample(range(len(population)), 3)
    winner = min(indexes, key=lambda i: scores[i])
    return population[winner]


def crossover(parent1, parent2, rng):
    # Order crossover (OX): preserve a segment, then fill unused genes.
    n = len(parent1)
    if n < 2:
        return parent1.copy()
    left, right = sorted(rng.sample(range(n), 2))
    child = [None] * n
    child[left:right + 1] = parent1[left:right + 1]
    used = set(child[left:right + 1])
    position = (right + 1) % n
    for i in range(n):
        gene = parent2[(right + 1 + i) % n]
        if gene not in used:
            child[position] = gene
            position = (position + 1) % n
    return child


def mutation(chromosome, rng, mutation_rate):
    # Swap or move two genes, preserving the permutation.
    if len(chromosome) >= 2 and rng.random() < mutation_rate:
        a, b = rng.sample(range(len(chromosome)), 2)
        if rng.random() < 0.5:
            chromosome[a], chromosome[b] = chromosome[b], chromosome[a]
        else:
            chromosome.insert(b, chromosome.pop(a))
    return chromosome


def search(request, data, population_size=40, generations=100,
           crossover_rate=0.9, mutation_rate=0.25, seed=42):
    if (population_size < 3 or generations < 1 or
            not 0 <= crossover_rate <= 1 or not 0 <= mutation_rate <= 1):
        raise ValueError('Invalid genetic algorithm parameters')

    if request['closed_required']:
        return result(None, complete=True)

    rng = random.Random(seed)
    candidates = list(request['candidates'])
    required = [i for i in candidates if i in request['required']]
    optional = [i for i in candidates if i not in request['required']]
    population = []
    evaluations = 0
    best = None

    # 1. Initial population: one greedy seed and random permutations.
    # Keep the greedy route itself as an incumbent, just like SA.
    initial = greedy(request, data)
    evaluations += initial['evaluations']
    if initial['route'] is not None:
        best = initial['route']
        genes = list(best['route'])
        remaining = [i for i in candidates if i not in genes]
        rng.shuffle(remaining)
        population.append(genes + remaining)

    while len(population) < population_size:
        if len(population) % 2 == 0:
            # Mix required-first chromosomes with unrestricted ones.
            first, last = required.copy(), optional.copy()
            rng.shuffle(first)
            rng.shuffle(last)
            chromosome = first + last
        else:
            chromosome = candidates.copy()
            rng.shuffle(chromosome)
        population.append(chromosome)

    # 2. Evaluate the population and keep the best feasible route.
    def evaluate_population(chromosomes):
        nonlocal best, evaluations
        scores = []
        for chromosome in chromosomes:
            state = decode(chromosome, request, data)
            evaluations += 1
            scores.append(fitness(state, request))
            if is_goal(state, request) and better(state, best, request):
                best = state
        return scores

    scores = evaluate_population(population)
    elite_count = 2

    for _ in range(generations):
        # 3. Elitism: preserve the two best individuals.
        ranked = sorted(range(population_size), key=lambda i: scores[i])
        new_population = [population[i].copy() for i in ranked[:elite_count]]
        new_scores = [scores[i] for i in ranked[:elite_count]]
        children = []

        # 4. Selection, crossover and mutation.
        while len(new_population) + len(children) < population_size:
            parent1 = selection(population, scores, rng)
            parent2 = selection(population, scores, rng)
            if rng.random() < crossover_rate:
                child = crossover(parent1, parent2, rng)
            else:
                child = parent1.copy()
            children.append(mutation(child, rng, mutation_rate))

        # 5. Form the next generation.
        population = new_population + children
        scores = new_scores + evaluate_population(children)

    # GA is a heuristic: failure is not proof of infeasibility.
    answer = result(best, evaluations=evaluations)
    answer['seed'] = seed
    return answer
