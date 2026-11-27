"""
Further explained in publication:
Semeraro, F., Ferguson, J.C., Acin, M., Panerai, F. and Mansour, N.N., 2021.
Anisotropic analysis of fibrous and woven materials part 2: Computation of effective conductivity.
Computational Materials Science, 186, p.109956.
https://www.sciencedirect.com/science/article/abs/pii/S092702562030447X
"""
from pumapy.physics_models.finite_volume.anisotropic_conductivity_utils import create_Ab_indices_cy, create_T_ivs_cy, assign_prescribed_bc_cy
from pumapy.physics_models.finite_volume.mpxa_matrices import (fill_Ampfa, fill_Bmpfa, fill_Cmpfa, fill_Dmpfa, create_d1_mpfa,
                                                               create_d2_mpfa, div_Eu_mpfa, div_Ed_mpfa, create_mpfa_indices)
from pumapy.physics_models.finite_volume.elasticity_utils import pad_domain_cy
from pumapy.physics_models.utils.linear_solvers import PropertySolver
from pumapy.physics_models.utils.boundary_conditions import AnisotropicConductivityBC
from pumapy.physics_models.utils.local_tensors import orient_conductivity_tensor
from pumapy.utilities.timer import Timer
from pumapy.utilities.logger import print_warning
from pumapy.utilities.generic_checks import (check_bc_shapes, estimate_max_memory, validate_and_normalize_orientation,
                                              validate_material_coverage, normalize_side_bc)
from scipy.sparse import coo_matrix, diags
import numpy as np
import sys


class AnisotropicConductivity(PropertySolver):

    def __init__(self, workspace, cond_map, direction, side_bc, dirichlet_bc, tolerance, maxiter, solver_type, display_iter):
        allowed_solvers = ['bicgstab', 'direct', 'gmres']
        super().__init__(workspace, solver_type, allowed_solvers, tolerance, maxiter, display_iter)

        self.cond_map = cond_map
        self.mat_cond = dict()
        self.direction = direction
        self.side_bc = side_bc

        self.dirichlet_bc = dirichlet_bc

        self.need_to_orient = False  # changes if an oriented (k_axial, k_radial) material is detected
        self.T = None
        self.q = None
        self.keff = None

        self.orient_pad = None

        # index arrays (indexing dtype: adding int8 offsets to vertex 127
        # wraps to -128 and silently gathers a wrong transverse plane)
        self.kf_i_inds = np.tile(np.tile(np.array([0, 1], dtype=np.intp), 2), 2)
        self.kf_j_inds = np.tile(np.repeat(np.array([0, 1], dtype=np.intp), 2), 2)
        self.kf_k_inds = np.repeat(np.array([0, 1], dtype=np.intp), 4)
        self.Aind, self.Bind, self.Cind, self.Dind = create_mpfa_indices()
        self.inds_sw = [3, 7, 11]
        self.inds_se = [3, 6, 10]
        self.inds_nw = [2, 7, 9]
        self.inds_ne = [2, 6, 8]
        self.inds_tsw = [1, 5, 11]
        self.inds_tse = [1, 4, 10]
        self.inds_tnw = [0, 5, 9]
        self.inds_tne = [0, 4, 8]

    def compute(self):
        t = Timer()
        if self.estimate_directions:
            estimate_max_memory("anisotropic_conductivity", self.ws.matrix.shape, self.solver_type, self.need_to_orient,
                                directions=self.estimate_directions, output_fields=self.estimate_fields)
        self.initialize()
        self.assemble_matrices()
        print("Time to assemble matrices: ", t.elapsed()); t.reset()
        super().solve()
        print("Time to solve: ", t.elapsed())
        self.compute_fluxes()
        self.compute_effective_coefficient()
        self.solve_time = t.elapsed()

    def initialize(self):

        # Rotating domain to avoid having different cases and padding
        shape = [self.len_x, self.len_y, self.len_z]
        reorder = [0, 1, 2]
        if self.direction in ['y', 'z']:
            if self.direction == 'y':
                shape = [self.len_y, self.len_x, self.len_z]
                reorder = [1, 0, 2]
                reorder_nondiagcond = [3, 5, 4]
            else:
                shape = [self.len_z, self.len_y, self.len_x]
                reorder = [2, 1, 0]
                reorder_nondiagcond = [5, 4, 3]

            # Rotating mat_cond
            for key in self.mat_cond.keys():
                tmp_cond = list(self.mat_cond[key])
                if len(tmp_cond) == 6:
                    self.mat_cond[key] = tuple([x for _, x in sorted(zip(reorder + reorder_nondiagcond, tmp_cond))])

            self.ws.matrix = self.ws.matrix.transpose(reorder)

        # solve iterative systems on unit-scaled conductivities: Krylov inner
        # products underflow at extreme k; results are scaled back.
        # Power-of-two scale and a safe band keep ordinary problems untouched
        self.kscale = 1.0
        if self.solver_type != 'direct':
            kmax = max(float(np.max(np.abs(np.asarray(v, dtype=float)))) for v in self.mat_cond.values())
            if kmax > 0 and not (2.0 ** -10 <= kmax <= 2.0 ** 10):
                _, kexp = np.frexp(kmax)
                self.kscale = float(np.ldexp(1.0, int(kexp) - 1))
                for key in self.mat_cond:
                    self.mat_cond[key] = np.asarray(self.mat_cond[key], dtype=float) / self.kscale

        self.len_x, self.len_y, self.len_z = shape
        self.len_xy = self.len_x * self.len_y
        self.len_xyz = self.len_x * self.len_y * self.len_z

        # solve-frame gather grids for the per-IV Kmat flattening
        self.kf_igrid = self.kf_i_inds[:, None, None]
        self.kf_jgrid = self.kf_j_inds[:, None, None] + np.arange(self.len_y + 1, dtype=np.intp)[None, :, None]
        self.kf_kgrid = self.kf_k_inds[:, None, None] + np.arange(self.len_z + 1, dtype=np.intp)[None, None, :]

        # Segmenting padded domain
        for i in range(self.cond_map.get_size()):
            low, high, _ = self.cond_map.get_material(i)
            self.ws[np.logical_and(self.ws.matrix >= low, self.ws.matrix <= high)] = low

        # Padding domain, imposing symmetric or periodic BC on faces
        self.ws_pad = np.zeros(np.array(shape) + 2, dtype=np.int32)
        self.ws_pad[1:-1, 1:-1, 1:-1] = self.ws.matrix

        if self.need_to_orient:
            self.orient_pad = np.zeros((np.array(shape) + 2).tolist() + [3], dtype=float)
            self.orient_pad[1:-1, 1:-1, 1:-1, :] = self.ws.orientation.transpose(reorder + [3])[:, :, :, reorder]

        pad_domain_cy(self.ws_pad, self.orient_pad, self.need_to_orient, self.len_x, self.len_y, self.len_z, self.side_bc)

        if self.solver_type != 'direct':
            if self.direction != '' and self.side_bc == 'p':
                # the affine-periodic drive solves for the fluctuation, whose
                # natural start is zero
                self.initial_guess = None
            else:
                self.initial_guess = np.zeros((self.len_x, self.len_y, self.len_z), dtype=float)
                for i in range(self.len_x):
                    self.initial_guess[i, :, :] = i / (self.len_x - 1)
                self.initial_guess = self.initial_guess.flatten('F')

    def compute_Kmat(self, i, i_cv):

        # Reset layer
        self.Kmat[i].fill(0)

        six_comp = None
        if self.side_bc == 's':
            six_comp = np.zeros(self.ws_pad.shape[1:], dtype=bool)

        for key, value in self.mat_cond.items():
            mask = self.ws_pad[i_cv] == key
            if len(value) == 6:  # passing input conductivity
                self.Kmat[i, mask] = value
                if six_comp is not None:
                    six_comp |= mask
            else:  # tensor aligned with the voxel orientation
                K = orient_conductivity_tensor(value[0], value[1], self.orient_pad[i_cv, mask])
                self.Kmat[i, mask] = K[:, [0, 1, 2, 0, 0, 1], [0, 1, 2, 1, 2, 2]]

        if six_comp is not None:
            # symmetric ghosts hold the mirror image material: reflect explicit
            # tensors by negating the face-normal couplings, componentwise per
            # mirrored axis so edge and corner ghosts compose correctly
            # (oriented cells are already reflected through orient_pad)
            for j in (0, self.len_y + 1):
                self.Kmat[i, j, six_comp[j], 3] *= -1
                self.Kmat[i, j, six_comp[j], 5] *= -1
            for k in (0, self.len_z + 1):
                self.Kmat[i, six_comp[:, k], k, 4] *= -1
                self.Kmat[i, six_comp[:, k], k, 5] *= -1
            if i_cv == 0 or i_cv == self.len_x + 1:
                self.Kmat[i, six_comp, 3] *= -1
                self.Kmat[i, six_comp, 4] *= -1

    def initialize_mpfa(self):

        # Initialize matrix slice of conductivities (per CV)
        self.Kmat = np.zeros((2, self.len_y + 2, self.len_z + 2, 6), dtype=float)
        self.compute_Kmat(0, 0)
        self.compute_Kmat(1, 1)

        # Initialize mpfa variables (variables per IV)
        self.Eu = np.zeros((2, self.len_y + 1, self.len_z + 1, 12, 8), dtype=float)
        self.Ed = np.zeros((2, self.len_y + 1, self.len_z + 1, 12, 1), dtype=float)
        self.mpfa12x12 = np.zeros((self.len_y + 1, self.len_z + 1, 12, 12), dtype=float)
        self.mpfa_rhs = np.zeros((self.len_y + 1, self.len_z + 1, 12, 9), dtype=float)
        self.Td = np.zeros((12, self.len_y + 1, self.len_z + 1), dtype=float)
        self.not_dir_x = np.ones((8, self.len_y + 1, self.len_z + 1), dtype=np.int8)
        self.not_dir_y = np.ones((8, self.len_y + 1, self.len_z + 1), dtype=np.int8)
        self.not_dir_z = np.ones((8, self.len_y + 1, self.len_z + 1), dtype=np.int8)

        # compute first layer of transmissibility
        self.compute_transmissibility(0, 0)
        self.Kmat[0] = self.Kmat[1]

    def _interpolate_prescribed_data(self, i_iv):
        """Move the prescribed sub-face data of the current IV plane from the
        shared vertex value to each sub-face's continuity point at its
        cell-face center, by interpolation of the vertex arrays (linear
        extrapolation at the outermost vertices). The four sub-faces of one
        family within an IV are distinct unknowns collocated at their own
        face-center points, so each needs the value at its own point. Slots
        whose own vertex is unset, or whose interpolation would need unset
        vertices, keep the value assigned by assign_prescribed_bc_cy.
        """
        def q_minus(a, axis):
            lo = 2.0 * np.take(a, [0], axis) - np.take(a, [1], axis)
            shifted = np.concatenate([lo, np.take(a, range(a.shape[axis] - 1), axis)], axis)
            return 0.5 * (a + shifted)

        def q_plus(a, axis):
            n = a.shape[axis]
            hi = 2.0 * np.take(a, [n - 1], axis) - np.take(a, [n - 2], axis)
            shifted = np.concatenate([np.take(a, range(1, n), axis), hi], axis)
            return 0.5 * (a + shifted)

        def scalar_pair(d, idx):
            lo = 2.0 * d[0] - d[1] if idx - 1 < 0 else d[idx - 1]
            hi = 2.0 * d[-1] - d[-2] if idx + 1 >= d.shape[0] else d[idx + 1]
            return 0.5 * (d[idx] + lo), 0.5 * (d[idx] + hi)

        if i_iv == 0 or i_iv == self.len_x:
            d = np.asarray(self.dirichlet_bc.xfaces[0 if i_iv == 0 else 1], dtype=float)
            own = np.isfinite(d)
            jm, jp = q_minus(d, 0), q_plus(d, 0)
            for f, val in ((0, q_minus(jm, 1)), (1, q_minus(jp, 1)),
                           (2, q_plus(jm, 1)), (3, q_plus(jp, 1))):
                ok = own & np.isfinite(val)
                self.Td[f][ok] = val[ok]
        for side, jrow in ((0, 0), (1, self.len_y)):
            d = np.asarray(self.dirichlet_bc.yfaces[side], dtype=float)
            own = np.isfinite(d[i_iv])
            im, ip = scalar_pair(d, i_iv)
            for f, val in ((4, q_minus(im, 0)), (5, q_minus(ip, 0)),
                           (6, q_plus(im, 0)), (7, q_plus(ip, 0))):
                ok = own & np.isfinite(val)
                self.Td[f, jrow][ok] = val[ok]
        for side, kcol in ((0, 0), (1, self.len_z)):
            d = np.asarray(self.dirichlet_bc.zfaces[side], dtype=float)
            own = np.isfinite(d[i_iv])
            im, ip = scalar_pair(d, i_iv)
            for f, val in ((8, q_minus(im, 0)), (9, q_minus(ip, 0)),
                           (10, q_plus(im, 0)), (11, q_plus(ip, 0))):
                ok = own & np.isfinite(val)
                self.Td[f, :, kcol][ok] = val[ok]

    def compute_transmissibility(self, i, i_cv_in):
        i_iv = i_cv_in + i

        # flattening Kmat per IVs
        self.kf = self.Kmat[self.kf_igrid, self.kf_jgrid, self.kf_kgrid] \
            .transpose(0, 3, 1, 2).reshape(48, self.len_y + 1, self.len_z + 1)

        # Td arranged as:
        # Pe: 0  Ne: 1  Te: 2   TNe: 3
        # Pn: 4  En: 5  Tn: 6   TEn: 7
        # Pt: 8  Et: 9  Nt: 10  NEt: 11
        # not_dir_xyz arranged as:
        # P: 0   E: 1   N: 2   NE: 3
        # T: 4  TE: 5  TN: 6  TNE: 7
        self.not_dir_x.fill(1)
        self.not_dir_y.fill(1)
        self.not_dir_z.fill(1)
        self.Td.fill(0)
        if self.direction == '':
            assign_prescribed_bc_cy(self.not_dir_x, self.not_dir_y, self.not_dir_z, self.Td,
                                    self.dirichlet_bc.xfaces, self.dirichlet_bc.yfaces, self.dirichlet_bc.zfaces,
                                    self.len_x, self.len_y, self.len_z, i_iv)
            self._interpolate_prescribed_data(i_iv)
        elif self.side_bc == 's':
            if i_iv == 0:
                self.not_dir_x[[0, 2, 4, 6]] = 0
            elif i_iv == self.len_x:
                self.not_dir_x[[1, 3, 5, 7]] = 0
                self.Td[[0, 1, 2, 3]] = 1
        # direction mode under periodic side BCs: every interaction volume
        # stays in interior/wrap form and the load enters as the affine
        # seam jump assembled into the right-hand side (assemble_matrices)

        self.mpfa12x12.fill(0)

        # mpfa12x12 = C
        self.mpfa12x12[:, :, self.Cind[0], self.Cind[1]] = fill_Cmpfa(self.kf, self.not_dir_x, self.not_dir_y, self.not_dir_z)

        # [D | d1] right-hand sides: the D slots and the d1 column are fully
        # rewritten each layer; every other slot stays zero from allocation
        self.mpfa_rhs[:, :, self.Dind[0], self.Dind[1]] = fill_Dmpfa(self.kf).transpose(1, 2, 0)
        self.mpfa_rhs[:, :, :, 8:] = create_d1_mpfa(self.kf, self.Td)

        # Eu = Cinv * D and Ed = Cinv * d1 via one factorization of C
        try:
            sol = np.linalg.solve(self.mpfa12x12, self.mpfa_rhs)
        except np.linalg.LinAlgError:
            raise Exception("Singular MPFA local system: MPFA needs positive definite conductivity tensors (replace "
                            "a zero principal conductivity with a small positive value).")
        self.Eu[i] = sol[:, :, :, :8]
        self.Ed[i] = sol[:, :, :, 8:]
        del sol

        # mpfa12x12 = A
        self.mpfa12x12.fill(0)
        self.mpfa12x12[:, :, self.Aind[0], self.Aind[1]] = fill_Ampfa(self.kf, self.not_dir_x, self.not_dir_y, self.not_dir_z)

        # Eu = A * Eu = A * (Cinv * D)
        self.Eu[i] = self.mpfa12x12 @ self.Eu[i]

        # Ed = A * Ed = A * (Cinv * d1)
        self.Ed[i] = self.mpfa12x12 @ self.Ed[i]
        self.Ed[i] += create_d2_mpfa(self.kf, self.Td)

        # mpfa12x12 = B
        self.mpfa12x12[:, :, :, :8].fill(0)
        self.mpfa12x12[:, :, self.Bind[0], self.Bind[1]] = fill_Bmpfa(self.kf)

        # Eu = Eu + B = A * (Cinv * D) + B
        self.Eu[i] += self.mpfa12x12[:, :, :, :8]

        # to avoid all the *2 in mpfa_matrices
        self.Eu[i] *= 2
        self.Ed[i] *= 2

    def assemble_matrices(self):
        print("Creating system:")
        print("Initializing large data structures ... ", flush=True, end='')
        # affine-periodic direction drive: the load is a seam jump routed
        # through the assembled operator, so b = -A g - (jump terms), the
        # constant mode is gauge-pinned, and the solve unknown is the
        # periodic fluctuation
        affine_p = self.direction != '' and self.side_bc == 'p'
        I_A, J_A = np.zeros((2, 27 * self.len_xyz + 1), dtype=np.uint32)
        V_A = np.zeros(27 * self.len_xyz + 1, dtype=float)
        A_layer_n = 27 * self.len_y * self.len_z
        counter_A = 0
        I_b = np.zeros(self.len_xyz, dtype=np.uint32)
        V_b = np.zeros(self.len_xyz, dtype=float)
        b_layer_n = self.len_y * self.len_z
        counter_b = 0
        if affine_p:
            corr = np.zeros(self.len_xyz, dtype=float)
            self.pin_row = 0
            pin_scale = 0.0
            # neighbor-slot masks within the 27-cell (k2, j2, i2) stencil:
            # i-offset west/east columns
            slots_iw = np.arange(0, 27, 3)
            slots_ie = np.arange(2, 27, 3)
            jj, kk = np.meshgrid(np.arange(self.len_y), np.arange(self.len_z), indexing='ij')
        self.initialize_mpfa()
        print("Done")

        for i_cv in range(self.len_x):
            sys.stdout.write("\rCreating indices ... {:.1f}% ".format(max(1, i_cv) / max(1, self.len_x - 1) * 100))

            self.compute_Kmat(1, i_cv + 2)
            self.compute_transmissibility(1, i_cv)

            # x,y,z divergence equations for P control volume
            # local_b
            V_b[counter_b:counter_b + b_layer_n] = -div_Ed_mpfa(self.Ed[0, :-1, :-1, :, 0], self.Ed[1, :-1, :-1, :, 0],
                                                                self.Ed[0, 1:, :-1, :, 0], self.Ed[1, 1:, :-1, :, 0],
                                                                self.Ed[0, :-1, 1:, :, 0], self.Ed[1, :-1, 1:, :, 0],
                                                                self.Ed[0, 1:, 1:, :, 0], self.Ed[1, 1:, 1:, :, 0]).ravel()

            # local_A
            layer_V = div_Eu_mpfa(self.Eu[0, :-1, :-1], self.Eu[1, :-1, :-1],
                                  self.Eu[0, 1:, :-1], self.Eu[1, 1:, :-1],
                                  self.Eu[0, :-1, 1:], self.Eu[1, :-1, 1:],
                                  self.Eu[0, 1:, 1:], self.Eu[1, 1:, 1:]).transpose((1, 2, 0))

            if affine_p:
                pin_scale = max(pin_scale, float(np.abs(layer_V).max()))
                if i_cv == 0:
                    # gauge row: the first cell's balance equation
                    layer_V[0, 0] = 0.0
                contrib = None
                if i_cv == 0:
                    # unit temperature jump across the x seam (the unit drop
                    # of the plate solve)
                    contrib = layer_V[:, :, slots_iw].sum(2) * (-1.0)
                elif i_cv == self.len_x - 1:
                    contrib = layer_V[:, :, slots_ie].sum(2)
                if contrib is not None:
                    cells = i_cv + self.len_x * (jj + self.len_y * kk)
                    corr[cells] += contrib

            V_A[counter_A:counter_A + A_layer_n] = layer_V.ravel()

            create_Ab_indices_cy(I_A, J_A, I_b, counter_A, counter_b, i_cv,
                                 self.len_x, self.len_y, self.len_z, self.len_xyz, self.side_bc)

            counter_A += A_layer_n
            counter_b += b_layer_n

            # Passing layers
            self.Eu[0] = self.Eu[1]
            self.Ed[0] = self.Ed[1]
            self.Kmat[0] = self.Kmat[1]

        # delete mpfa variables
        del self.Kmat, self.Eu, self.Ed, self.mpfa12x12, self.mpfa_rhs, self.kf, self.Td, self.not_dir_x, self.not_dir_y, self.not_dir_z

        print("\nAssembling sparse matrices ... ", end='')
        if affine_p:
            # gauge pin in the reserved trailing slot
            if pin_scale == 0.0:
                pin_scale = 1.0
            I_A[-1] = self.pin_row
            J_A[-1] = self.pin_row
            V_A[-1] = pin_scale
        # Compact in place so the 27 * len_xyz buffers are freed before
        # COO/CSR makes its own copies.
        nonzero_V = V_A != 0
        V_A = V_A[nonzero_V]
        I_A = I_A[nonzero_V]
        J_A = J_A[nonzero_V]
        del nonzero_V
        self.Amat = coo_matrix((V_A, (I_A, J_A)),
                               shape=(self.len_xyz, self.len_xyz)).tocsr()
        del I_A, J_A, V_A

        if affine_p:
            # cell-center ramp with a unit drop across the periodic cell,
            # the parameterization of the plate solve
            g = np.tile((np.arange(self.len_x) + 0.5) / self.len_x,
                        self.len_y * self.len_z)
            b = -(self.Amat @ g) - corr
            b[self.pin_row] = 0.0
            self.affine_g = g
            rows = np.nonzero(b)[0].astype(np.uint32)
            self.bvec = coo_matrix((b[rows], (rows, np.zeros_like(rows))),
                                   shape=(self.len_xyz, 1)).tocsr()
            del I_b, V_b, corr
        else:
            nonzero_V = V_b != 0
            self.bvec = coo_matrix((V_b[nonzero_V], (I_b[nonzero_V], np.zeros_like(I_b[nonzero_V]))),
                                   shape=(self.len_xyz, 1)).tocsr()
            del I_b, V_b

        if not np.isfinite(self.Amat.data).all() or not np.isfinite(self.bvec.data).all():
            raise Exception("MPFA assembly produced non-finite coefficients: the conductivity "
                            "contrast is too extreme for the transmissibility computation "
                            "(raise the smallest phase conductivities).")

        scale = max(float(np.abs(np.asarray(v)).max()) for v in self.mat_cond.values())
        if self.direction == '':
            pres = np.concatenate([np.asarray(f, dtype=float).ravel() for f in
                                   (self.dirichlet_bc.xfaces, self.dirichlet_bc.yfaces,
                                    self.dirichlet_bc.zfaces)])
            pres = pres[np.isfinite(pres)]
            if pres.size > 0 and np.abs(pres).mean() > 0:
                scale *= float(np.abs(pres).mean())
        self.rhs_zero_threshold = 1e-12 * scale * np.sqrt(self.len_xyz)

        # Jacobi preconditioner
        diag = self.Amat.diagonal()
        if np.any(diag == 0):
            self.M = None  # identity matrix if singularity has happened in mpfa
        else:
            self.M = diags(1. / diag, 0).tocsr()
        del diag

        print("Done")

    def compute_fluxes(self):

        # reduced system
        self.T = self.x.reshape([self.len_x, self.len_y, self.len_z], order='F')
        del self.x

        # Initialize required data structures
        self.q = np.zeros((self.len_x, self.len_y, self.len_z, 3))

        self.initialize_mpfa()

        t_sw, t_se, t_nw, t_ne, t_tsw, t_tse, t_tnw, t_tne = np.zeros((8, self.len_y, self.len_z, 8))
        tf = np.zeros(27)

        # affine-periodic drive: the solved field is the periodic
        # fluctuation, so the wrap gathers are exact; the affine load is
        # added to the gathered buffers analytically (per corner cell
        # offset, with the east corners one cell further along x)
        affine_p = self.direction != '' and self.side_bc == 'p'
        if affine_p:
            i2_w = np.array([-1., 0., -1., 0., -1., 0., -1., 0.])
            west_bufs = (t_sw, t_nw, t_tsw, t_tnw)
            east_bufs = (t_se, t_ne, t_tse, t_tne)

        for i_cv in range(self.len_x):
            sys.stdout.write("\rComputing fluxes ... {:.1f}% ".format(max(1, i_cv) / max(1, self.len_x - 1) * 100))

            self.compute_Kmat(1, i_cv + 2)
            self.compute_transmissibility(1, i_cv)

            create_T_ivs_cy(self.T, tf, i_cv, self.len_x, self.len_y, self.len_z, self.len_xyz, self.side_bc,
                            t_sw, t_se, t_nw, t_ne, t_tsw, t_tse, t_tnw, t_tne)

            if affine_p:
                e_int = 1.0 / self.len_x
                for buf in west_bufs:
                    buf += e_int * (i_cv + i2_w + 0.5)
                for buf in east_bufs:
                    buf += e_int * (i_cv + i2_w + 1.5)

            # Computing: fluxes = Eu @ T + Ed
            q_sw  = np.einsum('ijko,jko->ijk', self.Eu[0, :-1, :-1, self.inds_sw],  t_sw)  + self.Ed[0, :-1, :-1, self.inds_sw, 0]
            q_se  = np.einsum('ijko,jko->ijk', self.Eu[1, :-1, :-1, self.inds_se],  t_se)  + self.Ed[1, :-1, :-1, self.inds_se, 0]
            q_nw  = np.einsum('ijko,jko->ijk', self.Eu[0, 1:, :-1,  self.inds_nw],  t_nw)  + self.Ed[0, 1:, :-1,  self.inds_nw, 0]
            q_ne  = np.einsum('ijko,jko->ijk', self.Eu[1, 1:, :-1,  self.inds_ne],  t_ne)  + self.Ed[1, 1:, :-1,  self.inds_ne, 0]
            q_tsw = np.einsum('ijko,jko->ijk', self.Eu[0, :-1, 1:,  self.inds_tsw], t_tsw) + self.Ed[0, :-1, 1:,  self.inds_tsw, 0]
            q_tse = np.einsum('ijko,jko->ijk', self.Eu[1, :-1, 1:,  self.inds_tse], t_tse) + self.Ed[1, :-1, 1:,  self.inds_tse, 0]
            q_tnw = np.einsum('ijko,jko->ijk', self.Eu[0, 1:, 1:,   self.inds_tnw], t_tnw) + self.Ed[0, 1:, 1:,   self.inds_tnw, 0]
            q_tne = np.einsum('ijko,jko->ijk', self.Eu[1, 1:, 1:,   self.inds_tne], t_tne) + self.Ed[1, 1:, 1:,   self.inds_tne, 0]

            # Summing fluxes CV-wise
            self.q[i_cv, :, :, 0] = (q_se[0] + q_ne[0] + q_tse[0] + q_tne[0] + q_sw[0] + q_nw[0] + q_tsw[0] + q_tnw[0])
            self.q[i_cv, :, :, 1] = (q_nw[1] + q_ne[1] + q_tnw[1] + q_tne[1] + q_sw[1] + q_se[1] + q_tsw[1] + q_tse[1])
            self.q[i_cv, :, :, 2] = (q_tsw[2] + q_tse[2] + q_tnw[2] + q_tne[2] + q_sw[2] + q_se[2] + q_nw[2] + q_ne[2])

            # Passing layers
            self.Eu[0] = self.Eu[1]
            self.Ed[0] = self.Ed[1]
            self.Kmat[0] = self.Kmat[1]

        # delete mpfa variables
        del self.Kmat, self.Eu, self.Ed, self.mpfa12x12, self.mpfa_rhs, self.kf, self.Td, self.not_dir_x, self.not_dir_y, self.not_dir_z

        self.q /= 8 * self.ws.voxel_length

        if affine_p:
            # returned field is the total temperature: affine ramp plus the
            # periodic fluctuation
            self.T = self.T + self.affine_g.reshape(
                (self.len_x, self.len_y, self.len_z), order='F')

    def compute_effective_coefficient(self):

        # Accumulating and volume averaging fluxes; the scale factor
        # multiplies the finished coefficient last. Prescribed mode returns
        # fields only (no effective property in general)
        if self.direction != '':
            fluxes = [np.sum(self.q[:, :, :, i]) / self.len_xyz for i in range(3)]
            self.keff = [fluxes[i] * self.len_x * self.ws.voxel_length * self.kscale for i in range(3)]
        if self.kscale != 1.0:
            self.q *= self.kscale

        # Rotating output back
        if self.direction == 'y':
            self.T = self.T.transpose(1, 0, 2)
            self.q = self.q.transpose(1, 0, 2, 3)[:, :, :, [1, 0, 2]]
            self.keff = [self.keff[1], self.keff[0], self.keff[2]]
        elif self.direction == 'z':
            self.T = self.T.transpose(2, 1, 0)
            self.q = self.q.transpose(2, 1, 0, 3)[:, :, :, [2, 1, 0]]
            self.keff = [self.keff[2], self.keff[1], self.keff[0]]

    def log_input(self):
        self.ws.log.log_section("Computing Anisotropic Conductivity")
        self.ws.log.log_line("Simulation direction: " + str(self.direction))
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
        self.ws.log.log_section("Finished Anisotropic Conductivity Calculation")
        if self.keff is not None:
            self.ws.log.log_line("Conductivity: " + "[" + str(self.keff) + "]")
        self.ws.log.log_line("Solver Time: " + str(self.solve_time))
        self.ws.log.write_log()

    def error_check(self):
        if self.len_x < 3 or self.len_y < 3 or self.len_z < 3:
            raise Exception("Workspace must be at least 3x3x3 for the MPFA solver.")
        if self.len_xyz > 2 ** 32 - 1:
            raise Exception("Domain too large for the MPFA solver: {0} cells exceeds the "
                            "2^32 - 1 sparse index range.".format(self.len_xyz))

        # cond_map checks: validate coverage, then populate mat_cond and
        # validate orientation only for ranges actually present in the workspace
        entries = [self.cond_map.get_material(i) for i in range(self.cond_map.get_size())]
        map_ranges = [(low, high) for low, high, _ in entries]
        range_has_voxels = validate_material_coverage(self.ws.matrix, map_ranges, type(self.cond_map).__name__)

        for low, high, k in entries:
            if not range_has_voxels[(int(low), int(high))]:
                continue
            if not np.any(k):
                raise Exception("MPFA does not support a conductivity of exactly 0: use a small positive value instead "
                                "(e.g. 1e-8 of the other phases), or method='fe' for periodic effective conductivity.")
            if isinstance(k, (int, float)):
                # Convert scalar isotropic conductivity to 6-component anisotropic format.
                k = (k, k, k, 0., 0., 0.)
            self.mat_cond[low] = np.array(k)
            if len(k) == 2:
                self.need_to_orient = True
                validate_and_normalize_orientation(
                    self.ws, low, high,
                    "The Workspace needs an orientation in order to align the conductivity.")

        # direction and prescribed_bc checks
        if self.direction != '':
            if self.direction.lower() in ['x', 'y', 'z']:
                self.direction = self.direction.lower()
            else:
                raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z', or '' for prescribed_bc.")
            if self.dirichlet_bc is not None:
                print_warning("{} Direction specified, prescribed_bc ignored.".format(self.direction))
        else:
            if not isinstance(self.dirichlet_bc, AnisotropicConductivityBC):
                raise Exception("prescribed_bc has to be a puma.AnisotropicConductivityBC.")
            x, y, z = self.len_x + 1, self.len_y + 1, self.len_z + 1  # face-vertex grids
            check_bc_shapes(self.dirichlet_bc, {'xfaces': (2, y, z), 'yfaces': (2, x, z), 'zfaces': (2, x, y)})
            faces = (self.dirichlet_bc.xfaces, self.dirichlet_bc.yfaces, self.dirichlet_bc.zfaces)
            if any(np.isinf(f).any() for f in faces):
                raise Exception("prescribed_bc values must be finite temperatures (np.nan marks unset vertices).")
            if not any(np.isfinite(f).any() for f in faces):
                raise Exception("prescribed_bc has no set values: assign at least one face vertex temperature.")

        if self.tolerance > 1e-4:
            print_warning("{} tolerance value is large. 1e-4 or smaller is recommended".format(self.tolerance))

        self.side_bc = normalize_side_bc(self.side_bc)
