import numpy as np
from pumapy.utilities.logger import print_warning
from scipy.sparse.linalg import bicgstab, spsolve, cg, gmres, minres
import sys
import time
import warnings


class PropertySolver:
    def __init__(self, workspace, solver_type, allowed_solvers, tolerance, maxiter, display_iter):
        # validate before the workspace copy so a bad request fails fast
        self.solver_type = solver_type
        self.allowed_solvers = allowed_solvers
        self._validate_solver_type()

        self.ws = workspace.copy()
        self.ws.log = workspace.log  # solver sections belong in the caller's log
        self.tolerance = tolerance
        self.maxiter = maxiter

        # First two sparse matrices need to be defined in Property child class, last two are optional
        self.Amat = None
        self.bvec = None
        self.initial_guess = None
        self.M = None

        # solution vector
        self.x = None

        self.del_matrices = True

        self.len_x, self.len_y, self.len_z = self.ws.matrix.shape
        self.len_xy = self.len_x * self.len_y
        self.len_xyz = self.len_xy * self.len_z

        self.callback = None
        self.display_iter = display_iter

        # memory estimate printed by compute(): number of directions solved by the calling wrapper (0 when an
        # earlier direction already printed it) and whether their fields are kept
        self.estimate_directions = 1
        self.estimate_fields = True

    def _validate_solver_type(self):
        if self.solver_type not in self.allowed_solvers:
            raise ValueError("Solver '{0}' is not available for this method (allowed: {1}).".format(
                self.solver_type, self.allowed_solvers))

    def solve(self):
        self._validate_solver_type()

        print("Solving Ax=b using {} solver".format(self.solver_type), end='')

        info = 0
        solver_warnings = []
        if self.solver_type == 'direct':
            # spsolve only warns on a singular factorization: keep the message for the check below
            with warnings.catch_warnings(record=True) as solver_warnings:
                warnings.simplefilter('always')
                self.x = spsolve(self.Amat, self.bvec)
            if not isinstance(self.x, np.ndarray):
                self.x = self.x.toarray()
        else:  # the iterative solvers take a dense right-hand side
            if not isinstance(self.bvec, np.ndarray):
                self.bvec = np.asarray(self.bvec.todense()).ravel()
            bnorm = np.linalg.norm(self.bvec)
            # Near-zero RHS (assembly noise) has trivial solution x=0; solvers
            # whose RHS carries a physical scale set rhs_zero_threshold to a
            # problem-relative value
            if bnorm <= getattr(self, 'rhs_zero_threshold', 1e-12):
                self.x = np.zeros(self.bvec.shape[0], dtype=self.bvec.dtype)
                if self.del_matrices:
                    del self.Amat, self.bvec, self.initial_guess, self.M
                print(" ... Done (zero RHS)")
                return
            print()
            self.callback = SolverDisplay(self.display_iter, self.tolerance,
                                          lambda x: np.linalg.norm(self.Amat @ x - self.bvec) / bnorm)

        # iterative solvers
        if self.solver_type == 'gmres':
            # gmres_restart is an internal experimentation hook (None = scipy's
            # default 20, which can stagnate on high-contrast periodic FV systems)
            self.x, info = gmres(self.Amat, self.bvec, x0=self.initial_guess, M=self.M,
                                 rtol=self.tolerance, maxiter=self.maxiter,
                                 restart=getattr(self, 'gmres_restart', None),
                                 callback=self.callback, callback_type='pr_norm')

        elif self.solver_type == 'minres':
            self.x, info = minres(self.Amat, self.bvec, x0=self.initial_guess, M=self.M,
                                  rtol=self.tolerance, maxiter=self.maxiter, callback=self.callback)

        elif self.solver_type == 'cg':
            self.x, info = cg(self.Amat, self.bvec, x0=self.initial_guess, M=self.M,
                              rtol=self.tolerance, maxiter=self.maxiter, callback=self.callback)

        elif self.solver_type == 'bicgstab':
            self.x, info = bicgstab(self.Amat, self.bvec, x0=self.initial_guess, M=self.M,
                                    rtol=self.tolerance, maxiter=self.maxiter, callback=self.callback)

        # Sparse backends can replace non-finite entries with zeros.
        cleaned_non_finite = any("zeroing nan and inf entries" in str(w.message).lower()
                                 for w in solver_warnings)
        if not np.all(np.isfinite(self.x)) or cleaned_non_finite:
            causes = "".join(" ({0})".format(w.message) for w in solver_warnings)
            alts = ", ".join("'{0}'".format(s) for s in self.allowed_solvers if s != self.solver_type)
            raise Exception("The {0} solve returned non-finite values (NaN or Inf){1}: the system is singular or "
                            "ill-posed for this solver. Check the material properties{2}.".format(
                                self.solver_type, causes, ", or try solver_type " + alts if alts else ""))
        for w in solver_warnings:
            warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)

        if info > 0:
            raise Exception("Convergence to tolerance not achieved: raise maxiter, loosen the tolerance or try another "
                            "solver_type.")
        elif info < 0:
            raise Exception("Solver illegal input or breakdown.")

        done = " ... Done"
        if self.solver_type != 'direct':
            # solvers stop on their own residual estimates: report the true one
            rel_res = np.linalg.norm(self.Amat @ self.x - self.bvec) / np.linalg.norm(self.bvec)
            done = " ... Done ({} iterations, relative residual {:.1e}, tolerance {:.1e})".format(
                self.callback.niter, rel_res, self.tolerance)
            # MINRES rtol controls backward error ||r||/(||A||*||x||), not ||r||/||b||.
            # For ill-conditioned systems this can be much looser than expected.
            if self.solver_type == 'minres' and rel_res > 10 * self.tolerance:
                alts = " or ".join("'{0}'".format(s) for s in ('cg', 'bicgstab')
                                   if s in self.allowed_solvers) or "'direct'"
                if self.display_iter and self.callback.niter > 0:
                    print()  # end the progress line
                print_warning("MINRES converged but the true relative residual ({:.2e}) exceeds the requested "
                              "tolerance ({:.0e}) by {:.0f}x. Consider using {} solver, or tightening the "
                              "tolerance.".format(rel_res, self.tolerance, rel_res / self.tolerance, alts))

        if self.del_matrices:
            del self.Amat, self.bvec, self.initial_guess, self.M
        print(done)


class SolverDisplay(object):
    """ Iterative solver callback: counts the iterations and, with display on, prints the count with the relative
        residual of the current iterate (gmres passes its own estimate instead), refreshed at most once a second
        and at most every 20 evaluation times, so that it costs at most about 5% of the solve """
    def __init__(self, display, tolerance, residual):
        self.niter = 0
        self.display = display
        self.tolerance = tolerance
        self.residual = residual
        self.shown = ''
        self.refreshed = time.time()
        self.interval = 1.

    def __call__(self, xk):
        self.niter += 1
        if not self.display:
            return
        if np.isscalar(xk):
            self.shown = ", estimated residual {:.1e} (tolerance {:.1e})".format(xk, self.tolerance)
        elif time.time() - self.refreshed >= self.interval:
            start = time.perf_counter()
            self.shown = ", relative residual {:.1e} (tolerance {:.1e})".format(self.residual(xk), self.tolerance)
            self.interval = max(1., 20 * (time.perf_counter() - start))
            self.refreshed = time.time()
        sys.stdout.write("\rIteration: {}{}".format(self.niter, self.shown))
