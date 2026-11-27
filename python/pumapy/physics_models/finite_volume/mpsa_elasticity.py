from pumapy.physics_models.finite_volume.elasticity_utils import pad_domain_cy, create_Ab_indices_cy, create_u_ivs_cy, assign_prescribed_bc_cy
from pumapy.physics_models.finite_volume.mpxa_matrices import (fill_Ampsa, fill_Bmpsa, fill_Cmpsa, fill_Dmpsa, create_d1_mpsa, create_d2_mpsa,
                                                               div_Eu_mpsa, div_Ed_mpsa, create_mpsa_indices)
from pumapy.physics_models.utils.linear_solvers import PropertySolver
from pumapy.physics_models.utils.local_tensors import (material_to_c6_engineering, ti_params_to_c6_engineering,
                                                       rotate_c6_engineering_batch)
from pumapy.physics_models.utils.boundary_conditions import ElasticityBC
from pumapy.utilities.timer import Timer
from pumapy.utilities.generic_checks import (check_bc_shapes, estimate_max_memory, validate_and_normalize_orientation,
                                              validate_material_coverage, normalize_side_bc)
from scipy.sparse import coo_matrix, diags
import numpy as np
import sys


class Elasticity(PropertySolver):

    def __init__(self, workspace, elast_map, direction, side_bc, tolerance, maxiter, solver_type, display_iter, dirichlet_bc):
        # MPSA produces an asymmetric stiffness matrix for heterogeneous materials.
        # Only solvers for non-symmetric systems are allowed.
        allowed_solvers = ['bicgstab', 'direct', 'gmres']
        super().__init__(workspace, solver_type, allowed_solvers, tolerance, maxiter, display_iter)

        self.elast_map = elast_map
        self.mat_elast = dict()
        self.direction = direction
        self.side_bc = side_bc

        self.dirichlet_bc = dirichlet_bc

        self.need_to_orient = False  # changes if (E_axial, E_radial, nu_poissrat_12, nu_poissrat_23, G12) detected
        self.u = None
        self.s = None
        self.t = None
        self.Ceff = None

        self.orient_pad = None

        # index arrays in the indexing dtype (np.intp): in a narrower integer
        # type, an offset added to a vertex index near the type's maximum wraps
        self.c_i_inds = np.tile(np.tile(np.array([0, 1], dtype=np.intp), 2), 2)
        self.c_j_inds = np.tile(np.repeat(np.array([0, 1], dtype=np.intp), 2), 2)
        self.c_k_inds = np.repeat(np.array([0, 1], dtype=np.intp), 4)
        self.Aind, self.Bind, self.Cind, self.Dind = create_mpsa_indices()
        # the fill tables read the cross-shear couplings (C45/C46/C56) at
        # half weight on the x-face tangential and y-face z-component
        # traction rows; compute_transmissibility adds the missing half on
        # those rows in all six table-built operators (A, B, C, D, d1, d2)
        cross_rows = np.array([1, 2, 4, 5, 7, 8, 10, 11, 14, 17, 20, 23])
        self.cross_shear_entries = np.array([k for k in range(168) if k % 21 in (16, 17, 19)])
        self.cross_shear_A = np.isin(self.Aind[0], cross_rows).astype(float)
        self.cross_shear_B = np.isin(self.Bind[0], cross_rows).astype(float)
        self.cross_shear_C = np.isin(self.Cind[0], cross_rows).astype(float)
        self.cross_shear_D = np.isin(self.Dind[0], cross_rows).astype(float)[:, np.newaxis, np.newaxis]
        self.cross_shear_d = np.isin(np.arange(36), cross_rows).astype(float)[np.newaxis, np.newaxis, :, np.newaxis]
        self.inds_sw = [9, 22, 35, 34, 23, 33, 11, 21, 10]
        self.inds_se = [9, 19, 32, 31, 20, 30, 11, 18, 10]
        self.inds_nw = [6, 22, 29, 28, 23, 27, 8, 21, 7]
        self.inds_ne = [6, 19, 26, 25, 20, 24, 8, 18, 7]
        self.inds_tsw = [3, 16, 35, 34, 17, 33, 5, 15, 4]
        self.inds_tse = [3, 13, 32, 31, 14, 30, 5, 12, 4]
        self.inds_tnw = [0, 16, 29, 28, 17, 27, 2, 15, 1]
        self.inds_tne = [0, 13, 26, 25, 14, 24, 2, 12, 1]

    def compute(self):
        t = Timer()
        if self.estimate_directions:
            estimate_max_memory("elasticity", self.ws.matrix.shape, self.solver_type, self.need_to_orient,
                                directions=self.estimate_directions, output_fields=self.estimate_fields)
        self.initialize()
        self.assemble_matrices()
        print("Time to assemble matrices: ", t.elapsed()); t.reset()
        super().solve()
        print("Time to solve: ", t.elapsed())
        self.compute_stresses()
        if self.direction != '':
            self.compute_effective_coefficient()
        # returned fields rescale only after Ceff consumes the normalized stresses
        if self.cscale != 1.0:
            self.s *= self.cscale
            self.t *= self.cscale
        self.solve_time = t.elapsed()

    def initialize(self):

        # Rotating domain to avoid having different cases and padding
        shape = [self.len_x, self.len_y, self.len_z]
        reorder = [0, 1, 2]
        if self.direction in ['y', 'z', 'yz', 'xz']:
            if self.direction == 'y':
                shape = [self.len_y, self.len_z, self.len_x]
                reorder = [1, 2, 0]
                a1, b1, g1, a2, b2, g2, a3, b3, g3 = (0, 1, 0,
                                                      0, 0, 1,
                                                      1, 0, 0)
            elif self.direction == 'z':
                shape = [self.len_z, self.len_x, self.len_y]
                reorder = [2, 0, 1]
                a1, b1, g1, a2, b2, g2, a3, b3, g3 = (0, 0, 1,
                                                      1, 0, 0,
                                                      0, 1, 0)
            elif self.direction == 'yz':
                shape = [self.len_z, self.len_y, self.len_x]
                reorder = [2, 1, 0]
                a1, b1, g1, a2, b2, g2, a3, b3, g3 = (0, 0, 1,
                                                      0, 1, 0,
                                                      1, 0, 0)
            else:  # xz
                shape = [self.len_x, self.len_z, self.len_y]
                reorder = [0, 2, 1]
                a1, b1, g1, a2, b2, g2, a3, b3, g3 = (1, 0, 0,
                                                      0, 0, 1,
                                                      0, 1, 0)

            # Rotating mat_elast
            C = np.zeros((6, 6), dtype=float)
            R = np.array([[a1 ** 2, a2 ** 2, a3 ** 2, -2 * a2 * a3, -2 * a3 * a1, -2 * a1 * a2],
                          [b1 ** 2, b2 ** 2, b3 ** 2, -2 * b2 * b3, -2 * b3 * b1, -2 * b1 * b2],
                          [g1 ** 2, g2 ** 2, g3 ** 2, -2 * g2 * g3, -2 * g3 * g1, -2 * g1 * g2],
                          [-b1 * g1, -b2 * g2, -b3 * g3, b2 * g3 + b3 * g2, b1 * g3 + b3 * g1, b1 * g2 + b2 * g1],
                          [-g1 * a1, -g2 * a2, -g3 * a3, g2 * a3 + g3 * a2, g1 * a3 + g3 * a1, g1 * a2 + g2 * a1],
                          [-a1 * b1, -a2 * b2, -a3 * b3, a2 * b3 + a3 * b2, a1 * b3 + a3 * b1, a1 * b2 + a2 * b1]])
            for key, value in self.mat_elast.items():
                if len(value) == 21:
                    C[np.triu_indices(6)] = value
                    C[np.tril_indices(6, -1)] = np.tril(C.T, -1)[np.tril_indices(6, -1)]
                    C = R.T @ C @ R
                    self.mat_elast[key] = C[np.triu_indices(6)]

            self.ws.matrix = self.ws.matrix.transpose(reorder)

        # solve iterative systems on unit-scaled stiffnesses: Krylov inner
        # products underflow at extreme moduli; results are scaled back.
        # Power-of-two scale and a safe band keep ordinary problems
        # untouched. Oriented entries scale through their moduli only
        # (E_axial, E_radial, G12); Poisson ratios are dimensionless
        self.cscale = 1.0
        if self.solver_type != 'direct':
            cmax = 0.0
            for v in self.mat_elast.values():
                v = np.asarray(v, dtype=float)
                if len(v) == 5:
                    cmax = max(cmax, float(np.max(np.abs(v[[0, 1, 4]]))))
                else:
                    cmax = max(cmax, float(np.max(np.abs(v))))
            if cmax > 0 and not (2.0 ** -10 <= cmax <= 2.0 ** 10):
                _, cexp = np.frexp(cmax)
                self.cscale = float(np.ldexp(1.0, int(cexp) - 1))
                for key, v in self.mat_elast.items():
                    v = np.asarray(v, dtype=float).copy()
                    if len(v) == 5:
                        v[[0, 1, 4]] /= self.cscale
                    else:
                        v /= self.cscale
                    self.mat_elast[key] = v

        self.len_x, self.len_y, self.len_z = shape
        self.len_xy = self.len_x * self.len_y
        self.len_xyz = self.len_x * self.len_y * self.len_z

        # solve-frame gather grids for the per-IV Cmat flattening
        self.c_igrid = self.c_i_inds[:, None, None]
        self.c_jgrid = self.c_j_inds[:, None, None] + np.arange(self.len_y + 1, dtype=np.intp)[None, :, None]
        self.c_kgrid = self.c_k_inds[:, None, None] + np.arange(self.len_z + 1, dtype=np.intp)[None, None, :]

        # Segmenting domain according to elast_map
        for i in range(self.elast_map.get_size()):
            low, high, _ = self.elast_map.get_material(i)
            self.ws[np.logical_and(self.ws.matrix >= low, self.ws.matrix <= high)] = low

        # Padding domain, imposing symmetric or periodic BC on faces
        self.ws_pad = np.zeros(np.array(shape) + 2, dtype=np.int32)
        self.ws_pad[1:-1, 1:-1, 1:-1] = self.ws.matrix

        if self.need_to_orient:
            self.orient_pad = np.zeros((np.array(shape) + 2).tolist() + [3], dtype=float)
            self.orient_pad[1:-1, 1:-1, 1:-1, :] = self.ws.orientation.transpose(reorder + [3])[:, :, :, reorder]

        pad_domain_cy(self.ws_pad, self.orient_pad, self.need_to_orient, self.len_x, self.len_y, self.len_z, self.side_bc)

        # ghost cells whose displacement uses the prescribed data continuation
        # carry the adjacent cell's material and orientation unchanged in the
        # global frame: the continued field is an extrapolation, not a mirror
        # image. Cells without a valid continuation keep the side_bc pad.
        if self.direction == '':
            self._presc_gd, self._presc_gv = self._prescribed_ghost_data()
            self._presc_shell = self._presc_gv.any(axis=0)
            icl = np.clip(np.arange(self.len_x + 2) - 1, 0, self.len_x - 1) + 1
            jcl = np.clip(np.arange(self.len_y + 2) - 1, 0, self.len_y - 1) + 1
            kcl = np.clip(np.arange(self.len_z + 2) - 1, 0, self.len_z - 1) + 1
            clamped = self.ws_pad[np.ix_(icl, jcl, kcl)]
            self.ws_pad[self._presc_shell] = clamped[self._presc_shell]
            if self.need_to_orient:
                clamped_o = self.orient_pad[np.ix_(icl, jcl, kcl)]
                self.orient_pad[self._presc_shell] = clamped_o[self._presc_shell]

        if self.solver_type != 'direct':
            if self.direction != '' and self.side_bc == 'p':
                # the affine-periodic drive solves for the fluctuation, whose
                # natural start is zero
                self.initial_guess = None
            elif self.direction != '':
                # the 's' solution ramps between face-collocated Dirichlet
                # values, so cell centers sit at (i + 0.5) / n; shear modes
                # drive component 1 across the x-faces and component 0 across
                # the y-faces
                self.initial_guess = np.zeros((self.len_x, self.len_y, self.len_z, 3), dtype=float)
                x_ramp = (np.arange(self.len_x) + 0.5) / self.len_x
                if self.direction in ['x', 'y', 'z']:
                    self.initial_guess[:, :, :, 0] = x_ramp[:, np.newaxis, np.newaxis]
                else:
                    y_ramp = (np.arange(self.len_y) + 0.5) / self.len_y
                    self.initial_guess[:, :, :, 1] = x_ramp[:, np.newaxis, np.newaxis]
                    self.initial_guess[:, :, :, 0] = y_ramp[np.newaxis, :, np.newaxis]
                self.initial_guess = self.initial_guess.flatten('F')
            else:
                self.initial_guess = np.zeros((self.len_x, self.len_y, self.len_z, 3), dtype=float)
                for i in range(self.len_x):
                    self.initial_guess[i, :, :, 0] = i / max((self.len_x - 1), 1)
                self.initial_guess = self.initial_guess.flatten('F')

    def compute_Cmat(self, i, i_cv):

        # Reset layer of Cmat
        self.Cmat[i].fill(0)

        # under 's' the ghost cells are mirror images and must carry the
        # reflected tensor M C M^T: the odd-parity Voigt couplings flip
        # sign per reflected axis, composed at edges and corners; the
        # oriented branch inherits this through the reflected orientation
        # pad, explicit 21-component values are reflected in place below
        mirror = self.side_bc == 's' and any(len(v) == 21 for v in self.mat_elast.values())
        if mirror:
            explicit = np.zeros((self.len_y + 2, self.len_z + 2), dtype=bool)

        # Assigning elasticities throughout domain
        for key, value in self.mat_elast.items():
            mask = self.ws_pad[i_cv] == key
            if len(value) == 21:
                self.Cmat[i, mask] = value
                if mirror:
                    explicit |= mask

            else:  # local elasticity orientation
                # rotate the physical engineering tensor onto each voxel
                # orientation, then restore the 2G storage the tables consume
                c6_local = ti_params_to_c6_engineering(*value)
                orients = self.orient_pad[i_cv, mask]
                rotated = np.empty((orients.shape[0], 6, 6), dtype=float)
                chunk = 65536
                for start in range(0, orients.shape[0], chunk):
                    stop = min(start + chunk, orients.shape[0])
                    rotated[start:stop] = rotate_c6_engineering_batch(c6_local, orients[start:stop])
                rotated[:, [3, 4, 5], [3, 4, 5]] *= 2.0
                ind = np.triu_indices(6)
                self.Cmat[i, mask] = rotated[:, ind[0], ind[1]]

        if mirror:
            iu = np.triu_indices(6)
            sx = np.array([1.0, 1.0, 1.0, 1.0, -1.0, -1.0])
            sy = np.array([1.0, 1.0, 1.0, -1.0, 1.0, -1.0])
            sz = np.array([1.0, 1.0, 1.0, -1.0, -1.0, 1.0])
            # ghosts on the prescribed data continuation keep the unreflected
            # tensor; the parity factors apply only to genuinely mirrored
            # (unset-face) ghosts
            mirrored = explicit
            if self.direction == '' and getattr(self, '_presc_shell', None) is not None:
                mirrored = explicit & ~self._presc_shell[i_cv]
            if i_cv == 0 or i_cv == self.len_x + 1:
                self.Cmat[i][mirrored] *= np.outer(sx, sx)[iu]
            s21y = np.outer(sy, sy)[iu]
            self.Cmat[i][0][mirrored[0]] *= s21y
            self.Cmat[i][-1][mirrored[-1]] *= s21y
            s21z = np.outer(sz, sz)[iu]
            self.Cmat[i][:, 0][mirrored[:, 0]] *= s21z
            self.Cmat[i][:, -1][mirrored[:, -1]] *= s21z

    def initialize_mpsa(self):

        # Initialize matrix slice of elasticities
        self.Cmat = np.zeros((2, self.len_y + 2, self.len_z + 2, 21), dtype=float)  # per CV
        self.compute_Cmat(0, 0)
        self.compute_Cmat(1, 1)

        # Initialize MPSA variables (variables per IV)
        self.Eu = np.zeros((2, self.len_y + 1, self.len_z + 1, 36, 24), dtype=float)
        self.Ed = np.zeros((2, self.len_y + 1, self.len_z + 1, 36, 1), dtype=float)
        self.mpsa36x36 = np.zeros((self.len_y + 1, self.len_z + 1, 36, 36), dtype=float)
        self.mpsa_rhs = np.zeros((self.len_y + 1, self.len_z + 1, 36, 25), dtype=float)
        self.Dd = np.zeros((36, self.len_y + 1, self.len_z + 1), dtype=float)
        self.not_dir_x = np.ones((24, self.len_y + 1, self.len_z + 1), dtype=np.int8)
        self.not_dir_y = np.ones((24, self.len_y + 1, self.len_z + 1), dtype=np.int8)
        self.not_dir_z = np.ones((24, self.len_y + 1, self.len_z + 1), dtype=np.int8)

        # Computing first layer of E
        self.compute_transmissibility(0, 0)
        self.Cmat[0] = self.Cmat[1]

    def compute_transmissibility(self, i, i_cv_in):

        i_iv = i_cv_in + i

        # flattening Cmat per IVs
        self.c = self.Cmat[self.c_igrid, self.c_jgrid, self.c_kgrid] \
            .transpose(0, 3, 1, 2).reshape(168, self.len_y + 1, self.len_z + 1)

        # Dd arranged as:
        # Pe: 0,1,2     Ne: 3,4,5     Te: 6,7,8     TNe: 9,10,11
        # Pn: 12,13,14  En: 15,16,17  Tn: 18,19,20  TEn: 21,22,23
        # Pt: 24,25,26  Et: 27,28,29  Nt: 30,31,32  NEt: 33,34,35
        # not_dir_xyz arranged as:
        # P: 0,8,16    E: 1,9,17    N: 2,10,18   NE: 3,11,19
        # T: 4,12,20  TE: 5,13,21  TN: 6,14,22  TNE: 7,15,23
        self.not_dir_x.fill(1)
        self.not_dir_y.fill(1)
        self.not_dir_z.fill(1)
        self.Dd.fill(0)
        if self.direction == '':
            assign_prescribed_bc_cy(self.not_dir_x, self.not_dir_y, self.not_dir_z, self.Dd,
                                    self.dirichlet_bc.xfaces, self.dirichlet_bc.yfaces, self.dirichlet_bc.zfaces,
                                    self.len_x, self.len_y, self.len_z, i_iv)
            self._interpolate_prescribed_data(i_iv)
        elif self.side_bc == 's':
            if self.direction in ["x", "y", "z"]:
                if i_iv == 0:
                    self.not_dir_x[[0, 2, 4, 6]] = 0
                elif i_iv == self.len_x:
                    self.not_dir_x[[1, 3, 5, 7]] = 0
                    self.Dd[[0, 3, 6, 9]] = 1
            else:  # yz, xz, xy
                if i_iv == 0:
                    self.not_dir_x[[0 + 8, 2 + 8, 4 + 8, 6 + 8]] = 0
                if i_iv == self.len_x:
                    self.not_dir_x[[1 + 8, 3 + 8, 5 + 8, 7 + 8]] = 0
                    self.Dd[[1, 4, 7, 10]] = 1
                self.not_dir_y[[0, 1, 4, 5], 0] = 0
                self.not_dir_y[[2, 3, 6, 7], self.len_y] = 0
                self.Dd[[12, 15, 18, 21], self.len_y] = 1

            # Symmetric BCs on non-loaded side faces: u_n=0 (explicit constraint
            # below) and sigma_t=0 (implicit from ghost cell mirroring).
            # Normal loading: 4 side faces (j and k pairs) -> u_y=0 and u_z=0.
            # Shear loading: j faces carry Dirichlet, only 2 k faces -> u_z=0.
            if self.direction in ['x', 'y', 'z']:
                self.not_dir_y[[8, 9, 12, 13], 0] = 0              # u_y_int=0 at j=0
                self.not_dir_y[[10, 11, 14, 15], self.len_y] = 0   # u_y_int=0 at j=ny
            self.not_dir_z[[16, 17, 18, 19], :, 0] = 0             # u_z_int=0 at k=0
            self.not_dir_z[[20, 21, 22, 23], :, self.len_z] = 0    # u_z_int=0 at k=nz
        # direction mode under periodic side BCs: every interaction volume
        # stays in interior/wrap form and the load enters as the affine
        # seam jump assembled into the right-hand side (assemble_matrices)

        self.mpsa36x36.fill(0)

        # couplings-only stiffness copy for the cross-shear row correction
        c_cpl = np.zeros_like(self.c)
        c_cpl[self.cross_shear_entries] = self.c[self.cross_shear_entries]

        # mpsa36x36 = C
        self.mpsa36x36[:, :, self.Cind[0], self.Cind[1]] = \
            fill_Cmpsa(self.c, self.not_dir_x, self.not_dir_y, self.not_dir_z) + \
            fill_Cmpsa(c_cpl, self.not_dir_x, self.not_dir_y, self.not_dir_z) * self.cross_shear_C

        # [D | d1] right-hand sides: the D slots and the d1 column are fully
        # rewritten each layer; every other slot stays zero from allocation
        self.mpsa_rhs[:, :, self.Dind[0], self.Dind[1]] = \
            (fill_Dmpsa(self.c) + fill_Dmpsa(c_cpl) * self.cross_shear_D).transpose(1, 2, 0)
        self.mpsa_rhs[:, :, :, 24:] = create_d1_mpsa(self.c, self.Dd) + \
            create_d1_mpsa(c_cpl, self.Dd) * self.cross_shear_d

        # Eu = Cinv * D and Ed = Cinv * d1 via one factorization of C
        try:
            sol = np.linalg.solve(self.mpsa36x36, self.mpsa_rhs)
        except np.linalg.LinAlgError:
            raise Exception("Singular MPSA local system: MPSA needs positive definite stiffness tensors.")
        self.Eu[i] = sol[:, :, :, :24]
        self.Ed[i] = sol[:, :, :, 24:]
        del sol

        # mpsa36x36 = A
        self.mpsa36x36.fill(0)
        self.mpsa36x36[:, :, self.Aind[0], self.Aind[1]] = \
            fill_Ampsa(self.c, self.not_dir_x, self.not_dir_y, self.not_dir_z) + \
            fill_Ampsa(c_cpl, self.not_dir_x, self.not_dir_y, self.not_dir_z) * self.cross_shear_A

        # Eu = A * Eu = A * (Cinv * D)
        self.Eu[i] = self.mpsa36x36 @ self.Eu[i]

        # Ed = A * Ed = A * (Cinv * d1)
        self.Ed[i] = self.mpsa36x36 @ self.Ed[i]
        self.Ed[i] += create_d2_mpsa(self.c, self.Dd) + \
            create_d2_mpsa(c_cpl, self.Dd) * self.cross_shear_d

        # mpsa36x36 = B
        self.mpsa36x36[:, :, :, :24].fill(0)
        self.mpsa36x36[:, :, self.Bind[0], self.Bind[1]] = \
            fill_Bmpsa(self.c) + fill_Bmpsa(c_cpl) * self.cross_shear_B

        # Eu = Eu + B = A * (Cinv * D) + B
        self.Eu[i] += self.mpsa36x36[:, :, :, :24]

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

        def assign(slot, own_set, val):
            ok = own_set & np.isfinite(val)
            self.Dd[slot][ok] = val[ok]

        if i_iv == 0 or i_iv == self.len_x:
            xf = np.asarray(self.dirichlet_bc.xfaces[0 if i_iv == 0 else 1], dtype=float)
            for c in range(3):
                d = xf[:, :, c]
                own = np.isfinite(d)
                jm, jp = q_minus(d, 0), q_plus(d, 0)
                for f, val in ((0, q_minus(jm, 1)), (1, q_minus(jp, 1)),
                               (2, q_plus(jm, 1)), (3, q_plus(jp, 1))):
                    assign(3 * f + c, own, val)
        for side, jrow in ((0, 0), (1, self.len_y)):
            yf = np.asarray(self.dirichlet_bc.yfaces[side], dtype=float)
            for c in range(3):
                d = yf[:, :, c]
                own = np.isfinite(d[i_iv])
                im, ip = scalar_pair(d, i_iv)
                for q, val in ((0, q_minus(im, 0)), (1, q_minus(ip, 0)),
                               (2, q_plus(im, 0)), (3, q_plus(ip, 0))):
                    ok = own & np.isfinite(val)
                    self.Dd[12 + 3 * q + c, jrow][ok] = val[ok]
        for side, kcol in ((0, 0), (1, self.len_z)):
            zf = np.asarray(self.dirichlet_bc.zfaces[side], dtype=float)
            for c in range(3):
                d = zf[:, :, c]
                own = np.isfinite(d[i_iv])
                im, ip = scalar_pair(d, i_iv)
                for q, val in ((0, q_minus(im, 0)), (1, q_minus(ip, 0)),
                               (2, q_plus(im, 0)), (3, q_plus(ip, 0))):
                    ok = own & np.isfinite(val)
                    self.Dd[24 + 3 * q + c, :, kcol][ok] = val[ok]

    def _prescribed_ghost_data(self):
        """Prescribed-boundary displacement continued to the one-cell ghost
        shell by point reflection, per component.

        Returns (values, valid), both shaped (3, len_x+2, len_y+2, len_z+2)
        with cell index p stored at p+1. For a ghost cell the value is the
        prescribed displacement at the reflection feature between the ghost
        and its in-domain mirror image: the face point (mean of the four
        enclosing face vertices), the edge point (mean of two), or the corner
        vertex. valid is False wherever the needed data is not prescribed
        (those references keep the side_bc ghost semantics) and everywhere
        in the domain interior.
        """
        nx, ny, nz = self.len_x, self.len_y, self.len_z
        gd = np.zeros((3, nx + 2, ny + 2, nz + 2), dtype=float)
        gv = np.zeros((3, nx + 2, ny + 2, nz + 2), dtype=bool)
        xf = np.asarray(self.dirichlet_bc.xfaces, dtype=float)
        yf = np.asarray(self.dirichlet_bc.yfaces, dtype=float)
        zf = np.asarray(self.dirichlet_bc.zfaces, dtype=float)

        def put(sel, val):
            val = np.moveaxis(val, -1, 0)
            gd[(slice(None),) + sel] = np.where(np.isfinite(val), val, 0.0)
            gv[(slice(None),) + sel] = np.isfinite(val)

        def face_mean(a):
            return 0.25 * (a[:-1, :-1] + a[1:, :-1] + a[:-1, 1:] + a[1:, 1:])

        def line_mean(a):
            return 0.5 * (a[:-1] + a[1:])

        def first_finite(*cands):
            out = cands[0]
            for nxt in cands[1:]:
                out = np.where(np.isfinite(out), out, nxt)
            return out

        inner = slice(1, -1)
        put((0, inner, inner), face_mean(xf[0]))
        put((-1, inner, inner), face_mean(xf[1]))
        put((inner, 0, inner), face_mean(yf[0]))
        put((inner, -1, inner), face_mean(yf[1]))
        put((inner, inner, 0), face_mean(zf[0]))
        put((inner, inner, -1), face_mean(zf[1]))

        for si, gi in ((0, 0), (1, -1)):
            iv = 0 if si == 0 else nx
            for sj, gj in ((0, 0), (1, -1)):
                jv = 0 if sj == 0 else ny
                put((gi, gj, inner), first_finite(line_mean(xf[si, jv]),
                                                  line_mean(yf[sj, iv])))
            for sk, gk in ((0, 0), (1, -1)):
                kv = 0 if sk == 0 else nz
                put((gi, inner, gk), first_finite(line_mean(xf[si, :, kv]),
                                                  line_mean(zf[sk, iv])))
        for sj, gj in ((0, 0), (1, -1)):
            jv = 0 if sj == 0 else ny
            for sk, gk in ((0, 0), (1, -1)):
                kv = 0 if sk == 0 else nz
                put((inner, gj, gk), first_finite(line_mean(yf[sj, :, kv]),
                                                  line_mean(zf[sk, :, jv])))
                for si, gi in ((0, 0), (1, -1)):
                    iv = 0 if si == 0 else nx
                    put((gi, gj, gk), first_finite(xf[si, jv, kv], yf[sj, iv, kv],
                                                   zf[sk, iv, jv]))
        return gd, gv

    def assemble_matrices(self):
        print("Creating system:")
        print("Initializing large data structures ... ", flush=True, end='')
        # affine-periodic direction drive: the load is a seam jump routed
        # through the assembled operator, so b = -A g - (jump terms), the
        # rigid translations are gauge-pinned, and the solve unknown is the
        # periodic fluctuation
        affine_p = self.direction != '' and self.side_bc == 'p'
        I_A, J_A = np.zeros((2, 81 * 3 * self.len_xyz + 3), dtype=np.uint32)
        V_A = np.zeros(81 * 3 * self.len_xyz + 3, dtype=float)
        A_layer_n = 3 * 81 * self.len_y * self.len_z
        counter_A = 0
        I_b = np.zeros(3 * self.len_xyz, dtype=np.uint32)
        V_b = np.zeros(3 * self.len_xyz, dtype=float)
        b_layer_n = 3 * self.len_y * self.len_z
        counter_b = 0
        if affine_p:
            corr = np.zeros(3 * self.len_xyz, dtype=float)
            self.pin_rows = np.array([0, self.len_xyz, 2 * self.len_xyz], dtype=np.int64)
            pin_scale = 0.0
            # neighbor-slot masks within one 27-cell (k2, j2, i2) component
            # block of the 81-wide stencil: i-offset west/east and j-offset
            # south/north, applied to the x-component block (columns 0..26)
            # and, for the symmetric shear drive, the y-component block
            # (columns 27..53)
            slots_iw = np.arange(0, 27, 3)
            slots_ie = np.arange(2, 27, 3)
            slots_js = np.array([0, 1, 2, 9, 10, 11, 18, 19, 20])
            slots_jn = np.array([6, 7, 8, 15, 16, 17, 24, 25, 26])
            jj, kk = np.meshgrid(np.arange(self.len_y), np.arange(self.len_z), indexing='ij')
        # prescribed mode: stencil references to ghost cells across a
        # prescribed boundary use the data-consistent reflection
        # u_ghost = 2 d - u_mirror instead of the side_bc continuation
        # (unset components keep the wrap or clamp of that continuation)
        prescribed = self.direction == ''
        if prescribed:
            ghost_d, ghost_ok = self._presc_gd, self._presc_gv
            off27 = np.arange(27)
            off_i = off27 % 3 - 1
            off_j = (off27 // 3) % 3 - 1
            off_k = off27 // 9 - 1
            jg, kg = np.meshgrid(np.arange(self.len_y), np.arange(self.len_z), indexing='ij')
        self.initialize_mpsa()
        print("Done")

        for i_cv in range(self.len_x):
            sys.stdout.write("\rCreating indices ... {:.1f}% ".format(max(1, i_cv) / max(1, self.len_x - 1) * 100))

            self.compute_Cmat(1, i_cv + 2)
            self.compute_transmissibility(1, i_cv)

            # x,y,z divergence equations for P control volume
            # local_b
            V_b[counter_b:counter_b + b_layer_n] = \
                -div_Ed_mpsa(self.Ed[0, :-1, :-1, :, 0], self.Ed[1, :-1, :-1, :, 0],
                        self.Ed[0, 1:, :-1, :, 0], self.Ed[1, 1:, :-1, :, 0],
                        self.Ed[0, :-1, 1:, :, 0], self.Ed[1, :-1, 1:, :, 0],
                        self.Ed[0, 1:, 1:, :, 0], self.Ed[1, 1:, 1:, :, 0]).transpose((1, 2, 0)).ravel()

            # local_A
            layer_V = div_Eu_mpsa(self.Eu[0, :-1, :-1], self.Eu[1, :-1, :-1],
                       self.Eu[0, 1:, :-1], self.Eu[1, 1:, :-1],
                       self.Eu[0, :-1, 1:], self.Eu[1, :-1, 1:],
                       self.Eu[0, 1:, 1:], self.Eu[1, 1:, 1:]).transpose((2, 3, 0, 1))

            if affine_p:
                pin_scale = max(pin_scale, float(np.abs(layer_V).max()))
                if i_cv == 0:
                    # gauge rows: the first cell's three balance equations
                    layer_V[0, 0] = 0.0
                contrib = None
                if self.direction in ["x", "y", "z"]:
                    # unit displacement jump on the loaded component across
                    # the x seam (the unit drop of the plate solve)
                    if i_cv == 0:
                        contrib = layer_V[:, :, :, slots_iw].sum(3) * (-1.0)
                    elif i_cv == self.len_x - 1:
                        contrib = layer_V[:, :, :, slots_ie].sum(3)
                else:
                    # engineering shear gamma imposed symmetrically: jumps of
                    # gamma/2 * len_y on the x component across the y seam and
                    # gamma/2 * len_x on the y component across the x seam
                    # (the split keeps the two members of the shear pair
                    # equivalent, preserving index symmetries on symmetric
                    # media)
                    gamma_int = 1.0 / self.len_x + 1.0 / self.len_y
                    jump_y = 0.5 * gamma_int * self.len_y
                    contrib = np.zeros((self.len_y, self.len_z, 3))
                    contrib[0] = layer_V[0][:, :, slots_js].sum(2) * (-jump_y)
                    contrib[-1] = layer_V[-1][:, :, slots_jn].sum(2) * jump_y
                    jump_x = 0.5 * gamma_int * self.len_x
                    if i_cv == 0:
                        contrib += layer_V[:, :, :, 27 + slots_iw].sum(3) * (-jump_x)
                    elif i_cv == self.len_x - 1:
                        contrib += layer_V[:, :, :, 27 + slots_ie].sum(3) * jump_x
                if contrib is not None:
                    cells = i_cv + self.len_x * (jj + self.len_y * kk)
                    for c in range(3):
                        corr[c * self.len_xyz + cells] += contrib[:, :, c]

            col_rewrites = []
            if prescribed:
                vb_layer = V_b[counter_b:counter_b + b_layer_n].reshape(
                    self.len_y, self.len_z, 3)
                for slot in range(81):
                    s27 = slot % 27
                    i_ref = i_cv + off_i[s27]
                    if 0 <= i_ref < self.len_x and off_j[s27] == 0 and off_k[s27] == 0:
                        continue
                    comp = slot // 27
                    j_ref = jg + off_j[s27]
                    k_ref = kg + off_k[s27]
                    aff = ghost_ok[comp, i_ref + 1, j_ref + 1, k_ref + 1]
                    if not aff.any():
                        continue
                    rj, rk = np.nonzero(aff)
                    d = ghost_d[comp, i_ref + 1, j_ref[rj, rk] + 1, k_ref[rj, rk] + 1]
                    coeffs = layer_V[rj, rk, :, slot]
                    vb_layer[rj, rk] -= 2.0 * coeffs * d[:, np.newaxis]
                    layer_V[rj, rk, :, slot] = -coeffs
                    cols = comp * self.len_xyz + \
                        np.clip(i_ref, 0, self.len_x - 1) + self.len_x * \
                        (np.clip(j_ref[rj, rk], 0, self.len_y - 1) +
                         self.len_y * np.clip(k_ref[rj, rk], 0, self.len_z - 1))
                    base = (rj * self.len_z + rk) * 3
                    for r in range(3):
                        col_rewrites.append((counter_A + (base + r) * 81 + slot, cols))

            V_A[counter_A:counter_A + A_layer_n] = layer_V.ravel()

            create_Ab_indices_cy(I_A, J_A, I_b, counter_A, counter_b, i_cv,
                                 self.len_x, self.len_y, self.len_z, self.len_xyz, self.side_bc)

            for pos, cols in col_rewrites:
                J_A[pos] = cols

            counter_A += A_layer_n
            counter_b += b_layer_n

            # Passing layers
            self.Eu[0] = self.Eu[1]
            self.Ed[0] = self.Ed[1]
            self.Cmat[0] = self.Cmat[1]

        # delete mpsa variables
        del self.Cmat, self.Eu, self.Ed, self.mpsa36x36, self.mpsa_rhs, self.c, self.Dd, self.not_dir_x, self.not_dir_y, self.not_dir_z

        print("\nAssembling sparse matrices ... ", end='')
        if affine_p:
            # gauge pins in the three reserved trailing slots
            if pin_scale == 0.0:
                pin_scale = 1.0
            I_A[-3:] = self.pin_rows
            J_A[-3:] = self.pin_rows
            V_A[-3:] = pin_scale
        # Compact in place so the 81 * 3 * len_xyz buffers are freed before
        # COO/CSR makes its own copies.
        nonzero_V = V_A != 0
        V_A = V_A[nonzero_V]
        I_A = I_A[nonzero_V]
        J_A = J_A[nonzero_V]
        del nonzero_V
        self.Amat = coo_matrix((V_A, (I_A, J_A)),
                               shape=(3 * self.len_xyz, 3 * self.len_xyz)).tocsr()
        del I_A, J_A, V_A

        if affine_p:
            n = self.len_xyz
            g = np.zeros(3 * n, dtype=float)
            if self.direction in ["x", "y", "z"]:
                # cell-center ramp, the parameterization of the plate solve
                g[:n] = np.tile((np.arange(self.len_x) + 0.5) / self.len_x,
                                self.len_y * self.len_z)
            else:
                gamma_int = 1.0 / self.len_x + 1.0 / self.len_y
                g[:n] = np.tile(np.repeat((np.arange(self.len_y) + 0.5) * 0.5 * gamma_int,
                                          self.len_x), self.len_z)
                g[n:2 * n] = np.tile((np.arange(self.len_x) + 0.5) * 0.5 * gamma_int,
                                     self.len_y * self.len_z)
            b = -(self.Amat @ g) - corr
            b[self.pin_rows] = 0.0
            self.affine_g = g
            rows = np.nonzero(b)[0].astype(np.uint32)
            self.bvec = coo_matrix((b[rows], (rows, np.zeros_like(rows))),
                                   shape=(3 * n, 1)).tocsr()
            del I_b, V_b, corr
        else:
            nonzero_V = V_b != 0
            self.bvec = coo_matrix((V_b[nonzero_V], (I_b[nonzero_V], np.zeros_like(I_b[nonzero_V]))),
                                   shape=(3 * self.len_xyz, 1)).tocsr()
            del I_b, V_b

        if not np.isfinite(self.Amat.data).all() or not np.isfinite(self.bvec.data).all():
            raise Exception("MPSA assembly produced non-finite coefficients: the stiffness "
                            "contrast is too extreme for the transmissibility computation "
                            "(raise the smallest phase moduli).")

        scale = max(float(np.abs(np.asarray(v)).max()) for v in self.mat_elast.values())
        if self.direction == '':
            pres = np.concatenate([np.asarray(f, dtype=float).ravel() for f in
                                   (self.dirichlet_bc.xfaces, self.dirichlet_bc.yfaces,
                                    self.dirichlet_bc.zfaces)])
            pres = pres[np.isfinite(pres)]
            if pres.size > 0 and np.abs(pres).mean() > 0:
                scale *= float(np.abs(pres).mean())
        self.rhs_zero_threshold = 1e-12 * scale * np.sqrt(3 * self.len_xyz)

        # Jacobi preconditioner: clamp near-zero diagonals to avoid disabling
        # the entire preconditioner when a few entries are degenerate
        diag = self.Amat.diagonal()
        max_diag = np.max(np.abs(diag))
        if max_diag > 0:
            diag[np.abs(diag) < 1e-12 * max_diag] = 1.0
            self.M = diags(1. / diag, 0).tocsr()
        else:
            self.M = None
        del diag

        print("Done")

    def compute_stresses(self):

        self.u = self.x.reshape([self.len_x, self.len_y, self.len_z, 3], order='F')
        del self.x

        # Initialize required data structures
        self.s = np.zeros((self.len_x, self.len_y, self.len_z, 3))
        self.t = np.zeros((self.len_x, self.len_y, self.len_z, 3))

        self.initialize_mpsa()

        u_sw, u_se, u_nw, u_ne, u_tsw, u_tse, u_tnw, u_tne = np.zeros((8, self.len_y, self.len_z, 24))
        uf = np.zeros(81)

        # affine-periodic drive: the solved field is the periodic
        # fluctuation, so the wrap gathers are exact; the affine load is
        # added to the gathered buffers analytically (per corner cell
        # offset, with the east/north corners one cell further along their
        # axis), which evaluates the tables on the continued total field
        affine_p = self.direction != '' and self.side_bc == 'p'
        if affine_p:
            i2_w = np.array([-1., 0., -1., 0., -1., 0., -1., 0.])
            j2_s = np.array([-1., -1., 0., 0., -1., -1., 0., 0.])
            west_bufs, east_bufs = (u_sw, u_nw, u_tsw, u_tnw), (u_se, u_ne, u_tse, u_tne)
            south_bufs, north_bufs = (u_sw, u_se, u_tsw, u_tse), (u_nw, u_ne, u_tnw, u_tne)
            jcol = np.arange(self.len_y, dtype=float)[:, np.newaxis, np.newaxis]
        # prescribed mode: gathered ghost entries across a prescribed boundary
        # are replaced by the same reflection the assembly used
        prescribed = self.direction == ''
        if prescribed:
            ghost_d, ghost_ok = self._presc_gd, self._presc_gv
            m_i2 = np.array([-1, 0, -1, 0, -1, 0, -1, 0])
            m_j2 = np.array([-1, -1, 0, 0, -1, -1, 0, 0])
            m_k2 = np.array([-1, -1, -1, -1, 0, 0, 0, 0])
            buf_specs = ((u_sw, 0, 0, 0), (u_se, 1, 0, 0), (u_nw, 0, 1, 0), (u_ne, 1, 1, 0),
                         (u_tsw, 0, 0, 1), (u_tse, 1, 0, 1), (u_tnw, 0, 1, 1), (u_tne, 1, 1, 1))
            jg, kg = np.meshgrid(np.arange(self.len_y), np.arange(self.len_z), indexing='ij')

        # Compute stresses
        for i_cv in range(self.len_x):
            sys.stdout.write("\rComputing stresses ... {:.1f}% ".format(max(1, i_cv) / max(1, self.len_x - 1) * 100))

            self.compute_Cmat(1, i_cv + 2)
            self.compute_transmissibility(1, i_cv)

            create_u_ivs_cy(self.u, uf, i_cv, self.len_x, self.len_y, self.len_z, self.len_xyz, self.side_bc,
                            u_sw, u_se, u_nw, u_ne, u_tsw, u_tse, u_tnw, u_tne)

            if affine_p:
                if self.direction in ["x", "y", "z"]:
                    e_int = 1.0 / self.len_x
                    for buf in west_bufs:
                        buf[:, :, :8] += e_int * (i_cv + i2_w + 0.5)
                    for buf in east_bufs:
                        buf[:, :, :8] += e_int * (i_cv + i2_w + 1.5)
                else:
                    half_g = 0.5 * (1.0 / self.len_x + 1.0 / self.len_y)
                    for buf in south_bufs:
                        buf[:, :, :8] += half_g * (jcol + j2_s + 0.5)
                    for buf in north_bufs:
                        buf[:, :, :8] += half_g * (jcol + j2_s + 1.5)
                    for buf in west_bufs:
                        buf[:, :, 8:16] += half_g * (i_cv + i2_w + 0.5)
                    for buf in east_bufs:
                        buf[:, :, 8:16] += half_g * (i_cv + i2_w + 1.5)

            if prescribed:
                for buf, di, dj, dk in buf_specs:
                    for m in range(8):
                        i_ref = i_cv + di + m_i2[m]
                        joff = dj + m_j2[m]
                        koff = dk + m_k2[m]
                        if 0 <= i_ref < self.len_x and joff == 0 and koff == 0:
                            continue
                        j_ref = jg + joff
                        k_ref = kg + koff
                        for c in range(3):
                            aff = ghost_ok[c, i_ref + 1, j_ref + 1, k_ref + 1]
                            if not aff.any():
                                continue
                            rj, rk = np.nonzero(aff)
                            d = ghost_d[c, i_ref + 1, j_ref[rj, rk] + 1, k_ref[rj, rk] + 1]
                            buf[rj, rk, c * 8 + m] = 2.0 * d - self.u[
                                np.clip(i_ref, 0, self.len_x - 1),
                                np.clip(j_ref[rj, rk], 0, self.len_y - 1),
                                np.clip(k_ref[rj, rk], 0, self.len_z - 1), c]

            # Computing: stresses = Eu @ u + Ed
            s_sw  = np.einsum('ijko,jko->ijk', self.Eu[0, :-1, :-1, self.inds_sw],  u_sw)  + self.Ed[0, :-1, :-1, self.inds_sw, 0]
            s_se  = np.einsum('ijko,jko->ijk', self.Eu[1, :-1, :-1, self.inds_se],  u_se)  + self.Ed[1, :-1, :-1, self.inds_se, 0]
            s_nw  = np.einsum('ijko,jko->ijk', self.Eu[0, 1:, :-1,  self.inds_nw],  u_nw)  + self.Ed[0, 1:, :-1,  self.inds_nw, 0]
            s_ne  = np.einsum('ijko,jko->ijk', self.Eu[1, 1:, :-1,  self.inds_ne],  u_ne)  + self.Ed[1, 1:, :-1,  self.inds_ne, 0]
            s_tsw = np.einsum('ijko,jko->ijk', self.Eu[0, :-1, 1:,  self.inds_tsw], u_tsw) + self.Ed[0, :-1, 1:,  self.inds_tsw, 0]
            s_tse = np.einsum('ijko,jko->ijk', self.Eu[1, :-1, 1:,  self.inds_tse], u_tse) + self.Ed[1, :-1, 1:,  self.inds_tse, 0]
            s_tnw = np.einsum('ijko,jko->ijk', self.Eu[0, 1:, 1:,   self.inds_tnw], u_tnw) + self.Ed[0, 1:, 1:,   self.inds_tnw, 0]
            s_tne = np.einsum('ijko,jko->ijk', self.Eu[1, 1:, 1:,   self.inds_tne], u_tne) + self.Ed[1, 1:, 1:,   self.inds_tne, 0]

            # Summing stresses CV-wise
            self.s[i_cv, :, :, 0] = (s_se[0] + s_ne[0] + s_tse[0] + s_tne[0] +
                                     s_sw[0] + s_nw[0] + s_tsw[0] + s_tnw[0])  # sigma_x
            self.s[i_cv, :, :, 1] = (s_nw[1] + s_ne[1] + s_tnw[1] + s_tne[1] +
                                     s_sw[1] + s_se[1] + s_tsw[1] + s_tse[1])  # sigma_y
            self.s[i_cv, :, :, 2] = (s_tsw[2] + s_tse[2] + s_tnw[2] + s_tne[2] +
                                     s_sw[2] + s_se[2] + s_nw[2] + s_ne[2])  # sigma_z

            self.t[i_cv, :, :, 0] = (s_tsw[3] + s_tse[3] + s_tnw[3] + s_tne[3] +
                                     s_sw[3] + s_se[3] + s_nw[3] + s_ne[3] +
                                     s_nw[4] + s_ne[4] + s_tnw[4] + s_tne[4] +
                                     s_sw[4] + s_se[4] + s_tsw[4] + s_tse[4])  # tau_yz
            self.t[i_cv, :, :, 1] = (s_tsw[5] + s_tse[5] + s_tnw[5] + s_tne[5] +
                                     s_sw[5] + s_se[5] + s_nw[5] + s_ne[5] +
                                     s_se[6] + s_ne[6] + s_tse[6] + s_tne[6] +
                                     s_sw[6] + s_nw[6] + s_tsw[6] + s_tnw[6])  # tau_xz
            self.t[i_cv, :, :, 2] = (s_nw[7] + s_ne[7] + s_tnw[7] + s_tne[7] +
                                     s_sw[7] + s_se[7] + s_tsw[7] + s_tse[7] +
                                     s_se[8] + s_ne[8] + s_tse[8] + s_tne[8] +
                                     s_sw[8] + s_nw[8] + s_tsw[8] + s_tnw[8])  # tau_xy

            # Passing layers
            self.Eu[0] = self.Eu[1]
            self.Ed[0] = self.Ed[1]
            self.Cmat[0] = self.Cmat[1]

        # delete mpsa variables
        del self.Cmat, self.Eu, self.Ed, self.mpsa36x36, self.mpsa_rhs, self.c, self.Dd, self.not_dir_x, self.not_dir_y, self.not_dir_z

        self.s /= 8 * self.ws.voxel_length
        self.t /= 16 * self.ws.voxel_length

        if affine_p:
            # returned displacement is the total field: fluctuation plus
            # the affine load
            self.u = self.u + self.affine_g.reshape([self.len_x, self.len_y, self.len_z, 3], order='F')
            del self.affine_g

    def compute_effective_coefficient(self):

        # Accumulating and volume averaging stresses; the scale factor
        # multiplies the finished coefficient last
        stresses = [np.sum(self.s[:, :, :, i]) / self.len_xyz for i in range(3)]
        stresses.extend([np.sum(self.t[:, :, :, i]) / self.len_xyz for i in range(3)])

        if self.direction in ["x", "y", "z"]:
            self.Ceff = [stresses[i] * self.len_x * self.ws.voxel_length * self.cscale for i in range(6)]
        else:
            # shear loading imposes the engineering shear gamma = 1/lx + 1/ly in
            # the solve frame: unit displacements on two face pairs ('s') or the
            # matching jumps across the periodic seams ('p')
            gamma = (1.0 / (self.len_x * self.ws.voxel_length) +
                     1.0 / (self.len_y * self.ws.voxel_length))
            self.Ceff = [stresses[i] / gamma * self.cscale for i in range(6)]
            # loaded shear diagonal reported in PuMA's 2G convention (see ElasticityMap);
            # couplings stay in engineering units
            self.Ceff[5] *= 2

        # Rotating output back
        if self.direction == 'y':
            self.u = self.u.transpose(2, 0, 1, 3)[:, :, :, [2, 0, 1]]
            self.s = self.s.transpose(2, 0, 1, 3)[:, :, :, [2, 0, 1]]
            self.t = self.t.transpose(2, 0, 1, 3)[:, :, :, [2, 0, 1]]
            self.Ceff = [self.Ceff[2], self.Ceff[0], self.Ceff[1],
                         self.Ceff[5], self.Ceff[3], self.Ceff[4]]
        elif self.direction == 'z':
            self.u = self.u.transpose(1, 2, 0, 3)[:, :, :, [1, 2, 0]]
            self.s = self.s.transpose(1, 2, 0, 3)[:, :, :, [1, 2, 0]]
            self.t = self.t.transpose(1, 2, 0, 3)[:, :, :, [1, 2, 0]]
            self.Ceff = [self.Ceff[1], self.Ceff[2], self.Ceff[0],
                         self.Ceff[4], self.Ceff[5], self.Ceff[3]]

        elif self.direction == 'yz':
            self.u = self.u.transpose(2, 1, 0, 3)[:, :, :, [2, 1, 0]]
            self.s = self.s.transpose(2, 1, 0, 3)[:, :, :, [2, 1, 0]]
            self.t = self.t.transpose(2, 1, 0, 3)[:, :, :, [2, 1, 0]]
            self.Ceff = [self.Ceff[2], self.Ceff[1], self.Ceff[0],
                         self.Ceff[5], self.Ceff[4], self.Ceff[3]]
        elif self.direction == 'xz':
            self.u = self.u.transpose(0, 2, 1, 3)[:, :, :, [0, 2, 1]]
            self.s = self.s.transpose(0, 2, 1, 3)[:, :, :, [0, 2, 1]]
            self.t = self.t.transpose(0, 2, 1, 3)[:, :, :, [0, 2, 1]]
            self.Ceff = [self.Ceff[0], self.Ceff[2], self.Ceff[1],
                         self.Ceff[3], self.Ceff[5], self.Ceff[4]]
        self.Ceff = [float(c) for c in self.Ceff]

    def log_input(self):
        self.ws.log.log_section("Computing Elasticity")
        self.ws.log.log_line("Simulation direction: " + str(self.direction))
        self.ws.log.log_line("Domain Size: " + str(self.ws.get_shape()))
        self.ws.log.log_line("Elasticity Map: ")
        for i in range(self.elast_map.get_size()):
            low, high, cond = self.elast_map.get_material(i)
            self.ws.log.log_line("  - Material " + str(i) + "[" + str(low) + "," + str(high) + "," + str(cond) + "]")
        self.ws.log.log_line("Solver Type: " + str(self.solver_type))
        self.ws.log.log_line("Solver Tolerance: " + str(self.tolerance))
        self.ws.log.log_line("Max Iterations: " + str(self.maxiter))
        self.ws.log.write_log()

    def log_output(self):
        self.ws.log.log_section("Finished Elasticity Calculation")
        if self.Ceff is not None:
            self.ws.log.log_line("Elasticity: " + "[" + str(self.Ceff) + "]")
        self.ws.log.log_line("Solver Time: " + str(self.solve_time))
        self.ws.log.write_log()

    def error_check(self):
        if self.len_x < 3 or self.len_y < 3 or self.len_z < 3:
            raise Exception("Workspace must be at least 3x3x3 for the MPSA solver.")
        if 3 * self.len_xyz > 2 ** 32 - 1:
            raise Exception("Domain too large for the MPSA solver: {0} cells (3 unknowns each) "
                            "exceeds the 2^32 - 1 sparse index range.".format(self.len_xyz))

        # elast_map checks: validate coverage, then populate mat_elast and
        # validate orientation only for ranges actually present in the workspace
        entries = [self.elast_map.get_material(i) for i in range(self.elast_map.get_size())]
        map_ranges = [(low, high) for low, high, _ in entries]
        range_has_voxels = validate_material_coverage(self.ws.matrix, map_ranges, "ElasticityMap")

        levels = {}  # largest engineering stiffness entry, one measure for both material formats
        for low, high, C in entries:
            if not range_has_voxels[(int(low), int(high))]:
                continue
            self.mat_elast[low] = np.array(C)
            levels[(low, high)] = float(np.abs(material_to_c6_engineering(C, input_two_g_convention=True)).max())
            if len(C) == 5:
                self.need_to_orient = True
                validate_and_normalize_orientation(
                    self.ws, low, high,
                    "The Workspace needs an orientation in order to align the elasticity.")

        # a far softer phase turns the direct solve silently wrong and stalls the iterative solvers; the limit
        # itself passes despite round-off
        stiffest = max(levels.values())
        soft = [r for r, v in levels.items() if v == 0 or v < (1 - 4 * np.finfo(float).eps) * 1e-12 * stiffest]
        if soft:
            raise Exception("MPSA does not support a phase below 1e-12 of the stiffest one (largest engineering "
                            "stiffness entries), zero included: material {}. Use a stiffer value (e.g. 1e-6 of the "
                            "stiffest phase), or method='fe' with solver_type='cg' for periodic effective "
                            "elasticity.".format(", ".join(str(r) for r in soft)))

        # direction and prescribed_bc checks
        if self.direction != '':
            if self.direction.lower() in ['x', 'y', 'z', 'yz', 'xz', 'xy']:
                self.direction = self.direction.lower()
            else:
                raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z', 'yz', 'xz', 'xy'.")
        else:
            if not isinstance(self.dirichlet_bc, ElasticityBC):
                raise Exception("prescribed_bc has to be a puma.experimental.ElasticityBC.")
            x, y, z = self.len_x + 1, self.len_y + 1, self.len_z + 1  # face-vertex grids
            check_bc_shapes(self.dirichlet_bc, {'xfaces': (2, y, z, 3), 'yfaces': (2, x, z, 3), 'zfaces': (2, x, y, 3)})
            faces = (self.dirichlet_bc.xfaces, self.dirichlet_bc.yfaces, self.dirichlet_bc.zfaces)
            if any(np.isinf(f).any() for f in faces):
                raise Exception("prescribed_bc values must be finite displacements (np.nan marks unset components).")
            if not any(np.isfinite(f).any() for f in faces):
                raise Exception("prescribed_bc has no set values: assign at least one face vertex displacement component.")

        self.side_bc = normalize_side_bc(self.side_bc)
