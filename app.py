# =============================================================
# app.py — Flask Backend for ACO / TSP Lab
# Algorithms: Ant System (AS) and Max-Min Ant System (MMAS)
# Run: python app.py
# =============================================================

import numpy as np
import random
import time
from flask import Flask, request, jsonify
from flask_cors import CORS  # pip install flask-cors

app = Flask(__name__)
CORS(app)  # Allow frontend (different port) to call this backend


# ─────────────────────────────────────────────────────────────
# SHARED UTILITY FUNCTIONS
# ─────────────────────────────────────────────────────────────

def calculate_total_distance(path, dist_matrix):
    """
    Compute the total round-trip distance for a given path.
    Goes city-by-city and adds the return leg (last → first).
    """
    total = 0
    for i in range(len(path) - 1):
        total += dist_matrix[path[i]][path[i + 1]]
    total += dist_matrix[path[-1]][path[0]]  # return to start
    return total


def select_next_city(current_city, visited, pheromone, dist_matrix, alpha, beta):
    """
    Probabilistically select the next unvisited city.
    - alpha: controls pheromone influence (τ^alpha)
    - beta:  controls heuristic influence  (1/d)^beta
    Higher alpha → more pheromone-guided
    Higher beta  → more greedy (prefer short edges)
    """
    num_cities = len(dist_matrix)
    probabilities = []

    for city in range(num_cities):
        if city not in visited:
            tau = pheromone[current_city][city] ** alpha        # pheromone factor
            eta = (1.0 / dist_matrix[current_city][city]) ** beta  # heuristic factor
            probabilities.append(tau * eta)
        else:
            probabilities.append(0)  # already visited → probability 0

    probabilities = np.array(probabilities)
    total = probabilities.sum()

    if total == 0:
        # Fallback: pick any unvisited city uniformly
        unvisited = [c for c in range(num_cities) if c not in visited]
        return random.choice(unvisited)

    probabilities /= total  # normalize to sum = 1
    return np.random.choice(range(num_cities), p=probabilities)


def build_ant_path(num_cities, pheromone, dist_matrix, alpha, beta):
    """
    Construct one ant's complete tour starting from a random city.
    Returns the full path (list of city indices).
    """
    start = random.randint(0, num_cities - 1)
    path = [start]

    while len(path) < num_cities:
        next_city = select_next_city(
            path[-1], path, pheromone, dist_matrix, alpha, beta
        )
        path.append(next_city)

    return path


# ─────────────────────────────────────────────────────────────
# ALGORITHM 1: ANT SYSTEM (AS)
# All ants deposit pheromone after each iteration.
# ─────────────────────────────────────────────────────────────

def ant_system(dist_matrix, num_ants, iterations,
               alpha=1, beta=2, rho=0.5, Q=1):
    """
    Classic Ant System by Dorigo (1992).
    Steps per iteration:
      1. Each ant builds a complete tour.
      2. Pheromone evaporates uniformly.
      3. ALL ants deposit pheromone proportional to 1/tour_cost.
    """
    num_cities = len(dist_matrix)
    # Start with uniform pheromone on all edges
    pheromone = np.ones((num_cities, num_cities))

    best_path = None
    best_cost = float('inf')

    for _ in range(iterations):
        all_paths = []
        all_costs = []

        # Step 1: Build tours for all ants
        for _ in range(num_ants):
            path = build_ant_path(num_cities, pheromone, dist_matrix, alpha, beta)
            cost = calculate_total_distance(path, dist_matrix)
            all_paths.append(path)
            all_costs.append(cost)

            # Track global best
            if cost < best_cost:
                best_cost = cost
                best_path = path[:]

        # Step 2: Pheromone evaporation
        pheromone *= (1 - rho)

        # Step 3: Pheromone deposit — ALL ants contribute
        for ant_idx in range(num_ants):
            path = all_paths[ant_idx]
            cost = all_costs[ant_idx]
            deposit = Q / cost  # better tour → more pheromone

            for j in range(num_cities - 1):
                pheromone[path[j]][path[j + 1]] += deposit
            pheromone[path[-1]][path[0]] += deposit  # closing edge

    return best_path, best_cost


# ─────────────────────────────────────────────────────────────
# ALGORITHM 2: MAX-MIN ANT SYSTEM (MMAS)
# Only the best ant deposits pheromone; values clamped to [τ_min, τ_max].
# ─────────────────────────────────────────────────────────────

def max_min_ant_system(dist_matrix, num_ants, iterations,
                       alpha=1, beta=2, rho=0.5, Q=1,
                       tau_max=5.0, tau_min=0.1):
    """
    Max-Min Ant System by Stützle & Hoos (2000).
    Key differences from AS:
      - Only the BEST ant of each iteration deposits pheromone.
      - Pheromone is clamped to [tau_min, tau_max] to prevent stagnation.
    """
    num_cities = len(dist_matrix)
    # Initialize pheromone at tau_max (exploration-friendly start)
    pheromone = np.full((num_cities, num_cities), tau_max)

    best_path = None
    best_cost = float('inf')

    for _ in range(iterations):
        all_paths = []
        all_costs = []

        # Step 1: Build tours for all ants
        for _ in range(num_ants):
            path = build_ant_path(num_cities, pheromone, dist_matrix, alpha, beta)
            cost = calculate_total_distance(path, dist_matrix)
            all_paths.append(path)
            all_costs.append(cost)

        # Step 2: Find iteration-best ant
        iter_best_idx = int(np.argmin(all_costs))
        iter_best_path = all_paths[iter_best_idx]
        iter_best_cost = all_costs[iter_best_idx]

        # Update global best
        if iter_best_cost < best_cost:
            best_cost = iter_best_cost
            best_path = iter_best_path[:]

        # Step 3: Pheromone evaporation
        pheromone *= (1 - rho)

        # Step 4: Only BEST ant deposits pheromone
        deposit = Q / iter_best_cost
        for j in range(num_cities - 1):
            pheromone[iter_best_path[j]][iter_best_path[j + 1]] += deposit
        pheromone[iter_best_path[-1]][iter_best_path[0]] += deposit

        # Step 5: Clamp pheromone to [tau_min, tau_max]
        pheromone = np.clip(pheromone, tau_min, tau_max)

    return best_path, best_cost


# ─────────────────────────────────────────────────────────────
# API ROUTES
# ─────────────────────────────────────────────────────────────

@app.route('/solve-as', methods=['POST'])
def solve_as():
    """
    POST /solve-as
    Body (JSON):
      {
        "distance_matrix": [[0,2,9,10],[1,0,6,4],[15,7,0,8],[6,3,12,0]],
        "num_ants": 10,
        "iterations": 50,
        "alpha": 1,
        "beta": 2,
        "rho": 0.5,
        "Q": 1
      }
    Returns: best_path, best_distance, execution_time
    """
    try:
        data = request.get_json()

        dist_matrix = np.array(data['distance_matrix'], dtype=float)
        num_ants    = int(data.get('num_ants', 10))
        iterations  = int(data.get('iterations', 50))
        alpha       = float(data.get('alpha', 1))
        beta        = float(data.get('beta', 2))
        rho         = float(data.get('rho', 0.5))
        Q           = float(data.get('Q', 1))

        start_time = time.time()
        best_path, best_cost = ant_system(
            dist_matrix, num_ants, iterations, alpha, beta, rho, Q
        )
        elapsed = round(time.time() - start_time, 5)

        return jsonify({
            'algorithm':      'Ant System (AS)',
            'best_path':      best_path,
            'best_distance':  best_cost,
            'execution_time': elapsed
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/solve-mmas', methods=['POST'])
def solve_mmas():
    """
    POST /solve-mmas
    Same body as /solve-as.
    Additional optional params: tau_max, tau_min
    """
    try:
        data = request.get_json()

        dist_matrix = np.array(data['distance_matrix'], dtype=float)
        num_ants    = int(data.get('num_ants', 10))
        iterations  = int(data.get('iterations', 50))
        alpha       = float(data.get('alpha', 1))
        beta        = float(data.get('beta', 2))
        rho         = float(data.get('rho', 0.5))
        Q           = float(data.get('Q', 1))
        tau_max     = float(data.get('tau_max', 5.0))
        tau_min     = float(data.get('tau_min', 0.1))

        start_time = time.time()
        best_path, best_cost = max_min_ant_system(
            dist_matrix, num_ants, iterations, alpha, beta, rho, Q, tau_max, tau_min
        )
        elapsed = round(time.time() - start_time, 5)

        return jsonify({
            'algorithm':      'Max-Min Ant System (MMAS)',
            'best_path':      best_path,
            'best_distance':  best_cost,
            'execution_time': elapsed
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/', methods=['GET'])
def health():
    return jsonify({'status': 'ACO Backend is running ✓'})


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

if __name__ == '__main__':
    print("Starting ACO Flask Backend on http://localhost:5000")
    print("Endpoints: POST /solve-as   POST /solve-mmas")
    app.run(debug=True, port=5000)
