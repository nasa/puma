import unittest
import numpy as np
import pumapy as puma
import os
from pumapy.physics_models.finite_element.fe_conductivity import ConductivityFE
from pumapy.physics_models.finite_volume.isotropic_conductivity import IsotropicConductivity
test_dir = os.path.dirname(os.path.abspath(__file__))


class TestFiniteVolumeIsotropicTC(unittest.TestCase):

    def setUp(self):
        self.X = 10
        self.Y = 8
        self.Z = 14

        self.ws_homoiso = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.cond_map_homoiso = puma.IsotropicConductivityMap()
        self.cond_map_homoiso.add_material((1, 1), 10)
        # 10   0   0
        #  0  10   0
        #  0   0  10

        # direction-'p' returns the affine-periodic total field: the
        # cell-center ramp (i + 0.5)/n with a unit drop across the cell
        self.solution_homoiso_x = np.zeros((self.X, self.Y, self.Z), dtype=float)
        for i in range(self.X):
            self.solution_homoiso_x[i] = (i + 0.5) / self.X

        self.solution_homoiso_y = np.zeros((self.X, self.Y, self.Z), dtype=float)
        for j in range(self.Y):
            self.solution_homoiso_y[:, j] = (j + 0.5) / self.Y

        self.solution_homoiso_z = np.zeros((self.X, self.Y, self.Z), dtype=float)
        for k in range(self.Z):
            self.solution_homoiso_z[:, :, k] = (k + 0.5) / self.Z

        self.ws_matSeriesInx = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInx[int(self.ws_matSeriesInx.matrix.shape[0] / 2.):, :] = 2  # in series in x

        self.ws_matSeriesIny = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesIny[:, int(self.ws_matSeriesIny.matrix.shape[1] / 2.):] = 2  # in series in y

        self.ws_matSeriesInz = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInz[:, :, int(self.ws_matSeriesInz.matrix.shape[2] / 2.):] = 2  # in series in z

        self.cond_map_matSeries = puma.IsotropicConductivityMap()
        self.cond_map_matSeries.add_material((1, 1), 10)
        self.cond_map_matSeries.add_material((2, 2), 1)
        # conductivity solution tensor for mat in series along x
        # 1.8181   0   0
        #      0 5.5   0
        #      0   0 5.5

        # conductivity solution tensor for mat in series along y
        # 5.5      0    0
        #   0 1.8181    0
        #   0      0  5.5

        # conductivity solution tensor for mat in series along z
        # 5.5   0      0
        #   0 5.5      0
        #   0   0 1.8181

    def test_homoiso_x(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [10, 0., 0.])
        np.testing.assert_array_almost_equal(T, self.solution_homoiso_x)

    def test_homoiso_y(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 10, 0.])
        np.testing.assert_array_almost_equal(T, self.solution_homoiso_y)

    def test_homoiso_z(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 0., 10])
        np.testing.assert_array_almost_equal(T, self.solution_homoiso_z)

    def test_matSeriesInx_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0., 0.])

    def test_matSeriesInx_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 5.5, 0.])

    def test_matSeriesInx_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 0., 5.5])

    def test_matSeriesIny_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [5.5, 0., 0.])

    def test_matSeriesIny_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 1.818181818, 0.])

    def test_matSeriesIny_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 0., 5.5])

    def test_matSeriesInz_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [5.5, 0., 0.])

    def test_matSeriesInz_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 5.5, 0.])

    def test_matSeriesInz_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 0., 1.818181818])

    def test_matSeriesInx_x_sym(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0., 0.])

    def test_matSeriesInx_y_sym(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 5.5, 0.])

    def test_matSeriesInx_z_sym(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0., 0., 5.5])

    def test_matSeriesInx_x_sym_bicgstab(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', 's', solver_type='bicgstab', matrix_free=False)
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0., 0.], decimal=4)

    def test_matSeriesInx_y_sym_bicgstab(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', 's', solver_type='bicgstab', matrix_free=False)
        np.testing.assert_array_almost_equal(keff, [0., 5.5, 0.], decimal=4)

    def test_matSeriesInx_z_sym_bicgstab(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', 's', solver_type='bicgstab', matrix_free=False)
        np.testing.assert_array_almost_equal(keff, [0., 0., 5.5], decimal=4)

    def test_matSeriesInx_x_sym_bicgstab_mf(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', 's', solver_type='bicgstab', matrix_free=True)
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0., 0.], decimal=4)

    def test_matSeriesInx_y_sym_bicgstab_mf(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', 's', solver_type='bicgstab', matrix_free=True)
        np.testing.assert_array_almost_equal(keff, [0., 5.5, 0.], decimal=4)

    def test_matSeriesInx_z_sym_bicgstab_mf(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', 's', solver_type='bicgstab', matrix_free=True)
        np.testing.assert_array_almost_equal(keff, [0., 0., 5.5], decimal=4)

    def test_iterative_tiny_conductivity(self):
        # tiny conductivities must not defeat the iterative stopping
        # criterion: the laminate series value holds at k ~ 1e-14
        ws = puma.Workspace.from_array(np.ones((10, 8, 8)))
        ws[5:, :, :] = 2
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 1.0e-14)
        cond_map.add_material((2, 2), 3.0e-14)
        keff, T, _ = puma.compute_thermal_conductivity(ws, cond_map, 'x', 'p', solver_type='bicgstab', tolerance=1e-9)
        np.testing.assert_allclose(keff[0], 1.5e-14, rtol=1e-6)

    def test_transverse_keff_noncubic(self):
        # every keff component must equal the mean returned flux times the
        # loading-axis length: the affine-periodic drop spans the dims[a]
        # cells of the periodic cell
        dims = (8, 12, 16)
        i, j, k = np.indices(dims)
        mat = (((i + j + k) // 4) % 2).astype(np.uint16) + 1
        ws = puma.Workspace.from_array(mat)
        ws.voxel_length = 1.0
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 1.0)
        cond_map.add_material((2, 2), 10.0)

        for a, d in enumerate('xyz'):
            keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, d, 'p', solver_type='direct')
            for t in range(3):
                mean_q = np.mean(q[..., t])
                if t != a:
                    self.assertGreater(abs(mean_q), 1e-8)
                np.testing.assert_allclose(keff[t], mean_q * dims[a], rtol=1e-10)

    def test_thermal_analysis_values(self):
        # value-pinned prescribed solves ('s' sides) on a two-phase block; references from the direct solver
        ws = puma.Workspace.from_shape_value((14, 14, 14), 1)
        ws[4:10, 3:8, 5:12] = 2
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 1)
        cond_map.add_material((2, 2), 10)

        # x-face plates under 's' are the plate problem of the 'x' solve, which also returns keff
        bc = puma.IsotropicConductivityBC(ws)
        bc.dirichlet[0] = 0
        bc.dirichlet[-1] = 1
        T, q = puma.compute_thermal_analysis(ws.copy(), cond_map, bc, 's', solver_type='direct', display_iter=False)
        keff, T_x, q_x = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'x', 's', solver_type='direct', display_iter=False)
        np.testing.assert_allclose(keff[0], 1.2100635831646225, rtol=1e-7)
        np.testing.assert_allclose(T, T_x, rtol=0, atol=1e-12)
        np.testing.assert_allclose(q, q_x, rtol=1e-12, atol=1e-12 * np.abs(q_x).max())
        prescribed = np.isfinite(bc.dirichlet)
        np.testing.assert_allclose(np.asarray(T)[prescribed], bc.dirichlet[prescribed], rtol=0, atol=1e-12)
        self.assertGreaterEqual(float(np.min(T)), 0.0)
        self.assertLessEqual(float(np.max(T)), 1.0)

        # partial faces drive a genuine transverse response
        bc = puma.IsotropicConductivityBC(ws)
        bc.dirichlet[0, :7] = 0
        bc.dirichlet[-1, 7:] = 1
        T_direct, q = puma.compute_thermal_analysis(ws.copy(), cond_map, bc, 's', solver_type='direct',
                                                    display_iter=False)
        np.testing.assert_allclose([T_direct[7, 3, 5], T_direct[7, 10, 8], T_direct[3, 12, 2]],
                                   [0.4549400855252322, 0.5628790477746562, 0.44482159593205134], rtol=1e-7)
        np.testing.assert_allclose(np.sum(q[7, :, :, 0]) * ws.voxel_length, 12.188701006021343, rtol=1e-7)
        prescribed = np.isfinite(bc.dirichlet)
        np.testing.assert_allclose(np.asarray(T_direct)[prescribed], bc.dirichlet[prescribed], rtol=0, atol=1e-12)
        T_iter, _ = puma.compute_thermal_analysis(ws.copy(), cond_map, bc, 's', solver_type='bicgstab',
                                                  tolerance=1e-9, display_iter=False)
        np.testing.assert_allclose(T_iter, T_direct, rtol=0, atol=1e-6)
        np.testing.assert_allclose(np.asarray(T_iter)[prescribed], bc.dirichlet[prescribed], rtol=0, atol=1e-12)

    def test_thermal_analysis_plates_match_direction_solves(self):
        # holding the two faces of one axis at 0 and 1 under 's' is the plate problem of that direction:
        # identical fields for both FV solvers on a non-cubic heterogeneous domain
        mat = np.where(np.random.default_rng(3).random((10, 8, 6)) < 0.4, 2, 1).astype(np.uint16)
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 1)
        cond_map.add_material((2, 2), 10)
        for method in ('fv', 'fv-mpfa'):
            for a, d in enumerate('xyz'):
                with self.subTest(method=method, direction=d):
                    ws = puma.Workspace.from_array(mat.copy())
                    if method == 'fv':
                        bc = puma.IsotropicConductivityBC(ws)
                        lo, hi = [slice(None)] * 3, [slice(None)] * 3
                        lo[a], hi[a] = 0, -1
                        bc.dirichlet[tuple(lo)] = 0
                        bc.dirichlet[tuple(hi)] = 1
                    else:
                        bc = puma.AnisotropicConductivityBC(ws)
                        getattr(bc, d + 'faces')[0] = 0
                        getattr(bc, d + 'faces')[1] = 1
                    T, q = puma.compute_thermal_analysis(ws.copy(), cond_map, bc, 's', solver_type='direct',
                                                         display_iter=False)
                    _, T_d, q_d = puma.compute_thermal_conductivity(ws.copy(), cond_map, d, 's', method=method,
                                                                    solver_type='direct', display_iter=False)
                    np.testing.assert_allclose(T, T_d, rtol=0, atol=1e-12)
                    np.testing.assert_allclose(q, q_d, rtol=1e-10, atol=1e-10 * np.abs(q_d).max())
                    V, q_e = puma.compute_electrical_analysis(ws.copy(), cond_map, bc, 's', solver_type='direct',
                                                              display_iter=False)
                    np.testing.assert_array_equal(V, T)
                    np.testing.assert_array_equal(q_e, q)

    def test_fv_symmetric_boundary_flux(self):
        # under 's' every x layer, the plates included, carries the flux keff measures; an insulated face is a mirror
        # plane, so its voxel layer matches the same voxels inside the domain mirrored across it
        mat = np.where(np.random.default_rng(3).random((10, 8, 6)) < 0.4, 2, 1).astype(np.uint16)
        nx, ny = mat.shape[:2]
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 1)
        cond_map.add_material((2, 2), 10)
        ws = puma.Workspace.from_array(mat)
        keff, _, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', 's', solver_type='direct',
                                                       display_iter=False)
        np.testing.assert_allclose(q[..., 0].mean(axis=(1, 2)) * (nx - 1) * ws.voxel_length, keff[0], rtol=1e-10)
        ws = puma.Workspace.from_array(np.concatenate((mat[:, ::-1], mat), axis=1))
        _, _, q_m = puma.compute_thermal_conductivity(ws, cond_map, 'x', 's', solver_type='direct',
                                                      display_iter=False)
        np.testing.assert_allclose(q[:, 0, :, 1], q_m[:, ny, :, 1], rtol=0, atol=1e-10 * np.abs(q).max())

    def test_conductivity_needs_a_direction(self):
        ws = puma.Workspace.from_shape_value((5, 5, 5), 1)
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 1)
        for f in (puma.compute_thermal_conductivity, puma.compute_electrical_conductivity):
            with self.assertRaisesRegex(Exception, "analysis"):
                f(ws, cond_map, '')
        aniso_map = puma.AnisotropicConductivityMap()
        aniso_map.add_isotropic_material((1, 1), 1)
        with self.assertRaisesRegex(Exception, "IsotropicConductivityMap"):
            puma.compute_thermal_analysis(ws, aniso_map, puma.IsotropicConductivityBC(ws))
        with self.assertRaisesRegex(Exception, "prescribed_bc"):
            puma.compute_thermal_analysis(ws, cond_map, np.zeros((5, 5, 5)))

    def test_matrix_free_jacobi_matches_assembled_diagonal(self):
        # under 's' the matvec folds each mirrored boundary neighbor onto the
        # diagonal; the Jacobi vector must carry the same folds and the operator
        # action must match the assembled operator. The partial prescribed mode
        # keeps the x-face folds nonzero (direction mode zeroes those rows)
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 10.0)
        cond_map.add_material((2, 2), 1.0)

        def staged(direction, side_bc, matrix_free):
            ws = puma.Workspace.from_shape_value((5, 4, 6), 1)
            ws[2:, :, :] = 2
            bc = None
            if direction == '':
                bc = puma.IsotropicConductivityBC(ws)
                bc.dirichlet[0, 0, 0] = 1.0
                bc.dirichlet[0, 3, 4] = 0.5
                bc.dirichlet[-1, 1, 2] = 0.0
                bc.dirichlet[2, 2, 3] = 0.75
            s = IsotropicConductivity(ws, cond_map, direction, side_bc, bc, 1e-4,
                                      1000, 'bicgstab', False, matrix_free)
            s.error_check()
            s.initialize()
            s.assemble_bvector()
            s.assemble_Amatrix()
            return s

        for direction, side_bc in (('x', 's'), ('x', 'p'), ('', 's'), ('', 'p')):
            with self.subTest(direction=direction, side_bc=side_bc):
                mf = staged(direction, side_bc, True)
                asm = staged(direction, side_bc, False)
                v = np.random.default_rng(59).standard_normal(asm.Amat.shape[0])
                np.testing.assert_allclose(mf.Amat @ v, asm.Amat @ v, rtol=1e-12,
                                           atol=1e-12 * np.abs(asm.Amat @ v).max())
                d_ref = asm.Amat.diagonal()
                np.testing.assert_allclose(1.0 / mf.kf_inonzero, d_ref, rtol=1e-12,
                                           atol=1e-12 * np.abs(d_ref).max())


class TestFiniteVolumeAnisotropicTC(unittest.TestCase):

    def setUp(self):
        self.X = 10
        self.Y = 8
        self.Z = 14

        self.ws_homoiso = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.cond_map_homoiso = puma.AnisotropicConductivityMap()
        self.cond_map_homoiso.add_material((1, 1), 10, 11, 12, 0.5, 0.2, 0.4)
        # conductivity solution tensor for homogeneous
        # 10  0.5 0.2
        # 0.5  11 0.4
        # 0.2 0.4, 12

        self.solution_homoiso_x = np.zeros((self.X, self.Y, self.Z), dtype=float)
        step = (1. / self.X) / 2
        acc = step
        for ind in range(self.X):
            self.solution_homoiso_x[ind] = acc
            acc += 2 * step

        self.solution_homoiso_y = np.zeros((self.X, self.Y, self.Z), dtype=float)
        step = (1. / self.Y) / 2
        acc = step
        for ind in range(self.Y):
            self.solution_homoiso_y[:, ind] = acc
            acc += 2 * step

        self.solution_homoiso_z = np.zeros((self.X, self.Y, self.Z), dtype=float)
        step = (1. / self.Z) / 2
        acc = step
        for ind in range(self.Z):
            self.solution_homoiso_z[:, :, ind] = acc
            acc += 2 * step

        self.ws_matSeriesInx = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInx[int(self.ws_matSeriesInx.matrix.shape[0] / 2.):, :] = 2  # in series in x

        self.ws_matSeriesIny = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesIny[:, int(self.ws_matSeriesIny.matrix.shape[1] / 2.):] = 2  # in series in y

        self.ws_matSeriesInz = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInz[:, :, int(self.ws_matSeriesInz.matrix.shape[2] / 2.):] = 2  # in series in z

        self.cond_map_matSeries = puma.AnisotropicConductivityMap()
        self.cond_map_matSeries.add_material((1, 1), 10, 10, 10, 0.2, 0.3, 0.5)
        self.cond_map_matSeries.add_material((2, 2), 1, 1, 1, 0.2, 0.3, 0.5)
        # conductivity solution tensor for mat in series along x
        # 1.8181 0.2 0.3
        #    0.2 5.5 0.5
        #    0.3 0.5 5.5

        # conductivity solution tensor for mat in series along y
        # 5.5    0.2 0.3
        # 0.2 1.8181 0.5
        # 0.3    0.5 5.5

        # conductivity solution tensor for mat in series along z
        # 5.5 0.2    0.3
        # 0.2 5.5    0.5
        # 0.3 0.5 1.8181

    def test_homoiso_x(self):
        keff, T, q = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [10, 0.5, 0.2])
        np.testing.assert_array_almost_equal(T, self.solution_homoiso_x)

    def test_homoiso_y(self):
        keff, T, q = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.5, 11, 0.4])
        np.testing.assert_array_almost_equal(T, self.solution_homoiso_y)

    def test_homoiso_z(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.2, 0.4, 12])
        np.testing.assert_array_almost_equal(T, self.solution_homoiso_z)

    def test_matSeriesInx_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0.2, 0.3])

    def test_matSeriesInx_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.2, 5.5, 0.5])

    def test_matSeriesInx_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 5.5])

    def test_matSeriesIny_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [5.5, 0.2, 0.3])

    def test_matSeriesIny_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.2, 1.818181818, 0.5])

    def test_matSeriesIny_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 5.5])

    def test_matSeriesInz_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [5.5, 0.2, 0.3])

    def test_matSeriesInz_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.2, 5.5, 0.5])

    def test_matSeriesInz_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 1.818181818])

    def test_matSeriesInx_x_sym(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [1.7624504373712677, 0.06588919698525166, 0.15969873300086035])

    def test_matSeriesInx_y_sym(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.09570872010533465, 5.454524728202269, 0.3240009442548432])

    def test_matSeriesInx_z_sym(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0.09240915477601418, 0.134012961556583, 5.397669383905478])

    def test_matSeriesInx_x_sym_bicgstab(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', 's', solver_type='bicgstab')
        np.testing.assert_array_almost_equal(keff, [1.7624504373712677, 0.06588919698525166, 0.15969873300086035], decimal=4)

    def test_matSeriesInx_y_sym_bicgstab(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', 's', solver_type='bicgstab', tolerance=1e-6)
        np.testing.assert_array_almost_equal(keff, [0.09570872010533465, 5.454524728202269, 0.3240009442548432], decimal=3)

    def test_matSeriesInx_z_sym_bicgstab(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', 's', solver_type='bicgstab', tolerance=1e-6)
        np.testing.assert_array_almost_equal(keff, [0.09240915477601418, 0.134012961556583, 5.397669383905478], decimal=3)

    def test_tensor_rotation_x(self):
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (1, 0, 0))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [10, 0, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0, 1, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0, 0, 1], decimal=6)

    def test_tensor_rotation_y(self):
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (0, 1, 0))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [1, 0, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0, 10, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0, 0, 1], decimal=6)

    def test_tensor_rotation_z(self):
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (0, 0, 1))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [1, 0, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0, 1, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, [0, 0, 10], decimal=6)

    def test_tensor_rotation_oblique_xz(self):
        # oblique orientation exercises the sign of K_xz: exact tensor is
        # k_r I + (k_a - k_r) o o^T = [[5.5, 0, 4.5], [0, 1, 0], [4.5, 0, 5.5]]
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (1 / np.sqrt(2), 0, 1 / np.sqrt(2)))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', 'p', solver_type='direct')
        np.testing.assert_allclose(keff, [5.5, 0, 4.5], rtol=1e-12, atol=1e-12)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', 'p', solver_type='direct')
        np.testing.assert_allclose(keff, [0, 1, 0], rtol=1e-12, atol=1e-12)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', 'p', solver_type='direct')
        np.testing.assert_allclose(keff, [4.5, 0, 5.5], rtol=1e-12, atol=1e-12)

    def test_tensor_rotation_oblique_xyz(self):
        # fully oblique orientation: all three couplings K_xy, K_xz, K_yz nonzero
        o = np.array([0.5, 0.5, np.sqrt(0.5)])
        Kexp = np.eye(3) + (10 - 1) * np.outer(o, o)
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, tuple(o))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        for i, d in enumerate(('x', 'y', 'z')):
            keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, d, 'p', solver_type='direct')
            np.testing.assert_allclose(keff, Kexp[:, i], rtol=1e-12, atol=1e-12)

    def test_symmetric_bc_tensor_vs_oriented(self):
        # symmetric ghosts hold the mirror image material: the same
        # homogeneous tensor entered as 6 components or as an oriented
        # (k_axial, k_radial) pair must solve the same problem under 's'
        o = np.array([0.5, 0.5, np.sqrt(0.5)])
        K = np.eye(3) + (10 - 1) * np.outer(o, o)

        ws_o = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws_o.set(1, tuple(o))
        cm_o = puma.AnisotropicConductivityMap()
        cm_o.add_material_to_orient((1, 1), 10, 1)

        ws_t = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        cm_t = puma.AnisotropicConductivityMap()
        cm_t.add_material((1, 1), K[0, 0], K[1, 1], K[2, 2], K[0, 1], K[0, 2], K[1, 2])

        for d in ('x', 'y', 'z'):
            keff_o, T, q = puma.compute_thermal_conductivity(ws_o.copy(), cm_o, d, 's', solver_type='direct')
            keff_t, T, q = puma.compute_thermal_conductivity(ws_t.copy(), cm_t, d, 's', solver_type='direct')
            np.testing.assert_allclose(keff_t, keff_o, rtol=1e-12, atol=1e-12)

    def test_mpfa_prescribed_affine_consistency(self):
        # a fully prescribed affine temperature must be reproduced exactly
        # with its uniform flux (q = K grad(T), the FV family convention),
        # independently of side_bc; with every face prescribed side_bc has
        # nothing left to govern, so heterogeneous solves must also coincide
        nx, ny, nz = 4, 5, 6
        K = np.array([[10.0, 2.0, 1.0], [2.0, 8.0, 1.5], [1.0, 1.5, 6.0]])
        grad = np.array([0.2, 0.3, -0.15])

        def T_of(x, y, z):
            return grad[0] * x + grad[1] * y + grad[2] * z

        def fill(bc, fn):
            for side, x in ((0, 0.0), (1, float(nx))):
                for j in range(ny + 1):
                    for k in range(nz + 1):
                        bc.xfaces[side, j, k] = fn(x, j, k)
            for side, y in ((0, 0.0), (1, float(ny))):
                for i in range(nx + 1):
                    for k in range(nz + 1):
                        bc.yfaces[side, i, k] = fn(i, y, k)
            for side, z in ((0, 0.0), (1, float(nz))):
                for i in range(nx + 1):
                    for j in range(ny + 1):
                        bc.zfaces[side, i, j] = fn(i, j, z)

        T_ex = np.zeros((nx, ny, nz))
        for i in range(nx):
            for j in range(ny):
                for k in range(nz):
                    T_ex[i, j, k] = T_of(i + 0.5, j + 0.5, k + 0.5)
        q_ex = K @ grad

        ws = puma.Workspace.from_shape_value((nx, ny, nz), 1)
        ws.voxel_length = 1.0
        cmap = puma.AnisotropicConductivityMap()
        cmap.add_material((1, 1), K[0, 0], K[1, 1], K[2, 2], K[0, 1], K[0, 2], K[1, 2])
        bc = puma.AnisotropicConductivityBC(ws)
        fill(bc, T_of)
        for side_bc in ('p', 's'):
            with self.subTest(side_bc=side_bc):
                T, q = puma.compute_thermal_analysis(ws, cmap, bc, side_bc, solver_type='direct')
                np.testing.assert_allclose(T, T_ex, rtol=0, atol=1e-10)
                np.testing.assert_allclose(q, np.broadcast_to(q_ex, q.shape), rtol=0, atol=1e-8)

        # oblique oriented material: exact affine field and equal to the same
        # tensor entered explicitly (K = kr I + (ka - kr) o o^T built in-test)
        o = np.array([1.0, 2.0, 3.0]) / np.sqrt(14.0)
        Ko = 1.7 * np.eye(3) + (11.0 - 1.7) * np.outer(o, o)
        q_exo = Ko @ grad
        ws_o = puma.Workspace.from_shape_value_vector((nx, ny, nz), 1, tuple(o))
        ws_o.voxel_length = 1.0
        cmap_o = puma.AnisotropicConductivityMap()
        cmap_o.add_material_to_orient((1, 1), 11.0, 1.7)
        ws_e = puma.Workspace.from_shape_value((nx, ny, nz), 1)
        ws_e.voxel_length = 1.0
        cmap_e = puma.AnisotropicConductivityMap()
        cmap_e.add_material((1, 1), Ko[0, 0], Ko[1, 1], Ko[2, 2],
                            Ko[0, 1], Ko[0, 2], Ko[1, 2])
        for side_bc in ('p', 's'):
            with self.subTest(material='oriented', side_bc=side_bc):
                T, q = puma.compute_thermal_analysis(ws_o, cmap_o, bc, side_bc, solver_type='direct')
                np.testing.assert_allclose(T, T_ex, rtol=0, atol=1e-10)
                np.testing.assert_allclose(q, np.broadcast_to(q_exo, q.shape), rtol=0, atol=1e-8)
                T_e, q_e = puma.compute_thermal_analysis(ws_e, cmap_e, bc, side_bc, solver_type='direct')
                np.testing.assert_allclose(T, T_e, rtol=0, atol=1e-11)
                np.testing.assert_allclose(q, q_e, rtol=0, atol=1e-10)

        # heterogeneous coupled media under full prescription with nonlinear
        # data: side_bc must not matter
        rng = np.random.default_rng(11)
        ws_h = puma.Workspace.from_array(
            (rng.random((nx, ny, nz)) < 0.5).astype(np.uint16) + 1)
        ws_h.voxel_length = 1.0
        cmap_h = puma.AnisotropicConductivityMap()
        cmap_h.add_material((1, 1), K[0, 0], K[1, 1], K[2, 2], K[0, 1], K[0, 2], K[1, 2])
        cmap_h.add_material((2, 2), 2.7, 2.2, 1.6, 0.54, 0.27, 0.4)
        bc_nl = puma.AnisotropicConductivityBC(ws_h)
        fill(bc_nl, lambda x, y, z: T_of(x, y, z) + 0.05 * x * y - 0.03 * y * z)
        res = {}
        for side_bc in ('p', 's'):
            res[side_bc] = puma.compute_thermal_analysis(ws_h, cmap_h, bc_nl, side_bc, solver_type='direct')
        for a, b in zip(res['p'], res['s']):
            np.testing.assert_allclose(a, b, rtol=0, atol=1e-11)

    def test_artfib50_thermal_analysis(self):
        ws = puma.import_vti(os.path.join(test_dir, "testdata", "artifib.vtk"))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_isotropic_material((0, 128), 0.0257)
        cond_map.add_isotropic_material((129, 255), 10)
        # regression pins of the fields: the mean flux times the plate distance (50 voxels)
        for d, side_bc, pinned in (('x', 's', [0.08943850091779587, 0.0009302391577982926, 0.003266055217241104]),
                                   ('y', 's', [0.0006042199183454983, 0.1524122632672828, 0.0017681983127303493]),
                                   ('z', 'p', [-0.004294621647451377, 0.009307678810456408, 0.13749729264962243])):
            with self.subTest(direction=d, side_bc=side_bc):
                bc = puma.AnisotropicConductivityBC(ws)
                getattr(bc, d + 'faces')[0] = 0
                getattr(bc, d + 'faces')[1] = 1
                T, q = puma.compute_thermal_analysis(ws, cond_map, bc, side_bc, tolerance=1e-5)
                np.testing.assert_array_almost_equal(np.mean(q, axis=(0, 1, 2)) * 50 * ws.voxel_length, pinned,
                                                     decimal=3)

    def test_artfib50_orient_thermal_analysis(self):
        ws = puma.import_vti(os.path.join(test_dir, "testdata", "artifib.vtk"))
        ws.orientation = puma.import_vti(os.path.join(test_dir, "testdata", "artifib_orient.vtk"), import_ws=False)["PuMA_Vec3"]

        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_isotropic_material((0, 128), 0.0257)
        cond_map.add_material_to_orient((129, 255), 10, 1)

        # regression pins of the fields: the mean flux times the plate distance (50 voxels)
        for d, pinned in (('x', [0.07767445171786223, 0.002448479117568439, 0.0018053341521411682]),
                          ('y', [0.0014768125157730088, 0.11544951596118441, 0.005445057150388472]),
                          ('z', [0.0005223896313985933, -0.0035969230081973644, 0.06535489986832677])):
            with self.subTest(direction=d):
                bc = puma.AnisotropicConductivityBC(ws)
                getattr(bc, d + 'faces')[0] = 0
                getattr(bc, d + 'faces')[1] = 1
                T, q = puma.compute_thermal_analysis(ws, cond_map, bc, 's', tolerance=1e-5)
                np.testing.assert_array_almost_equal(np.mean(q, axis=(0, 1, 2)) * 50 * ws.voxel_length, pinned,
                                                     decimal=3)

    def test_mpfa_transverse_offset_indexing(self):
        # periodic results must be invariant under cyclic material
        # translation; ny = 128 makes vertex 127 interior, the smallest
        # size where the transverse offset addition must not wrap
        from pumapy.physics_models.finite_volume.mpfa_conductivity import AnisotropicConductivity
        ix, iy, iz = np.indices((3, 128, 5))
        values = (1 + ((3 * ix + 7 * iz + (iy // 2) + (iy // 3)) % 2)).astype(np.uint16)
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_isotropic_material((1, 1), 100.0)
        cond_map.add_isotropic_material((2, 2), 0.7)

        probe = AnisotropicConductivity(puma.Workspace.from_array(values), cond_map,
                                        'x', 'p', None, 1e-10, 10000, 'direct', False)
        self.assertEqual(int((127 + probe.kf_j_inds).min()), 127)
        self.assertEqual(int((127 + probe.kf_j_inds).max()), 128)
        self.assertEqual(int((127 + probe.kf_k_inds).max()), 128)

        keff = []
        for vals in (values, np.roll(values, 11, axis=1)):
            solver = AnisotropicConductivity(puma.Workspace.from_array(vals), cond_map,
                                             'x', 'p', None, 1e-10, 10000, 'direct', False)
            solver.error_check()
            solver.compute()
            keff.append(np.asarray(solver.keff, dtype=float))
        relative = np.linalg.norm(keff[0] - keff[1]) / np.linalg.norm(keff[0])
        self.assertLess(relative, 1e-12)


class TestFiniteElementAnisotropicTC(unittest.TestCase):

    def setUp(self):
        self.X = 10
        self.Y = 8
        self.Z = 14

        self.ws_homoiso = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.cond_map_homoiso = puma.AnisotropicConductivityMap()
        self.cond_map_homoiso.add_material((1, 1), 10, 11, 12, 0.5, 0.2, 0.4)
        # conductivity solution tensor for homogeneous
        # 10  0.5 0.2
        # 0.5  11 0.4
        # 0.2 0.4, 12

        self.ws_matSeriesInx = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInx[int(self.ws_matSeriesInx.matrix.shape[0] / 2.):, :] = 2  # in series in x

        self.ws_matSeriesIny = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesIny[:, int(self.ws_matSeriesIny.matrix.shape[1] / 2.):] = 2  # in series in y

        self.ws_matSeriesInz = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInz[:, :, int(self.ws_matSeriesInz.matrix.shape[2] / 2.):] = 2  # in series in z

        self.cond_map_matSeries = puma.AnisotropicConductivityMap()
        self.cond_map_matSeries.add_material((1, 1), 10, 10, 10, 0.2, 0.3, 0.5)
        self.cond_map_matSeries.add_material((2, 2), 1, 1, 1, 0.2, 0.3, 0.5)
        # conductivity solution tensor for mat in series along x
        # 1.8181 0.2 0.3
        #    0.2 5.5 0.5
        #    0.3 0.5 5.5

        # conductivity solution tensor for mat in series along y
        # 5.5    0.2 0.3
        # 0.2 1.8181 0.5
        # 0.3    0.5 5.5

        # conductivity solution tensor for mat in series along z
        # 5.5 0.2    0.3
        # 0.2 5.5    0.5
        # 0.3 0.5 1.8181

    def test_matrix_free_operator_matches_assembled(self):
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material((1, 1), 10, 10, 10, 0, 0, 0)
        cond_map.add_material((2, 2), 5, 3, 2, 1, 0.5, 0.2)

        def build(matrix_free):
            ws = puma.Workspace.from_shape_value((5, 4, 6), 1)
            ws[2:, :, :] = 2
            s = ConductivityFE(ws, cond_map, 'x', 1e-8, 1000, 'cg', False, matrix_free)
            s.error_check()
            s.initialize()
            s.compute_rhs()
            s.assemble_Amatrix()
            return s

        mf = build(True)
        asm = build(False)
        v = np.random.default_rng(3).standard_normal(mf.Amat.shape[0])

        np.testing.assert_allclose(mf.Adiag, asm.Amat.diagonal(), rtol=1e-12, atol=1e-10)
        np.testing.assert_allclose(mf.Amat @ v, asm.Amat @ v, rtol=1e-12, atol=1e-10)
        y1 = mf.Amat @ v
        y2 = mf.Amat @ v
        self.assertIsNot(y1, y2)
        np.testing.assert_array_equal(y1, y2)
        self.assertEqual(mf.Amat.dtype, np.float64)
        self.assertEqual((mf.Amat @ v.astype(np.float32)).dtype, np.float64)

    def test_oriented_matrix_free_operator_matches_assembled(self):
        # non-cubic on purpose: a wrong element-to-grid permutation cannot
        # cancel; the tiny batch size makes every stage cross chunk boundaries
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 12.0, 0.7)
        cond_map.add_material((2, 2), 5, 3, 2, 1, 0.5, 0.2)
        v_orient = np.random.default_rng(5).normal(size=(5, 4, 6, 3))
        v_orient /= np.linalg.norm(v_orient, axis=3, keepdims=True)

        def build(matrix_free, batch=None):
            ws = puma.Workspace.from_shape_value((5, 4, 6), 1)
            ws[2:, :, :] = 2
            ws.orientation = v_orient.copy()
            s = ConductivityFE(ws, cond_map, 'y', 1e-8, 1000, 'cg', False, matrix_free)
            s.error_check()
            if batch is not None:
                s.batch_elems = batch
            s.initialize()
            s.compute_rhs()
            s.assemble_Amatrix()
            return s

        mf = build(True, batch=7)
        asm = build(False)

        np.testing.assert_allclose(mf.bvec, asm.bvec, rtol=1e-12,
                                   atol=1e-12 * np.abs(asm.bvec).max())
        np.testing.assert_allclose(mf.Adiag, asm.Amat.diagonal(), rtol=1e-12, atol=1e-10)
        v = np.random.default_rng(3).standard_normal(asm.Amat.shape[0])
        np.testing.assert_allclose(mf.Amat @ v, asm.Amat @ v, rtol=1e-12,
                                   atol=1e-12 * np.abs(asm.Amat @ v).max())
        y1 = mf.Amat @ v
        y2 = mf.Amat @ v
        self.assertIsNot(y1, y2)
        np.testing.assert_array_equal(y1, y2)
        self.assertEqual(mf.Amat.dtype, np.float64)
        self.assertEqual((mf.Amat @ v.astype(np.float32)).dtype, np.float64)

        # recovery equivalence on a shared solution vector
        x = np.random.default_rng(11).standard_normal(asm.Amat.shape[0])
        mf.x = x
        asm.x = x
        mf.compute_effective_coefficient()
        asm.compute_effective_coefficient()
        np.testing.assert_allclose(mf.keff, asm.keff, rtol=1e-11,
                                   atol=1e-11 * np.abs(asm.keff).max())
        np.testing.assert_allclose(mf.T, asm.T, rtol=1e-11,
                                   atol=1e-11 * np.abs(asm.T).max())
        np.testing.assert_allclose(mf.q, asm.q, rtol=1e-11,
                                   atol=1e-11 * np.abs(asm.q).max())

    def test_matrix_free_diagonal_thin_periodic_axes(self):
        # one-voxel periodic axes alias local slots onto shared global DOFs;
        # the operator diagonal must match the assembled diagonal, which also
        # receives the aliased local couplings
        oriented_map = puma.AnisotropicConductivityMap()
        oriented_map.add_material_to_orient((1, 1), 12.0, 0.7)
        oriented_map.add_material((2, 2), 5, 3, 2, 1, 0.5, 0.2)
        plain_map = puma.AnisotropicConductivityMap()
        plain_map.add_material((1, 1), 10, 10, 10, 0, 0, 0)
        plain_map.add_material((2, 2), 5, 3, 2, 1, 0.5, 0.2)

        def staged(ws, cmap, matrix_free):
            s = ConductivityFE(ws, cmap, 'x', 1e-8, 1000, 'cg', False, matrix_free)
            s.error_check()
            s.batch_elems = 7
            s.initialize()
            s.compute_rhs()
            s.assemble_Amatrix()
            return s

        for shape in [(1, 6, 5), (6, 1, 5), (6, 5, 1), (1, 1, 6)]:
            for oriented in (False, True):
                with self.subTest(shape=shape, oriented=oriented):
                    seed = shape[0] * 100 + shape[1] * 10 + shape[2] + (10000 if oriented else 0)
                    ws = puma.Workspace.from_shape_value(shape, 1)
                    ax = int(np.argmax(shape))
                    half = [slice(None)] * 3
                    half[ax] = slice(shape[ax] // 2, None)
                    ws[tuple(half)] = 2
                    if oriented:
                        v = np.random.default_rng(seed).normal(size=shape + (3,))
                        ws.orientation = v / np.linalg.norm(v, axis=3, keepdims=True)
                    cmap = oriented_map if oriented else plain_map
                    mf = staged(ws, cmap, True)
                    asm = staged(ws, cmap, False)
                    v = np.random.default_rng(seed + 1).standard_normal(asm.Amat.shape[0])
                    np.testing.assert_allclose(mf.Amat @ v, asm.Amat @ v, rtol=1e-12,
                                               atol=1e-12 * np.abs(asm.Amat @ v).max())
                    d_ref = asm.Amat.diagonal()
                    np.testing.assert_allclose(mf.Adiag, d_ref, rtol=1e-12,
                                               atol=1e-12 * np.abs(d_ref).max())

    def test_homoiso_x(self):
        keff, T, q = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'x', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [10, 0.5, 0.2])

    def test_homoiso_y(self):
        keff, T, q = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'y', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.5, 11, 0.4])

    def test_homoiso_z(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_homoiso, self.cond_map_homoiso, 'z', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.2, 0.4, 12])

    def test_matSeriesInx_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0.2, 0.3])

    def test_matSeriesInx_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.2, 5.5, 0.5])

    def test_matSeriesInx_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 5.5])

    def test_matSeriesIny_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'x', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [5.5, 0.2, 0.3])

    def test_matSeriesIny_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'y', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.2, 1.818181818, 0.5])

    def test_matSeriesIny_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesIny, self.cond_map_matSeries, 'z', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 5.5])

    def test_matSeriesInz_x_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'x', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [5.5, 0.2, 0.3])

    def test_matSeriesInz_y_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'y', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.2, 5.5, 0.5])

    def test_matSeriesInz_z_per(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInz, self.cond_map_matSeries, 'z', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 1.818181818])

    def test_matSeriesInx_x_per_cg_mf(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', solver_type='cg', tolerance=1e-6, method='fe', matrix_free=True)
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0.2, 0.3], decimal=4)

    def test_matSeriesInx_y_per_cg_mf(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', solver_type='cg', tolerance=1e-6, method='fe', matrix_free=True)
        np.testing.assert_array_almost_equal(keff, [0.2, 5.5, 0.5], decimal=4)

    def test_matSeriesInx_z_per_cg_mf(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', solver_type='cg', tolerance=1e-6, method='fe', matrix_free=True)
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 5.5], decimal=4)

    def test_matSeriesInx_x_per_bicgstab(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'x', solver_type='bicgstab', tolerance=1e-6, method='fe', matrix_free=False)
        np.testing.assert_array_almost_equal(keff, [1.818181818, 0.2, 0.3], decimal=4)

    def test_matSeriesInx_y_per_minres(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'y', solver_type='minres', tolerance=1e-6, method='fe', matrix_free=False)
        np.testing.assert_array_almost_equal(keff, [0.2, 5.5, 0.5], decimal=4)

    def test_matSeriesInx_z_per_gmres(self):
        keff, T, _ = puma.compute_thermal_conductivity(self.ws_matSeriesInx, self.cond_map_matSeries, 'z', solver_type='gmres', tolerance=1e-6, method='fe', matrix_free=False)
        np.testing.assert_array_almost_equal(keff, [0.3, 0.5, 5.5], decimal=4)

    def test_tensor_rotation_x(self):
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (1, 0, 0))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [10, 0, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0, 1, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0, 0, 1], decimal=6)

    def test_tensor_rotation_y(self):
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (0, 1, 0))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [1, 0, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0, 10, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0, 0, 1], decimal=6)

    def test_tensor_rotation_z(self):
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (0, 0, 1))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [1, 0, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0, 1, 0], decimal=6)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(keff, [0, 0, 10], decimal=6)

    def test_tensor_rotation_oblique_xz(self):
        # oblique orientation exercises the sign of K_xz: exact tensor is
        # k_r I + (k_a - k_r) o o^T = [[5.5, 0, 4.5], [0, 1, 0], [4.5, 0, 5.5]]
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, (1 / np.sqrt(2), 0, 1 / np.sqrt(2)))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', solver_type='direct', method='fe')
        np.testing.assert_allclose(keff, [5.5, 0, 4.5], rtol=1e-12, atol=1e-12)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', solver_type='direct', method='fe')
        np.testing.assert_allclose(keff, [0, 1, 0], rtol=1e-12, atol=1e-12)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', solver_type='direct', method='fe')
        np.testing.assert_allclose(keff, [4.5, 0, 5.5], rtol=1e-12, atol=1e-12)

    def test_tensor_rotation_oblique_xyz(self):
        # fully oblique orientation: all three couplings K_xy, K_xz, K_yz nonzero
        o = np.array([0.5, 0.5, np.sqrt(0.5)])
        Kexp = np.eye(3) + (10 - 1) * np.outer(o, o)
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        ws.set(1, tuple(o))
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material_to_orient((1, 1), 10, 1)

        for i, d in enumerate(('x', 'y', 'z')):
            keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, d, solver_type='direct', method='fe')
            np.testing.assert_allclose(keff, Kexp[:, i], rtol=1e-12, atol=1e-12)

    def test_flux_physical_units(self):
        # returned flux is for the unit drop across the domain, so it scales
        # as 1/(N_axis*voxel_length); keff is voxel-length invariant
        ws = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        ws.voxel_length = 1.0
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_isotropic_material((1, 1), 2.5)
        keff1, T, q1 = puma.compute_thermal_conductivity(ws, cond_map, 'x', solver_type='direct', method='fe')
        ws.voxel_length = 2.0
        keff2, T, q2 = puma.compute_thermal_conductivity(ws, cond_map, 'x', solver_type='direct', method='fe')
        np.testing.assert_allclose(keff1, [2.5, 0, 0], rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(keff2, keff1, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(np.mean(q1[..., 0]), 2.5 / self.X, rtol=1e-12)
        np.testing.assert_allclose(np.mean(q2[..., 0]), 1.25 / self.X, rtol=1e-12)

    def test_fe_field_load_convention(self):
        # returned fields correspond to a unit temperature drop across the
        # loaded axis: T is the total nodal temperature with a zero-mean
        # fluctuation gauge and mean(q_axis)*N_axis*voxel_length == keff
        dims = (6, 8, 10)
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_isotropic_material((1, 1), 2.5)
        for axis, d in enumerate(['x', 'y', 'z']):
            with self.subTest(direction=d):
                ws = puma.Workspace.from_array(np.ones(dims))
                ws.voxel_length = 1.0
                keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, d, solver_type='direct', method='fe')
                np.testing.assert_allclose(keff[axis], 2.5, rtol=1e-12)
                np.testing.assert_allclose(np.mean(q[..., axis]), 2.5 / dims[axis], rtol=1e-12)
                shape = [1, 1, 1]
                shape[axis] = dims[axis]
                ramp = (np.arange(dims[axis]) / dims[axis]).reshape(shape)
                np.testing.assert_allclose(T, np.broadcast_to(ramp, dims), atol=1e-12)

        # exact series-laminate nodal temperature profile in each direction
        # (pins the fluctuation sign and the frame mapping)
        lam_map = puma.AnisotropicConductivityMap()
        lam_map.add_isotropic_material((1, 1), 1.0)
        lam_map.add_isotropic_material((2, 2), 4.0)
        n = 6
        ks = n / (3.0 / 1.0 + 3.0 / 4.0)
        for axis, d in enumerate(['x', 'y', 'z']):
            with self.subTest(laminate=d):
                mat = np.ones((n, n, n), dtype=np.uint16)
                sl = [slice(None)] * 3
                sl[axis] = slice(3, None)
                mat[tuple(sl)] = 2
                ws = puma.Workspace.from_array(mat)
                ws.voxel_length = 1.0
                keff, T, q = puma.compute_thermal_conductivity(ws, lam_map, d, solver_type='direct', method='fe')
                np.testing.assert_allclose(keff[axis], ks, rtol=1e-12)
                slopes = np.where(np.arange(n) < 3, ks / n / 1.0, ks / n / 4.0)
                nodal = np.concatenate(([0.0], np.cumsum(slopes)))[:n]
                nodal += np.mean(np.arange(n) / n - nodal)
                shape = [1, 1, 1]
                shape[axis] = n
                np.testing.assert_allclose(T, np.broadcast_to(nodal.reshape(shape), (n, n, n)), atol=1e-12)

    def test_artfib50_orient_directions(self):
        ws = puma.import_vti(os.path.join(test_dir, "testdata", "artifib.vtk"))
        ws.orientation = puma.import_vti(os.path.join(test_dir, "testdata", "artifib_orient.vtk"), import_ws=False)["PuMA_Vec3"]

        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_isotropic_material((0, 128), 0.0257)
        cond_map.add_material_to_orient((129, 255), 10, 1)

        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', solver_type='cg', tolerance=1e-10, matrix_free=False, method='fe')
        np.testing.assert_array_almost_equal(keff, [0.1110923365243537, 0.01710277105636397, 0.0028780770123064503], decimal=4)
        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'y', solver_type='cg', tolerance=1e-10, matrix_free=False, method='fe')
        np.testing.assert_array_almost_equal(keff, [0.01710277105548393, 0.16031311083596572, 0.019232109384926095], decimal=4)
        keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'z', solver_type='cg', tolerance=1e-10, matrix_free=False, method='fe')
        np.testing.assert_array_almost_equal(keff, [0.0028780770102055813, 0.019232109385742276, 0.10198744573141369], decimal=4)

    def test_fe_anisotropic_coordinate_covariance(self):
        # relabeling or reflecting coordinates in the geometry, the
        # orientations/tensors, and the loading is a pure coordinate
        # transform, so the effective tensor must conjugate accordingly;
        # fails if one axis is mirrored inside the element wiring
        P = np.array([[0., 1., 0.], [1., 0., 0.], [0., 0., 1.]])
        R = np.diag([1.0, -1.0, 1.0])
        shape = (4, 5, 6)
        matrix = np.ones(shape, dtype=np.uint16)
        matrix[0, 1::2, ::3] = 2
        matrix[2:, 3:, 1] = 2

        def tensor(ws, cmap):
            out = np.zeros((3, 3))
            for col, d in enumerate(('x', 'y', 'z')):
                out[:, col] = puma.compute_thermal_conductivity(
                    ws, cmap, d, 'p', solver_type='direct', method='fe',
                    display_iter=False)[0]
            return out

        def oriented(mat, orient):
            ws = puma.Workspace.from_array(mat.astype(np.uint16))
            ws.voxel_length = 1.0
            ws.orientation = orient.copy()
            cmap = puma.AnisotropicConductivityMap()
            cmap.add_material_to_orient((1, 1), 10.0, 1.0)
            cmap.add_isotropic_material((2, 2), 0.17)
            return tensor(ws, cmap)

        def explicit(mat, tensors):
            ws = puma.Workspace.from_array(mat.astype(np.uint16))
            ws.voxel_length = 1.0
            cmap = puma.AnisotropicConductivityMap()
            for label, t in ((1, tensors[0]), (2, tensors[1])):
                cmap.add_material((label, label), t[0, 0], t[1, 1], t[2, 2],
                                  t[0, 1], t[0, 2], t[1, 2])
            return tensor(ws, cmap)

        rng = np.random.default_rng(20260727)
        orientation = rng.normal(size=shape + (3,))
        orientation /= np.linalg.norm(orientation, axis=-1, keepdims=True)

        K = oriented(matrix, orientation)
        K_xy = oriented(matrix.transpose(1, 0, 2),
                        orientation.transpose(1, 0, 2, 3)[..., [1, 0, 2]])
        self.assertLess(
            np.linalg.norm(K_xy - P @ K @ P.T) / np.linalg.norm(K), 1e-12)

        orient_ref = orientation[:, ::-1].copy()
        orient_ref[..., 1] *= -1.0
        K_ref = oriented(matrix[:, ::-1].copy(), orient_ref)
        self.assertLess(
            np.linalg.norm(K_ref - R @ K @ R) / np.linalg.norm(K), 1e-12)

        K1 = np.array([[5.0, 0.8, 0.4], [0.8, 3.0, 0.3], [0.4, 0.3, 2.0]])
        K2 = np.array([[1.2, -0.15, 0.1], [-0.15, 0.7, -0.05], [0.1, -0.05, 0.4]])
        Ke = explicit(matrix, (K1, K2))
        Ke_xy = explicit(matrix.transpose(1, 0, 2), (P @ K1 @ P.T, P @ K2 @ P.T))
        self.assertLess(
            np.linalg.norm(Ke_xy - P @ Ke @ P.T) / np.linalg.norm(Ke), 1e-12)

    def test_direct_gauge_matches_cg(self):
        # singular pivoting (seeded draw), an isolated zero-conductivity node and
        # two disconnected conducting slabs: the direct route must match cg
        rng = np.random.default_rng(7)
        for _ in range(128):
            seeded = (rng.random((6, 5, 4)) < 0.5).astype(np.uint16) + 1
        block = np.ones((6, 5, 4), dtype=np.uint16)
        block[2:4, 1:3, 1:3] = 2
        planes = np.ones((6, 5, 4), dtype=np.uint16)
        planes[[1, 4]] = 2
        for name, matrix, k2 in (('seeded', seeded, 1.0), ('zero block', block, 0.0), ('two slabs', planes, 0.0)):
            ws = puma.Workspace.from_array(matrix)
            cond_map = puma.IsotropicConductivityMap()
            cond_map.add_material((1, 1), 10.0 if name == 'seeded' else 1.0)
            cond_map.add_material((2, 2), k2)
            for direction in ('x', 'y'):
                with self.subTest(case=name, direction=direction):
                    k_direct = puma.compute_thermal_conductivity(ws, cond_map, direction, 'p', method='fe',
                                                                 solver_type='direct', display_iter=False)[0]
                    k_cg = puma.compute_thermal_conductivity(ws, cond_map, direction, 'p', method='fe',
                                                             solver_type='cg', tolerance=1e-12,
                                                             display_iter=False)[0]
                    np.testing.assert_allclose(k_direct, k_cg, rtol=0, atol=1e-9)

        # a singular tensor leaves modes no gauge fixes: rejected, cg solves it
        ws = puma.Workspace.from_shape_value((3, 3, 3), 1)
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material((1, 1), 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        with self.assertRaisesRegex(Exception, 'near-singular conductivity tensor'):
            puma.compute_thermal_conductivity(ws, cond_map, 'x', 'p', method='fe', solver_type='direct',
                                              display_iter=False)
        k_cg = puma.compute_thermal_conductivity(ws, cond_map, 'x', 'p', method='fe', solver_type='cg',
                                                 tolerance=1e-12, display_iter=False)[0]
        np.testing.assert_allclose(k_cg, [1.0, 0.0, 0.0], rtol=0, atol=1e-9)


class TestCrossSolverConsistency(unittest.TestCase):

    def test_isotropic_map_all_methods(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        ws[5:, :, :] = 2
        iso_map = puma.IsotropicConductivityMap()
        iso_map.add_material((1, 1), 10)
        iso_map.add_material((2, 2), 1)
        keff_fv, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), iso_map, 'x', 'p', solver_type='direct', method='fv')
        keff_fe, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), iso_map, 'x', 'p', solver_type='direct', method='fe')
        keff_mpfa, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), iso_map, 'x', 'p', solver_type='direct', method='fv-mpfa')
        np.testing.assert_almost_equal(keff_fv[0], keff_fe[0], decimal=4,
                                       err_msg='FV vs FE')
        np.testing.assert_almost_equal(keff_fv[0], keff_mpfa[0], decimal=4,
                                       err_msg='FV vs MPFA')

    def test_laminate_against_exact_analytical(self):
        aniso_map = puma.AnisotropicConductivityMap()
        aniso_map.add_material((1, 1), 10, 5, 8, 0, 0, 0)
        aniso_map.add_material((2, 2), 2, 7, 3, 0, 0, 0)
        kx_exact = 2 * 10 * 2 / (10 + 2)  # Reuss (series)
        ky_exact = (5 + 7) / 2             # Voigt (parallel)
        kz_exact = (8 + 3) / 2             # Voigt (parallel)
        for method, rtol in [('fe', 1e-10), ('fv', 1e-10)]:
            keff = np.zeros(3)
            for i, d in enumerate(['x', 'y', 'z']):
                ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
                ws[5:, :, :] = 2
                k, _, _ = puma.compute_thermal_conductivity(
                    ws, aniso_map, d, 'p', solver_type='direct', method=method)
                keff[i] = k[i]
            np.testing.assert_allclose(keff, [kx_exact, ky_exact, kz_exact], rtol=rtol,
                                       err_msg=f"method='{method}'")

    def test_fv_periodic_affine_laminate_exactness(self):
        # direction-'p' is the affine-periodic ensemble: the coupled
        # two-phase x-laminate must reproduce the exact mixed-form periodic
        # tensor, symmetrically, and the iso laminates their series/parallel
        # values
        K1 = np.array([[5.0, 0.8, 0.4], [0.8, 3.0, 0.3], [0.4, 0.3, 2.0]])
        K2 = np.array([[1.2, -0.15, 0.1], [-0.15, 0.7, -0.05], [0.1, -0.05, 0.4]])
        a = np.array([K[0, 0] for K in (K1, K2)])
        b = np.array([K[0, 1:] for K in (K1, K2)])
        C = np.array([K[1:, 1:] for K in (K1, K2)])
        a_eff = 1.0 / np.mean(1.0 / a)
        boa = np.mean(b / a[:, None], axis=0)
        KE = np.zeros((3, 3))
        KE[0, 0] = a_eff
        KE[0, 1:] = KE[1:, 0] = a_eff * boa
        KE[1:, 1:] = np.mean(C - np.einsum('pi,pj->pij', b, b) / a[:, None, None],
                             axis=0) + a_eff * np.outer(boa, boa)

        ws = puma.Workspace.from_shape_value((8, 4, 4), 1)
        ws.matrix[4:] = 2
        ws.voxel_length = 1.0
        cmap = puma.AnisotropicConductivityMap()
        for label, K in ((1, K1), (2, K2)):
            cmap.add_material((label, label), K[0, 0], K[1, 1], K[2, 2],
                              K[0, 1], K[0, 2], K[1, 2])
        KP = np.zeros((3, 3))
        for col, d in enumerate(('x', 'y', 'z')):
            KP[:, col] = puma.compute_thermal_conductivity(
                ws, cmap, d, 'p', solver_type='direct', method='fv-mpfa',
                display_iter=False)[0]
        self.assertLess(np.abs(KP - KE).max() / np.abs(KE).max(), 1e-10)
        self.assertLess(np.linalg.norm(KP - KP.T) / np.linalg.norm(KP), 1e-10)

        imap = puma.IsotropicConductivityMap()
        imap.add_material((1, 1), 10.0)
        imap.add_material((2, 2), 1.0)
        kx, _, _ = puma.compute_thermal_conductivity(
            ws, imap, 'x', 'p', solver_type='direct', method='fv', display_iter=False)
        ky, _, _ = puma.compute_thermal_conductivity(
            ws, imap, 'y', 'p', solver_type='direct', method='fv', display_iter=False)
        np.testing.assert_allclose(kx[0], 2 * 10.0 / 11.0, rtol=1e-12)
        np.testing.assert_allclose(ky[1], 5.5, rtol=1e-12)

    def test_fv_periodic_independent_rhs(self):
        # the affine load must equal b = -A g - (seam jumps) rebuilt from the
        # assembled operator alone, with seam entries identified by their
        # wrap distance; gauge rows are the ones without off-diagonals
        from pumapy.physics_models.finite_volume.mpfa_conductivity import AnisotropicConductivity
        import contextlib
        import io

        rng = np.random.default_rng(4712)
        mat = (rng.random((6, 5, 4)) < 0.5).astype(np.uint16) + 1
        ws = puma.Workspace.from_array(mat)
        ws.voxel_length = 1.0
        cmap = puma.AnisotropicConductivityMap()
        cmap.add_material((1, 1), 5.0, 3.0, 2.0, 0.8, 0.4, 0.3)
        cmap.add_isotropic_material((2, 2), 1.0)
        imap = puma.IsotropicConductivityMap()
        imap.add_material((1, 1), 10.0)
        imap.add_material((2, 2), 1.0)

        def rhs_error(amat, bvec, len_x, len_y, len_z):
            A = amat.tocoo()
            n = len_x * len_y * len_z
            g = np.tile((np.arange(len_x) + 0.5) / len_x, len_y * len_z)
            corr = np.zeros(n)
            i_row = A.row % len_x
            i_col = A.col % len_x
            west = (i_row - i_col) == -(len_x - 1)
            east = (i_col - i_row) == -(len_x - 1)
            np.add.at(corr, A.row[west], -A.data[west])
            np.add.at(corr, A.row[east], A.data[east])
            b = -(amat @ g) - corr
            prod = bvec.toarray().ravel() if hasattr(bvec, 'toarray') else np.asarray(bvec)
            offdiag = np.zeros(n, dtype=np.int64)
            np.add.at(offdiag, A.row[A.row != A.col], 1)
            free = offdiag > 0
            return np.abs(prod[free] - b[free]).max() / np.abs(b[free]).max()

        solver = AnisotropicConductivity(ws.copy(), cmap, 'x', 'p', None,
                                         1e-9, 10000, 'direct', False)
        solver.error_check()
        with contextlib.redirect_stdout(io.StringIO()):
            solver.initialize()
            solver.assemble_matrices()
        self.assertLess(rhs_error(solver.Amat, solver.bvec, solver.len_x,
                                  solver.len_y, solver.len_z), 1e-12)

        iso = IsotropicConductivity(ws.copy(), imap, 'x', 'p', None,
                                    1e-9, 10000, 'direct', False, False)
        iso.error_check()
        with contextlib.redirect_stdout(io.StringIO()):
            iso.initialize()
            iso.assemble_bvector()
            iso.assemble_Amatrix()
        self.assertLess(rhs_error(iso.Amat, iso.bvec, iso.len_x,
                                  iso.len_y, iso.len_z), 1e-12)

    def test_fv_periodic_zero_phase_component_gauges(self):
        # zero-conductivity matrix with one channel wrapping through the
        # periodic x faces and one disconnected finite component: each
        # conducting component gets exactly one gauge pin, keff is the exact
        # area-fraction value on every route, and a cyclic translation moves
        # the fields with the material
        mat = np.full((6, 5, 4), 2, dtype=np.uint16)
        mat[:, 1, 1] = 1
        mat[2:4, 3, 2] = 1
        ws = puma.Workspace.from_array(mat)
        ws.voxel_length = 1.0
        imap = puma.IsotropicConductivityMap()
        imap.add_material((1, 1), 1.0)
        imap.add_material((2, 2), 0.0)
        exact = 1.0 / (5 * 4)
        keff_ref = None
        q_ref = None
        for kw in (dict(solver_type='direct'),
                   dict(solver_type='bicgstab', tolerance=1e-10, matrix_free=False),
                   dict(solver_type='cg', tolerance=1e-10, matrix_free=True)):
            keff, T, q = puma.compute_thermal_conductivity(
                ws, imap, 'x', 'p', method='fv', display_iter=False, **kw)
            self.assertTrue(np.all(np.isfinite(T)) and np.all(np.isfinite(q)))
            np.testing.assert_allclose(keff[0], exact, rtol=1e-8)
            if keff_ref is None:
                keff_ref, q_ref = np.asarray(keff), q.copy()
        ws2 = puma.Workspace.from_array(np.roll(mat, 2, axis=0))
        ws2.voxel_length = 1.0
        keff2, _, q2 = puma.compute_thermal_conductivity(
            ws2, imap, 'x', 'p', solver_type='direct', method='fv', display_iter=False)
        np.testing.assert_allclose(keff2, keff_ref, rtol=0, atol=1e-12)
        np.testing.assert_allclose(q2, np.roll(q_ref, 2, axis=0), rtol=0, atol=1e-12)

    def test_palindromic_laminate_symmetric_vs_periodic(self):
        # palindromic z-laminate: in-plane loading is exact for both
        # ensembles (uniform gradient), so 'p' == 's'; through-layer the
        # ensembles legitimately differ at finite N: the wrapped palindrome
        # is the half-half laminate, so 'p' gives the exact continuum
        # series value while 's' keeps its finite-plate sandwich value
        ws = puma.Workspace.from_shape_value((12, 12, 12), 1)
        ws[:, :, 3:9] = 2
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 10)
        cond_map.add_material((2, 2), 1)
        for d in ['x', 'y']:
            keff_p, _, _ = puma.compute_thermal_conductivity(
                ws.copy(), cond_map, d, 'p', solver_type='direct', method='fv')
            keff_s, _, _ = puma.compute_thermal_conductivity(
                ws.copy(), cond_map, d, 's', solver_type='direct', method='fv')
            np.testing.assert_allclose(keff_p, keff_s, atol=1e-10,
                                       err_msg=f"direction='{d}'")
        keff_p, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'z', 'p', solver_type='direct', method='fv')
        keff_s, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'z', 's', solver_type='direct', method='fv')
        np.testing.assert_allclose(keff_p[2], 2 * 10 * 1 / 11.0, rtol=1e-12)
        np.testing.assert_allclose(keff_s[2], 22.0 / 13.0, rtol=1e-12)


class TestIterativeTolerance(unittest.TestCase):

    def test_fe_cg_respects_tolerance(self):
        """FE CG with tol=1e-8 should match direct to better than 1e-8."""
        ws = puma.Workspace.from_shape_value((15, 15, 15), 1)
        ws[7:, :, :] = 2
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material((1, 1), 100, 100, 100, 0, 0, 0)
        cond_map.add_material((2, 2), 1, 1, 1, 0, 0, 0)
        keff_ref, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'x', 'p', solver_type='direct', display_iter=False, method='fe')
        keff_cg, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'x', 'p', solver_type='cg', tolerance=1e-8, display_iter=False, method='fe')
        np.testing.assert_allclose(keff_cg, keff_ref, rtol=1e-8, atol=1e-12)

    def test_fv_iso_bicgstab_respects_tolerance(self):
        """FV isotropic BiCGSTAB with tol=1e-9 should match direct to better than 1e-8."""
        # the affine-periodic residual understates the keff error by about a
        # decade on this fixture, so the request sits a decade below the acceptance
        ws = puma.Workspace.from_shape_value((15, 15, 15), 1)
        ws[7:, :, :] = 2
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 100)
        cond_map.add_material((2, 2), 1)
        keff_ref, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'x', 'p', solver_type='direct', display_iter=False)
        keff_bicg, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'x', 'p', solver_type='bicgstab', tolerance=1e-9, display_iter=False)
        np.testing.assert_allclose(keff_bicg, keff_ref, rtol=1e-8, atol=1e-12)

    def test_fv_mpfa_bicgstab_respects_tolerance(self):
        """FV MPFA BiCGSTAB agrees with the direct solve on a layered medium."""
        ws = puma.Workspace.from_shape_value((15, 15, 15), 1)
        ws[7:, :, :] = 2
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material((1, 1), 100, 100, 100, 0, 0, 0)
        cond_map.add_material((2, 2), 1, 1, 1, 0, 0, 0)
        keff_ref, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'x', 'p', solver_type='direct', display_iter=False, method='fv-mpfa')
        keff_bicg, _, _ = puma.compute_thermal_conductivity(
            ws.copy(), cond_map, 'x', 'p', solver_type='bicgstab', tolerance=1e-9, display_iter=False, method='fv-mpfa')
        np.testing.assert_allclose(keff_bicg, keff_ref, rtol=1e-8, atol=1e-12)


class TestAllDirections(unittest.TestCase):
    # direction='all' runs the single-direction solves in turn, under one memory estimate that adds the fields
    # kept from the earlier directions

    @classmethod
    def setUpClass(cls):
        cls.ws = puma.Workspace.from_array(np.random.default_rng(3).integers(1, 3, (8, 7, 6)).astype(np.uint16))
        cls.iso_map = puma.IsotropicConductivityMap()
        cls.iso_map.add_material((1, 1), 1)
        cls.iso_map.add_material((2, 2), 7)
        cls.aniso_map = puma.AnisotropicConductivityMap()
        cls.aniso_map.add_material((1, 1), 1, 2, 3, 0.1, 0.2, 0.3)
        cls.aniso_map.add_material((2, 2), 5, 4, 6, 0, 0, 0)

    def test_matches_single_directions(self):
        for cond_map, method in ((self.iso_map, 'fv'), (self.aniso_map, 'fv'), (self.aniso_map, 'fe')):
            keff, T, q = puma.compute_thermal_conductivity(self.ws, cond_map, 'all', method=method,
                                                           display_iter=False)
            self.assertEqual((keff.shape, len(T), len(q)), ((3, 3), 3, 3))
            for i, direction in enumerate('xyz'):
                keff_i, T_i, q_i = puma.compute_thermal_conductivity(self.ws, cond_map, direction, method=method,
                                                                     display_iter=False)
                np.testing.assert_array_equal(keff[:, i], keff_i)
                np.testing.assert_array_equal(T[i], T_i)
                np.testing.assert_array_equal(q[i], q_i)

    def test_without_fields(self):
        keff, _, _ = puma.compute_thermal_conductivity(self.ws, self.iso_map, 'all', display_iter=False)
        keff_nf, V, q = puma.compute_electrical_conductivity(self.ws, self.iso_map, 'ALL', display_iter=False,
                                                              output_fields=False)
        np.testing.assert_array_equal(keff_nf, keff)
        self.assertEqual((V, q), ((None,) * 3, (None,) * 3))
        _, T, q = puma.compute_thermal_conductivity(self.ws, self.iso_map, 'x', display_iter=False,
                                                    output_fields=False)
        self.assertTrue(T is None and q is None)

    def test_one_memory_estimate(self):
        from unittest import mock
        from pumapy.physics_models.finite_volume import isotropic_conductivity, mpfa_conductivity
        from pumapy.physics_models.finite_element import fe_conductivity
        for module, cond_map, method in ((isotropic_conductivity, self.iso_map, 'fv'),
                                         (mpfa_conductivity, self.aniso_map, 'fv'),
                                         (fe_conductivity, self.aniso_map, 'fe')):
            for fields in (True, False):
                with mock.patch.object(module, 'estimate_max_memory') as estimate:
                    puma.compute_thermal_conductivity(self.ws, cond_map, 'all', method=method, display_iter=False,
                                                      output_fields=fields)
                estimate.assert_called_once()
                kwargs = estimate.call_args.kwargs
                self.assertEqual((kwargs['directions'], kwargs['output_fields']), (3, fields))

    def test_memory_estimate_adds_kept_fields(self):
        from pumapy.utilities.generic_checks import estimate_max_memory
        shape = (20, 30, 40)
        voxels = 20 * 30 * 40
        for prop, kept, directions in (('isotropic_conductivity', 32, 3), ('anisotropic_conductivity', 32, 3),
                                       ('conductivity_fe', 32, 3), ('tortuosity', 8, 3), ('elasticity', 72, 6),
                                       ('elasticity_fe', 72, 6), ('permeability', 24, 3)):
            single = estimate_max_memory(prop, shape, 'cg')
            self.assertEqual(estimate_max_memory(prop, shape, 'cg', directions=directions),
                             single + (directions - 1) * kept * voxels)
            self.assertEqual(estimate_max_memory(prop, shape, 'cg', directions=directions, output_fields=False),
                             single)
        # the direct permeability solve takes the three loads at once: no direction waits with its fields
        self.assertEqual(estimate_max_memory('permeability', shape, 'direct', directions=3),
                         estimate_max_memory('permeability', shape, 'direct'))
        for directions in (0, 1.5, True):
            with self.assertRaisesRegex(Exception, 'directions'):
                estimate_max_memory('tortuosity', shape, directions=directions)


if __name__ == '__main__':
    unittest.main()
