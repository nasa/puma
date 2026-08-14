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

_ELEMENT_KERNELS = None


def _element_kernels():
    """ Fixed-Q1 quadrature kernels, built once: B8 stacks the 6x24 strain
        matrix at the eight Gauss points (shear rows in engineering strain,
        matching the engineering-Voigt stiffness); Bbar is the Gauss mean of
        B8; Kmap maps a row-flattened 6x6 stiffness to the row-flattened
        24x24 element stiffness mean_g(B^T C B); KmapV emits the same entries
        in the assembled-triplet (transposed) layout; Dmap emits only the
        element stiffness diagonal. """
    global _ELEMENT_KERNELS
    if _ELEMENT_KERNELS is None:
        gauss_points = [0.21132486540518708, 0.78867513459481290]
        B8 = np.zeros((8, 6, 24), dtype=float)
        g = 0
        for zp in gauss_points:
            for yp in gauss_points:
                for xp in gauss_points:
                    B8[g] = np.array([[(-1+yp)*(1-zp), 0, 0, (1-yp)*(1-zp), 0, 0, yp*(1-zp), 0, 0, -yp*(1-zp), 0, 0, (-1+yp)*zp, 0, 0, (1-yp)*zp, 0, 0, yp*zp, 0, 0, -yp*zp, 0, 0],
                                      [0, (-1+xp)*(1-zp), 0, 0, -xp*(1-zp), 0, 0, xp*(1-zp), 0, 0, (1-xp)*(1-zp), 0, 0, (-1+xp)*zp, 0, 0, -xp*zp, 0, 0, xp*zp, 0, 0, (1-xp)*zp, 0],
                                      [0, 0, (-1+xp)*(1-yp), 0, 0, -xp*(1-yp), 0, 0, -xp*yp, 0, 0, (-1+xp)*yp, 0, 0, (1-xp)*(1-yp), 0, 0, xp*(1-yp), 0, 0, xp*yp, 0, 0, (1-xp)*yp],
                                      [0, (-1+xp)*(1-yp), (-1+xp)*(1-zp), 0, -xp*(1-yp), -xp*(1-zp), 0, -xp*yp, xp*(1-zp), 0, (-1+xp)*yp, (1-xp)*(1-zp), 0, (1-xp)*(1-yp), (-1+xp)*zp, 0, xp*(1-yp), -xp*zp, 0, xp*yp, xp*zp, 0, (1-xp)*yp, (1-xp)*zp],
                                      [(-1+xp)*(1-yp), 0, (-1+yp)*(1-zp), -xp*(1-yp), 0, (1-yp)*(1-zp), -xp*yp, 0, yp*(1-zp), (-1+xp)*yp, 0, -yp*(1-zp), (1-xp)*(1-yp), 0, (-1+yp)*zp, xp*(1-yp), 0, (1-yp)*zp, xp*yp, 0, yp*zp, (1-xp)*yp, 0, -yp*zp],
                                      [(-1+xp)*(1-zp), (-1+yp)*(1-zp), 0, -xp*(1-zp), (1-yp)*(1-zp), 0, xp*(1-zp), yp*(1-zp), 0, (1-xp)*(1-zp), -yp*(1-zp), 0, (-1+xp)*zp, (-1+yp)*zp, 0, -xp*zp, (1-yp)*zp, 0, xp*zp, yp*zp, 0, (1-xp)*zp, -yp*zp, 0]])
                    g += 1
        Bbar = B8.sum(axis=0) * 0.125
        Kmap = 0.125 * np.einsum('gja,gkb->abjk', B8, B8).reshape(576, 36)
        KmapV = Kmap.reshape(24, 24, 36).transpose(1, 0, 2).reshape(576, 36)
        Dmap = Kmap.reshape(24, 24, 36)[np.arange(24), np.arange(24)]
        _ELEMENT_KERNELS = (B8, Bbar, Kmap, KmapV, Dmap)
    return _ELEMENT_KERNELS


def _aliased_slot_groups(pcol):
    """ Groups of local DOF slots sharing a global DOF: on one-voxel periodic
        axes every element wraps onto itself, so opposing-face slots alias
        (the pattern is element-independent). None when all slots are
        distinct. """
    vals, inv = np.unique(pcol, return_inverse=True)
    if vals.size == pcol.size:
        return None
    return [np.flatnonzero(inv == k) for k in range(vals.size)]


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
        self.batch_elems = 65536  # element batch for the chunked builders; tests shrink it to cross chunk boundaries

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

        # per-material element tables; the oriented routes build their element
        # data in bounded chunks during assembly and recovery instead
        self.oriented_mf = self.need_to_orient and self.matrix_free and self.solver_type != 'direct'
        if not self.need_to_orient:
            self.create_element_matrices(onlyB=False)
        elif self.oriented_mf:
            # matrix-free operator data, retained through the solve
            self.C_field = self._build_C_field()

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
            self.bvec = np.bincount(self.pElemDOFNum.ravel(), weights=b_elems.ravel(),
                                    minlength=self.nDOFs)
            del self.m_B
        else:
            self.bvec = np.zeros(self.nDOFs, dtype=float)
            if self.oriented_mf:
                _, Bbar, _, _, _ = _element_kernels()
                for i0 in range(0, self.nElems, self.batch_elems):
                    sl = slice(i0, min(i0 + self.batch_elems, self.nElems))
                    self.bvec += np.bincount(self.pElemDOFNum[:, sl].T.ravel(),
                                             weights=(self.C_field[sl, self.axis, :] @ Bbar).ravel(),
                                             minlength=self.nDOFs)
            # otherwise filled in assemble_Amatrix, where each element C chunk
            # is built once for the stiffness and RHS contributions together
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

        elif self.oriented_mf:
            # energy-form operator over the retained per-element C field:
            # eps_g = B8 xe, sig_g = C eps_g, ye = mean_g(B8^T sig_g), applied
            # in bounded chunks with one scatter and a fresh vector per call
            B8, _, Kmap, _, Dmap = _element_kernels()
            B8R = np.ascontiguousarray(B8.reshape(48, 24))
            Cf = self.C_field
            pT = np.ascontiguousarray(self.pElemDOFNum.T)
            pT_flat = pT.ravel()
            nE = self.nElems
            # matvec chunks capped so the per-chunk strain/stress transients
            # stay cache-resident
            batch = min(self.batch_elems, 4096)

            def matvec(x):
                ye = np.empty((nE, 24), dtype=float)
                for i0 in range(0, nE, batch):
                    sl = slice(i0, min(i0 + batch, nE))
                    eps = (x[pT[sl]] @ B8R.T).reshape(-1, 8, 6)
                    # C_e is symmetric, so eps @ C applies C to each Gauss strain
                    sig = np.matmul(eps, Cf[sl])
                    ye[sl] = 0.125 * (sig.reshape(-1, 48) @ B8R)
                return np.bincount(pT_flat, weights=ye.ravel(), minlength=self.nDOFs)
            self.Amat = LinearOperator(shape=(self.nDOFs, self.nDOFs), matvec=matvec, dtype=Cf.dtype)

            # operator diagonal for the Jacobi preconditioner; aliased slots
            # also contribute their local couplings, matching the assembled
            # diagonal
            groups = _aliased_slot_groups(self.pElemDOFNum[:, 0])
            if groups is None:
                Deff = Dmap
            else:
                Deff = np.zeros((24, 36), dtype=float)
                Kmap3 = Kmap.reshape(24, 24, 36)
                for g in groups:
                    Deff[g[0]] = Kmap3[np.ix_(g, g)].sum(axis=(0, 1))
            dK = np.empty((nE, 24), dtype=float)
            for i0 in range(0, nE, self.batch_elems):
                sl = slice(i0, min(i0 + self.batch_elems, nE))
                dK[sl] = Cf[sl].reshape(-1, 36) @ Deff.T
            self.Adiag = np.bincount(pT_flat, weights=dK.ravel(), minlength=self.nDOFs)
            del dK

        else:  # actually assemble sparse matrix
            _, Bbar, _, KmapV, _ = _element_kernels()
            # element-major triplets; the ravel() calls below return views
            I = np.repeat(self.pElemDOFNum.T, 24, axis=1)
            J = np.tile(self.pElemDOFNum.T, (1, 24))
            if self.need_to_orient:
                V = np.empty((self.nElems, 576), dtype=float)
                for mat_id, cs in self.mat_elast.items():
                    idx = np.flatnonzero(self.elemMatMap == mat_id)
                    if idx.size == 0:
                        continue
                    if len(cs) != 5:  # one stiffness for the whole material
                        C = self.create_C(cs)
                        V[idx] = KmapV @ C.ravel()
                        b_elem = (C[self.axis] @ Bbar)[:, np.newaxis]
                        for i0 in range(0, idx.size, self.batch_elems):
                            sel = idx[i0:i0 + self.batch_elems]
                            self.bvec += np.bincount(self.pElemDOFNum[:, sel].ravel(),
                                                     weights=np.broadcast_to(b_elem, (24, sel.size)).ravel(),
                                                     minlength=self.nDOFs)
                    else:
                        c6_local = ti_params_to_c6_engineering(*cs)
                        for i0 in range(0, idx.size, self.batch_elems):
                            sel = idx[i0:i0 + self.batch_elems]
                            C_chunk = rotate_c6_engineering_batch(c6_local, self.elemMatMap_orient[sel])
                            V[sel] = C_chunk.reshape(-1, 36) @ KmapV.T
                            self.bvec += np.bincount(self.pElemDOFNum[:, sel].T.ravel(),
                                                     weights=(C_chunk[:, self.axis, :] @ Bbar).ravel(),
                                                     minlength=self.nDOFs)
            else:
                vtab = self.m_K.transpose(2, 1, 0).reshape(len(self.mat_elast), 576)
                V = vtab[self.elemMatMap]
                del self.m_K
            self.Amat = coo_matrix((V.ravel(), (I.ravel(), J.ravel()))).tocsc()
            del I, J, V

        print("Done")

    def compute_effective_coefficient(self):
        print("Computing stresses ... ", flush=True, end='')

        if self.matrix_free and self.solver_type != 'direct' and not self.need_to_orient:
            del self.m_K

        _, Bbar, _, _, _ = _element_kernels()

        # element order is e = y + x*ny + z*nx*ny, hence the (z, x, y) reshape
        # before transposing to the (x, y, z) grid
        self.u = self.x[self.pElemDOFNum[:3]].T.reshape(
            self.len_z, self.len_x, self.len_y, 3).transpose(1, 2, 0, 3).copy()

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

        s_f = np.empty((self.nElems, 3), dtype=float)
        t_f = np.empty((self.nElems, 3), dtype=float)
        if not self.need_to_orient:
            self.create_element_matrices(onlyB=True)
            for i_mat in range(len(self.mat_elast)):
                idx = np.flatnonzero(self.elemMatMap == i_mat)
                if idx.size == 0:
                    continue
                m_B_T = self.m_B[:, :, i_mat].T
                for i0 in range(0, idx.size, self.batch_elems):
                    sel = idx[i0:i0 + self.batch_elems]
                    st = (t - self.x[self.pElemDOFNum[:, sel]].T) @ m_B_T
                    s_f[sel] = st[:, :3]
                    t_f[sel] = st[:, 3:]
            del self.m_B
        elif self.oriented_mf:
            # recovery straight from the retained C field, freed afterwards
            for i0 in range(0, self.nElems, self.batch_elems):
                sl = slice(i0, min(i0 + self.batch_elems, self.nElems))
                eps = (t - self.x[self.pElemDOFNum[:, sl]].T) @ Bbar.T
                st = np.einsum('nij,nj->ni', self.C_field[sl], eps)
                s_f[sl] = st[:, :3]
                t_f[sl] = st[:, 3:]
            del self.C_field
        else:
            for mat_id, cs in self.mat_elast.items():
                idx = np.flatnonzero(self.elemMatMap == mat_id)
                if idx.size == 0:
                    continue
                if len(cs) != 5:
                    m_B_T = (self.create_C(cs) @ Bbar).T
                    for i0 in range(0, idx.size, self.batch_elems):
                        sel = idx[i0:i0 + self.batch_elems]
                        st = (t - self.x[self.pElemDOFNum[:, sel]].T) @ m_B_T
                        s_f[sel] = st[:, :3]
                        t_f[sel] = st[:, 3:]
                else:
                    c6_local = ti_params_to_c6_engineering(*cs)
                    for i0 in range(0, idx.size, self.batch_elems):
                        sel = idx[i0:i0 + self.batch_elems]
                        C_chunk = rotate_c6_engineering_batch(c6_local, self.elemMatMap_orient[sel])
                        eps = (t - self.x[self.pElemDOFNum[:, sel]].T) @ Bbar.T
                        st = np.einsum('nij,nj->ni', C_chunk, eps)
                        s_f[sel] = st[:, :3]
                        t_f[sel] = st[:, 3:]

        self.s = s_f.reshape(self.len_z, self.len_x, self.len_y, 3).transpose(1, 2, 0, 3).copy()
        self.t = t_f.reshape(self.len_z, self.len_x, self.len_y, 3).transpose(1, 2, 0, 3).copy()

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
        """ Per-material element stiffness (m_K) and mean-stress (m_B) tables
            for the non-oriented routes; the oriented routes build their
            element data in bounded chunks during assembly and recovery. """
        _, Bbar, Kmap, _, _ = _element_kernels()
        nMat = len(self.mat_elast)
        if not onlyB:
            self.m_K = np.zeros((24, 24, nMat), dtype=float)
        self.m_B = np.zeros((6, 24, nMat), dtype=float)
        for i_mat, mat_props in enumerate(self.mat_elast.values()):
            C = self.create_C(mat_props)
            if not onlyB:
                self.m_K[:, :, i_mat] = (Kmap @ C.ravel()).reshape(24, 24)
            self.m_B[:, :, i_mat] = C @ Bbar

    def create_C(self, cs):
        return material_to_c6_engineering(cs, input_two_g_convention=True)

    def _build_C_field(self):
        """ Engineering stiffness per element: constant-C materials fill from
            one tensor, 5-entry materials rotate onto their element
            orientations in bounded chunks. """
        C_field = np.empty((self.nElems, 6, 6), dtype=float)
        for mat_id, cs in self.mat_elast.items():
            idx = np.flatnonzero(self.elemMatMap == mat_id)
            if idx.size == 0:
                continue
            if len(cs) != 5:
                C_field[idx] = self.create_C(cs)
            else:
                c6_local = ti_params_to_c6_engineering(*cs)
                for i0 in range(0, idx.size, self.batch_elems):
                    sel = idx[i0:i0 + self.batch_elems]
                    C_field[sel] = rotate_c6_engineering_batch(c6_local, self.elemMatMap_orient[sel])
        return C_field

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
