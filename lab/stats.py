"""Paired statistics. Seeds are averaged within task first; the task is the unit."""
import numpy as np
from scipy.stats import binomtest, fisher_exact


def mcnemar_exact(gains, losses):
    n = gains + losses
    return float(binomtest(gains, n, 0.5).pvalue) if n else 1.0


def bootstrap_diff_ci(a, b, iterations=10000, seed=520):
    """95% CI of mean(b - a) for paired per-task scores."""
    d = np.asarray(b, float) - np.asarray(a, float)
    if len(d) == 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (iterations, len(d)))].mean(axis=1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def sign_flip_p(a, b, iterations=20000, seed=520):
    """Two-sided paired permutation test on per-task mean scores."""
    d = np.asarray(b, float) - np.asarray(a, float)
    d = d[d != 0]
    if len(d) == 0:
        return 1.0
    rng = np.random.default_rng(seed)
    observed = abs(d.mean())
    flips = rng.choice([-1, 1], (iterations, len(d)))
    return float(((np.abs((flips * d).mean(axis=1)) >= observed - 1e-12).sum() + 1) / (iterations + 1))


def holm(pvalues):
    """Holm-adjusted p-values, in the input order."""
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    adjusted = [0.0] * len(pvalues)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def fisher_p(a, n_a, b, n_b):
    return float(fisher_exact([[a, n_a - a], [b, n_b - b]])[1])
