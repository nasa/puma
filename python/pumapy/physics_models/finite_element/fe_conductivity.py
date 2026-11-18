"""
The following FE numerical method and implementation are based on the following research paper:

Lopes, P.C., Vianna, R.S., Sapucaia, V.W., Semeraro, F., Leiderman, R. and Pereira, A.M., 2023.
Simulation toolkit for digital material characterization of large image-based microstructures.
Computational Materials Science, 219, p.112021.
(https://www.sciencedirect.com/science/article/pii/S0927025623000150)
"""
from pumapy.utilities.timer import Timer
from pumapy.physics_models.utils.linear_solvers import PropertySolver
from pumapy.utilities.generic_checks import (estimate_max_memory, validate_and_normalize_orientation,
                                              validate_material_coverage)
from pumapy.physics_models.utils.property_maps import AnisotropicConductivityMap, IsotropicConductivityMap
from pumapy.physics_models.utils.local_tensors import orient_conductivity_tensor
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import LinearOperator
import numpy as np

_ELEMENT_KERNELS = None


def _element_kernels():
    """ Fixed-Q1 quadrature kernels, built once: B8 stacks the 3x8 gradient
        matrix at the eight Gauss points; Bbar is the Gauss mean of B8; Kmap
        maps a row-flattened 3x3 conductivity to the row-flattened 8x8
        element matrix mean_g(B^T K B); KmapV emits the same entries in the
        assembled-triplet (transposed) layout; Dmap emits only the element
        matrix diagonal. """
    global _ELEMENT_KERNELS
    if _ELEMENT_KERNELS is None:
        gauss_points = [0.21132486540518708, 0.78867513459481290]
        B8 = np.zeros((8, 3, 8), dtype=float)
        g = 0
        for zp in gauss_points:
            for yp in gauss_points:
                for xp in gauss_points:
                    B8[g] = np.array([[(-1+yp)*(1-zp), (1-yp)*(1-zp), yp*(1-zp), -yp*(1-zp), (-1+yp)*zp, (1-yp)*zp, yp*zp, -yp*zp],
                                      [(-1+xp)*(1-zp), -xp*(1-zp), xp*(1-zp), (1-xp)*(1-zp), (-1+xp)*zp, -xp*zp, xp*zp, (1-xp)*zp],
                                      [(-1+xp)*(1-yp), -xp*(1-yp), -xp*yp, (-1+xp)*yp, (1-xp)*(1-yp), xp*(1-yp), xp*yp, (1-xp)*yp]])
                    g += 1
        Bbar = B8.sum(axis=0) * 0.125
        Kmap = 0.125 * np.einsum('gja,gkb->abjk', B8, B8).reshape(64, 9)
        KmapV = Kmap.reshape(8, 8, 9).transpose(1, 0, 2).reshape(64, 9)
        Dmap = Kmap.reshape(8, 8, 9)[np.arange(8), np.arange(8)]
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


class ConductivityFE(PropertySolver):

    def __init__(self, workspace, cond_map, direction, tolerance, maxiter, solver_type, display_iter, matrix_free):

        allowed_solvers = ['cg', 'minres', 'direct', 'bicgstab', 'gmres']
        super().__init__(workspace, solver_type, allowed_solvers, tolerance, maxiter, display_iter)

        self.cond_map = cond_map
        self.matrix_free = matrix_free
        self.direction = direction
        self.voxlength = self.ws.voxel_length
        self.len_x, self.len_y, self.len_z = self.ws.matrix.shape
        self.mat_cond = dict()
        self.need_to_orient = False  # changes if an oriented (k_axial, k_radial) material is detected
        self.batch_elems = 65536  # element batch for the chunked builders; tests shrink it to cross chunk boundaries

        if self.direction == 'x':
            self.axis = 0
        elif self.direction == 'y':
            self.axis = 1
        elif self.direction == 'z':
            self.axis = 2

        self.keff = None
        self.T = None
        self.q = None
        self.Adiag = None

    def compute(self):
        t = Timer()
        estimate_max_memory("conductivity_fe", self.ws.matrix.shape, self.solver_type, self.need_to_orient, mf=self.matrix_free)
        self.initialize()
        self.compute_rhs()
        self.assemble_Amatrix()
        if self.solver_type != 'direct':
            d = self.Amat.diagonal() if hasattr(self.Amat, 'diagonal') else self.Adiag
            dmax = np.max(np.abs(d))
            if dmax > 0:
                d[np.abs(d) < 1e-12 * dmax] = dmax
                self.M = diags(1. / d, 0).tocsr()
        print("Time to assemble matrices: ", t.elapsed())
        t.reset()
        super().solve()
        print("Time to solve: ", t.elapsed())
        self.compute_effective_coefficient()
        self.solve_time = t.elapsed()

    def initialize(self):
        print("Initializing indexing matrices ... ", flush=True, end='')
        self.nElems = self.len_x * self.len_y * self.len_z
        self.pElemDOFNum = np.zeros((8, self.nElems), dtype=np.uint32)

        # Segmenting domain according to cond_map
        for i in range(self.cond_map.get_size()):
            low, high, _ = self.cond_map.get_material(i)
            self.ws[np.logical_and(self.ws.matrix >= low, self.ws.matrix <= high)] = low

        # remap segmented domain and property map to start from 0
        if not self.need_to_orient:
            keys, props = self.mat_cond.keys(), self.mat_cond.values()
            del self.mat_cond
            self.mat_cond = dict()
            counter = 0
            for key, prop in sorted(zip(keys, props)):
                self.mat_cond[counter] = prop
                self.ws.matrix[self.ws.matrix == key] = counter
                counter += 1

        self.elemMatMap = self.ws.matrix.transpose(2, 0, 1).ravel().astype(int)

        if self.need_to_orient:
            self.elemMatMap_orient = np.ascontiguousarray(
                self.ws.orientation.transpose(2, 0, 1, 3), dtype=float).reshape(-1, 3)

        # per-material element tables; the oriented routes build their element
        # data in bounded chunks during assembly and recovery instead
        self.oriented_mf = self.need_to_orient and self.matrix_free and self.solver_type != 'direct'
        if not self.need_to_orient:
            self.create_element_matrices(onlyB=False)
        elif self.oriented_mf:
            # matrix-free operator data, retained through the solve
            self.K_field = self._build_K_field()

        # DOF slots follow the B-matrix shape-function corner order
        # [(0,0,0),(1,0,0),(1,1,0),(0,1,0)] plus their z+1 counterparts:
        # each corner DOF is the periodic-neighbor element's index
        shape3 = (self.len_z, self.len_x, self.len_y)
        base = np.arange(self.nElems, dtype=np.uint32).reshape(shape3)
        self.pElemDOFNum[0] = base.ravel()
        self.pElemDOFNum[1] = np.roll(base, -1, axis=1).ravel()
        self.pElemDOFNum[3] = np.roll(base, -1, axis=2).ravel()
        del base
        self.pElemDOFNum[2] = np.roll(self.pElemDOFNum[1].reshape(shape3), -1, axis=2).ravel()
        for a in range(4):
            self.pElemDOFNum[4 + a] = np.roll(self.pElemDOFNum[a].reshape(shape3), -1, axis=0).ravel()
        print("Done")

    def compute_rhs(self):
        print("Creating b vector ... ", flush=True, end='')
        if not self.need_to_orient:
            b_elems = self.m_B[self.axis][:, self.elemMatMap]
            self.bvec = np.bincount(self.pElemDOFNum.ravel(), weights=b_elems.ravel(),
                                    minlength=self.nElems)
            del self.m_B
        else:
            self.bvec = np.zeros(self.nElems, dtype=float)
            if self.oriented_mf:
                _, Bbar, _, _, _ = _element_kernels()
                # per-slot node indices are unique, so indexed addition is safe here
                for i0 in range(0, self.nElems, self.batch_elems):
                    sl = slice(i0, min(i0 + self.batch_elems, self.nElems))
                    b_chunk = self.K_field[sl, self.axis, :] @ Bbar
                    for a in range(8):
                        self.bvec[self.pElemDOFNum[a, sl]] += b_chunk[:, a]
            # otherwise filled in assemble_Amatrix, where each element K chunk
            # is built once for the matrix and RHS contributions together
        self.rhs_zero_threshold = 1e-12 * max(
            float(np.abs(np.asarray(v)).max()) for v in self.mat_cond.values()) * np.sqrt(self.bvec.size)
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
                return np.bincount(p_flat, weights=ye.ravel(), minlength=self.nElems)
            self.Amat = LinearOperator(shape=(self.nElems, self.nElems), matvec=matvec, dtype=operator_dtype)

            # operator diagonal for the Jacobi preconditioner (a LinearOperator
            # has no .diagonal()); aliased slots also contribute their local
            # couplings, matching the assembled diagonal
            groups = _aliased_slot_groups(self.pElemDOFNum[:, 0])
            if groups is None:
                dloc = self.m_K[np.arange(8), np.arange(8)]
            else:
                dloc = np.zeros((8, nMat), dtype=float)
                for g in groups:
                    dloc[g[0]] = self.m_K[np.ix_(g, g)].sum(axis=(0, 1))
            self.Adiag = np.bincount(self.pElemDOFNum.ravel(),
                                     weights=dloc[:, self.elemMatMap].ravel(),
                                     minlength=self.nElems)

        elif self.oriented_mf:
            # energy-form operator over the retained per-element K field:
            # grad_g = B8 xe, flux_g = K grad_g, ye = mean_g(B8^T flux_g),
            # applied in bounded chunks with one scatter and a fresh vector
            # per call
            B8, _, Kmap, _, Dmap = _element_kernels()
            B8R = np.ascontiguousarray(B8.reshape(24, 8))
            Kf = self.K_field
            pT = np.ascontiguousarray(self.pElemDOFNum.T)
            pT_flat = pT.ravel()
            nE = self.nElems
            # matvec chunks capped so the per-chunk gradient/flux transients
            # stay cache-resident
            batch = min(self.batch_elems, 4096)

            def matvec(x):
                ye = np.empty((nE, 8), dtype=float)
                for i0 in range(0, nE, batch):
                    sl = slice(i0, min(i0 + batch, nE))
                    grad = (x[pT[sl]] @ B8R.T).reshape(-1, 8, 3)
                    # K_e is symmetric, so grad @ K applies K to each Gauss gradient
                    flux = np.matmul(grad, Kf[sl])
                    ye[sl] = 0.125 * (flux.reshape(-1, 24) @ B8R)
                return np.bincount(pT_flat, weights=ye.ravel(), minlength=self.nElems)
            self.Amat = LinearOperator(shape=(self.nElems, self.nElems), matvec=matvec, dtype=Kf.dtype)

            # operator diagonal for the Jacobi preconditioner; aliased slots
            # also contribute their local couplings, matching the assembled
            # diagonal
            groups = _aliased_slot_groups(self.pElemDOFNum[:, 0])
            if groups is None:
                Deff = Dmap
            else:
                Deff = np.zeros((8, 9), dtype=float)
                Kmap3 = Kmap.reshape(8, 8, 9)
                for g in groups:
                    Deff[g[0]] = Kmap3[np.ix_(g, g)].sum(axis=(0, 1))
            dK = np.empty((nE, 8), dtype=float)
            for i0 in range(0, nE, self.batch_elems):
                sl = slice(i0, min(i0 + self.batch_elems, nE))
                dK[sl] = Kf[sl].reshape(-1, 9) @ Deff.T
            self.Adiag = np.bincount(pT_flat, weights=dK.ravel(), minlength=self.nElems)
            del dK

        else:  # actually assemble sparse matrix
            _, Bbar, _, KmapV, _ = _element_kernels()
            # element-major triplets; the ravel() calls below return views
            I = np.repeat(self.pElemDOFNum.T, 8, axis=1)
            J = np.tile(self.pElemDOFNum.T, (1, 8))
            if self.need_to_orient:
                V = np.empty((self.nElems, 64), dtype=float)
                for mat_id, ks in self.mat_cond.items():
                    idx = np.flatnonzero(self.elemMatMap == mat_id)
                    if idx.size == 0:
                        continue
                    # per-slot node indices are unique, so indexed addition is safe here
                    if len(ks) == 6:  # one conductivity for the whole material
                        cond = self.create_k(ks)
                        V[idx] = KmapV @ cond.ravel()
                        b_elem = cond[self.axis] @ Bbar
                        for a in range(8):
                            self.bvec[self.pElemDOFNum[a, idx]] += b_elem[a]
                    else:
                        for i0 in range(0, idx.size, self.batch_elems):
                            sel = idx[i0:i0 + self.batch_elems]
                            K_chunk = orient_conductivity_tensor(ks[0], ks[1], self.elemMatMap_orient[sel])
                            V[sel] = K_chunk.reshape(-1, 9) @ KmapV.T
                            b_chunk = K_chunk[:, self.axis, :] @ Bbar
                            for a in range(8):
                                self.bvec[self.pElemDOFNum[a, sel]] += b_chunk[:, a]
            else:
                vtab = self.m_K.transpose(2, 1, 0).reshape(len(self.mat_cond), 64)
                V = vtab[self.elemMatMap]
                del self.m_K
            # the COO copies I/J but its data array shares memory with V
            Amat_coo = coo_matrix((V.ravel(), (I.ravel(), J.ravel())))
            del I, J
            self.Amat = Amat_coo.tocsc()
            del Amat_coo, V
            if self.solver_type == 'direct':
                self._pin_component_gauges()

        print("Done")

    def _pin_component_gauges(self):
        # one constant null mode per connected component of the coupling graph:
        # pin one temperature in each (keff and the flux are gauge invariant)
        _, labels = connected_components(abs(self.Amat) > 0, directed=False)
        pinned = np.zeros(self.nElems, dtype=bool)
        pinned[np.unique(labels, return_index=True)[1]] = True
        A = self.Amat
        A.data[np.repeat(pinned, np.diff(A.indptr)) | pinned[A.indices]] = 0.0
        self.Amat = (A + diags(pinned.astype(float))).tocsc()
        self.bvec[pinned] = 0.0

    def compute_effective_coefficient(self):
        print("Computing heat fluxes ... ", flush=True, end='')

        if self.matrix_free and self.solver_type != 'direct' and not self.need_to_orient:
            del self.m_K

        _, Bbar, _, _, _ = _element_kernels()

        # DOFs are element-indexed (e = y + x*ny + z*nx*ny), so the raw
        # solution maps to the grid by one (z, x, y) reshape and transpose
        self.T = self.x.reshape(self.len_z, self.len_x, self.len_y).transpose(1, 2, 0).copy()

        # total nodal temperature for a unit drop across the domain: ramp along
        # the loaded axis plus the fluctuation gauged to zero mean; the flux
        # recovery below uses the raw solution vector, not this field
        n_axis = (self.len_x, self.len_y, self.len_z)[self.axis]
        shape = [1, 1, 1]
        shape[self.axis] = n_axis
        ramp = np.arange(n_axis, dtype=float).reshape(shape)
        self.T -= self.T.mean()
        self.T *= -1.0
        self.T += ramp
        self.T /= n_axis

        t = np.zeros(8, dtype=float)
        if self.axis == 0:
            t[[1, 2, 5, 6]] = 1
        elif self.axis == 1:
            t[[2, 3, 6, 7]] = 1
        elif self.axis == 2:
            t[[4, 5, 6, 7]] = 1

        q_f = np.empty((self.nElems, 3), dtype=float)
        if not self.need_to_orient:
            self.create_element_matrices(onlyB=True)
            for i_mat in range(len(self.mat_cond)):
                idx = np.flatnonzero(self.elemMatMap == i_mat)
                if idx.size == 0:
                    continue
                m_B_T = self.m_B[:, :, i_mat].T
                for i0 in range(0, idx.size, self.batch_elems):
                    sel = idx[i0:i0 + self.batch_elems]
                    q_f[sel] = (t - self.x[self.pElemDOFNum[:, sel]].T) @ m_B_T
            del self.m_B
        elif self.oriented_mf:
            # recovery straight from the retained K field, freed afterwards
            for i0 in range(0, self.nElems, self.batch_elems):
                sl = slice(i0, min(i0 + self.batch_elems, self.nElems))
                grad = (t - self.x[self.pElemDOFNum[:, sl]].T) @ Bbar.T
                q_f[sl] = np.einsum('nij,nj->ni', self.K_field[sl], grad)
            del self.K_field
        else:
            for mat_id, ks in self.mat_cond.items():
                idx = np.flatnonzero(self.elemMatMap == mat_id)
                if idx.size == 0:
                    continue
                if len(ks) == 6:
                    m_B_T = (self.create_k(ks) @ Bbar).T
                    for i0 in range(0, idx.size, self.batch_elems):
                        sel = idx[i0:i0 + self.batch_elems]
                        q_f[sel] = (t - self.x[self.pElemDOFNum[:, sel]].T) @ m_B_T
                else:
                    for i0 in range(0, idx.size, self.batch_elems):
                        sel = idx[i0:i0 + self.batch_elems]
                        K_chunk = orient_conductivity_tensor(ks[0], ks[1], self.elemMatMap_orient[sel])
                        grad = (t - self.x[self.pElemDOFNum[:, sel]].T) @ Bbar.T
                        q_f[sel] = np.einsum('nij,nj->ni', K_chunk, grad)

        self.q = q_f.reshape(self.len_z, self.len_x, self.len_y, 3).transpose(1, 2, 0, 3).copy()

        self.keff = [self.q[:, :, :, 0].sum() / self.nElems, self.q[:, :, :, 1].sum() / self.nElems, self.q[:, :, :, 2].sum() / self.nElems]

        # flux for the unit domain drop in physical units (keff stays as computed)
        self.q /= n_axis * self.voxlength
        print("Done")

    def create_element_matrices(self, onlyB):
        """ Per-material element matrix (m_K) and mean-flux (m_B) tables for
            the non-oriented routes; the oriented routes build their element
            data in bounded chunks during assembly and recovery. """
        _, Bbar, Kmap, _, _ = _element_kernels()
        nMat = len(self.mat_cond)
        if not onlyB:
            self.m_K = np.zeros((8, 8, nMat), dtype=float)
        self.m_B = np.zeros((3, 8, nMat), dtype=float)
        for i_mat, mat_props in enumerate(self.mat_cond.values()):
            cond = self.create_k(mat_props)
            if not onlyB:
                self.m_K[:, :, i_mat] = (Kmap @ cond.ravel()).reshape(8, 8)
            self.m_B[:, :, i_mat] = cond @ Bbar

    def create_k(self, ks):
        return np.array([[ks[0], ks[3], ks[4]],
                         [ks[3], ks[1], ks[5]],
                         [ks[4], ks[5], ks[2]]])

    def _build_K_field(self):
        """ Conductivity tensor per element: constant-K materials fill from
            one tensor, (k_axial, k_radial) materials orient onto their
            element directions in bounded chunks. """
        K_field = np.empty((self.nElems, 3, 3), dtype=float)
        for mat_id, ks in self.mat_cond.items():
            idx = np.flatnonzero(self.elemMatMap == mat_id)
            if idx.size == 0:
                continue
            if len(ks) == 6:
                K_field[idx] = self.create_k(ks)
            else:
                for i0 in range(0, idx.size, self.batch_elems):
                    sel = idx[i0:i0 + self.batch_elems]
                    K_field[sel] = orient_conductivity_tensor(ks[0], ks[1], self.elemMatMap_orient[sel])
        return K_field

    def log_input(self):
        self.ws.log.log_section("Computing Conductivity")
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
        self.ws.log.log_line("Conductivity: " + "[" + str(self.keff) + "]")
        self.ws.log.log_line("Solver Time: " + str(self.solve_time))
        self.ws.log.write_log()

    def error_check(self):
        # cond_map checks: validate coverage, then populate mat_cond and
        # validate orientation only for ranges actually present in the workspace
        if not isinstance(self.cond_map, (AnisotropicConductivityMap, IsotropicConductivityMap)):
            raise Exception("cond_map has to be an AnisotropicConductivityMap or IsotropicConductivityMap object.")
        entries = [self.cond_map.get_material(i) for i in range(self.cond_map.get_size())]
        map_ranges = [(low, high) for low, high, _ in entries]
        range_has_voxels = validate_material_coverage(self.ws.matrix, map_ranges, type(self.cond_map).__name__)

        for low, high, k in entries:
            if not range_has_voxels[(int(low), int(high))]:
                continue
            if isinstance(k, (int, float)):
                # Convert scalar isotropic conductivity to 6-component anisotropic format.
                # For isotropic materials, method='fv' is recommended for better performance.
                k = (k, k, k, 0., 0., 0.)
            self.mat_cond[low] = k

            if len(k) == 2:
                self.need_to_orient = True
                validate_and_normalize_orientation(
                    self.ws, low, high,
                    "The Workspace needs an orientation in order to align the conductivities.")

        # eigenvalues at or below the map's PSD threshold leave null modes the gauge cannot remove
        if self.solver_type == 'direct':
            for k in self.mat_cond.values():
                ev = (np.array([k[0], k[1], k[1]], dtype=float) if len(k) == 2
                      else np.linalg.eigvalsh(self.create_k(k)))
                if ev.max() > 0 and ev.min() <= 10.0 * np.finfo(float).eps * 3 * float(np.abs(ev).max()):
                    raise Exception("solver_type='direct' cannot solve a medium with the singular or numerically "
                                    "near-singular conductivity tensor {0}. Use an iterative solver_type such as "
                                    "'cg'.".format(tuple(k)))

        # direction checks
        if self.direction.lower() in ['x', 'y', 'z']:
            self.direction = self.direction.lower()
        else:
            raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z'.")

