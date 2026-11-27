from pumapy.utilities.timer import Timer
from pumapy.physics_models.utils.linear_solvers import PropertySolver
from pumapy.physics_models.utils.boundary_conditions import IsotropicConductivityBC
from pumapy.utilities.workspace import Workspace
from pumapy.physics_models.finite_volume.isotropic_conductivity_utils import (setup_matrices_cy, compute_flux,
                                                                              matvec_cy, jacobi_inverse_cy,
                                                                              affine_rhs_cy, add_affine_flux_cy)
from pumapy.utilities.generic_checks import (check_bc_shapes, estimate_max_memory, normalize_side_bc,
                                              validate_material_coverage)
from pumapy.utilities.logger import print_warning
from scipy import ndimage
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import LinearOperator
import numpy as np


class IsotropicConductivity(PropertySolver):

    def __init__(self, workspace, cond_map, direction, side_bc, prescribed_bc, tolerance, maxiter, solver_type,
                 display_iter, matrix_free):
        allowed_solvers = ['bicgstab', 'direct', 'gmres', 'cg']
        super().__init__(workspace, solver_type, allowed_solvers, tolerance, maxiter, display_iter)
        self.cond = np.zeros([1, 1, 1])

        self.matrix_free = matrix_free
        # property of the memory estimate printed by compute(); the tortuosity wrapper sets 'tortuosity'
        self.estimate_property = "isotropic_conductivity"
        self.cond_map = cond_map
        self.direction = str(direction).lower()
        self.side_bc = side_bc
        self.prescribed_bc = prescribed_bc

        if self.direction == 'y':
            self._matrix = workspace.matrix.transpose(1, 0, 2)
        elif self.direction == 'z':
            self._matrix = workspace.matrix.transpose(2, 1, 0)
        else:  # 'x' and ''; error_check rejects any other direction
            self._matrix = workspace.matrix

        self.len_x, self.len_y, self.len_z = self._matrix.shape
        self.len_xy = self.len_x * self.len_y
        self.len_xyz = self.len_xy * self.len_z
        self.bc_check = 0
        self.domain_bc_check = 1

        self.kf_inonzero = None

        self.Amat = None
        self.M = None
        self.bvec = np.zeros(1)
        self.initial_guess = np.zeros(1)

        self.keff = [-1., -1., -1.]
        self.solve_time = -1
        self.T = np.zeros([1, 1, 1])
        self.q = np.zeros([1, 1, 1, 3])

    def compute(self):
        t = Timer()
        if self.estimate_directions:
            estimate_max_memory(self.estimate_property, self.ws.get_shape(), self.solver_type, mf=self.matrix_free,
                                directions=self.estimate_directions, output_fields=self.estimate_fields)
        self.initialize()
        self.assemble_bvector()  # needs to be first because of prescribed_bc
        self.assemble_Amatrix()
        print("Time to assemble matrices: ", t.elapsed()); t.reset()
        super().solve()
        print("Time to solve: ", t.elapsed())
        self.compute_effective_coefficient()
        self.solve_time = t.elapsed()

    def initialize(self):
        print("Creating conductivity matrix ... ", end='')
        self.cond = np.zeros(self._matrix.shape, dtype=float)
        for i in range(self.cond_map.get_size()):
            low, high, k = self.cond_map.get_material(i)
            mask_low = self._matrix >= low
            mask_high = self._matrix <= high
            mask_low = mask_low * mask_high
            self.cond[mask_low] = k
        print("Done")

        # solve iterative systems on unit-scaled conductivities: identity BC
        # rows are O(1), so extreme-magnitude physics rows defeat the relative
        # residual criterion; results are scaled back. Power-of-two scale and
        # a safe band keep ordinary problems untouched
        self.kscale = 1.0
        if self.solver_type != "direct":
            kmax = float(np.max(np.abs(self.cond)))
            if kmax > 0 and not (2.0 ** -10 <= kmax <= 2.0 ** 10):
                _, kexp = np.frexp(kmax)
                self.kscale = float(np.ldexp(1.0, int(kexp) - 1))
                self.cond = self.cond / self.kscale

        print("Initializing temperature field ... ", end='')
        if self.solver_type != "direct":
            if self.direction != "" and self.side_bc == 'p':
                # the affine-periodic drive solves for the fluctuation, whose
                # natural start is zero
                self.initial_guess = np.zeros([self.len_x, self.len_y, self.len_z])
            else:
                self.initial_guess = np.ones([self.len_x, self.len_y, self.len_z])
                if self.direction != "":
                    for i in range(self.len_x):
                        self.initial_guess[i, :, :] = i / (self.len_x - 1.)
            self.initial_guess = self.initial_guess.flatten('F')
        print("Done")

    def assemble_bvector(self):
        print("Setting up b matrix ... ", end='')
        bsq = np.zeros([self.len_x, self.len_y, self.len_z])
        affine_p = self.direction != '' and self.side_bc == 'p'
        # boundary voxels held at a value (the prescribed voxels, or the plates), for compute_flux under 's'
        self.held_faces = (None, None, None)

        if self.direction == '':
            dirichlet = self.prescribed_bc.dirichlet
            np.copyto(bsq, dirichlet, where=dirichlet != np.inf)
            if self.side_bc == 's':
                self.held_faces = tuple(np.isfinite(f).view(np.uint8) for f in
                                        (dirichlet[[0, -1]], dirichlet[:, [0, -1]], dirichlet[:, :, [0, -1]]))

            # array for cython; a copy keeps the zero-conductivity pins below out of the caller's BC
            self.prescribed_bc = dirichlet.copy()
            self.bc_check = 1
            self.domain_bc_check = 0

        elif affine_p:
            # affine-periodic drive: no loaded plates, the all-periodic
            # operator is driven by the discrete divergence of the unit
            # affine gradient and the solve unknown is the fluctuation
            self.bc_check = 0
            self.domain_bc_check = 0
            self.prescribed_bc = np.full(self._matrix.shape, np.inf, dtype=float)

        else:
            self.bc_check = 0
            self.domain_bc_check = 1
            self.prescribed_bc = np.full(self._matrix.shape, np.inf, dtype=float)
            bsq[-1, :, :] = 1
            self.held_faces = (np.ones((2, self.len_y, self.len_z), np.uint8),
                               np.zeros((self.len_x, 2, self.len_z), np.uint8),
                               np.zeros((self.len_x, self.len_y, 2), np.uint8))

        # check for zero conductivity
        for i in range(self.cond_map.get_size()):
            low, high, k = self.cond_map.get_material(i)
            if k == 0:
                self.bc_check = 1
                self.prescribed_bc[(self._matrix >= low) * (self._matrix <= high)] = 0

        if self.direction != '' and not affine_p and self.cond.min() == 0:
            # hold one cell at zero in each conducting piece that touches neither loaded face
            labels, _ = ndimage.label(self.cond > 0)
            anchored = set(np.unique(labels[[0, -1]]).tolist())
            for label, sl in enumerate(ndimage.find_objects(labels), start=1):
                if label not in anchored:
                    local = self._first_cell(labels[sl] == label)
                    self.prescribed_bc[tuple(int(local[d] + sl[d].start) for d in range(3))] = 0.0

        if affine_p:
            # the periodic operator is singular on each conducting
            # component's constant mode: gauge-pin one cell per component
            # through the prescribed-cell identity rows
            self.bc_check = 1
            for cell in self._conducting_pin_cells():
                self.prescribed_bc[cell] = 0.0

        # seed pinned cells with their identity-row RHS so the iterative
        # guess satisfies them from the start
        if self.solver_type != "direct" and self.bc_check == 1:
            pinned = np.isfinite(self.prescribed_bc)
            self.initial_guess.reshape(self._matrix.shape, order='F')[pinned] = bsq[pinned]

        if affine_p:
            # b = -A g for the cell-center ramp g(i) = (i + 0.5)/len_x: only
            # the x-face terms survive and every x-neighbor pair of the true
            # affine field differs by exactly 1/len_x, seam included
            self.bvec = affine_rhs_cy(self.cond)
            self.bvec.reshape(self._matrix.shape, order='F')[np.isfinite(self.prescribed_bc)] = 0.0
            self.affine_ramp = (np.arange(self.len_x) + 0.5) / self.len_x
            bmax = float(np.abs(self.bvec).max())
            self.rhs_zero_threshold = 1e-12 * bmax * np.sqrt(self.bvec.size)
        else:
            self.bvec = bsq.flatten('F')

            # b carries boundary temperatures directly (Dirichlet identity
            # rows), so its scale is the load, not the conductivity
            scale = 1.0
            if self.bc_check == 1:
                pres = self.prescribed_bc[np.isfinite(self.prescribed_bc)]
                if pres.size > 0 and np.abs(pres).mean() > 0:
                    scale = float(np.abs(pres).mean())
            self.rhs_zero_threshold = 1e-12 * scale * np.sqrt(self.bvec.size)
        print("Done")

    def _conducting_pin_cells(self):
        # one representative cell per conducting component, with components
        # merged across the periodic wrap faces; all-positive maps form a
        # single toroidal component, so only mixed zero/positive fields pay
        # for the labeling
        if self.cond.min() > 0:
            return [(0, 0, 0)]
        if self.cond.max() == 0:
            return []
        conducting = self.cond > 0
        labels, n = ndimage.label(conducting)
        if n == 0:
            return []
        parent = np.arange(n + 1)

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for axis in range(3):
            lo = np.take(labels, 0, axis=axis).ravel()
            hi = np.take(labels, -1, axis=axis).ravel()
            pair = (lo > 0) & (hi > 0)
            for a, b in zip(lo[pair], hi[pair]):
                ra, rb = find(int(a)), find(int(b))
                if ra != rb:
                    parent[rb] = ra
        pins = []
        seen = set()
        slices = ndimage.find_objects(labels)
        for label in range(1, n + 1):
            root = find(label)
            if root in seen:
                continue
            seen.add(root)
            sl = slices[label - 1]
            local = self._first_cell(labels[sl] == label)
            pins.append(tuple(int(local[d] + (sl[d].start or 0)) for d in range(3)))
        return pins

    @staticmethod
    def _first_cell(mask):
        # first set cell in C order, found without listing every set cell
        return np.unravel_index(int(np.argmax(mask)), mask.shape)

    def setup_cond_matrices(self):
        # matrix-free operator in the Fortran order of the solve vectors: makes the conductivity field Fortran-ordered
        # (the flux recovery reuses it), sets the Jacobi inverse kf_inonzero and returns the product x -> A x
        fixed = None  # held cells: prescribed values, zero-conductivity cells and pins
        if self.bc_check == 1:
            fixed = np.isfinite(self.prescribed_bc).ravel(order='F').view(np.uint8)
        self.cond = np.asfortranarray(self.cond)
        cond = self.cond
        self.kf_inonzero = jacobi_inverse_cy(cond, fixed, self.side_bc, self.domain_bc_check)
        n, side_bc, plates = self.len_xyz, self.side_bc, self.domain_bc_check
        hy, hz = np.empty(self.len_x), np.empty(self.len_xy)  # face scratch, reused by every product

        # a fresh output per product: bicgstab still reads an iteration's first product after the second
        def matvec(x):
            y = np.empty(n)
            matvec_cy(np.ascontiguousarray(x, dtype=float).ravel(), y, cond, fixed, hy, hz, side_bc, plates)
            return y
        return matvec

    def assemble_Amatrix(self):
        if not self.matrix_free or self.solver_type == "direct":
            self._row, self._col, self._data = setup_matrices_cy(self.cond.flatten('F'), self.len_x, self.len_y, self.len_z, self.domain_bc_check,
                                                                 self.bc_check, self.prescribed_bc, self.side_bc)
            # Guard against 0/0 NaN from harmonic mean when both neighbors have k=0
            np.nan_to_num(self._data, copy=False, nan=0.0)
            del self.prescribed_bc
            self.Amat = coo_matrix((self._data, (self._row, self._col)), shape=(self.len_xyz, self.len_xyz)).tocsr()
            del self._data, self._row, self._col
            print("Done")

            print("Setting up preconditioner ...", end ='')
            diag = self.Amat.diagonal()
            diag[diag==0] = 1
            diag[:] = 1./diag[:]
            self.M = diags(diag, 0).tocsr()
            print("Done")
        else:
            matvec = self.setup_cond_matrices()
            del self.prescribed_bc
            self.Amat = LinearOperator(shape=(self.len_xyz, self.len_xyz), matvec=matvec, dtype=float)

            dinv = self.kf_inonzero  # Jacobi preconditioner

            def vecvec_prec(x):
                return dinv * np.ravel(x)
            self.M = LinearOperator(shape=(self.len_xyz, self.len_xyz), matvec=vecvec_prec, dtype=float)

    def compute_effective_coefficient(self):
        # reshaping solution
        self.T = self.x.reshape([self.len_x, self.len_y, self.len_z], order='F')
        del self.x
        self.kf_inonzero = None

        # Compute flux in the transposed domain where x is always the loading direction.
        # Under 'p' neighbors wrap; under 's' boundary voxels take their inner face flux, in full when held, else half.
        print("Computing flux from converged temperature field ... ", end='')
        flux_x, flux_y, flux_z, self.q = compute_flux(self.T, self.cond, *self.held_faces, self.len_x, self.len_y,
                                                      self.len_z, self.side_bc, self.domain_bc_check)
        print("Done")

        affine_p = self.direction != '' and self.side_bc == 'p'
        if affine_p:
            # the flux above is the fluctuation part (wrap-exact gathers);
            # every x-face additionally carries the affine gradient, whose
            # true difference is 1/len_x on every x-neighbor pair
            add_affine_flux_cy(self.q, self.cond)
            flux_x = float(np.mean(self.q[:, :, :, 0]))
            # returned field is the total temperature: ramp + fluctuation
            self.T = self.T + self.affine_ramp[:, np.newaxis, np.newaxis]

        if self.kscale != 1.0:
            self.q *= self.kscale

        if self.direction == '':
            # prescribed mode returns fields only: prescribed values define no effective property in general
            self.keff = None
        else:
            # the imposed unit temperature drop spans the loading axis (solve-frame
            # x), so every keff component scales with that one length: the plate
            # drop spans len_x - 1 cell spacings, the affine-periodic drop spans
            # the len_x cells of the periodic cell; the scale factor multiplies
            # the finished coefficient last
            length = self.len_x if affine_p else self.len_x - 1
            self.keff[0] = flux_x * length * self.kscale
            self.keff[1] = flux_y * length * self.kscale
            self.keff[2] = flux_z * length * self.kscale

        # Un-transpose T, cond, q and keff back to original orientation
        if self.direction == 'y':
            self.T = self.T.transpose(1, 0, 2)
            self.cond = self.cond.transpose(1, 0, 2)
            self.q = self.q.transpose(1, 0, 2, 3)[:, :, :, [1, 0, 2]]
            self.keff[0], self.keff[1] = self.keff[1], self.keff[0]
            self.len_x, self.len_y = self.len_y, self.len_x
        elif self.direction == 'z':
            self.T = self.T.transpose(2, 1, 0)
            self.cond = self.cond.transpose(2, 1, 0)
            self.q = self.q.transpose(2, 1, 0, 3)[:, :, :, [2, 1, 0]]
            self.keff[0], self.keff[2] = self.keff[2], self.keff[0]
            self.len_x, self.len_z = self.len_z, self.len_x

        # making the flux have the correct spacial units
        self.q /= self.ws.voxel_length

    def log_input(self):
        self.ws.log.log_section("Computing Conductivity using Isotropic solver")
        self.ws.log.log_line("Domain Size: " + str(self.ws.get_shape()))
        self.ws.log.log_line("Conductivity Map: ")
        for i in range(self.cond_map.get_size()):
            low, high, cond = self.cond_map.get_material(i)
            self.ws.log.log_line("  - Material " + str(i) + "[" + str(low) + "," + str(high) + "," + str(cond) + "]")
        self.ws.log.log_line("Solver Type: " + str(self.solver_type))
        self.ws.log.log_line("Solver Tolerance: " + str(self.tolerance))
        self.ws.log.log_line("Max Iterations: " + str(self.maxiter))
        self.ws.log.write_log()

    def log_output(self):
        self.ws.log.log_section("Finished Conductivity Calculation")
        if self.keff is not None:
            self.ws.log.log_line("Conductivity: " + "[" + str(self.keff) + "]")
        self.ws.log.log_line("Solver Time: " + str(self.solve_time))
        self.ws.log.write_log()

    def error_check(self):
        # ws checks
        if not isinstance(self.ws, Workspace):
            raise Exception("Workspace must be a puma.Workspace.")
        if self.ws.len_x() < 3 or self.ws.len_y() < 3 or self.ws.len_z() < 3:
            raise Exception("Workspace must be at least 3x3x3 for Conductivity finite volume solvers.")
        if self.len_xyz > 2 ** 32 - 1:
            raise Exception("Domain too large for the isotropic FV solver: {0} cells exceeds the "
                            "2^32 - 1 sparse index range.".format(self.len_xyz))

        # cond_map coverage check
        map_ranges = [self.cond_map.get_material(i)[:2] for i in range(self.cond_map.get_size())]
        validate_material_coverage(self.ws.matrix, map_ranges, "IsotropicConductivityMap")

        # direction and prescribed_bc checks
        if self.direction != '':
            if self.direction.lower() in ['x', 'y', 'z']:
                self.direction = self.direction.lower()
            else:
                raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z', or '' for prescribed_bc.")
            if self.prescribed_bc is not None:
                print_warning("{} Direction specified, prescribed_bc ignored.".format(self.direction))
        else:
            if not isinstance(self.prescribed_bc, IsotropicConductivityBC):
                raise Exception("prescribed_bc has to be a puma.IsotropicConductivityBC.")
            check_bc_shapes(self.prescribed_bc, {'dirichlet': self.ws.matrix.shape})
            if np.isnan(self.prescribed_bc.dirichlet).any() or np.isneginf(self.prescribed_bc.dirichlet).any():
                raise Exception("prescribed_bc values must be finite temperatures (np.inf marks unset voxels).")
            if not np.isfinite(self.prescribed_bc.dirichlet).any():
                raise Exception("prescribed_bc has no set values: assign at least one dirichlet temperature.")

        if self.tolerance > 1e-4:
            print_warning("{} tolerance value is large. 1e-4 or smaller is recommended".format(self.tolerance))

        self.side_bc = normalize_side_bc(self.side_bc)
