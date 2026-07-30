"""
The following FE numerical method and implementation are based on the following research paper:

Lopes, P.C., Vianna, R.S., Sapucaia, V.W., Semeraro, F., Leiderman, R. and Pereira, A.M., 2023.
Simulation toolkit for digital material characterization of large image-based microstructures.
Computational Materials Science, 219, p.112021.
(https://www.sciencedirect.com/science/article/pii/S0927025623000150)
"""
from pumapy.utilities.timer import Timer
from pumapy.physics_models.utils.linear_solvers import PropertySolver
from pumapy.physics_models.utils.local_tensors import (material_to_c6_engineering, rotate_c6_engineering_batch,
                                                       ti_params_to_c6_engineering)
from pumapy.utilities.generic_checks import (estimate_max_memory, validate_and_normalize_orientation,
                                              validate_material_coverage)
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import LinearOperator
import numpy as np


class ElasticityFE(PropertySolver):

    def __init__(self, workspace, elast_map, direction, tolerance, maxiter, solver_type, display_iter, matrix_free):

        allowed_solvers = ['cg', 'direct', 'minres', 'bicgstab', 'gmres']
        super().__init__(workspace, solver_type, allowed_solvers, tolerance, maxiter, display_iter)

        self.elast_map = elast_map
        self.matrix_free = matrix_free
        self.direction = direction
        self.voxlength = self.ws.voxel_length
        self.len_x, self.len_y, self.len_z = self.ws.matrix.shape
        self.mat_elast = dict()
        self.need_to_orient = False  # changes if (E_axial, E_radial, nu_poissrat_12, nu_poissrat_23, G12) detected

        if self.direction == 'x':
            self.axis = 0
        elif self.direction == 'y':
            self.axis = 1
        elif self.direction == 'z':
            self.axis = 2
        elif self.direction == 'xy':
            self.axis = 5
        elif self.direction == 'xz':
            self.axis = 4
        else:
            self.axis = 3

        self.Ceff = None
        self.u = None
        self.s = None
        self.t = None
        self.Adiag = None

    def compute(self):
        t = Timer()
        estimate_max_memory("elasticity_fe", self.ws.matrix.shape, self.solver_type, self.need_to_orient, mf=self.matrix_free)
        self.initialize()
        self.compute_rhs()
        self.assemble_Amatrix()
        if self.solver_type != 'direct':
            d = self.Amat.diagonal() if hasattr(self.Amat, 'diagonal') else self.Adiag
            dmax = np.max(np.abs(d))
            if dmax > 0:
                d[np.abs(d) < 1e-12 * dmax] = dmax
                self.M = diags(1. / d, 0).tocsr()
        print("Time to assemble matrices: ", t.elapsed()); t.reset()
        super().solve()
        print("Time to solve: ", t.elapsed())
        self.compute_effective_coefficient()
        self.solve_time = t.elapsed()

    def initialize(self):
        print("Initializing indexing matrices ... ", flush=True, end='')
        self.nElems = self.len_x * self.len_y * self.len_z
        self.nDOFs = self.nElems * 3
        self.pElemDOFNum = np.zeros((24, self.nElems), dtype=np.uint32)
        self.nElemS = self.len_x * self.len_y
        nNodeS = (self.len_x + 1) * (self.len_y + 1)
        DOFMap = np.zeros((self.len_x + 1) * (self.len_y + 1) * (self.len_z + 1), dtype=int)

        # Segmenting domain according to elast_map
        for i in range(self.elast_map.get_size()):
            low, high, _ = self.elast_map.get_material(i)
            self.ws[np.logical_and(self.ws.matrix >= low, self.ws.matrix <= high)] = low

        # remap segmented domain and property map to start from 0
        if not self.need_to_orient:
            keys, props = self.mat_elast.keys(), self.mat_elast.values()
            del self.mat_elast; self.mat_elast = dict()
            counter = 0
            for key, prop in sorted(zip(keys, props)):
                self.mat_elast[counter] = prop
                self.ws.matrix[self.ws.matrix == key] = counter
                counter += 1

        self.elemMatMap = np.zeros(self.nElems, dtype=int)
        for k in range(self.len_z):
            for i in range(self.len_y):
                for j in range(self.len_x):
                    self.elemMatMap[i + j * self.len_y + k * self.len_x * self.len_y] = self.ws[j, i, k]

        if self.need_to_orient:
            self.elemMatMap_orient = np.zeros((self.nElems, 3), dtype=float)
            for k in range(self.len_z):
                for i in range(self.len_y):
                    for j in range(self.len_x):
                        self.elemMatMap_orient[i + j * self.len_y + k * self.len_x * self.len_y] = self.ws.orientation[j, i, k]

        # compute self.m_K and self.m_B
        self.create_element_matrices(onlyB=False)

        for n in range(nNodeS * (self.len_z + 1)):
            i = n % nNodeS
            DOFMap[n] = (i - (i // (self.len_y + 1)) - self.len_y * ((i % (self.len_y + 1)) // self.len_y)) \
                        % self.nElemS + ((n // nNodeS) % self.len_z) * self.nElemS + 1

        # DOF slots follow the B-matrix shape-function corner order
        # [(0,0,0),(1,0,0),(1,1,0),(0,1,0)] plus their z+1 counterparts,
        # which is nodes [N4, N3, N2, N1] then [N8, N7, N6, N5]
        for e in range(self.nElems):
            N1 = 2 + e % self.nElemS + (e % self.nElemS) // self.len_y + e // self.nElemS * nNodeS - 1
            N3 = N1 + self.len_y
            N2 = N3 + 1
            N4 = N1 - 1
            N5 = N1 + nNodeS
            N6 = N2 + nNodeS
            N7 = N3 + nNodeS
            N8 = N4 + nNodeS
            self.pElemDOFNum[0, e] = DOFMap[N4] * 3 - 3
            self.pElemDOFNum[1, e] = DOFMap[N4] * 3 - 2
            self.pElemDOFNum[2, e] = DOFMap[N4] * 3 - 1
            self.pElemDOFNum[3, e] = DOFMap[N3] * 3 - 3
            self.pElemDOFNum[4, e] = DOFMap[N3] * 3 - 2
            self.pElemDOFNum[5, e] = DOFMap[N3] * 3 - 1
            self.pElemDOFNum[6, e] = DOFMap[N2] * 3 - 3
            self.pElemDOFNum[7, e] = DOFMap[N2] * 3 - 2
            self.pElemDOFNum[8, e] = DOFMap[N2] * 3 - 1
            self.pElemDOFNum[9, e] = DOFMap[N1] * 3 - 3
            self.pElemDOFNum[10, e] = DOFMap[N1] * 3 - 2
            self.pElemDOFNum[11, e] = DOFMap[N1] * 3 - 1
            self.pElemDOFNum[12, e] = DOFMap[N8] * 3 - 3
            self.pElemDOFNum[13, e] = DOFMap[N8] * 3 - 2
            self.pElemDOFNum[14, e] = DOFMap[N8] * 3 - 1
            self.pElemDOFNum[15, e] = DOFMap[N7] * 3 - 3
            self.pElemDOFNum[16, e] = DOFMap[N7] * 3 - 2
            self.pElemDOFNum[17, e] = DOFMap[N7] * 3 - 1
            self.pElemDOFNum[18, e] = DOFMap[N6] * 3 - 3
            self.pElemDOFNum[19, e] = DOFMap[N6] * 3 - 2
            self.pElemDOFNum[20, e] = DOFMap[N6] * 3 - 1
            self.pElemDOFNum[21, e] = DOFMap[N5] * 3 - 3
            self.pElemDOFNum[22, e] = DOFMap[N5] * 3 - 2
            self.pElemDOFNum[23, e] = DOFMap[N5] * 3 - 1
        print("Done")

    def compute_rhs(self):
        print("Creating b vector ... ", flush=True, end='')
        if not self.need_to_orient:
            b_elems = self.m_B[self.axis][:, self.elemMatMap]
        else:
            b_elems = self.m_B[self.axis]
        self.bvec = np.bincount(self.pElemDOFNum.ravel(), weights=b_elems.ravel(),
                                minlength=self.nDOFs)
        del self.m_B
        self.rhs_zero_threshold = 1e-12 * max(
            float(np.abs(np.asarray(v)).max()) for v in self.mat_elast.values()) * np.sqrt(self.bvec.size)
        print("Done")

    def assemble_Amatrix(self):
        print("Creating A matrix ... ", flush=True, end='')

        if self.matrix_free and self.solver_type != 'direct' and not self.need_to_orient:
            # elements sorted by material: the operator applies one contiguous
            # GEMM per material and scatters with bincount, returning a fresh
            # vector each call; only for phases without per-voxel orientation
            nMat = self.m_K.shape[2]
            order = np.argsort(self.elemMatMap, kind='stable')
            starts = np.concatenate(([0], np.cumsum(np.bincount(self.elemMatMap, minlength=nMat))))
            p_sorted = np.ascontiguousarray(self.pElemDOFNum[:, order])
            p_flat = p_sorted.ravel()
            operator_dtype = self.m_K.dtype

            def matvec(x):
                xe = x[p_sorted]
                ye = np.empty(xe.shape, dtype=operator_dtype)
                for m in range(nMat):
                    sl = slice(starts[m], starts[m + 1])
                    ye[:, sl] = self.m_K[:, :, m] @ xe[:, sl]
                return np.bincount(p_flat, weights=ye.ravel(), minlength=self.nDOFs)
            self.Amat = LinearOperator(shape=(self.nDOFs, self.nDOFs), matvec=matvec, dtype=operator_dtype)

            # operator diagonal for the Jacobi preconditioner (a LinearOperator
            # has no .diagonal())
            rng = np.arange(24)
            self.Adiag = np.bincount(self.pElemDOFNum.ravel(),
                                     weights=self.m_K[rng, rng][:, self.elemMatMap].ravel(),
                                     minlength=self.nDOFs)

        else:  # actually assemble sparse matrix
            range24 = np.arange(24)
            m_K_inds = (np.tile(range24, 24), np.repeat(range24, 24))
            I, J = np.zeros((2, self.nElems * 576), dtype=np.uint32)
            V = np.zeros(self.nElems * 576, dtype=float)
            counter = 0
            if self.need_to_orient:
                for e in range(self.nElems):
                    I[counter:counter + 576] = np.repeat(self.pElemDOFNum[range24, e], 24)
                    J[counter:counter + 576] = np.tile(self.pElemDOFNum[range24, e], 24)
                    V[counter:counter + 576] = self.m_K[m_K_inds[0], m_K_inds[1], e]
                    counter += 576
            else:
                for e in range(self.nElems):
                    I[counter:counter + 576] = np.repeat(self.pElemDOFNum[range24, e], 24)
                    J[counter:counter + 576] = np.tile(self.pElemDOFNum[range24, e], 24)
                    V[counter:counter + 576] = self.m_K[m_K_inds[0], m_K_inds[1], self.elemMatMap[e]]
                    counter += 576
            del self.m_K
            self.Amat = coo_matrix((V, (I, J))).tocsc()

        print("Done")

    def compute_effective_coefficient(self):
        print("Computing stresses ... ", flush=True, end='')

        if self.matrix_free and self.solver_type != 'direct' and not self.need_to_orient:
            del self.m_K

        # compute self.m_B
        self.create_element_matrices(onlyB=True)

        self.u = np.zeros((self.len_x, self.len_y, self.len_z, 3), dtype=float)
        for k in range(self.len_z):
            for i in range(self.len_y):
                for j in range(self.len_x):
                    e = i + j * self.len_y + k * self.len_x * self.len_y
                    self.u[j, i, k, 0] = self.x[self.pElemDOFNum[0, e]]
                    self.u[j, i, k, 1] = self.x[self.pElemDOFNum[1, e]]
                    self.u[j, i, k, 2] = self.x[self.pElemDOFNum[2, e]]

        t = np.zeros(24, dtype=float)
        if self.axis == 0:
            t[[3, 6, 15, 18]] = 1
        elif self.axis == 1:
            t[[7, 10, 19, 22]] = 1
        elif self.axis == 2:
            t[[14, 17, 20, 23]] = 1
        elif self.axis == 3:
            t[[8, 11, 20, 23]] = 1
        elif self.axis == 4:
            t[[12, 15, 18, 21]] = 1
        elif self.axis == 5:
            t[[6, 9, 18, 21]] = 1

        s_f = np.zeros((self.nElems, 3), dtype=float)
        t_f = np.zeros((self.nElems, 3), dtype=float)
        if not self.need_to_orient:
            for e in range(self.nElems):
                s_f[e, 0] += (self.m_B[0, :, self.elemMatMap[e]] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                s_f[e, 1] += (self.m_B[1, :, self.elemMatMap[e]] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                s_f[e, 2] += (self.m_B[2, :, self.elemMatMap[e]] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                t_f[e, 0] += (self.m_B[3, :, self.elemMatMap[e]] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                t_f[e, 1] += (self.m_B[4, :, self.elemMatMap[e]] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                t_f[e, 2] += (self.m_B[5, :, self.elemMatMap[e]] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
        else:
            for e in range(self.nElems):
                s_f[e, 0] += (self.m_B[0, :, e] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                s_f[e, 1] += (self.m_B[1, :, e] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                s_f[e, 2] += (self.m_B[2, :, e] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                t_f[e, 0] += (self.m_B[3, :, e] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                t_f[e, 1] += (self.m_B[4, :, e] * (t - self.x[self.pElemDOFNum[:, e]])).sum()
                t_f[e, 2] += (self.m_B[5, :, e] * (t - self.x[self.pElemDOFNum[:, e]])).sum()

        self.s = np.zeros((self.len_x, self.len_y, self.len_z, 3), dtype=float)
        self.t = np.zeros((self.len_x, self.len_y, self.len_z, 3), dtype=float)
        for k in range(self.len_z):
            for i in range(self.len_y):
                for j in range(self.len_x):
                    self.s[j, i, k, 0] = s_f[i + j * self.len_y + k * self.len_x * self.len_y, 0]
                    self.s[j, i, k, 1] = s_f[i + j * self.len_y + k * self.len_x * self.len_y, 1]
                    self.s[j, i, k, 2] = s_f[i + j * self.len_y + k * self.len_x * self.len_y, 2]
                    self.t[j, i, k, 0] = t_f[i + j * self.len_y + k * self.len_x * self.len_y, 0]
                    self.t[j, i, k, 1] = t_f[i + j * self.len_y + k * self.len_x * self.len_y, 1]
                    self.t[j, i, k, 2] = t_f[i + j * self.len_y + k * self.len_x * self.len_y, 2]

        self.Ceff = [self.s[:, :, :, 0].sum() / self.nElems,
                     self.s[:, :, :, 1].sum() / self.nElems,
                     self.s[:, :, :, 2].sum() / self.nElems,
                     self.t[:, :, :, 0].sum() / self.nElems,
                     self.t[:, :, :, 1].sum() / self.nElems,
                     self.t[:, :, :, 2].sum() / self.nElems]
        # loaded shear diagonal reported in PuMA's legacy 2G convention;
        # fields and internals stay in engineering units
        if self.axis >= 3:
            self.Ceff[self.axis] *= 2

        # total nodal fields for a unit drop across the domain (finite volume
        # convention): normal modes ramp the loaded component, shear modes
        # split the engineering shear between the two coupled components;
        # fluctuations gauged to zero mean. Ceff stays as computed above.
        dims = (self.len_x, self.len_y, self.len_z)
        ramps = []
        for a in range(3):
            shape = [1, 1, 1]
            shape[a] = dims[a]
            ramps.append(np.arange(dims[a], dtype=float).reshape(shape))
        self.u -= self.u.mean(axis=(0, 1, 2))
        self.u *= -1.0
        if self.axis < 3:
            scale = 1.0 / dims[self.axis]
            self.u[:, :, :, self.axis] += ramps[self.axis]
        else:
            ca, cb = ((1, 2), (0, 2), (0, 1))[self.axis - 3]
            scale = 1.0 / dims[ca] + 1.0 / dims[cb]
            self.u[:, :, :, ca] += 0.5 * ramps[cb]
            self.u[:, :, :, cb] += 0.5 * ramps[ca]
        self.u *= scale
        self.s *= scale / self.voxlength
        self.t *= scale / self.voxlength
        print("Done")

    def create_element_matrices(self, onlyB):

        if self.need_to_orient:
            if not onlyB:
                self.m_K = np.zeros((24, 24, self.nElems), dtype=float)
            self.m_B = np.zeros((6, 24, self.nElems), dtype=float)
        else:
            nMat = len(self.mat_elast)
            if not onlyB:
                self.m_K = np.zeros((24, 24, nMat), dtype=float)
            self.m_B = np.zeros((6, 24, nMat), dtype=float)

        k = np.zeros((24, 24), dtype=float)
        BC = np.zeros((6, 24), dtype=float)
        B = np.zeros((6, 24), dtype=float)
        C = np.zeros((6, 6), dtype=float)

        if self.need_to_orient:
            C_orient = self.orient_C_field()
            KBiso_prev = dict()
            for e in range(self.nElems):
                cs = self.mat_elast[self.elemMatMap[e]]

                if len(cs) == 21:
                    if self.elemMatMap[e] in KBiso_prev.keys():
                        if onlyB:
                            self.m_B[:, :, e] = KBiso_prev[self.elemMatMap[e]]
                        else:
                            self.m_K[:, :, e], self.m_B[:, :, e] = KBiso_prev[self.elemMatMap[e]]
                        continue
                    C[:] = self.create_C(cs)
                else:
                    C[:] = C_orient[e]

                self.compute_element_stiffness(C, k, BC, B, e, onlyB)

                if len(cs) == 21:  # store previously computed k,BC for isotropic phases
                    if onlyB:
                        KBiso_prev[self.elemMatMap[e]] = self.m_B[:, :, e]
                    else:
                        KBiso_prev[self.elemMatMap[e]] = self.m_K[:, :, e], self.m_B[:, :, e]
        else:
            for i_mat, mat_props in enumerate(self.mat_elast.values()):
                C[:] = self.create_C(mat_props)
                self.compute_element_stiffness(C, k, BC, B, i_mat, onlyB)

    def create_C(self, cs):
        return material_to_c6_engineering(cs, input_two_g_convention=True)

    def orient_C_field(self):
        """ Engineering stiffness per element for the oriented path, rotating
            each 5-entry material onto its element orientations in bounded
            chunks; 21-entry materials are handled by create_C and left zero
            here. """
        C_field = np.zeros((self.nElems, 6, 6), dtype=float)
        for mat_id, cs in self.mat_elast.items():
            if len(cs) != 5:
                continue
            c6_local = ti_params_to_c6_engineering(*cs)
            idx = np.flatnonzero(self.elemMatMap == mat_id)
            for i0 in range(0, idx.size, 65536):
                sel = idx[i0:i0 + 65536]
                C_field[sel] = rotate_c6_engineering_batch(c6_local, self.elemMatMap_orient[sel])
        return C_field

    def compute_element_stiffness(self, C, k, BC, B, ind, onlyB):
        if not onlyB:
            k.fill(0)
        BC.fill(0)

        gauss_points = [0.21132486540518708, 0.78867513459481290]
        for zp in gauss_points:
            for yp in gauss_points:
                for xp in gauss_points:
                    B[:] = np.array([[(-1+yp)*(1-zp), 0, 0, (1-yp)*(1-zp), 0, 0, yp*(1-zp), 0, 0, -yp*(1-zp), 0, 0, (-1+yp)*zp, 0, 0, (1-yp)*zp, 0, 0, yp*zp, 0, 0, -yp*zp, 0, 0],
                                     [0, (-1+xp)*(1-zp), 0, 0, -xp*(1-zp), 0, 0, xp*(1-zp), 0, 0, (1-xp)*(1-zp), 0, 0, (-1+xp)*zp, 0, 0, -xp*zp, 0, 0, xp*zp, 0, 0, (1-xp)*zp, 0],
                                     [0, 0, (-1+xp)*(1-yp), 0, 0, -xp*(1-yp), 0, 0, -xp*yp, 0, 0, (-1+xp)*yp, 0, 0, (1-xp)*(1-yp), 0, 0, xp*(1-yp), 0, 0, xp*yp, 0, 0, (1-xp)*yp],
                                     [0, (-1+xp)*(1-yp), (-1+xp)*(1-zp), 0, -xp*(1-yp), -xp*(1-zp), 0, -xp*yp, xp*(1-zp), 0, (-1+xp)*yp, (1-xp)*(1-zp), 0, (1-xp)*(1-yp), (-1+xp)*zp, 0, xp*(1-yp), -xp*zp, 0, xp*yp, xp*zp, 0, (1-xp)*yp, (1-xp)*zp],
                                     [(-1+xp)*(1-yp), 0, (-1+yp)*(1-zp), -xp*(1-yp), 0, (1-yp)*(1-zp), -xp*yp, 0, yp*(1-zp), (-1+xp)*yp, 0, -yp*(1-zp), (1-xp)*(1-yp), 0, (-1+yp)*zp, xp*(1-yp), 0, (1-yp)*zp, xp*yp, 0, yp*zp, (1-xp)*yp, 0, -yp*zp],
                                     [(-1+xp)*(1-zp), (-1+yp)*(1-zp), 0, -xp*(1-zp), (1-yp)*(1-zp), 0, xp*(1-zp), yp*(1-zp), 0, (1-xp)*(1-zp), -yp*(1-zp), 0, (-1+xp)*zp, (-1+yp)*zp, 0, -xp*zp, (1-yp)*zp, 0, xp*zp, yp*zp, 0, (1-xp)*zp, -yp*zp, 0]])
                    # Shear rows use engineering strain (gamma), matching the engineering-Voigt stiffness
                    if not onlyB:
                        k += B.T @ C @ B
                    BC += C @ B

        if not onlyB:
            self.m_K[:, :, ind] = k * 0.125
        self.m_B[:, :, ind] = BC * 0.125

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
        self.ws.log.log_line("Elasticity: " + "[" + str(self.Ceff) + "]")
        self.ws.log.log_line("Solver Time: " + str(self.solve_time))
        self.ws.log.write_log()

    def error_check(self):
        # elast_map checks: validate coverage, then populate mat_elast and
        # validate orientation only for ranges actually present in the workspace
        entries = [self.elast_map.get_material(i) for i in range(self.elast_map.get_size())]
        map_ranges = [(low, high) for low, high, _ in entries]
        range_has_voxels = validate_material_coverage(self.ws.matrix, map_ranges, "ElasticityMap")

        for low, high, C in entries:
            if not range_has_voxels[(int(low), int(high))]:
                continue
            self.mat_elast[low] = np.array(C)
            if len(C) == 5:
                self.need_to_orient = True
                validate_and_normalize_orientation(
                    self.ws, low, high,
                    "The Workspace needs an orientation in order to align the elasticity.")

        # direction checks
        if self.direction.lower() in ['x', 'y', 'z', 'yz', 'xz', 'xy']:
            self.direction = self.direction.lower()
        else:
            raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z', 'yz', 'xz', 'xy'.")
