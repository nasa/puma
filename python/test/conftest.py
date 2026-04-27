"""Set BLAS thread limits before any scipy/numpy import.

Without these defaults, scipy iterative solvers run inside the test
suite spawn one BLAS thread pool per core, oversubscribing the CPU and
roughly tripling wall time. `setdefault` lets a shell override stand.
"""
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
