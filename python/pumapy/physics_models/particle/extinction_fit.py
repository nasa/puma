"""Extinction estimate from censored ray lengths, shared by the radiation solvers."""
import numpy as np
from matplotlib import pyplot as plt


def censored_exponential_rate(hits, travel, population):
    """Censored exponential rate, hits / observed travel, and its source-sampling standard error.

    ``hits`` and ``travel`` are per source (travel: hit lengths plus censored travel), the sources drawn without
    replacement from ``population`` void voxels. Returns (0, nan) without hits; the error is nan for fewer than two
    sources and zero when every void voxel is a source.
    """
    hits = np.asarray(hits, dtype=float)
    travel = np.asarray(travel, dtype=float)
    total_hits = hits.sum()
    if total_hits == 0:
        return 0.0, np.nan
    total_travel = travel.sum()
    beta = total_hits / total_travel
    n = hits.size
    if n < 2:
        return float(beta), np.nan
    fpc = max(0.0, 1.0 - n / population)
    beta_std = np.sqrt(fpc * n / (n - 1) * np.sum((hits - beta * travel) ** 2)) / total_travel
    return float(beta), float(beta_std)


def survival_curve(lengths, hit_mask):
    """Kaplan-Meier survival of censored ray lengths, as step points from (0, 1) to the longest length."""
    order = np.lexsort((~hit_mask, lengths))  # at equal lengths, hits before censored rays
    lengths, hit_mask = lengths[order], hit_mask[order]
    at_risk = np.arange(lengths.size, 0, -1, dtype=float)
    survival = np.cumprod(np.where(hit_mask, 1.0 - 1.0 / at_risk, 1.0))[hit_mask]
    last = survival[-1] if survival.size else 1.0
    return (np.concatenate(([0.], lengths[hit_mask], [lengths[-1]])),
            np.concatenate(([1.], survival, [last])))


def plot_survival(lengths, hit_mask, beta, beta_std, export_pathname, title):
    """Save the survival curve of the ray lengths (physical units) against exp(-beta s)."""
    s, survival = survival_curve(lengths, hit_mask)
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.step(s, survival, 'k-', where='post', label="Ray lengths")
    grid = np.linspace(0., float(lengths.max()), 200)
    ax.plot(grid, np.exp(-beta * grid), 'r-', label="Exp. fit")
    ax.set_xlim(0, float(lengths.max()))
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Ray length")
    ax.set_ylabel("I(s)/I_0")
    ax.grid()
    ax.legend(loc="upper right")
    ax.set_title("{}\nbeta: {:.4g} +/- {:.2g}".format(title, beta, beta_std))
    fig.tight_layout()
    fig.savefig(export_pathname)
    plt.close(fig)
