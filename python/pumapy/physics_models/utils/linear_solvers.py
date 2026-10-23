import numpy as np
from pumapy.utilities.logger import print_warning
from scipy.sparse.linalg import bicgstab, spsolve, cg, gmres, minres
import inspect
import sys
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

        # it returns answer in
        self.x = None

        self.del_matrices = True

        self.len_x, self.len_y, self.len_z = self.ws.matrix.shape
        self.len_xy = self.len_x * self.len_y
        self.len_xyz = self.len_xy * self.len_z

        self.callback = None
        self.display_iter = display_iter

    def _validate_solver_type(self):
        if self.solver_type not in self.allowed_solvers:
            raise ValueError("Solver '{0}' is not available for this method (allowed: {1}).".format(
                self.solver_type, self.allowed_solvers))

    def solve(self):
        self._validate_solver_type()

        print(f"Solving Ax=b using {self.solver_type} solver", end='')
        if self.display_iter:
            if self.solver_type == "minres":
                self.callback = MinResSolverDisplay()
            else:
                self.callback = SolverDisplay()

        info = 0
        solver_warnings = []
        if (self.solver_type == 'direct') and self.solver_type in self.allowed_solvers:
            # spsolve only warns on a singular factorization: keep the message for the check below
            with warnings.catch_warnings(record=True) as solver_warnings:
                warnings.simplefilter('always')
                self.x = spsolve(self.Amat, self.bvec)
            if not isinstance(self.x, np.ndarray):
                self.x = self.x.toarray()
        else:  # the iterative solvers take a dense right-hand side
            if not isinstance(self.bvec, np.ndarray):
                self.bvec = np.asarray(self.bvec.todense()).ravel()
            # Near-zero RHS (assembly noise) has trivial solution x=0; solvers
            # whose RHS carries a physical scale set rhs_zero_threshold to a
            # problem-relative value
            if np.linalg.norm(self.bvec) <= getattr(self, 'rhs_zero_threshold', 1e-12):
                self.x = np.zeros(self.bvec.shape[0], dtype=self.bvec.dtype)
                if self.del_matrices:
                    del self.Amat, self.bvec, self.initial_guess, self.M
                print(" ... Done (zero RHS)")
                return
            print()

        # iterative solvers
        if self.solver_type == 'gmres' and self.solver_type in self.allowed_solvers:
            # gmres_restart is an internal experimentation hook (None = scipy's
            # default 20, which can stagnate on high-contrast periodic FV systems)
            self.x, info = gmres(self.Amat, self.bvec, x0=self.initial_guess, M=self.M,
                                 rtol=self.tolerance, maxiter=self.maxiter,
                                 restart=getattr(self, 'gmres_restart', None),
                                 callback=self.callback, callback_type='pr_norm')

        elif self.solver_type == 'minres' and self.solver_type in self.allowed_solvers:
            self.x, info = minres(self.Amat, self.bvec, x0=self.initial_guess, M=self.M,
                                  rtol=self.tolerance, maxiter=self.maxiter, callback=self.callback)

        elif self.solver_type == 'cg' and self.solver_type in self.allowed_solvers:
            self.x, info = cg(self.Amat, self.bvec, x0=self.initial_guess, M=self.M,
                              rtol=self.tolerance, maxiter=self.maxiter, callback=self.callback)

        elif self.solver_type == 'bicgstab' and self.solver_type in self.allowed_solvers:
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
            raise Exception("Convergence to tolerance not achieved.")
        elif info < 0:
            raise Exception("Solver illegal input or breakdown")

        done = " ... Done"
        if self.solver_type != 'direct':
            # solvers stop on their own residual estimates; bicgstab's last displayed one can be half an iteration old
            rel_res = np.linalg.norm(self.Amat @ self.x - self.bvec) / np.linalg.norm(self.bvec)
            done = " ... Done (relative residual {:.1e}, tolerance {:.1e})".format(rel_res, self.tolerance)
            # MINRES rtol controls backward error ||r||/(||A||*||x||), not ||r||/||b||.
            # For ill-conditioned systems this can be much looser than expected.
            if self.solver_type == 'minres' and rel_res > 10 * self.tolerance:
                alts = " or ".join("'{0}'".format(s) for s in ('cg', 'bicgstab')
                                   if s in self.allowed_solvers) or "'direct'"
                if self.callback is not None and self.callback.niter > 0:
                    print()  # end the progress line
                print_warning(f"MINRES converged but the true relative residual ({rel_res:.2e}) "
                              f"exceeds the requested tolerance ({self.tolerance:.0e}) by "
                              f"{rel_res / self.tolerance:.0f}x. Consider using {alts} "
                              f"solver, or tightening the tolerance.")

        if self.del_matrices:
            del self.Amat, self.bvec, self.initial_guess, self.M
        print(done)


class SolverDisplay(object):
    def __init__(self):
        self.niter = 0

    def __call__(self, rk=None):
        self.niter += 1
        try:
            frame = inspect.currentframe().f_back
            loc = frame.f_locals
            resid = loc.get('resid', loc.get('presid', None))
            if resid is None and 'r' in loc:
                resid = np.linalg.norm(loc['r'])
            target = loc.get('atol', loc.get('rtol', None))
            if resid is not None and target is not None:
                sys.stdout.write(f"\rIteration: {self.niter}, residual = {resid:0.10f} --> target = {target:0.10f}")
            else:
                sys.stdout.write(f"\rIteration: {self.niter}")
        except Exception:
            sys.stdout.write(f"\rIteration: {self.niter}")


class MinResSolverDisplay(object):
    def __init__(self):
        self.niter = 0

    def __call__(self, rk=None):
        self.niter += 1
        try:
            frame = inspect.currentframe().f_back
            loc = frame.f_locals
            test1 = loc.get('test1', None)
            test2 = loc.get('test2', None)
            tol = loc.get('rtol', loc.get('tol', None))
            if test1 is not None and test2 is not None and tol is not None:
                sys.stdout.write(f"\rIteration: {self.niter}, residual ({test1:0.10f}, {test2:0.10f}) --> target = {tol:0.10f}")
            else:
                sys.stdout.write(f"\rIteration: {self.niter}")
        except Exception:
            sys.stdout.write(f"\rIteration: {self.niter}")
