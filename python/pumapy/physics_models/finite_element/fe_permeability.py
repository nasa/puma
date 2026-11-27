"""
The finite element method and its implementation are based on:

Lopes, P.C., Vianna, R.S., Sapucaia, V.W., Semeraro, F., Leiderman, R. and Pereira, A.M., 2023.
Simulation toolkit for digital material characterization of large image-based microstructures.
Computational Materials Science, 219, p.112021.
(https://www.sciencedirect.com/science/article/pii/S0927025623000150)

The formulation differs from the paper's in two respects. First, the pressure is stabilized by a continuous interior
penalty on the jumps of the normal pressure gradient across faces shared by two fluid voxels, in place of the paper's
element pressure stabilization. The penalty vanishes for linear pressures, so wherever a linear pressure can balance
the body force, as in closed pores and blocked directions, fluid at rest satisfies the discrete equations exactly. This
stabilization is described in:

Burman, E. and Hansbo, P., 2006. Edge stabilization for the generalized Stokes problem: a continuous interior penalty
method. Computer Methods in Applied Mechanics and Engineering, 195(19-22), pp.2393-2410.

Second, at each node the fluid voxels around it share one pressure unknown only if they are connected through a chain
of shared faces that contain the node, so pore regions that meet only along an edge or at a corner keep separate
pressures.
"""
from pumapy.utilities.timer import Timer
from pumapy.utilities.logger import print_warning
from pumapy.utilities.workspace import Workspace
from pumapy.physics_models.utils.linear_solvers import PropertySolver, SolverDisplay
from pumapy.material_properties.volume_fraction import compute_volume_fraction
from pumapy.utilities.generic_checks import estimate_max_memory
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import LinearOperator, minres
import numpy as np
import numbers


# element corner coordinates on the unit cell; the element axes run along the grid's +j, -i and +k
CORNERS = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]])
BLOCK = 8192  # cells per block of the matrix-free product


def fluid_face_pairs(shape, cells):
    # Face-adjacent fluid cells of `cells` (Fortran-ordered ids in a periodic grid of `shape`), per element axis a:
    # (a, lower, upper) as indices into `cells`, the upper cell following the lower one along a
    lookup = np.full(int(np.prod(shape)), -1, dtype=np.int64)
    lookup[cells] = np.arange(cells.size)
    position = np.unravel_index(cells, shape, order='F')
    pairs = []
    for axis, grid_axis, step in ((0, 1, 1), (1, 0, -1), (2, 2, 1)):
        neighbor = list(position)
        neighbor[grid_axis] = (neighbor[grid_axis] + step) % shape[grid_axis]
        upper = lookup[np.ravel_multi_index(neighbor, shape, order='F')]
        lower = np.flatnonzero(upper >= 0)
        pairs.append((axis, lower, upper[lower]))
    return pairs


def face_derivatives():
    # per element axis a: the 4 x 8 normal pressure derivative at the 2 x 2 Gauss points of a face normal to a, times
    # the square root of the quadrature weight (equal on both faces of a cell along a)
    points = (1 + np.array([-1., 1.]) / np.sqrt(3)) / 2
    derivatives = []
    for axis in range(3):
        tangent = [k for k in range(3) if k != axis]
        rows = []
        for s in points:
            for t in points:
                factors = np.where(CORNERS[:, tangent] == 1, (s, t), (1 - s, 1 - t))
                rows.append((2 * CORNERS[:, axis] - 1) * factors.prod(axis=1) / 2)
        derivatives.append(np.array(rows))
    return derivatives


def face_jump_matrices(gamma):
    # per element axis: gamma C^T C with C = [D, -D], the normal pressure derivative jump from the lower cell to the
    # upper one (16 unknowns: the lower cell's 8, then the upper cell's)
    return [gamma * np.hstack((d, -d)).T @ np.hstack((d, -d)) for d in face_derivatives()]


def face_connected_pressure(pairs, count):
    # Pressure labels (8 x count) of `count` fluid cells and their number: corners at one node share a label only
    # through a chain of shared fluid faces, so regions meeting at an edge or a corner keep separate pressures
    rows, cols = [], []
    for axis, lower, upper in pairs:
        for corner in np.flatnonzero(CORNERS[:, axis] == 1):
            match = CORNERS[corner].copy()
            match[axis] = 0
            rows.append(8 * lower + corner)
            cols.append(8 * upper + np.flatnonzero((CORNERS == match).all(axis=1))[0])
    rows, cols = np.concatenate(rows), np.concatenate(cols)
    graph = coo_matrix((np.ones(rows.size), (rows, cols)), shape=(8 * count, 8 * count))
    number, labels = connected_components(graph, directed=False)
    return labels.reshape(count, 8).T, number


class Permeability(PropertySolver):

    def __init__(self, workspace, solid_cutoff, direction, tolerance, maxiter, solver_type, display_iter,
                 matrix_free, preconditioner, output_fields):
        # validate before any use: the workspace is copied by the base
        # constructor and the cutoff is consumed by the binarization below
        if not isinstance(workspace, Workspace):
            raise Exception("Workspace must be a puma.Workspace.")
        if not (isinstance(solid_cutoff, tuple) and len(solid_cutoff) == 2
                and all(isinstance(c, numbers.Integral) and not isinstance(c, bool)
                        for c in solid_cutoff)
                and 0 <= solid_cutoff[0] <= solid_cutoff[1] <= 65535):
            raise Exception("solid_cutoff must be a tuple(int, int) with 0 <= low <= high <= 65535 indicating the "
                            "solid ID range in the workspace.")

        allowed_solvers = ['minres', 'direct']
        super().__init__(workspace, solver_type, allowed_solvers, tolerance, maxiter, display_iter)

        # binarize the solver's copy without logging into the caller's log
        self.ws.matrix = np.where(np.logical_and(self.ws.matrix >= solid_cutoff[0], self.ws.matrix <= solid_cutoff[1]),
                                  np.uint16(1), np.uint16(0))
        if solver_type == "direct" or matrix_free:
            self.ws.matrix = self.ws.matrix.swapaxes(1, 0)

        self.direction = direction
        self.matrix_free = matrix_free
        self.voxlength = self.ws.voxel_length
        self.len_x, self.len_y, self.len_z = self.ws.matrix.shape
        self.nel = self.len_x * self.len_y
        self.nels = self.nel * self.len_z

        # from create_element_matrices
        self.k = np.zeros((24, 24), dtype=float)
        self.g = np.zeros((24, 8), dtype=float)
        self.f = np.zeros((8, 1), dtype=float)
        self.SN = np.zeros((3, 24), dtype=float)

        # from initialize
        self.mgdlF = None
        self.nelF = None
        self.reduce = None

        # from generate_mf_inds_and_preconditioner
        self.el_dof_v, self.el_dof_p, self.only_fluid, self.v_fluid = None, None, None, None
        self.preconditioner = preconditioner

        # from solve
        self.x_full = None
        self.solve_records = []  # one per load solved by MINRES: iterations, MINRES calls, true relative residual
        self.keff = np.zeros((3, 3))
        self.solve_time = -1
        self.output_fields = output_fields
        self.ux, self.uy, self.uz = None, None, None

    def compute(self):
        t = Timer()
        estimate_max_memory("permeability", self.ws.get_shape(), self.solver_type,
                            mf=self.matrix_free, perm_fluid_vf=self.ws.porosity((0, 0), display=False),
                            directions=3 if self.direction == 'xyz' else 1, output_fields=self.output_fields)
        self.create_element_matrices()
        self.initialize()
        self.assemble_Amatrix()
        print("Time to setup system: {}".format(t.elapsed()))
        t.reset()
        self.solve()
        print("Time to solve: {}\n".format(t.elapsed()))
        self.solve_time = t.elapsed()

    def initialize(self):
        print("Initializing indexing matrices ... ", flush=True, end='')

        # matrix with element connectivity with Periodic boundary conditions (PBC).
        # Node IDs are reshaped/ravelled in Fortran order throughout this block
        # to match the workspace flattening (`self.ws.matrix.ravel(order='F')`)
        # consumed by the downstream solver path.
        mConectP1 = np.zeros((self.nel, 4, self.len_z + 1), dtype=np.uint32)
        aux = 1
        for k in range(self.len_z):
            mIdNosP = np.reshape(np.arange(aux, aux + self.nel, dtype=np.uint32), (self.len_x, self.len_y), order='F')
            mIdNosP = np.append(mIdNosP, mIdNosP[0][np.newaxis], axis=0)  # Numbering bottom nodes
            mIdNosP = np.append(mIdNosP, mIdNosP[:, 0][:, np.newaxis], axis=1)  # Numbering right nodes
            mConectP1[:, 0, k] = np.ravel(mIdNosP[1:, :-1], order='F')
            mConectP1[:, 1, k] = np.ravel(mIdNosP[1:, 1:], order='F')
            mConectP1[:, 2, k] = np.ravel(mIdNosP[:-1, 1:], order='F')
            mConectP1[:, 3, k] = np.ravel(mIdNosP[:-1, :-1], order='F')
            aux += self.nel
        del mIdNosP
        mConectP1[:, :, -1] = mConectP1[:, :, 0]

        mConectP = np.zeros((self.nels, 8), dtype=np.uint32)
        for k in range(self.len_z):
            mConectP[self.nel * k:self.nel * (k + 1), :4] = mConectP1[:, :, k]
            mConectP[self.nel * k:self.nel * (k + 1), 4:] = mConectP1[:, :, k + 1]
        del mConectP1

        # matrix to reduce the system
        resolveF_u = np.arange(1, self.nels * 3 + 1, dtype=np.uint32)
        nosnulos = np.unique(mConectP[np.where(self.ws.matrix.ravel(order='F') > 0)[0], :8])
        gdlnulos = np.hstack((nosnulos * 3 - 2, nosnulos * 3 - 1, nosnulos * 3))
        resolveF_u = np.delete(resolveF_u, gdlnulos - 1)
        del nosnulos, gdlnulos

        # degrees of freedom matrix
        velF = np.where(self.ws.matrix.ravel(order='F') == 0)[0].astype(np.uint32)  # only fluid elements
        self.nelF = velF.shape[0]
        self.face_pairs = fluid_face_pairs(self.ws.matrix.shape, velF)
        pressure_labels, self.n_pressure = face_connected_pressure(self.face_pairs, self.nelF)
        self.reduce = np.hstack((resolveF_u - 1, 3 * self.nels + np.arange(self.n_pressure)))
        del resolveF_u
        self.mgdlF = np.zeros((32, self.nelF), dtype=np.uint32)
        self.mgdlF[np.arange(0, 24, 3)] = mConectP[velF, np.arange(8)[:, np.newaxis]] * 3 - 3
        self.mgdlF[np.arange(1, 24, 3)] = mConectP[velF, np.arange(8)[:, np.newaxis]] * 3 - 2
        self.mgdlF[np.arange(2, 24, 3)] = mConectP[velF, np.arange(8)[:, np.newaxis]] * 3 - 1
        self.mgdlF[24:] = 3 * self.nels + pressure_labels
        if self.solver_type == 'direct':
            # pressures of fluid clusters without a free velocity node are coupled to nothing: leave them out
            free = np.zeros(3 * self.nels, dtype=bool)
            free[self.reduce[self.reduce < 3 * self.nels]] = True
            edges = np.hstack([np.vstack((lower, upper)) for axis, lower, upper in self.face_pairs])
            count, cluster = connected_components(coo_matrix((np.ones(edges.shape[1]), (edges[0], edges[1])),
                                                             shape=(self.nelF, self.nelF)), directed=False)
            moving = np.zeros(count, dtype=bool)
            np.logical_or.at(moving, cluster, free[self.mgdlF[:24]].any(axis=0))
            kept = np.zeros(self.n_pressure, dtype=bool)
            kept[(self.mgdlF[24:, moving[cluster]] - 3 * self.nels).ravel()] = True
            self.reduce = np.hstack((self.reduce[self.reduce < 3 * self.nels], 3 * self.nels + np.flatnonzero(kept)))
        del mConectP, velF
        if self.matrix_free and self.solver_type != 'direct':
            self.face_pairs = None  # the matrix-free route keeps its own pairs

        # creates indexing for matrix-free and M preconditioner
        self.generate_mf_inds_and_preconditioner()
        print("Done")

    def assemble_Amatrix(self):
        print("Creating A matrix ... ", flush=True, end='')
        if not self.matrix_free or self.solver_type == 'direct':
            if self.solver_type == 'direct':
                del self.el_dof_v, self.el_dof_p, self.only_fluid, self.v_fluid
            iK = np.repeat(np.reshape(self.mgdlF[:24], self.nelF * 24, order='F'), 24)
            iG = np.repeat(np.reshape(self.mgdlF[:24], self.nelF * 24, order='F'), 8)
            jG = np.reshape(np.repeat(self.mgdlF[24:], 24, axis=1), self.nelF * 192, order='F')
            iA = np.hstack((iK, iG, jG))
            del iK
            jK = np.reshape(np.repeat(self.mgdlF[:24], 24, axis=1), self.nelF * 576, order='F')
            jA = np.hstack((jK, jG, iG))
            del jK, jG, iG
            k_f = self.k.ravel()
            g_f = self.g.ravel()
            coeff = np.hstack((np.tile(k_f, self.nelF), np.tile(g_f, self.nelF), np.tile(g_f, self.nelF)))
            size = 3 * self.nels + self.n_pressure

            self.Amat = coo_matrix((coeff, (iA, jA)), shape=(size, size)).tocsc()
            del coeff, iA, jA
            # pressure stabilization -gamma C^T C, one row of C per Gauss point of each fluid-fluid face
            rows, cols, values, count = [], [], [], 0
            for (axis, lower, upper), derivative in zip(self.face_pairs, face_derivatives()):
                ids = np.vstack((self.mgdlF[24:, lower], self.mgdlF[24:, upper]))
                shape = (4, 16, lower.size)
                rows.append(np.broadcast_to(count + np.arange(4 * lower.size).reshape(4, 1, -1), shape).ravel())
                cols.append(np.broadcast_to(ids, shape).ravel())
                values.append(np.broadcast_to(np.hstack((derivative, -derivative))[:, :, np.newaxis], shape).ravel())
                count += 4 * lower.size
            jumps = coo_matrix((np.concatenate(values), (np.concatenate(rows), np.concatenate(cols))),
                               shape=(count, size)).tocsr()
            del rows, cols, values
            self.Amat = (self.Amat - self.gamma * (jumps.T @ jumps)).tocsc()
            del jumps

            # Reducing system of equations
            self.Amat = self.Amat[self.reduce][:, self.reduce]
            if self.preconditioner and self.solver_type != 'direct':
                diagonal = self.Amat.diagonal()
                mass = np.bincount(self.mgdlF[24:].ravel(), np.repeat(self.f.ravel(), self.nelF),
                                   3 * self.nels + self.n_pressure)[self.reduce]
                self.M = self.scaling_matrix(np.where(self.reduce >= 3 * self.nels, mass - diagonal, diagonal))

        else:  # matrix-free mat-vec function
            n = self.reduce.shape[0]
            el_dof_p, k, g = self.el_dof_p, self.k, self.g
            derivatives = face_derivatives()
            pairs = [(derivatives[axis], self.gamma * derivatives[axis].T, lower, upper)
                     for axis, lower, upper in self.mf_face_pairs]
            cells = el_dof_p.shape[1]
            # per block of cells: the velocity unknowns it touches and each element entry's position among them
            # (no-slip entries point to the zero appended at index n)
            blocks = []
            for start in range(0, cells, BLOCK):
                block = slice(start, min(start + BLOCK, cells))
                ids = np.where(self.only_fluid[:, block], self.el_dof_v[:, block], np.uint32(n))
                touched, local = np.unique(ids.ravel(), return_inverse=True)
                blocks.append((block, touched, local.reshape(ids.shape).astype(np.uint32)))
            extended = np.zeros(n + 1)

            def matvec(x):
                extended[:n] = x
                pressure = extended[el_dof_p]
                # face-jump stabilization: each fluid-fluid face takes its two cells' normal derivative difference
                pressure_rows = np.zeros((8, cells))
                for derivative, scaled, lower, upper in pairs:
                    normal = derivative @ pressure
                    jump = normal[:, lower] - normal[:, upper]
                    sums = np.zeros_like(normal)
                    # per axis, each cell is the lower (and the upper) cell of at most one face
                    sums[:, lower] = jump
                    sums[:, upper] -= jump
                    pressure_rows -= scaled @ sums
                y = np.zeros(n + 1)
                for block, touched, local in blocks:
                    velocity = extended[touched][local]
                    y[touched] += np.bincount(local.ravel(), (k @ velocity + g @ pressure[:, block]).ravel(),
                                              touched.size)
                    pressure_rows[:, block] += g.T @ velocity
                y += np.bincount(el_dof_p.ravel(), pressure_rows.ravel(), n + 1)
                return y[:n]
            self.Amat = LinearOperator(shape=(n, n), matvec=matvec, dtype=float)
        print("Done")

    def assemble_bvector(self, direction):
        print("Creating b vector ... ", flush=True, end='')
        if direction == 'd':  # direct solver
            iF = np.hstack((np.reshape(self.mgdlF[1:24:3], self.nelF * 8, order='F'),
                            np.reshape(self.mgdlF[:24:3], self.nelF * 8, order='F'),
                            np.reshape(self.mgdlF[2:24:3], self.nelF * 8, order='F')))
            jF = np.hstack((np.zeros(self.nelF * 8, dtype=np.uint8),
                            np.ones(self.nelF * 8, dtype=np.uint8),
                            np.full(self.nelF * 8, 2, dtype=np.uint8)))
            sF = np.squeeze(np.tile(self.f, (self.nelF * 3, 1)))
            shape = (3 * self.nels + self.n_pressure, 3)
        else:
            if direction == 'x':
                iF = np.reshape(self.mgdlF[1:24:3], self.nelF * 8, order='F')
            elif direction == 'y':
                iF = np.reshape(self.mgdlF[:24:3], self.nelF * 8, order='F')
            else:
                iF = np.reshape(self.mgdlF[2:24:3], self.nelF * 8, order='F')
            jF = np.zeros(self.nelF * 8, dtype=np.uint8)
            sF = np.squeeze(np.tile(self.f, (self.nelF, 1)))
            shape = (3 * self.nels + self.n_pressure, 1)

        self.bvec = coo_matrix((sF, (iF, jF)), shape=shape).tocsc()[self.reduce]
        print("Done")

    def solve(self):
        if not np.any(self.reduce < 3 * self.nels):
            print_warning("No velocity node is surrounded by fluid voxels (every fluid channel is narrower than two "
                          "voxels): the permeability is zero at this resolution.")
        if self.solver_type != "direct":
            self.x_full = np.zeros(3 * self.nels + self.n_pressure, dtype=float)
            self.del_matrices = False
        else:
            self.x_full = np.zeros((3 * self.nels + self.n_pressure, 3), dtype=float)

        for d in self.direction:
            if self.solver_type != "direct":
                print("Running {} direction".format(d))
            self.assemble_bvector(d)
            if self.solver_type == 'direct':
                self.solve_direct()
            else:
                print("Solving Ax=b using minres solver", end='')
                self.x = None  # free the previous direction's solution before this solve
                self.x = self.checked_minres(self.bvec)
            self.x_full[self.reduce] = self.x
            self.compute_effective_coefficient(d)
            if len(self.direction) > 1:  # 'all': each column as its direction ends
                i = 'xyz'.index(d)
                print('\nEffective permeability tensor ({} column): \n{}'.format(
                    ('first', 'second', 'third')[i], self.keff[:, i] * self.voxlength ** 2 / self.nels))

        self.keff = (self.keff * self.voxlength ** 2) / self.nels
        print('\nEffective permeability tensor: \n{}'.format(self.keff))

    def solve_direct(self):
        # one factorization for the three loads, accepted only if every load meets tol; otherwise each load is solved
        # by MINRES (the system can be singular beyond its constant pressure modes)
        if not self.reduce.size:  # no unknowns: no velocity node is free
            self.x = np.zeros((0, 3))
            return
        load = np.asarray(self.bvec.todense())
        self.del_matrices = False
        try:
            super().solve()
            norms = np.linalg.norm(self.Amat @ self.x - load, axis=0) / np.linalg.norm(load, axis=0)
            reason = "relative residual {:.1e}".format(norms.max())
            accepted = np.all(np.isfinite(self.x)) and norms.max() <= self.tolerance
        except Exception as error:
            reason, accepted = str(error), False
        if not accepted:
            print_warning("The direct solve does not meet tol ({}); solving each load with minres.".format(reason))
            self.x = np.column_stack([self.checked_minres(load[:, i]) for i in range(load.shape[1])])

    def checked_minres(self, load):
        # MINRES stops on its own residual estimate, so it is restarted on the true residual until
        # ||b - Ax|| <= tol ||b||, within maxiter iterations in total; otherwise an Exception is raised
        load = np.asarray(load.todense() if hasattr(load, 'todense') else load, dtype=float).ravel()
        norm = np.linalg.norm(load)
        solution = np.zeros_like(load)
        if norm == 0:
            print(" ... Done (zero load)")
            return solution
        residual, used, calls = load, 0, 0
        residual_norm, correction_rtol = norm, 1e-4
        display = SolverDisplay(self.display_iter, self.tolerance, None)
        while True:
            # the live residual is the full solution's: the correction's iterate added
            display.residual = lambda c, r=residual: np.linalg.norm(r - self.Amat @ c) / norm
            rtol = max(1e-15, 1e-3 * self.tolerance) if calls == 0 else \
                max(1e-15, min(correction_rtol, 1e-4 * self.tolerance * norm / residual_norm))
            correction, info = minres(self.Amat, residual, rtol=rtol, maxiter=self.maxiter - used, M=self.M,
                                      callback=display)
            stalled = display.niter == used
            used, calls = display.niter, calls + 1
            solution = solution + correction
            residual = load - self.Amat @ solution
            next_norm = np.linalg.norm(residual)
            relative = next_norm / norm
            if not np.isfinite(relative):
                raise Exception("The minres solve returned non-finite values (NaN or Inf).")
            if relative <= self.tolerance:
                self.solve_records.append(dict(iterations=used, minres_calls=calls, relative_residual=relative))
                print(" ... Done ({} iterations, relative residual {:.1e}, tolerance {:.1e})".format(
                    used, relative, self.tolerance))
                return solution
            if info < 0 or stalled or used >= self.maxiter:
                raise Exception("The minres solve did not reach tol = {:.1e} within maxiter = {} iterations "
                                "(relative residual {:.1e}): increase maxiter or tol.".format(
                                    self.tolerance, self.maxiter, relative))
            # a correction that reduces the residual by less than 10% tightens the inner tolerance tenfold for this load
            if calls > 1 and next_norm > 0.9 * residual_norm:
                correction_rtol = max(1e-15, 0.1 * rtol)
            residual_norm = next_norm

    def compute_effective_coefficient(self, d):
        inds = np.arange(1, self.nels + 1)

        # the internal node numbering is mirrored relative to the workspace
        # axes: the sign maps below convert the solution into the workspace frame
        if d == "d":  # if direct solver, then x_full contains the 3 solutions
            self.keff[0, 0] =   np.sum(self.x_full[inds * 3 - 3, 1])
            self.keff[1, 0] = - np.sum(self.x_full[inds * 3 - 2, 1])
            self.keff[2, 0] =   np.sum(self.x_full[inds * 3 - 1, 1])
            self.keff[0, 1] = - np.sum(self.x_full[inds * 3 - 3, 0])
            self.keff[1, 1] =   np.sum(self.x_full[inds * 3 - 2, 0])
            self.keff[2, 1] = - np.sum(self.x_full[inds * 3 - 1, 0])
            self.keff[0, 2] =   np.sum(self.x_full[inds * 3 - 3, 2])
            self.keff[1, 2] = - np.sum(self.x_full[inds * 3 - 2, 2])
            self.keff[2, 2] =   np.sum(self.x_full[inds * 3 - 1, 2])
            if self.output_fields:
                self.ux = np.zeros((self.len_x, self.len_y, self.len_z, 3))
                self.uy = np.zeros((self.len_x, self.len_y, self.len_z, 3))
                self.uz = np.zeros((self.len_x, self.len_y, self.len_z, 3))
                u = self.element_velocity(self.x_full[:, 1])
                self.ux[:, :, :, 0] =   np.reshape(u[0], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                self.ux[:, :, :, 1] = - np.reshape(u[1], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                self.ux[:, :, :, 2] =   np.reshape(u[2], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                u = self.element_velocity(self.x_full[:, 0])
                self.uy[:, :, :, 0] = - np.reshape(u[0], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                self.uy[:, :, :, 1] =   np.reshape(u[1], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                self.uy[:, :, :, 2] = - np.reshape(u[2], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                u = self.element_velocity(self.x_full[:, 2])
                self.uz[:, :, :, 0] =   np.reshape(u[0], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                self.uz[:, :, :, 1] = - np.reshape(u[1], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                self.uz[:, :, :, 2] =   np.reshape(u[2], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                self.ux = self.ux.swapaxes(0, 1)
                self.uy = self.uy.swapaxes(0, 1)
                self.uz = self.uz.swapaxes(0, 1)
        else:
            if d == "x":
                self.keff[0, 0] =   np.sum(self.x_full[inds * 3 - 2])
                self.keff[1, 0] = - np.sum(self.x_full[inds * 3 - 3])
                self.keff[2, 0] = - np.sum(self.x_full[inds * 3 - 1])
            elif d == "y":
                self.keff[0, 1] = - np.sum(self.x_full[inds * 3 - 2])
                self.keff[1, 1] =   np.sum(self.x_full[inds * 3 - 3])
                self.keff[2, 1] =   np.sum(self.x_full[inds * 3 - 1])
            else:
                self.keff[0, 2] = - np.sum(self.x_full[inds * 3 - 2])
                self.keff[1, 2] =   np.sum(self.x_full[inds * 3 - 3])
                self.keff[2, 2] =   np.sum(self.x_full[inds * 3 - 1])

            if self.output_fields:
                if not self.matrix_free:
                    u = self.element_velocity(self.x_full)
                if d == "x":
                    if not self.matrix_free:
                        self.ux = np.zeros((self.len_x, self.len_y, self.len_z, 3))
                        self.ux[:, :, :, 0] =   np.reshape(u[1], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                        self.ux[:, :, :, 1] = - np.reshape(u[0], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                        self.ux[:, :, :, 2] = - np.reshape(u[2], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                    else:
                        self.ux = self.reconstruct_velocity()
                        self.ux[:, :, :, [1, 2]] = - self.ux[:, :, :, [1, 2]]
                elif d == "y":
                    if not self.matrix_free:
                        self.uy = np.zeros((self.len_x, self.len_y, self.len_z, 3))
                        self.uy[:, :, :, 0] = - np.reshape(u[1], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                        self.uy[:, :, :, 1] =   np.reshape(u[0], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                        self.uy[:, :, :, 2] =   np.reshape(u[2], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                    else:
                        self.uy = self.reconstruct_velocity()
                        self.uy[:, :, :, 0] = - self.uy[:, :, :, 0]
                else:
                    if not self.matrix_free:
                        self.uz = np.zeros((self.len_x, self.len_y, self.len_z, 3))
                        self.uz[:, :, :, 0] = - np.reshape(u[1], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                        self.uz[:, :, :, 1] =   np.reshape(u[0], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                        self.uz[:, :, :, 2] =   np.reshape(u[2], (self.len_x, self.len_y, self.len_z), order='F') * self.voxlength **2
                    else:
                        self.uz = self.reconstruct_velocity()
                        self.uz[:, :, :, 0] = - self.uz[:, :, :, 0]

    def reconstruct_velocity(self):
        u = np.sum(self.SN[np.arange(3), 3 * np.arange(8)[:, np.newaxis] + np.arange(3), np.newaxis] * \
                   self.x[self.el_dof_v[3 * np.arange(8)[:, np.newaxis] + np.arange(3)]] * \
                   self.only_fluid[3 * np.arange(8)[:, np.newaxis] + np.arange(3)], axis=0)
        u_full = np.zeros((3, self.nels), dtype=float)
        u_full[:, self.v_fluid - 1] = u
        u_full = np.stack((np.reshape(u_full[1], (self.len_y, self.len_x, self.len_z), order='F'),
                           np.reshape(u_full[0], (self.len_y, self.len_x, self.len_z), order='F'),
                           np.reshape(u_full[2], (self.len_y, self.len_x, self.len_z), order='F')), axis=3)
        return u_full * self.voxlength **2

    def element_velocity(self, x):
        # element-mean velocity (the SN weights reconstruct_velocity applies) of a
        # nodal solution in the assembled DOF numbering; zero in solid elements
        u = np.zeros((3, self.nels))
        fluid = np.flatnonzero(self.ws.matrix.ravel(order='F') == 0)
        for c in range(3):
            rows = 3 * np.arange(8) + c
            u[c, fluid] = self.SN[c, rows] @ x[self.mgdlF[rows]]
        return u

    def generate_mf_inds_and_preconditioner(self):

        nodes_n = (self.len_x + 1) * (self.len_y + 1) * (self.len_z + 1)
        slice_n = (self.len_x + 1) * (self.len_y + 1)
        ns = np.arange(1, nodes_n + 1, dtype=int)

        # each node's slice, column and row (1-based)
        slices = ((ns - 1) / ((self.len_x + 1) * (self.len_y + 1)) + 1).astype(int)
        cs = (((ns - (slices - 1) * slice_n - 1) / (self.len_y + 1)) + 1).astype(int)
        rs = (ns - (slices - 1) * slice_n - (cs - 1) * (self.len_y + 1)).astype(int)

        flag_lastcols = (cs // (self.len_x + 1) == 1)
        flag_lastrows = (rs // (self.len_y + 1) == 1)
        flag_lastslices = (slices // (self.len_z + 1) == 1)
        flag_firstcols = cs == 1
        flag_firstrows = rs == 1
        flag_firstslices = slices == 1

        # Check Neighboring   |nw|ne|
        #                      - N -
        #                     |sw|se|
        reps = ns - (slices - 1) * slice_n - cs + (slices - 1) * self.nel + flag_lastslices * ((1 - slices) * self.nel)
        el_se_back = (reps - flag_lastrows * self.len_y + flag_lastcols * (-self.len_x * (self.len_y + 1) + cs - 1) + 1).astype(int)
        el_ne_back = (reps + flag_firstrows * self.len_y + flag_lastcols * (-self.nel)).astype(int)
        el_nw_back = (reps - self.len_y + flag_firstrows * self.len_y + flag_firstcols * self.nel).astype(int)
        el_sw_back = (reps - self.len_y + flag_firstcols * self.nel + flag_lastrows * (-self.len_y) + 1).astype(int)
        reps = flag_firstslices * self.nels + flag_lastslices * self.nels
        del cs, rs, flag_firstcols, flag_firstrows, flag_firstslices
        el_se_front = el_se_back - self.nel + reps
        el_ne_front = el_ne_back - self.nel + reps
        el_nw_front = el_nw_back - self.nel + reps
        el_sw_front = el_sw_back - self.nel + reps
        elem_se_back_ms = el_se_back - 1
        elem_ne_back_ms = el_ne_back - 1
        elem_nw_back_ms = el_nw_back - 1
        elem_sw_back_ms = el_sw_back - 1
        elem_se_front_ms = el_se_front - 1
        elem_ne_front_ms = el_ne_front - 1
        elem_nw_front_ms = el_nw_front - 1
        elem_sw_front_ms = el_sw_front - 1

        # Flags - type of node (At least one fluid elem / At least one solid elem / Only fluid elems)
        mat_map = self.ws.matrix.swapaxes(1, 0).ravel(order='F') > 0  # NB swapaxes

        flag_one_fluid = - (mat_map[elem_se_front_ms] * mat_map[elem_ne_front_ms] * mat_map[elem_nw_front_ms] *
                            mat_map[elem_sw_front_ms] * mat_map[elem_se_back_ms] * mat_map[elem_ne_back_ms] *
                            mat_map[elem_nw_back_ms] * mat_map[elem_sw_back_ms] - 1)
        flag_one_solid = (mat_map[elem_se_front_ms] + mat_map[elem_ne_front_ms] + mat_map[elem_nw_front_ms] +
                          mat_map[elem_sw_front_ms] + mat_map[elem_se_back_ms] + mat_map[elem_ne_back_ms] +
                          mat_map[elem_nw_back_ms] + mat_map[elem_sw_back_ms]) > 0
        flag_only_fluid = (mat_map[elem_se_front_ms] + mat_map[elem_ne_front_ms] + mat_map[elem_nw_front_ms] +
                           mat_map[elem_sw_front_ms] + mat_map[elem_se_back_ms] + mat_map[elem_ne_back_ms] +
                           mat_map[elem_nw_back_ms] + mat_map[elem_sw_back_ms]) == 0
        del reps, elem_ne_back_ms, elem_nw_back_ms, elem_sw_back_ms, elem_se_front_ms, elem_ne_front_ms, elem_nw_front_ms, elem_sw_front_ms

        vel_nodes_n = np.cumsum(flag_only_fluid * (1 - flag_lastrows) * (1 - flag_lastcols) * (1 - flag_lastslices))
        dof_map = flag_only_fluid * vel_nodes_n + flag_one_fluid * flag_one_solid * \
                  (nodes_n + np.cumsum(flag_one_solid * flag_one_fluid * (1 - flag_lastrows) * (1 - flag_lastcols) * (1 - flag_lastslices)))

        # Application of PBC
        top_nodes = flag_lastrows * (ns - self.len_y) + (1 - flag_lastrows) - 1
        left_nodes = flag_lastcols * (ns - self.len_x * (self.len_y + 1)) + (1 - flag_lastcols) - 1
        front_nodes = flag_lastslices * (ns - (slices - 1) * slice_n) + (1 - flag_lastslices) - 1

        # Vector of Fluid Elements
        fluid_el_n = np.cumsum((mat_map[elem_se_back_ms] == 0) * (1 - flag_lastrows) * (1 - flag_lastcols) * (1 - flag_lastslices))
        v_fluid_tmp = np.zeros(nodes_n, dtype=int)
        np.add.at(v_fluid_tmp, fluid_el_n * (mat_map[elem_se_back_ms] == 0) + (mat_map[elem_se_back_ms] != 0) - 1,
                  ((mat_map[elem_se_back_ms] == 0) * el_se_back) * (1 - flag_lastrows) * (1 - flag_lastcols) * (1 - flag_lastslices))
        for nms in range(nodes_n):
            dof_map[nms] += ((1 - flag_lastslices[nms]) * (flag_lastrows[nms] * (-dof_map[nms] + dof_map[top_nodes[nms]]) +
                                                           flag_lastcols[nms] * (-dof_map[nms] + dof_map[left_nodes[nms]]) +
                                                           flag_lastrows[nms] * flag_lastcols[nms] * (dof_map[nms] - dof_map[left_nodes[nms]])) +
                             flag_lastslices[nms] * (-dof_map[nms] + dof_map[front_nodes[nms]]))
        del top_nodes, left_nodes, front_nodes, slices, mat_map, flag_one_fluid, flag_one_solid, flag_only_fluid

        # Correction of the numbering of interface nodes and reduction of the vector of fluid elements
        nms = ns - 1
        dof_map[nms] += (dof_map[nms] > vel_nodes_n[-1]) * (vel_nodes_n[-1] - nodes_n)
        self.v_fluid = np.zeros(fluid_el_n[-1], dtype=int)
        np.add.at(self.v_fluid, (ns <= fluid_el_n[-1]) * ns + (ns > fluid_el_n[-1]) - 1, v_fluid_tmp[nms] * (ns <= fluid_el_n[-1]))

        v_nodes_n = vel_nodes_n[-1]
        del vel_nodes_n, nms, ns, fluid_el_n, v_fluid_tmp

        # the eight corner nodes of each fluid element (1-based), then their dofs
        dofs = np.zeros((8, self.v_fluid.shape[0]), dtype=np.int64)
        dofs[0] = ((self.v_fluid - 1) % self.nel + (((self.v_fluid - 1) % self.nel) // self.len_y) +
                   ((self.v_fluid - 1) // self.nel) * (self.len_x + 1) * (self.len_y + 1)) + 2
        dofs[1] = dofs[0] + self.len_y + 1
        dofs[2] = dofs[1] - 1
        dofs[3] = dofs[2] - (self.len_y + 1)
        dofs[4] = dofs[3] + (self.len_x + 1) * (self.len_y + 1) + 1
        dofs[5] = dofs[4] + self.len_y + 1
        dofs[6] = dofs[5] - 1
        dofs[7] = dofs[6] - (self.len_y + 1)

        dofs = dof_map[dofs - 1]

        # this route's cells are Fortran-ordered in the transposed grid, with the same corner pattern
        self.mf_face_pairs = fluid_face_pairs((self.len_y, self.len_x, self.len_z), self.v_fluid - 1)
        self.el_dof_p = (3 * v_nodes_n
                         + face_connected_pressure(self.mf_face_pairs, self.v_fluid.shape[0])[0]).astype(np.uint32)
        self.el_dof_v = np.swapaxes(np.expand_dims(v_nodes_n >= dofs[np.arange(8)], axis=2) *
                                    (np.expand_dims(dofs[np.arange(8)], axis=2) * 3 - 4 +
                                     np.tile(np.arange(1, 4), (self.v_fluid.shape[0], 1))), 2, 1)
        self.el_dof_v = self.el_dof_v.reshape(24, self.v_fluid.shape[0]).astype(np.uint32)
        self.only_fluid = np.repeat(v_nodes_n >= dofs, 3, axis=0).astype(bool)

        if self.preconditioner and self.matrix_free:
            self.M = self.positive_scaling()

    def positive_scaling(self):
        # the matrix-free route's diagonal scaling: the velocity diagonal and, per pressure unknown, its lumped mass
        # plus its face-jump diagonal; entries mapped to the same unknown are summed
        n = self.reduce.shape[0]
        scaling = np.zeros(n)
        for i in range(24):
            shared = (self.el_dof_v == self.el_dof_v[i]) & self.only_fluid & self.only_fluid[i]
            scaling += np.bincount(self.el_dof_v[i], np.sum(self.k[i, :, np.newaxis] * shared, axis=0), n)
        scaling += np.bincount(self.el_dof_p.ravel(), np.repeat(self.f.ravel(), self.el_dof_p.shape[1]), n)
        for (axis, lower, upper), jump in zip(self.mf_face_pairs, self.face_jump):
            ids = np.vstack((self.el_dof_p[:, lower], self.el_dof_p[:, upper]))
            for i in range(16):
                scaling += np.bincount(ids[i], np.sum(jump[i, :, np.newaxis] * (ids == ids[i]), axis=0), n)
        return self.scaling_matrix(scaling)

    @staticmethod
    def scaling_matrix(scaling):
        # MINRES takes a symmetric positive definite preconditioner: the inverse of a positive diagonal
        if not np.all(np.isfinite(scaling)) or np.any(scaling <= 0):
            raise Exception("The permeability preconditioner is not positive definite.")
        return diags(1. / scaling).tocsr()

    def create_element_matrices(self):
        delta = 1.
        coordsElem = np.array([[0, 0, 0], [delta, 0, 0], [delta, delta, 0],
                               [0, delta, 0], [0, 0, delta], [delta, 0, delta],
                               [delta, delta, delta], [0, delta, delta]])
        rr = np.array([-1. / np.sqrt(3), 1. / np.sqrt(3)])
        ss = rr.copy()
        tt = rr.copy()
        C = np.diag([2., 2., 2., 1., 1., 1.])
        mat111000 = np.array([[1.], [1.], [1.], [0.], [0.], [0.]])
        N = np.zeros((3, 24), dtype=float)
        for i in range(2):
            r = rr[i]
            for j in range(2):
                s = ss[j]
                for k in range(2):
                    t = tt[k]
                    N[0,  0] = 0.125 * (1 - r) * (1 - s) * (1 - t)
                    N[0,  3] = 0.125 * (1 + r) * (1 - s) * (1 - t)
                    N[0,  6] = 0.125 * (1 + r) * (1 + s) * (1 - t)
                    N[0,  9] = 0.125 * (1 - r) * (1 + s) * (1 - t)
                    N[0, 12] = 0.125 * (1 - r) * (1 - s) * (1 + t)
                    N[0, 15] = 0.125 * (1 + r) * (1 - s) * (1 + t)
                    N[0, 18] = 0.125 * (1 + r) * (1 + s) * (1 + t)
                    N[0, 21] = 0.125 * (1 - r) * (1 + s) * (1 + t)
                    N[1,  1] = N[0,  0]
                    N[1,  4] = N[0,  3]
                    N[1,  7] = N[0,  6]
                    N[1, 10] = N[0,  9]
                    N[1, 13] = N[0, 12]
                    N[1, 16] = N[0, 15]
                    N[1, 19] = N[0, 18]
                    N[1, 22] = N[0, 21]
                    N[2,  2] = N[0,  0]
                    N[2,  5] = N[0,  3]
                    N[2,  8] = N[0,  6]
                    N[2, 11] = N[0,  9]
                    N[2, 14] = N[0, 12]
                    N[2, 17] = N[0, 15]
                    N[2, 20] = N[0, 18]
                    N[2, 23] = N[0, 21]
                    dN1dr = - 0.125 * (1 - s) * (1 - t)
                    dN2dr = + 0.125 * (1 - s) * (1 - t)
                    dN3dr = + 0.125 * (1 + s) * (1 - t)
                    dN4dr = - 0.125 * (1 + s) * (1 - t)
                    dN5dr = - 0.125 * (1 - s) * (1 + t)
                    dN6dr = + 0.125 * (1 - s) * (1 + t)
                    dN7dr = + 0.125 * (1 + s) * (1 + t)
                    dN8dr = - 0.125 * (1 + s) * (1 + t)
                    dN1ds = - 0.125 * (1 - r) * (1 - t)
                    dN2ds = - 0.125 * (1 + r) * (1 - t)
                    dN3ds = + 0.125 * (1 + r) * (1 - t)
                    dN4ds = + 0.125 * (1 - r) * (1 - t)
                    dN5ds = - 0.125 * (1 - r) * (1 + t)
                    dN6ds = - 0.125 * (1 + r) * (1 + t)
                    dN7ds = + 0.125 * (1 + r) * (1 + t)
                    dN8ds = + 0.125 * (1 - r) * (1 + t)
                    dN1dt = - 0.125 * (1 - r) * (1 - s)
                    dN2dt = - 0.125 * (1 + r) * (1 - s)
                    dN3dt = - 0.125 * (1 + r) * (1 + s)
                    dN4dt = - 0.125 * (1 - r) * (1 + s)
                    dN5dt = + 0.125 * (1 - r) * (1 - s)
                    dN6dt = + 0.125 * (1 + r) * (1 - s)
                    dN7dt = + 0.125 * (1 + r) * (1 + s)
                    dN8dt = + 0.125 * (1 - r) * (1 + s)
                    DN = [[dN1dr, dN2dr, dN3dr, dN4dr, dN5dr, dN6dr, dN7dr, dN8dr],
                          [dN1ds, dN2ds, dN3ds, dN4ds, dN5ds, dN6ds, dN7ds, dN8ds],
                          [dN1dt, dN2dt, dN3dt, dN4dt, dN5dt, dN6dt, dN7dt, dN8dt]]
                    J = DN @ coordsElem
                    detJ = np.linalg.det(J)
                    invJ = np.linalg.inv(J)
                    DNxy = invJ @ DN
                    B = np.array([[DNxy[0, 0], 0, 0, DNxy[0, 1], 0, 0, DNxy[0, 2], 0, 0, DNxy[0, 3], 0, 0, DNxy[0, 4], 0, 0, DNxy[0, 5], 0, 0, DNxy[0, 6], 0, 0, DNxy[0, 7], 0, 0],
                                  [0, DNxy[1, 0], 0, 0, DNxy[1, 1], 0, 0, DNxy[1, 2], 0, 0, DNxy[1, 3], 0, 0, DNxy[1, 4], 0, 0, DNxy[1, 5], 0, 0, DNxy[1, 6], 0, 0, DNxy[1, 7], 0],
                                  [0, 0, DNxy[2, 0], 0, 0, DNxy[2, 1], 0, 0, DNxy[2, 2], 0, 0, DNxy[2, 3], 0, 0, DNxy[2, 4], 0, 0, DNxy[2, 5], 0, 0, DNxy[2, 6], 0, 0, DNxy[2, 7]],
                                  [DNxy[1, 0], DNxy[0, 0], 0, DNxy[1, 1], DNxy[0, 1], 0, DNxy[1, 2], DNxy[0, 2], 0, DNxy[1, 3], DNxy[0, 3], 0, DNxy[1, 4], DNxy[0, 4], 0, DNxy[1, 5], DNxy[0, 5], 0, DNxy[1, 6], DNxy[0, 6], 0, DNxy[1, 7], DNxy[0, 7], 0],
                                  [DNxy[2, 0], 0, DNxy[0, 0], DNxy[2, 1], 0, DNxy[0, 1], DNxy[2, 2], 0, DNxy[0, 2], DNxy[2, 3], 0, DNxy[0, 3], DNxy[2, 4], 0, DNxy[0, 4], DNxy[2, 5], 0, DNxy[0, 5], DNxy[2, 6], 0, DNxy[0, 6], DNxy[2, 7], 0, DNxy[0, 7]],
                                  [0, DNxy[2, 0], DNxy[1, 0], 0, DNxy[2, 1], DNxy[1, 1], 0, DNxy[2, 2], DNxy[1, 2], 0, DNxy[2, 3], DNxy[1, 3], 0, DNxy[2, 4], DNxy[1, 4], 0, DNxy[2, 5], DNxy[1, 5], 0, DNxy[2, 6], DNxy[1, 6], 0, DNxy[2, 7], DNxy[1, 7]]])
                    self.k  += (B.T @ C @ B) * detJ
                    self.g  += (B.T @ mat111000 @ np.array([N[0,0], N[0,3], N[0,6], N[0,9], N[0,12], N[0,15], N[0,18], N[0,21]])[np.newaxis]) * detJ
                    self.f  += np.array([N[0,0], N[0,3], N[0,6], N[0,9], N[0,12], N[0,15], N[0,18], N[0,21]])[np.newaxis].T * detJ
                    self.SN += N * detJ
        self.gamma = 1. / 6.  # the face-jump coefficient on unit cells
        self.face_jump = face_jump_matrices(self.gamma)

    def log_input(self):
        self.ws.log.log_section("Computing Permeability")
        self.ws.log.log_line("Domain Size: " + str(self.ws.get_shape()))
        self.ws.log.log_line("Solver Type: " + str(self.solver_type))
        self.ws.log.log_line("Solver Tolerance: " + str(self.tolerance))
        self.ws.log.log_line("Max Iterations: " + str(self.maxiter))
        self.ws.log.write_log()

    def log_output(self):
        self.ws.log.log_section("Finished Permeability Calculation")
        self.ws.log.log_line("Permeability: " + str(self.keff))
        self.ws.log.log_line("Solver Time: " + str(self.solve_time))
        self.ws.log.write_log()

    def error_check(self):
        self.direction = str(self.direction).lower()
        if self.direction not in ['x', 'y', 'z', 'all']:
            raise Exception("Invalid direction, it can only be 'x', 'y', 'z' or 'all'.")
        if self.direction == 'all':
            self.direction = 'xyz'  # solve() loads the three directions in turn

        if self.solver_type == 'direct':
            self.direction = 'd'
            self.preconditioner = False  # direct solves take no preconditioner

        solid_fraction = compute_volume_fraction(self.ws, (1, 1), display=False)
        if solid_fraction == 1:
            raise Exception("Entire domain is solid: check the provided cutoff.")
        if solid_fraction == 0:
            raise Exception("Entire domain is fluid: check the provided cutoff.")
