import unittest
import numpy as np
import pumapy as puma
from pumapy.physics_models.finite_element.fe_elasticity import ElasticityFE
from pumapy.physics_models.finite_volume.mpsa_elasticity import Elasticity as ElasticityFV
from pumapy.physics_models.finite_volume.elasticity_utils import create_u_ivs_cy


class TestFiniteVolumeElasticity(unittest.TestCase):

    def setUp(self):
        self.X = 6
        self.Y = 4
        self.Z = 8

        self.ws_homoiso = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.elast_map_homoiso = puma.experimental.ElasticityMap()
        self.elast_map_homoiso.add_material((1, 1),
                                            1, 0.1, 0.2, 0.3, 0.4, 0.5,
                                            2, 0.6, 0.7, 0.8, 0.9,
                                            3, 0.11, 0.12, 0.13,
                                            4, 0.14, 0.15,
                                            5, 0.16,
                                            6)
        # elasticity solution tensor for homogeneous
        #    1       0.1     0.2     0.3     0.4     0.5
        #    0.1       2     0.6     0.7     0.8     0.9
        #    0.2     0.6     3       0.11    0.12    0.13
        #    0.3     0.7     0.11    4       0.14    0.15
        #    0.4     0.8     0.12    0.14    5       0.16
        #    0.5     0.9     0.13    0.15    0.16    6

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

        self.elast_matSeries = puma.experimental.ElasticityMap()
        self.elast_matSeries.add_material((1, 1),
                                          10, 0.2, 0.3, 0, 0, 0,
                                          10, 0.5, 0, 0, 0,
                                          10, 0, 0, 0,
                                          0.5, 0, 0,
                                          0.5, 0,
                                          0.5)
        self.elast_matSeries.add_material((2, 2),
                                          1, 0.2, 0.3, 0, 0, 0,
                                          1, 0.5, 0, 0, 0,
                                          1, 0, 0, 0,
                                          0.5, 0, 0,
                                          0.5, 0,
                                          0.5)
        # elasticity solution tensor for mat in series along x
        # 1.8181 0.2 0.3
        #    0.2 5.5 0.5
        #    0.3 0.5 5.5

        # elasticity solution tensor for mat in series along y
        # 5.5    0.2 0.3
        # 0.2 1.8181 0.5
        # 0.3    0.5 5.5

        # elasticity solution tensor for mat in series along z
        # 5.5 0.2    0.3
        # 0.2 5.5    0.5
        # 0.3 0.5 1.8181

    def test_homoiso_x(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_homoiso, self.elast_map_homoiso, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [1, 0.1, 0.2, 0.3, 0.4, 0.5])
        np.testing.assert_array_almost_equal(u[:, :, :, 0], self.solution_homoiso_x)

    def test_homoiso_y(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_homoiso, self.elast_map_homoiso, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.1, 2, 0.6, 0.7, 0.8, 0.9])
        np.testing.assert_array_almost_equal(u[:, :, :, 1], self.solution_homoiso_y)

    def test_homoiso_z(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_homoiso, self.elast_map_homoiso, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 0.6, 3, 0.11, 0.12, 0.13])
        np.testing.assert_array_almost_equal(u[:, :, :, 2], self.solution_homoiso_z)

    def test_matSeriesInx_x_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [1.818181818, 0.2, 0.3, 0, 0, 0])

    def test_matSeriesInx_y_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0])

    def test_matSeriesInx_z_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0])

    def test_matSeriesIny_x_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesIny, self.elast_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [5.5, 0.2, 0.3, 0, 0, 0])

    def test_matSeriesIny_y_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesIny, self.elast_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 1.818181818, 0.5, 0, 0, 0])

    def test_matSeriesIny_z_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesIny, self.elast_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0])

    def test_matSeriesInz_x_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInz, self.elast_matSeries, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [5.5, 0.2, 0.3, 0, 0, 0])

    def test_matSeriesInz_y_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInz, self.elast_matSeries, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0])

    def test_matSeriesInz_z_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInz, self.elast_matSeries, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 1.818181818, 0, 0, 0])

    def test_matSeriesInx_x_sym(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'x', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [1.818181818, 0.2, 0.3, 0, 0, 0])

    def test_matSeriesInx_y_sym(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'y', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0])

    def test_matSeriesInx_z_sym(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'z', 's', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0])

    def test_matSeriesInx_x_sym_bicgstab(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'x', 's', solver_type='bicgstab')
        np.testing.assert_array_almost_equal(Ceff, [1.818181818, 0.2, 0.3, 0, 0, 0], decimal=4)

    def test_matSeriesInx_y_sym_bicgstab(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'y', 's', solver_type='bicgstab')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0], decimal=4)

    def test_matSeriesInx_z_sym_bicgstab(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'z', 's', solver_type='bicgstab')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0], decimal=4)

    def test_symmetry(self):
        X, Y, Z = (8, 6, 4)
        ws = puma.Workspace.from_array(np.ones((X, Y, Z)))
        bc = puma.experimental.ElasticityBC(ws)

        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 10, 0.3)
        elast_map.add_isotropic_material((2, 2), 7.3, 0.23)

        # Along x
        bc.xfaces[0, :, :, 0] = -1
        bc.xfaces[1, :, :, 0] = 1
        bc.xfaces[0, :, :, [1, 2]] = 0
        bc.xfaces[1, :, :, [1, 2]] = 0

        ws[:, :int(Y/2)] = 2

        u, _, _ = puma.experimental.compute_stress_analysis(ws, elast_map, bc, side_bc='p', solver_type='direct')

        np.testing.assert_array_almost_equal(u[:int(X / 2), :, :, 0], -u[int(X / 2):, :, :, 0][::-1], decimal=4)
        np.testing.assert_array_almost_equal(u[:int(X / 2), :, :, 1],  u[int(X / 2):, :, :, 1][::-1], decimal=4)
        np.testing.assert_array_almost_equal(u[:int(X / 2), :, :, 2],  u[int(X / 2):, :, :, 2][::-1], decimal=4)

        np.testing.assert_array_almost_equal(np.array([[0.12449089, 0.037790747, 0.],
                                                       [0.37333751, 0.037078046, 0.],
                                                       [0.62206142, 0.033759017, 0.],
                                                       [0.87215540, 0.021350867, 0.]], dtype=float), u[int(X / 2):, 2, 2], decimal=7)

        # Along y
        bc = puma.experimental.ElasticityBC(ws)
        bc.yfaces[0, :, :, 1] = -1
        bc.yfaces[1, :, :, 1] = 1
        bc.yfaces[0, :, :, [0, 2]] = 0
        bc.yfaces[1, :, :, [0, 2]] = 0

        ws = puma.Workspace.from_array(np.ones((X, Y, Z)))
        ws[:int(X/2)] = 2

        u, _, _ = puma.experimental.compute_stress_analysis(ws, elast_map, bc, side_bc='p', solver_type='direct')

        np.testing.assert_array_almost_equal(u[:, :int(Y / 2), :, 0],  u[:, int(Y / 2):, :, 0][:, ::-1], decimal=4)
        np.testing.assert_array_almost_equal(u[:, :int(Y / 2), :, 1], -u[:, int(Y / 2):, :, 1][:, ::-1], decimal=4)
        np.testing.assert_array_almost_equal(u[:, :int(Y / 2), :, 2],  u[:, int(Y / 2):, :, 2][:, ::-1], decimal=4)

        # Along z
        bc = puma.experimental.ElasticityBC(ws)
        bc.zfaces[0, :, :, 2] = -1
        bc.zfaces[1, :, :, 2] = 1
        bc.zfaces[0, :, :, [0, 1]] = 0
        bc.zfaces[1, :, :, [0, 1]] = 0

        u, _, _ = puma.experimental.compute_stress_analysis(ws, elast_map, bc, side_bc='p', solver_type='direct')
        self.assertGreater(np.max(np.abs(u[..., 2])), 1e-3)

        np.testing.assert_array_almost_equal(u[:, :, :int(Z / 2), 0],  u[:, :, int(Z / 2):, 0][:, :, ::-1], decimal=4)
        np.testing.assert_array_almost_equal(u[:, :, :int(Z / 2), 1],  u[:, :, int(Z / 2):, 1][:, :, ::-1], decimal=4)
        np.testing.assert_array_almost_equal(u[:, :, :int(Z / 2), 2], -u[:, :, int(Z / 2):, 2][:, :, ::-1], decimal=4)

    def test_prescribed_affine_consistency(self):
        # a fully prescribed affine displacement (shear included) must be
        # reproduced exactly with its uniform stress state, independently of
        # side_bc; with every face prescribed side_bc has nothing left to
        # govern, so heterogeneous solves must also coincide between 'p'
        # and 's'
        nx, ny, nz = 4, 5, 6
        E0, nu = 200.0, 0.3
        mu = E0 / (2 * (1 + nu))
        lam = nu * E0 / ((1 + nu) * (1 - 2 * nu))
        M = np.array([[0.2, 0.3, 0.0],
                      [0.0, -0.1, 0.15],
                      [0.05, 0.0, 0.1]])
        c0 = np.array([0.4, -0.2, 0.1])
        eps = 0.5 * (M + M.T)
        sig = lam * np.trace(eps) * np.eye(3) + 2 * mu * eps
        s_ex = np.array([sig[0, 0], sig[1, 1], sig[2, 2]])
        t_ex = np.array([sig[1, 2], sig[0, 2], sig[0, 1]])

        def affine(x, y, z):
            return M @ np.array([x, y, z]) + c0

        def fill(bc):
            for side, x in ((0, 0.0), (1, float(nx))):
                for j in range(ny + 1):
                    for k in range(nz + 1):
                        bc.xfaces[side, j, k, :] = affine(x, float(j), float(k))
            for side, y in ((0, 0.0), (1, float(ny))):
                for i in range(nx + 1):
                    for k in range(nz + 1):
                        bc.yfaces[side, i, k, :] = affine(float(i), y, float(k))
            for side, z in ((0, 0.0), (1, float(nz))):
                for i in range(nx + 1):
                    for j in range(ny + 1):
                        bc.zfaces[side, i, j, :] = affine(float(i), float(j), z)

        u_ex = np.zeros((nx, ny, nz, 3))
        for i in range(nx):
            for j in range(ny):
                for k in range(nz):
                    u_ex[i, j, k] = affine(i + 0.5, j + 0.5, k + 0.5)

        ws = puma.Workspace.from_array(np.ones((nx, ny, nz)))
        ws.voxel_length = 1.0
        emap = puma.experimental.ElasticityMap()
        emap.add_isotropic_material((1, 1), E0, nu)
        bc = puma.experimental.ElasticityBC(ws)
        fill(bc)
        for side_bc in ('p', 's'):
            with self.subTest(side_bc=side_bc):
                u, s, t = puma.experimental.compute_stress_analysis(
                    ws, emap, bc, side_bc=side_bc, solver_type='direct')
                np.testing.assert_allclose(u, u_ex, rtol=0, atol=1e-10)
                np.testing.assert_allclose(s, np.broadcast_to(s_ex, s.shape), rtol=0, atol=1e-9)
                np.testing.assert_allclose(t, np.broadcast_to(t_ex, t.shape), rtol=0, atol=1e-9)

        # heterogeneous ensemble invariance under full prescription
        rng = np.random.default_rng(11)
        ws2 = puma.Workspace.from_array(
            (rng.random((nx, ny, nz)) < 0.5).astype(np.uint16) + 1)
        ws2.voxel_length = 1.0
        emap2 = puma.experimental.ElasticityMap()
        emap2.add_isotropic_material((1, 1), E0, nu)
        emap2.add_isotropic_material((2, 2), 20.0, 0.2)
        bc2 = puma.experimental.ElasticityBC(ws2)
        fill(bc2)
        res = {}
        for side_bc in ('p', 's'):
            res[side_bc] = puma.experimental.compute_stress_analysis(
                ws2, emap2, bc2, side_bc=side_bc, solver_type='direct')
            self.assertTrue(all(np.all(np.isfinite(f)) for f in res[side_bc]))
        for a, b in zip(res['p'], res['s']):
            np.testing.assert_allclose(a, b, rtol=0, atol=1e-11)

        # coupled 21-component material: isotropy is reflection-invariant, so
        # only a coupled tensor detects a wrongly reflected continuation
        c21 = (270., 115., 115., 6., 0., 8.,
               270., 115., 0., -4., 0.,
               270., 0., 0., 0.,
               155., 5., 0.,
               155., 3.,
               155.)
        C_eng = np.zeros((6, 6))
        C_eng[np.triu_indices(6)] = c21
        C_eng = C_eng + np.triu(C_eng, 1).T
        C_eng[[3, 4, 5], [3, 4, 5]] /= 2.0
        eps_eng = np.array([M[0, 0], M[1, 1], M[2, 2],
                            M[1, 2] + M[2, 1], M[0, 2] + M[2, 0], M[0, 1] + M[1, 0]])
        sig = C_eng @ eps_eng
        ws3 = puma.Workspace.from_array(np.ones((nx, ny, nz)))
        ws3.voxel_length = 1.0
        emap3 = puma.experimental.ElasticityMap()
        emap3.add_material((1, 1), *c21)
        bc3 = puma.experimental.ElasticityBC(ws3)
        fill(bc3)
        for side_bc in ('p', 's'):
            with self.subTest(material='coupled21', side_bc=side_bc):
                u, s, t = puma.experimental.compute_stress_analysis(
                    ws3, emap3, bc3, side_bc=side_bc, solver_type='direct')
                np.testing.assert_allclose(u, u_ex, rtol=0, atol=1e-10)
                np.testing.assert_allclose(s, np.broadcast_to(sig[:3], s.shape), rtol=0, atol=1e-8)
                np.testing.assert_allclose(t, np.broadcast_to(sig[3:], t.shape), rtol=0, atol=1e-8)

        # oblique oriented TI: exact affine field under both modes and
        # equivalent to the same rotated tensor through the explicit route
        from pumapy.physics_models.utils.local_tensors import (
            ti_params_to_c6_engineering, rotate_c6_engineering_batch)
        o = np.array([1.0, 2.0, 3.0]) / np.sqrt(14.0)
        ws4 = puma.Workspace.from_shape_value_vector((nx, ny, nz), 1, tuple(o))
        ws4.voxel_length = 1.0
        emap4 = puma.experimental.ElasticityMap()
        emap4.add_material_to_orient((1, 1), 230.0, 85.0, 0.21, 0.31, 44.0)
        bc4 = puma.experimental.ElasticityBC(ws4)
        fill(bc4)
        res_o = {}
        for side_bc in ('p', 's'):
            with self.subTest(material='orientedTI', side_bc=side_bc):
                u, s, t = puma.experimental.compute_stress_analysis(
                    ws4, emap4, bc4, side_bc=side_bc, solver_type='direct')
                np.testing.assert_allclose(u, u_ex, rtol=0, atol=1e-10)
                res_o[side_bc] = (u, s, t)
        c6 = rotate_c6_engineering_batch(
            ti_params_to_c6_engineering(230.0, 85.0, 0.21, 0.31, 44.0),
            o[np.newaxis])[0]
        c6[[3, 4, 5], [3, 4, 5]] *= 2.0
        ws5 = puma.Workspace.from_shape_value((nx, ny, nz), 1)
        ws5.voxel_length = 1.0
        emap5 = puma.experimental.ElasticityMap()
        emap5.add_material((1, 1), *c6[np.triu_indices(6)])
        ue, se, te = puma.experimental.compute_stress_analysis(
            ws5, emap5, bc4, side_bc='p', solver_type='direct')
        for side_bc in ('p', 's'):
            for a, b in zip(res_o[side_bc], (ue, se, te)):
                np.testing.assert_allclose(a, b, rtol=0, atol=1e-9)

        # heterogeneous coupled media under full prescription: side_bc must
        # still not matter
        ws6 = puma.Workspace.from_array(
            (rng.random((nx, ny, nz)) < 0.5).astype(np.uint16) + 1)
        ws6.voxel_length = 1.0
        emap6 = puma.experimental.ElasticityMap()
        emap6.add_material((1, 1), *c21)
        emap6.add_material((2, 2), *tuple(0.27 * v for v in c21))
        res6 = {}
        for side_bc in ('p', 's'):
            res6[side_bc] = puma.experimental.compute_stress_analysis(
                ws6, emap6, bc3, side_bc=side_bc, solver_type='direct')
        for a, b in zip(res6['p'], res6['s']):
            np.testing.assert_allclose(a, b, rtol=0, atol=1e-11)

        # one prescribed vertex must switch the continuation of exactly one
        # ghost cell (the corner it determines), never a whole face plane
        ws7 = puma.Workspace.from_array(np.ones((nx, ny, nz)))
        ws7.voxel_length = 1.0
        bc7 = puma.experimental.ElasticityBC(ws7)
        bc7.xfaces[0, 0, 0, 1] = 0.5
        solver = ElasticityFV(ws7, emap, '', 'p', 1e-8, 100, 'direct', False,
                              dirichlet_bc=bc7)
        solver.error_check()
        solver.initialize()
        self.assertEqual(int(solver._presc_shell.sum()), 1)

    def test_tensor_rotation_x(self):
        ws = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        ws.set(orientation_value=(1, 0, 0))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [14.33251433, 9.41850942, 9.41850942, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [9.41850942, 28.16732817, 12.78271278, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [9.41850942, 12.78271278, 28.16732817, 0, 0, 0], decimal=7)

    def test_tensor_rotation_y(self):
        ws = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        ws.set(orientation_value=(0, 1, 0))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [28.167328167328126, 9.418509418509416, 12.782712782712776, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [9.418509418509423, 14.33251433251433, 9.418509418509421, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [12.78271278271278, 9.418509418509414, 28.16732816732822, 0, 0, 0], decimal=7)

    def test_tensor_rotation_z(self):
        ws = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        ws.set(orientation_value=(0, 0, 1))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [28.167328167328208, 12.782712782712784, 9.418509418509416, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'y', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [12.782712782712778, 28.167328167328137, 9.418509418509416, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'z', 'p', solver_type='direct')
        np.testing.assert_array_almost_equal(Ceff, [9.418509418509425, 9.418509418509425, 14.33251433251433, 0, 0, 0], decimal=7)

    def test_coupled_and_oblique_patch_round_trip(self):
        """Homogeneous patches must reproduce their input stiffness exactly.

        A coupled 21-component material must round-trip PuMA's storage
        convention (engineering couplings, 2G shear diagonal) in all six
        loading directions, and an obliquely oriented TI material must match
        the exactly rotated tensor, pinned here independently of the
        solver's rotation helpers.
        """
        dirs = ['x', 'y', 'z', 'yz', 'xz', 'xy']

        lam = 200.0 * 0.3 / ((1 + 0.3) * (1 - 2 * 0.3))
        mu = 200.0 / (2 * (1 + 0.3))
        C_sto = np.zeros((6, 6))
        C_sto[:3, :3] = lam
        C_sto[np.arange(3), np.arange(3)] = lam + 2 * mu
        C_sto[np.arange(3, 6), np.arange(3, 6)] = 2 * mu
        C_sto[0, 3] = C_sto[3, 0] = 5.0
        C_sto[3, 4] = C_sto[4, 3] = 3.0
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material((1, 1), *[float(v) for v in C_sto[np.triu_indices(6)]])
        got = np.zeros((6, 6))
        for i, d in enumerate(dirs):
            ws = puma.Workspace.from_shape_value((6, 6, 6), 1)
            vox = ws.voxel_length
            Ceff, u, s, t = puma.experimental.compute_elasticity(
                ws, elast_map, d, 'p', solver_type='direct', display_iter=False, method='fv')
            self.assertTrue(np.all(np.isfinite(np.asarray(Ceff, dtype=float))))
            got[:, i] = Ceff
            if d == 'yz':
                # returned stress fields in physical engineering units:
                # sigma_xx = C14 gamma, tau_yz = G gamma, tau_xz = C45 gamma
                gamma = 2.0 / (6 * vox)
                np.testing.assert_allclose(s[..., 0].mean(), 5.0 * gamma, rtol=1e-9)
                np.testing.assert_allclose(t[..., 0].mean(), mu * gamma, rtol=1e-9)
                np.testing.assert_allclose(t[..., 1].mean(), 3.0 * gamma, rtol=1e-9)
        np.testing.assert_allclose(got, C_sto, rtol=1e-12, atol=1e-10)

        # TI(E_a=100, E_t=10, nu_a=0.2, nu_t=0.3, G_a=5) rotated onto
        # (1,1,1)/sqrt(3), in the storage convention
        expected = np.array([
            [21.88923472160465, 12.658465490835436, 12.658465490835436, 9.442221234128745, 10.21145200335951, 10.21145200335951],
            [12.658465490835436, 21.88923472160468, 12.65846549083543, 10.211452003359522, 9.44222123412875, 10.211452003359522],
            [12.658465490835434, 12.65846549083543, 21.889234721604677, 10.211452003359522, 10.211452003359522, 9.44222123412875],
            [9.442221234128745, 10.21145200335952, 10.21145200335952, 28.441282545328793, 9.989872041895165, 9.989872041895165],
            [10.21145200335951, 9.44222123412875, 10.21145200335952, 9.989872041895165, 28.441282545328775, 9.989872041895158],
            [10.211452003359511, 10.21145200335952, 9.44222123412875, 9.989872041895163, 9.989872041895158, 28.44128254532878]])
        ori_map = puma.experimental.ElasticityMap()
        ori_map.add_material_to_orient((1, 1), 100.0, 10.0, 0.2, 0.3, 5.0)
        direction = (1 / np.sqrt(3.0),) * 3
        got = np.zeros((6, 6))
        for i, d in enumerate(dirs):
            ws = puma.Workspace.from_shape_value_vector((6, 6, 6), 1, direction)
            Ceff, _, _, _ = puma.experimental.compute_elasticity(
                ws, ori_map, d, 'p', solver_type='direct', display_iter=False, method='fv')
            self.assertTrue(np.all(np.isfinite(np.asarray(Ceff, dtype=float))))
            got[:, i] = Ceff
        np.testing.assert_allclose(got, expected, rtol=1e-11, atol=1e-10)

    def test_mpsa_symmetric_ghost_tensor_mirroring(self):
        """The oriented and explicit input routes must agree under 's'.

        Under symmetric BCs the ghost cells are mirror images: oriented
        materials inherit the reflection through the orientation pad, and
        explicit 21-component materials must carry the reflected tensor
        M C M^T. The same homogeneous oblique TI material entered both
        ways must therefore produce identical results under both side BCs.
        """
        from pumapy.physics_models.utils.local_tensors import (
            ti_params_to_c6_engineering, rotate_c6_engineering_batch)
        ti = (200.0, 80.0, 0.25, 0.35, 40.0)
        o = np.array([0.5, 0.5, np.sqrt(0.5)])
        o = o / np.linalg.norm(o)
        c6 = rotate_c6_engineering_batch(ti_params_to_c6_engineering(*ti), o[np.newaxis, :])[0]
        c6[[3, 4, 5], [3, 4, 5]] *= 2.0
        storage = [float(v) for v in c6[np.triu_indices(6)]]
        for bc in ('p', 's'):
            for d in ('x', 'y', 'z', 'yz', 'xz', 'xy'):
                with self.subTest(bc=bc, d=d):
                    ws = puma.Workspace.from_shape_value_vector((6, 6, 6), 1, tuple(o))
                    em = puma.experimental.ElasticityMap()
                    em.add_material_to_orient((1, 1), *ti)
                    co, _, _, _ = puma.experimental.compute_elasticity(
                        ws, em, d, bc, solver_type='direct', display_iter=False, method='fv')
                    ws = puma.Workspace.from_shape_value((6, 6, 6), 1)
                    em = puma.experimental.ElasticityMap()
                    em.add_material((1, 1), *storage)
                    ct, _, _, _ = puma.experimental.compute_elasticity(
                        ws, em, d, bc, solver_type='direct', display_iter=False, method='fv')
                    np.testing.assert_allclose(
                        np.asarray(ct, dtype=float), np.asarray(co, dtype=float),
                        rtol=1e-8, err_msg="route mismatch bc='{}' d='{}'".format(bc, d))

        # mixed media: the reflection applies only to explicit values, so a
        # two-phase fixture with the anisotropic phase entered through either
        # route (isotropic second phase identical in both) must also agree
        for bc, d in (('s', 'x'), ('s', 'xz')):
            with self.subTest(mixed=True, bc=bc, d=d):
                ws = puma.Workspace.from_shape_value_vector((6, 6, 6), 1, tuple(o))
                ws[:, 3:, :] = 2
                em = puma.experimental.ElasticityMap()
                em.add_material_to_orient((1, 1), *ti)
                em.add_isotropic_material((2, 2), 5.0, 0.3)
                co, _, _, _ = puma.experimental.compute_elasticity(
                    ws, em, d, bc, solver_type='direct', display_iter=False, method='fv')
                ws = puma.Workspace.from_shape_value((6, 6, 6), 1)
                ws[:, 3:, :] = 2
                em = puma.experimental.ElasticityMap()
                em.add_material((1, 1), *storage)
                em.add_isotropic_material((2, 2), 5.0, 0.3)
                ct, _, _, _ = puma.experimental.compute_elasticity(
                    ws, em, d, bc, solver_type='direct', display_iter=False, method='fv')
                np.testing.assert_allclose(
                    np.asarray(ct, dtype=float), np.asarray(co, dtype=float),
                    rtol=1e-8, err_msg="mixed-media route mismatch bc='{}' d='{}'".format(bc, d))

    def test_mpsa_affine_periodic_load_consistency(self):
        """The direction-'p' load must be the affine-periodic lifting.

        Trigger-class fixture (heterogeneous fully coupled media reaching
        the loaded boundary layers): the production right-hand side must
        equal the raw divergence stencils evaluated on the affinely
        continued (unwrapped) displacement, its pre-gauge translation
        resultants must vanish (the system is compatible), and direct and
        iterative solves must agree on finite results. The reference
        enumerates the 81 stencil slots as three (k, j, i) offset blocks
        independently of the production seam-slot lists.
        """
        shape = (3, 4, 5)
        labels = np.indices(shape).sum(axis=0) % 3 + 1
        rng = np.random.default_rng(11)
        q = rng.normal(size=(6, 6))
        c_a = q.T @ q + np.diag([15.0, 18.0, 21.0, 11.0, 13.0, 17.0])
        c_a *= 100.0 / np.max(np.abs(c_a))
        rng = np.random.default_rng(22)
        q = rng.normal(size=(6, 6))
        c_b = q.T @ q + np.diag([15.0, 18.0, 21.0, 11.0, 13.0, 17.0])
        c_b *= 37.0 / np.max(np.abs(c_b))

        def emap():
            em = puma.experimental.ElasticityMap()
            em.add_material((1, 1), *[float(v) for v in c_a[np.triu_indices(6)]])
            em.add_material((2, 2), *[float(v) for v in c_b[np.triu_indices(6)]])
            em.add_isotropic_material((3, 3), 9.0, 0.22)
            return em

        from pumapy.physics_models.finite_volume.mpxa_matrices import div_Eu_mpsa
        offsets = [(comp, di, dj, dk) for comp in range(3)
                   for dk in range(-1, 2) for dj in range(-1, 2) for di in range(-1, 2)]

        for d in ('x', 'xy'):
            ws = puma.Workspace.from_array(labels.astype(np.uint16))
            solver = ElasticityFV(ws, emap(), d, 'p', 1e-10, 100000, 'direct', False, None)
            solver.error_check()
            solver.initialize()
            solver.assemble_matrices()
            got = np.asarray(solver.bvec.toarray()).ravel()

            ws = puma.Workspace.from_array(labels.astype(np.uint16))
            solver = ElasticityFV(ws, emap(), d, 'p', 1e-10, 100000, 'direct', False, None)
            solver.error_check()
            solver.initialize()
            solver.initialize_mpsa()
            nx, ny, nz = solver.len_x, solver.len_y, solver.len_z
            n = nx * ny * nz
            ref = np.zeros(3 * n)
            for i in range(nx):
                solver.compute_Cmat(1, i + 2)
                solver.compute_transmissibility(1, i)
                layer = div_Eu_mpsa(
                    solver.Eu[0, :-1, :-1], solver.Eu[1, :-1, :-1],
                    solver.Eu[0, 1:, :-1], solver.Eu[1, 1:, :-1],
                    solver.Eu[0, :-1, 1:], solver.Eu[1, :-1, 1:],
                    solver.Eu[0, 1:, 1:], solver.Eu[1, 1:, 1:]).transpose((2, 3, 0, 1))
                for j in range(ny):
                    for k in range(nz):
                        cell = i + nx * (j + ny * k)
                        for rc in range(3):
                            total = 0.0
                            for slot, (cc, di, dj, _dk) in enumerate(offsets):
                                if d == 'x':
                                    g = (i + di + 0.5) / nx if cc == 0 else 0.0
                                else:
                                    half_g = 0.5 * (1.0 / nx + 1.0 / ny)
                                    if cc == 0:
                                        g = half_g * (j + dj + 0.5)
                                    elif cc == 1:
                                        g = half_g * (i + di + 0.5)
                                    else:
                                        g = 0.0
                                total += layer[j, k, rc, slot] * g
                            ref[rc * n + cell] = -total
                solver.Eu[0] = solver.Eu[1]
                solver.Ed[0] = solver.Ed[1]
                solver.Cmat[0] = solver.Cmat[1]

            resultants = np.array([ref[c * n:(c + 1) * n].sum() for c in range(3)])
            self.assertLess(np.max(np.abs(resultants)) / np.linalg.norm(ref), 2e-13,
                            "pre-gauge translation resultants must vanish (d='{}')".format(d))
            ref[[0, n, 2 * n]] = 0.0
            np.testing.assert_allclose(got, ref, rtol=2e-13, atol=2e-12 * np.max(np.abs(ref)),
                                       err_msg="production load != affine lifting (d='{}')".format(d))

            ws = puma.Workspace.from_array(labels.astype(np.uint16))
            Cd, _, _, _ = puma.experimental.compute_elasticity(
                ws, emap(), d, 'p', solver_type='direct', display_iter=False, method='fv')
            ws = puma.Workspace.from_array(labels.astype(np.uint16))
            Ci, _, s, t = puma.experimental.compute_elasticity(
                ws, emap(), d, 'p', tolerance=1e-10, maxiter=100000,
                solver_type='bicgstab', display_iter=False, method='fv')
            self.assertTrue(np.all(np.isfinite(s)) and np.all(np.isfinite(t)))
            np.testing.assert_allclose(np.asarray(Ci, dtype=float), np.asarray(Cd, dtype=float),
                                       rtol=1e-6, atol=1e-9,
                                       err_msg="direct vs iterative (d='{}')".format(d))

    def test_mpsa_heterogeneous_cross_shear_interface(self):
        """Interface tractions must vanish for an exact two-phase shear field.

        Two positive-definite phases whose only difference is the sign of the
        C45 coupling meet at a flat interface. The displacement-continuous
        exact field has zero cross-shear traction on the interface faces in
        both phases, which holds only if every interaction-volume operator
        contracts the cross-shear couplings with the engineering shear.
        Checked for a y-normal interface (y-face z-component rows) and an
        x-normal interface (x-face z-component rows).
        """
        def block_material(c45):
            c6 = np.zeros((6, 6))
            c6[:3, :3] = np.diag([30.0, 31.0, 32.0])
            c6[3:, 3:] = np.array([[9.0, c45, 0.0], [c45, 8.0, 0.0], [0.0, 0.0, 10.0]])
            c6[[3, 4, 5], [3, 4, 5]] *= 2.0
            return c6

        n = 6
        for normal, rows in (('y', [14, 17, 20, 23]), ('x', [2, 5, 8, 11])):
            ws = puma.Workspace.from_shape_value((n, n, n), 1)
            if normal == 'y':
                ws[:, n // 2:, :] = 2
            else:
                ws[n // 2:, :, :] = 2
            elast_map = puma.experimental.ElasticityMap()
            elast_map.add_material((1, 1), *[float(v) for v in block_material(3.0)[np.triu_indices(6)]])
            elast_map.add_material((2, 2), *[float(v) for v in block_material(-3.0)[np.triu_indices(6)]])
            solver = ElasticityFV(ws, elast_map, 'x', 'p', 1e-10, 1000, 'direct', False, None)
            solver.error_check()
            solver.initialize()
            solver.initialize_mpsa()
            i_cv = n // 2
            for step in range(i_cv + 1):
                solver.compute_Cmat(1, step + 2)
                solver.compute_transmissibility(1, step)
                if step == i_cv:
                    break
                solver.Eu[0] = solver.Eu[1]
                solver.Ed[0] = solver.Ed[1]
                solver.Cmat[0] = solver.Cmat[1]

            x, y, z = np.meshgrid(np.arange(n) + 0.5, np.arange(n) + 0.5,
                                  np.arange(n) + 0.5, indexing='ij')
            u = np.zeros((n, n, n, 3))
            if normal == 'y':
                # gamma_xz = 1, gamma_yz = -+ C45/C44 per phase -> tau_yz = 0
                u[..., 0] = z
                u[..., 2] = np.where(y < n // 2, -(y - n // 2) / 3.0, (y - n // 2) / 3.0)
            else:
                # gamma_yz = 1, gamma_xz = -+ C45/C55 per phase -> tau_xz = 0
                u[..., 1] = z
                u[..., 2] = np.where(x < n // 2, -(x - n // 2) * 3.0 / 8.0, (x - n // 2) * 3.0 / 8.0)
            solver.u = u
            bufs = np.zeros((8, solver.len_y, solver.len_z, 24))
            uf = np.zeros(81)
            create_u_ivs_cy(solver.u, uf, i_cv, solver.len_x, solver.len_y, solver.len_z,
                            solver.len_xyz, solver.side_bc, *bufs)
            traction = (solver.Eu[0, n // 2, n // 2] @ bufs[0, n // 2, n // 2]
                        + solver.Ed[0, n // 2, n // 2, :, 0])
            np.testing.assert_allclose(traction[rows], 0.0, atol=1e-10,
                                       err_msg="normal='{}'".format(normal))

    def test_mpsa_transverse_offset_indexing(self):
        # periodic results must be invariant under cyclic material
        # translation; ny = 128 makes vertex 127 interior, the smallest
        # size where the transverse offset addition must not wrap
        ix, iy, iz = np.indices((3, 128, 5))
        values = (1 + ((3 * ix + 7 * iz + (iy // 2) + (iy // 3)) % 2)).astype(np.uint16)
        emap = puma.experimental.ElasticityMap()
        emap.add_isotropic_material((1, 1), 100.0, 0.23)
        emap.add_isotropic_material((2, 2), 0.7, 0.19)

        probe = ElasticityFV(puma.Workspace.from_array(values), emap, 'x', 'p',
                             1e-10, 10000, 'direct', False, None)
        self.assertEqual(int((127 + probe.c_j_inds).min()), 127)
        self.assertEqual(int((127 + probe.c_j_inds).max()), 128)
        self.assertEqual(int((127 + probe.c_k_inds).max()), 128)

        ceff = []
        for vals in (values, np.roll(values, 11, axis=1)):
            solver = ElasticityFV(puma.Workspace.from_array(vals), emap, 'x', 'p',
                                  1e-10, 10000, 'direct', False, None)
            solver.error_check()
            solver.compute()
            ceff.append(np.asarray(solver.Ceff, dtype=float))
        relative = np.linalg.norm(ceff[0] - ceff[1]) / np.linalg.norm(ceff[0])
        self.assertLess(relative, 1e-12)


class TestFiniteElementElasticity(unittest.TestCase):

    def setUp(self):
        self.X = 6
        self.Y = 4
        self.Z = 8

        self.ws_homoiso = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.elast_map_homoiso = puma.experimental.ElasticityMap()
        self.elast_map_homoiso.add_material((1, 1),
                                            1, 0.1, 0.2, 0.3, 0.4, 0.5,
                                            2, 0.6, 0.7, 0.8, 0.9,
                                            3, 0.11, 0.12, 0.13,
                                            4, 0.14, 0.15,
                                            5, 0.16,
                                            6)
        # elasticity solution tensor for homogeneous
        #    1       0.1     0.2     0.3     0.4     0.5
        #    0.1       2     0.6     0.7     0.8     0.9
        #    0.2     0.6     3       0.11    0.12    0.13
        #    0.3     0.7     0.11    4       0.14    0.15
        #    0.4     0.8     0.12    0.14    5       0.16
        #    0.5     0.9     0.13    0.15    0.16    6

        self.ws_matSeriesInx = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInx[int(self.ws_matSeriesInx.matrix.shape[0] / 2.):, :] = 2  # in series in x

        self.ws_matSeriesIny = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesIny[:, int(self.ws_matSeriesIny.matrix.shape[1] / 2.):] = 2  # in series in y

        self.ws_matSeriesInz = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        self.ws_matSeriesInz[:, :, int(self.ws_matSeriesInz.matrix.shape[2] / 2.):] = 2  # in series in z

        self.elast_matSeries = puma.experimental.ElasticityMap()
        self.elast_matSeries.add_material((1, 1),
                                          10, 0.2, 0.3, 0, 0, 0,
                                          10, 0.5, 0, 0, 0,
                                          10, 0, 0, 0,
                                          0.5, 0, 0,
                                          0.5, 0,
                                          0.5)
        self.elast_matSeries.add_material((2, 2),
                                          1, 0.2, 0.3, 0, 0, 0,
                                          1, 0.5, 0, 0, 0,
                                          1, 0, 0, 0,
                                          0.5, 0, 0,
                                          0.5, 0,
                                          0.5)
        # elasticity solution tensor for mat in series along x
        # 1.8181 0.2 0.3
        #    0.2 5.5 0.5
        #    0.3 0.5 5.5

        # elasticity solution tensor for mat in series along y
        # 5.5    0.2 0.3
        # 0.2 1.8181 0.5
        # 0.3    0.5 5.5

        # elasticity solution tensor for mat in series along z
        # 5.5 0.2    0.3
        # 0.2 5.5    0.5
        # 0.3 0.5 1.8181

    def test_homoiso_x(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_homoiso, self.elast_map_homoiso, 'x', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [1, 0.1, 0.2, 0.3, 0.4, 0.5])

    def test_homoiso_y(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_homoiso, self.elast_map_homoiso, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.1, 2, 0.6, 0.7, 0.8, 0.9])

    def test_homoiso_z(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_homoiso, self.elast_map_homoiso, 'z', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 0.6, 3, 0.11, 0.12, 0.13])

    def test_matSeriesInx_x_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'x', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [1.818181818, 0.2, 0.3, 0, 0, 0])

    def test_matSeriesInx_y_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0])

    def test_matSeriesInx_z_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'z', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0])

    def test_matSeriesIny_x_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesIny, self.elast_matSeries, 'x', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [5.5, 0.2, 0.3, 0, 0, 0])

    def test_matSeriesIny_y_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesIny, self.elast_matSeries, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 1.818181818, 0.5, 0, 0, 0])

    def test_matSeriesIny_z_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesIny, self.elast_matSeries, 'z', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0])

    def test_matSeriesInz_x_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInz, self.elast_matSeries, 'x', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [5.5, 0.2, 0.3, 0, 0, 0])

    def test_matSeriesInz_y_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInz, self.elast_matSeries, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0])

    def test_matSeriesInz_z_per(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInz, self.elast_matSeries, 'z', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 1.818181818, 0, 0, 0])

    def test_matSeriesInx_x_per_cg_mf(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'x', 'p', solver_type='cg', method='fe', matrix_free=True)
        np.testing.assert_array_almost_equal(Ceff, [1.818181818, 0.2, 0.3, 0, 0, 0], decimal=4)

    def test_matSeriesInx_y_per_cg_mf(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'y', 'p', solver_type='cg', method='fe', matrix_free=True)
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0], decimal=4)

    def test_matSeriesInx_z_per_cg_mf(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'z', 'p', solver_type='cg', method='fe', matrix_free=True)
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0], decimal=4)

    def test_matSeriesInx_x_per_bicgstab(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'x', 'p', solver_type='bicgstab', method='fe', matrix_free=False)
        np.testing.assert_array_almost_equal(Ceff, [1.818181818, 0.2, 0.3, 0, 0, 0], decimal=4)

    def test_matSeriesInx_y_per_minres(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'y', 'p', solver_type='minres', method='fe', matrix_free=False)
        np.testing.assert_array_almost_equal(Ceff, [0.2, 5.5, 0.5, 0, 0, 0], decimal=4)

    def test_matSeriesInx_z_per_gmres(self):
        Ceff, u, _, _ = puma.experimental.compute_elasticity(self.ws_matSeriesInx, self.elast_matSeries, 'z', 'p', solver_type='gmres', method='fe', matrix_free=False)
        np.testing.assert_array_almost_equal(Ceff, [0.3, 0.5, 5.5, 0, 0, 0], decimal=4)

    def test_matrix_free_operator_matches_assembled(self):
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 200, 0.3)
        elast_map.add_material((2, 2), 100, 10, 20, 3, 4, 5, 200, 60, 7, 8, 9,
                               300, 1.1, 1.2, 1.3, 80, 1.4, 1.5, 100, 1.6, 120)

        def build(matrix_free):
            ws = puma.Workspace.from_shape_value((5, 4, 6), 1)
            ws[2:, :, :] = 2
            s = ElasticityFE(ws, elast_map, 'x', 1e-8, 1000, 'cg', False, matrix_free)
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
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)
        elast_map.add_material((2, 2), 100, 10, 20, 3, 4, 5, 200, 60, 7, 8, 9,
                               300, 1.1, 1.2, 1.3, 80, 1.4, 1.5, 100, 1.6, 120)
        v_orient = np.random.default_rng(5).normal(size=(5, 4, 6, 3))
        v_orient /= np.linalg.norm(v_orient, axis=3, keepdims=True)

        def build(matrix_free, batch=None):
            ws = puma.Workspace.from_shape_value((5, 4, 6), 1)
            ws[2:, :, :] = 2
            ws.orientation = v_orient.copy()
            s = ElasticityFE(ws, elast_map, 'xz', 1e-8, 1000, 'cg', False, matrix_free)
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
        np.testing.assert_allclose(mf.Ceff, asm.Ceff, rtol=1e-11,
                                   atol=1e-11 * np.abs(asm.Ceff).max())
        np.testing.assert_allclose(mf.u, asm.u, rtol=1e-11,
                                   atol=1e-11 * np.abs(asm.u).max())
        np.testing.assert_allclose(mf.s, asm.s, rtol=1e-11,
                                   atol=1e-11 * np.abs(asm.s).max())
        np.testing.assert_allclose(mf.t, asm.t, rtol=1e-11,
                                   atol=1e-11 * np.abs(asm.t).max())

    def test_matrix_free_diagonal_thin_periodic_axes(self):
        # one-voxel periodic axes alias local slots onto shared global DOFs;
        # the operator diagonal must match the assembled diagonal, which also
        # receives the aliased local couplings
        oriented_map = puma.experimental.ElasticityMap()
        oriented_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)
        oriented_map.add_material((2, 2), 100, 10, 20, 3, 4, 5, 200, 60, 7, 8, 9,
                                  300, 1.1, 1.2, 1.3, 80, 1.4, 1.5, 100, 1.6, 120)
        plain_map = puma.experimental.ElasticityMap()
        plain_map.add_isotropic_material((1, 1), 200, 0.3)
        plain_map.add_isotropic_material((2, 2), 1.0, 0.25)

        def staged(ws, emap, matrix_free):
            s = ElasticityFE(ws, emap, 'x', 1e-8, 1000, 'cg', False, matrix_free)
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
                    emap = oriented_map if oriented else plain_map
                    mf = staged(ws, emap, True)
                    asm = staged(ws, emap, False)
                    v = np.random.default_rng(seed + 1).standard_normal(asm.Amat.shape[0])
                    np.testing.assert_allclose(mf.Amat @ v, asm.Amat @ v, rtol=1e-12,
                                               atol=1e-12 * np.abs(asm.Amat @ v).max())
                    d_ref = asm.Amat.diagonal()
                    np.testing.assert_allclose(mf.Adiag, d_ref, rtol=1e-12,
                                               atol=1e-12 * np.abs(d_ref).max())

    def test_tensor_rotation_x(self):
        ws = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        ws.set(orientation_value=(1, 0, 0))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [14.33251433, 9.41850942, 9.41850942, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [9.41850942, 28.16732817, 12.78271278, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'z', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [9.41850942, 12.78271278, 28.16732817, 0, 0, 0], decimal=7)

    def test_tensor_rotation_y(self):
        ws = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        ws.set(orientation_value=(0, 1, 0))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [28.167328167328126, 9.418509418509416, 12.782712782712776, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [9.418509418509423, 14.33251433251433, 9.418509418509421, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'z', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [12.78271278271278, 9.418509418509414, 28.16732816732822, 0, 0, 0], decimal=7)

    def test_tensor_rotation_z(self):
        ws = puma.Workspace.from_array(np.ones((self.X, self.Y, self.Z)))
        ws.set(orientation_value=(0, 0, 1))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [28.167328167328208, 12.782712782712784, 9.418509418509416, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [12.782712782712778, 28.167328167328137, 9.418509418509416, 0, 0, 0], decimal=7)

        Ceff, u, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'z', 'p', solver_type='direct', method='fe')
        np.testing.assert_array_almost_equal(Ceff, [9.418509418509425, 9.418509418509425, 14.33251433251433, 0, 0, 0], decimal=7)

    def test_orientation_dtype_not_truncated(self):
        ws = puma.Workspace.from_array(np.ones((4, 4, 4)))
        ws.set(orientation_value=(0.6, 0.8, 0.0))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), 10, 20, 0.23, 0.3, 50)
        Ceff, _, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p', solver_type='direct', method='fe')
        ws_xaligned = puma.Workspace.from_array(np.ones((4, 4, 4)))
        ws_xaligned.set(orientation_value=(1, 0, 0))
        Ceff_xaligned, _, _, _ = puma.experimental.compute_elasticity(
            ws_xaligned, elast_map, 'x', 'p', solver_type='direct', method='fe')
        self.assertFalse(np.allclose(Ceff, Ceff_xaligned),
                         "Orientation (0.6,0.8,0) should differ from (1,0,0)")

    def test_shear_zstacked_laminate(self):
        ws = puma.Workspace.from_shape_value((12, 12, 12), 1)
        ws[:, :, 4:8] = 2
        ws[:, :, 8:] = 3
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 10, 0.25)
        elast_map.add_isotropic_material((2, 2), 2, 0.30)
        elast_map.add_isotropic_material((3, 3), 5, 0.20)
        G = [10/(2*(1+0.25)), 2/(2*(1+0.30)), 5/(2*(1+0.20))]
        twoG_voigt = 2 * sum(G) / 3
        twoG_reuss = 2 * 3 / sum(1/g for g in G)
        Ceff_yz, _, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'yz', 'p', solver_type='direct', method='fe')
        np.testing.assert_almost_equal(Ceff_yz[3], twoG_reuss, decimal=4)
        Ceff_xz, _, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'xz', 'p', solver_type='direct', method='fe')
        np.testing.assert_almost_equal(Ceff_xz[4], twoG_reuss, decimal=4)
        Ceff_xy, _, _, _ = puma.experimental.compute_elasticity(ws, elast_map, 'xy', 'p', solver_type='direct', method='fe')
        np.testing.assert_almost_equal(Ceff_xy[5], twoG_voigt, decimal=4)

    def test_fe_field_load_convention(self):
        # returned fields correspond to a unit displacement drop across the
        # domain: u is the total nodal displacement with zero-mean
        # fluctuation gauges, stresses match the scaled load
        dims = (4, 5, 6)

        def ramp(a):
            shape = [1, 1, 1]
            shape[a] = dims[a]
            return np.arange(dims[a], dtype=float).reshape(shape)

        # homogeneous fully coupled tensor over all six directions
        C = np.diag([10.0, 11.0, 12.0, 8.0, 9.0, 7.0])
        C[np.triu_indices(6, 1)] = 0.3
        C = np.triu(C) + np.triu(C, 1).T
        C_eng = C.copy()
        for i in (3, 4, 5):
            C_eng[i, i] /= 2
        em = puma.experimental.ElasticityMap()
        em.add_material((1, 1), *C[np.triu_indices(6)])
        pairs = {3: (1, 2), 4: (0, 2), 5: (0, 1)}
        for axis, d in enumerate(['x', 'y', 'z', 'yz', 'xz', 'xy']):
            with self.subTest(direction=d):
                ws = puma.Workspace.from_shape_value(dims, 1)
                ws.voxel_length = 1.0
                Ceff, u, s, t = puma.experimental.compute_elasticity(ws, em, d, 'p', solver_type='direct', method='fe')
                np.testing.assert_allclose(Ceff, C[:, axis], rtol=1e-9, atol=1e-12)
                exp_u = np.zeros(dims + (3,))
                if axis < 3:
                    scale = 1.0 / dims[axis]
                    exp_u[..., axis] = np.broadcast_to(scale * ramp(axis), dims)
                else:
                    ca, cb = pairs[axis]
                    scale = 1.0 / dims[ca] + 1.0 / dims[cb]
                    exp_u[..., ca] = np.broadcast_to(0.5 * scale * ramp(cb), dims)
                    exp_u[..., cb] = np.broadcast_to(0.5 * scale * ramp(ca), dims)
                np.testing.assert_allclose(u, exp_u, atol=1e-12)
                mean_st = [np.mean(s[..., i]) for i in range(3)] + [np.mean(t[..., i]) for i in range(3)]
                np.testing.assert_allclose(mean_st, C_eng[:, axis] * scale, rtol=1e-9, atol=1e-12)

        # voxel length enters the stresses only
        ws = puma.Workspace.from_shape_value(dims, 1)
        ws.voxel_length = 2.0
        Ceff, u, s, t = puma.experimental.compute_elasticity(ws, em, 'y', 'p', solver_type='direct', method='fe')
        np.testing.assert_allclose(np.mean(s[..., 1]) * dims[1] * 2.0, Ceff[1], rtol=1e-9)
        np.testing.assert_allclose(u[..., 1], np.broadcast_to(ramp(1) / dims[1], dims), atol=1e-12)

        # exact series x-laminate under the x load: constant sigma_xx, layer
        # strains follow the inverse uniaxial moduli (pins the normal-mode
        # fluctuation sign)
        em2 = puma.experimental.ElasticityMap()
        em2.add_isotropic_material((1, 1), 200, 0.3)
        em2.add_isotropic_material((2, 2), 50, 0.25)
        ws = puma.Workspace.from_shape_value(dims, 1)
        ws.voxel_length = 1.0
        ws[2:, :] = 2
        Ceff, u, s, t = puma.experimental.compute_elasticity(ws, em2, 'x', 'p', solver_type='direct', method='fe')
        nx = dims[0]
        C11 = np.where(np.arange(nx) < 2, 200 * 0.7 / (1.3 * 0.4), 50 * 0.75 / (1.25 * 0.5))
        C11_reuss = nx / np.sum(1.0 / C11)
        sig = C11_reuss / nx
        np.testing.assert_allclose(Ceff[0], C11_reuss, rtol=1e-9)
        np.testing.assert_allclose(s[..., 0], sig, rtol=1e-9)
        prof = np.concatenate(([0.0], np.cumsum(sig / C11)))[:nx]
        prof += np.mean(np.arange(nx) / nx - prof)
        np.testing.assert_allclose(u[..., 0], np.broadcast_to(prof.reshape(-1, 1, 1), dims), atol=1e-12)
        np.testing.assert_allclose(u[..., 1], 0, atol=1e-12)
        np.testing.assert_allclose(u[..., 2], 0, atol=1e-12)

        # exact anti-plane z-laminate under the xz load: constant shear
        # stress, layer slopes follow the inverse shear moduli (pins the
        # shear-mode fluctuation sign and the pair mapping)
        em3 = puma.experimental.ElasticityMap()
        em3.add_isotropic_material((1, 1), 10, 0.25)
        em3.add_isotropic_material((2, 2), 2, 0.25)
        ws = puma.Workspace.from_shape_value(dims, 1)
        ws.voxel_length = 1.0
        ws[:, :, 3:] = 2
        Ceff, u, s, t = puma.experimental.compute_elasticity(ws, em3, 'xz', 'p', solver_type='direct', method='fe')
        nz = dims[2]
        G = np.where(np.arange(nz) < 3, 10 / 2.5, 2 / 2.5)
        G_reuss = nz / np.sum(1.0 / G)
        gam = 1.0 / dims[0] + 1.0 / nz
        tau = G_reuss * gam
        np.testing.assert_allclose(Ceff[4], 2 * G_reuss, rtol=1e-9)
        np.testing.assert_allclose(t[..., 1], tau, rtol=1e-9)
        np.testing.assert_allclose(s, 0, atol=1e-9)
        np.testing.assert_allclose(t[..., 0], 0, atol=1e-9)
        np.testing.assert_allclose(t[..., 2], 0, atol=1e-9)
        prof = np.concatenate(([0.0], np.cumsum(tau / G - 0.5 * gam)))[:nz]
        prof += np.mean(0.5 * gam * np.arange(nz) - prof)
        np.testing.assert_allclose(u[..., 0], np.broadcast_to(prof.reshape(1, 1, -1), dims), atol=1e-12)
        np.testing.assert_allclose(u[..., 2], np.broadcast_to(0.5 * gam * ramp(0), dims), atol=1e-12)
        np.testing.assert_allclose(u[..., 1], 0, atol=1e-12)

    def test_fe_oriented_ti_laminate_matches_backus(self):
        """FE must assemble oriented anisotropic tensors in physical engineering notation."""
        material_a = (230.0, 120.0, 0.2, 0.3, 50.0)
        material_b = (150.0, 80.0, 0.25, 0.35, 30.0)
        orient_a = (np.cos(np.deg2rad(35.0)), np.sin(np.deg2rad(35.0)), 0.0)
        orient_b = (0.0, np.cos(np.deg2rad(50.0)), np.sin(np.deg2rad(50.0)))

        # Exact effective stiffness of this oblique oriented-TI z-laminate,
        # via full fourth-order rotation of each layer's TI tensor and
        # Schoenberg-Muir layered-media averaging, in PuMA's output
        # convention (loaded shear diagonal stores 2G)
        exact = np.array([
            [141.67725049621004, 48.969762312972364, 37.871044145913956, -1.029860735940651, -0.014919932583259573, 16.99941050130009],
            [48.96976231297237, 127.20965064971878, 46.43199093660776, 6.4484244658064895, 0.09342045476682667, 8.161972917119662],
            [37.871044145913956, 46.43199093660777, 125.61993575848166, 10.848110045093778, 0.15716015270816902, -1.8341310624966354],
            [-1.0298607359406526, 6.448424465806488, 10.848110045093785, 94.39631679343177, 0.6837753074349546, -0.15634176712117653],
            [-0.014919932583259653, 0.093420454766827, 0.15716015270816974, 0.6837753074349575, 74.02186731459409, 0.11077738428722253],
            [16.999410501300094, 8.161972917119645, -1.8341310624966367, -0.1563417671211766, 0.1107773842872225, 103.77385127506393]])

        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), *material_a)
        elast_map.add_material_to_orient((2, 2), *material_b)

        c_num = np.zeros((6, 6), dtype=float)
        for i, direction in enumerate(['x', 'y', 'z', 'yz', 'xz', 'xy']):
            ws = puma.Workspace.from_shape_value_vector((2, 2, 8), 1, orient_a)
            ws[:, :, 4:] = 2
            ws.orientation[:, :, 4:] = orient_b
            c_num[:, i], _, _, _ = puma.experimental.compute_elasticity(
                ws, elast_map, direction, 'p', solver_type='direct', display_iter=False, method='fe')

        np.testing.assert_allclose(c_num, exact, rtol=1e-11, atol=1e-10)

    def test_direct_system_has_full_rank(self):
        # the periodic system is singular in the three rigid translations, which the direct solve pins
        ws = puma.Workspace.from_shape_value((3, 2, 2), 1)
        ws[1:] = 2
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 10, 0.3)
        elast_map.add_isotropic_material((2, 2), 1, 0.2)
        s = ElasticityFE(ws, elast_map, 'x', 1e-8, 1000, 'direct', False, False)
        s.error_check()
        s.initialize()
        s.compute_rhs()
        s.assemble_Amatrix()
        self.assertEqual(np.linalg.matrix_rank(s.Amat.toarray()), s.nDOFs)


class TestCrossSolverConsistency(unittest.TestCase):

    def test_orient_ti_ortho_routes_agree(self):
        E_a, E_t, nu_a, nu_t, G_a = 200, 150, 0.23, 0.3, 50
        G_t = E_t / (2 * (1 + nu_t))
        ti_map = puma.experimental.ElasticityMap()
        ti_map.add_transverse_isotropic_material((1, 1), E_a, E_t, nu_a, nu_t, G_a)
        ori_map = puma.experimental.ElasticityMap()
        ori_map.add_material_to_orient((1, 1), E_a, E_t, nu_a, nu_t, G_a)
        ort_map = puma.experimental.ElasticityMap()
        ort_map.add_orthotropic_material((1, 1), E_a, E_t, E_t, nu_t, nu_a, nu_a, G_t, G_a, G_a)
        for method in ['fe', 'fv']:
            for d in ['x', 'y', 'z', 'yz', 'xz', 'xy']:
                ws_ti = puma.Workspace.from_shape_value((6, 6, 6), 1)
                Ceff_ti, _, _, _ = puma.experimental.compute_elasticity(ws_ti, ti_map, d, 'p', solver_type='direct', method=method)
                ws_ori = puma.Workspace.from_shape_value((6, 6, 6), 1)
                ws_ori.set(orientation_value=(1, 0, 0))
                Ceff_ori, _, _, _ = puma.experimental.compute_elasticity(ws_ori, ori_map, d, 'p', solver_type='direct', method=method)
                ws_ort = puma.Workspace.from_shape_value((6, 6, 6), 1)
                Ceff_ort, _, _, _ = puma.experimental.compute_elasticity(ws_ort, ort_map, d, 'p', solver_type='direct', method=method)
                np.testing.assert_array_almost_equal(Ceff_ori, Ceff_ti, decimal=4,
                                                     err_msg=f"orient vs TI: direction='{d}' method='{method}'")
                np.testing.assert_array_almost_equal(Ceff_ori, Ceff_ort, decimal=4,
                                                     err_msg=f"orient vs ortho: direction='{d}' method='{method}'")

    def test_get_E_nu_roundtrip_isotropic(self):
        E_in, nu_in = 200, 0.3
        G_in = E_in / (2 * (1 + nu_in))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), E_in, nu_in)
        for method in ['fe', 'fv']:
            C = np.zeros((6, 6))
            for i, d in enumerate(['x', 'y', 'z', 'yz', 'xz', 'xy']):
                ws = puma.Workspace.from_shape_value((6, 6, 6), 1)
                Ceff, _, _, _ = puma.experimental.compute_elasticity(ws, elast_map, d, 'p', solver_type='direct', method=method)
                C[:, i] = Ceff
            coeffs = puma.experimental.get_E_nu_from_elasticity(C)
            np.testing.assert_almost_equal(coeffs[0], E_in, decimal=2, err_msg=f"E method='{method}'")
            np.testing.assert_almost_equal(coeffs[3], G_in, decimal=2, err_msg=f"G method='{method}'")
            np.testing.assert_almost_equal(coeffs[8], nu_in, decimal=4, err_msg=f"nu method='{method}'")

    def test_get_E_nu_rotated_transversely_isotropic(self):
        # a TI material rotated in the xy plane couples normal and shear stiffness (C16, C26); its apparent E and G
        # along x follow the classical rotation formulas
        E_a, E_t, nu_a, nu_t, G_a = 10., 4., 0.3, 0.25, 3.
        theta = np.pi / 6
        c, s = np.cos(theta), np.sin(theta)
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_material_to_orient((1, 1), E_a, E_t, nu_a, nu_t, G_a)
        C = np.zeros((6, 6))
        for i, d in enumerate(['x', 'y', 'z', 'yz', 'xz', 'xy']):
            ws = puma.Workspace.from_shape_value_vector((3, 3, 3), 1, (c, s, 0.))
            C[:, i] = puma.experimental.compute_elasticity(ws, elast_map, d, method='fe', tolerance=1e-12,
                                                           display_iter=False)[0]
        coeffs = puma.experimental.get_E_nu_from_elasticity(C)
        inv_E1 = c ** 4 / E_a + (1 / G_a - 2 * nu_a / E_a) * c ** 2 * s ** 2 + s ** 4 / E_t
        inv_G12 = 4 * c ** 2 * s ** 2 * (1 / E_a + 1 / E_t + 2 * nu_a / E_a) + (c ** 2 - s ** 2) ** 2 / G_a
        np.testing.assert_allclose([1 / coeffs[0], 1 / coeffs[5]], [inv_E1, inv_G12], rtol=1e-10)

    def test_laminate_against_exact_analytical(self):
        # Exact analytical effective stiffness for X-stacked binary orthotropic laminate (f1=f2=0.5)
        # Layer 1: E=(200,150,100), nu=(0.25,0.20,0.30), G=(40,50,60)
        # Layer 2: E=(50,80,60), nu=(0.20,0.15,0.25), G=(20,25,30)
        # Computed via Schoenberg-Muir averaging (exact for layered media with full Poisson coupling)
        C_exact = np.array([
            [ 93.1292643373,  33.0773774365,  18.2021585452,  0.,  0.,  0.],
            [ 33.0773774365, 131.2463083284,  25.6940342587,  0.,  0.,  0.],
            [ 18.2021585452,  25.6940342587,  86.6593685494,  0.,  0.,  0.],
            [  0.,  0.,  0.,  60.,  0.,  0.],
            [  0.,  0.,  0.,   0.,  66.6666666667,  0.],
            [  0.,  0.,  0.,   0.,   0.,  80.]])

        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_orthotropic_material((1, 1), 200, 150, 100, 0.25, 0.20, 0.30, 40, 50, 60)
        elast_map.add_orthotropic_material((2, 2), 50, 80, 60, 0.20, 0.15, 0.25, 20, 25, 30)

        for method in ['fe', 'fv']:
            C_num = np.zeros((6, 6))
            for i, d in enumerate(['x', 'y', 'z', 'yz', 'xz', 'xy']):
                ws = puma.Workspace.from_shape_value((8, 8, 8), 1)
                ws[4:, :] = 2
                Ceff, _, _, _ = puma.experimental.compute_elasticity(ws, elast_map, d, 'p', solver_type='direct', method=method)
                C_num[:, i] = Ceff
            mask = np.abs(C_exact) > 0.1
            if method == 'fe':
                max_rel = np.max(np.abs((C_num[mask] - C_exact[mask]) / C_exact[mask]))
                self.assertLess(max_rel, 1e-10, f"method='fe': max rel err {max_rel:.6f}")
            else:
                # the fv periodic direction mode is laminate-exact except for
                # the through-layer shear diagonals (C55, C66 for x-stacked
                # layers), which carry the tables' first-order interface
                # response to tangential-gradient kinks
                exact_mask = mask.copy()
                exact_mask[4, 4] = exact_mask[5, 5] = False
                max_rel = np.max(np.abs((C_num[exact_mask] - C_exact[exact_mask]) / C_exact[exact_mask]))
                self.assertLess(max_rel, 1e-9, f"method='fv' exact class: max rel err {max_rel:.2e}")
                # tight pins on the current through-layer values (the
                # documented interface-class behavior under the symmetric
                # shear drive: 65/64 of the exact harmonic diagonals) plus
                # the analytical-gap record
                np.testing.assert_allclose(C_num[4, 4], 66.6666666667 * 65 / 64, rtol=1e-7)
                np.testing.assert_allclose(C_num[5, 5], 80.0 * 65 / 64, rtol=1e-7)
                for r in (4, 5):
                    rel = abs(C_num[r, r] - C_exact[r, r]) / C_exact[r, r]
                    self.assertLess(rel, 0.04, f"method='fv' through-layer shear C{r+1}{r+1}: rel err {rel:.4f}")
            # entries whose analytical value is zero must vanish under both
            # methods
            np.testing.assert_allclose(C_num[~mask], 0.0, atol=1e-8 * np.max(np.abs(C_exact)))


    def test_symmetric_bc_palindromic_laminate(self):
        """ABBA palindromic laminate with oriented layers: symmetric = periodic = analytical.

        Uses A(3)-B(6)-A(3) stacking in z with different oriented materials.
        Palindromic stacking produces identical infinite tilings under mirroring
        (symmetric) and wrapping (periodic), so both BCs must match and converge
        to the Schoenberg-Muir analytical solution.
        """
        # Analytical Ceff diagonal from Schoenberg-Muir (z-stacked, f_A=0.5, f_B=0.5)
        # A: orient=(1,0,0), E_a=230, E_r=120, v12=0.2, v23=0.3, G12=50
        # B: orient=(0,1,0), E_a=150, E_r=80, v12=0.25, v23=0.35, G12=30
        C_exact_diag = np.array([171.3793910203, 151.9794726228, 114.5059231220,
                                  72.7272727273,  74.4186046512,  80.0000000000])

        dirs = ['x', 'y', 'z', 'yz', 'xz', 'xy']
        Ceff_p = np.zeros(6)
        Ceff_s = np.zeros(6)
        for i, d in enumerate(dirs):
            for bc in ['p', 's']:
                ws = puma.Workspace.from_shape_value_vector((6, 6, 12), 1, (1, 0, 0))
                ws[:, :, 3:9] = 2
                ws.orientation[:, :, 3:9] = [0, 1, 0]
                elast_map = puma.experimental.ElasticityMap()
                elast_map.add_material_to_orient((1, 1), 230, 120, 0.2, 0.3, 50)
                elast_map.add_material_to_orient((2, 2), 150, 80, 0.25, 0.35, 30)
                Ceff, _, _, _ = puma.experimental.compute_elasticity(
                    ws, elast_map, d, bc, solver_type='direct', method='fv')
                if bc == 'p':
                    Ceff_p[i] = Ceff[i]
                else:
                    Ceff_s[i] = Ceff[i]

        # Both discretizations resolve the laminate exactly on the normal and
        # in-plane shear columns, so symmetric and periodic must agree there;
        # the through-layer shear columns (yz, xz for z-stacked layers) carry
        # each mode's first-order interface response to tangential-gradient
        # kinks and agree only at that class tolerance
        exact_cols = [0, 1, 2, 5]
        np.testing.assert_allclose(Ceff_s[exact_cols], Ceff_p[exact_cols], rtol=1e-10,
            err_msg="Symmetric and periodic BCs must match on the laminate-exact columns")
        np.testing.assert_allclose(Ceff_s[3:5], Ceff_p[3:5], rtol=0.01,
            err_msg="Through-layer shear columns beyond the interface class tolerance")

        # Both must match analytical (FV rtol=0.02 for O(1/N) convergence)
        np.testing.assert_allclose(Ceff_p, C_exact_diag, rtol=0.02,
            err_msg="Periodic Ceff deviates from Schoenberg-Muir analytical solution")
        np.testing.assert_allclose(Ceff_s, C_exact_diag, rtol=0.02,
            err_msg="Symmetric Ceff deviates from Schoenberg-Muir analytical solution")


class TestIterativeTolerance(unittest.TestCase):

    def test_fe_cg_respects_tolerance(self):
        """FE CG with tol=1e-8 should match direct to better than 1e-8."""
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        ws[5:, :, :] = 2
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 200, 0.3)
        elast_map.add_isotropic_material((2, 2), 50, 0.3)
        C_ref, _, _, _ = puma.experimental.compute_elasticity(
            ws.copy(), elast_map, 'x', 'p', solver_type='direct', display_iter=False, method='fe')
        C_cg, _, _, _ = puma.experimental.compute_elasticity(
            ws.copy(), elast_map, 'x', 'p', solver_type='cg', tolerance=1e-8, display_iter=False, method='fe')
        np.testing.assert_allclose(C_cg, C_ref, rtol=1e-8, atol=1e-8)

    def test_fv_bicgstab_respects_tolerance(self):
        """FV BiCGSTAB with tol=1e-8 should match direct to better than 1e-8."""
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        ws[5:, :, :] = 2
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 200, 0.3)
        elast_map.add_isotropic_material((2, 2), 50, 0.3)
        C_ref, _, _, _ = puma.experimental.compute_elasticity(
            ws.copy(), elast_map, 'x', 'p', solver_type='direct', display_iter=False, method='fv')
        C_bicg, _, _, _ = puma.experimental.compute_elasticity(
            ws.copy(), elast_map, 'x', 'p', solver_type='bicgstab', tolerance=1e-8, display_iter=False, method='fv')
        np.testing.assert_allclose(C_bicg, C_ref, rtol=1e-8, atol=1e-8)


class TestAllDirections(unittest.TestCase):

    def test_matches_single_directions(self):
        # the six loadings in turn, under one memory estimate that adds the fields kept from the earlier loadings
        from unittest import mock
        from pumapy.physics_models.finite_volume import mpsa_elasticity
        from pumapy.physics_models.finite_element import fe_elasticity
        ws = puma.Workspace.from_array(np.random.default_rng(5).integers(1, 3, (5, 4, 6)).astype(np.uint16))
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 200, 0.3)
        elast_map.add_isotropic_material((2, 2), 400, 0.1)
        for method, module in (('fv', mpsa_elasticity), ('fe', fe_elasticity)):
            C, u, s, t = puma.experimental.compute_elasticity(ws, elast_map, 'all', method=method, display_iter=False)
            self.assertEqual((C.shape, len(u), len(s), len(t)), ((6, 6), 6, 6, 6))
            for i, direction in enumerate(('x', 'y', 'z', 'yz', 'xz', 'xy')):
                C_i, u_i, s_i, t_i = puma.experimental.compute_elasticity(ws, elast_map, direction, method=method,
                                                                          display_iter=False)
                np.testing.assert_array_equal(C[:, i], C_i)
                for field, field_i in ((u[i], u_i), (s[i], s_i), (t[i], t_i)):
                    np.testing.assert_array_equal(field, field_i)
            with mock.patch.object(module, 'estimate_max_memory') as estimate:
                C_nf, u_nf, s_nf, t_nf = puma.experimental.compute_elasticity(
                    ws, elast_map, 'ALL', method=method, display_iter=False, output_fields=False)
            np.testing.assert_array_equal(C_nf, C)
            self.assertEqual((u_nf, s_nf, t_nf), ((None,) * 6,) * 3)
            estimate.assert_called_once()
            kwargs = estimate.call_args.kwargs
            self.assertEqual((kwargs['directions'], kwargs['output_fields']), (6, False))


class TestRemoveFloatingComponents(unittest.TestCase):

    def test_remove_floating_components_basic(self):
        # x-spanning bar of solid id=7 plus an isolated 3^3 island.
        # Workspace has orientation; retained voxels must keep their
        # original id and orientation; removed voxels must become
        # void_id with zeroed orientation.
        ws = puma.Workspace.from_shape_value((12, 12, 12), 0)
        ws.create_orientation()
        ws.matrix[:, 5:8, 5:8] = 7  # connected x-bar
        ws.matrix[1:4, 1:4, 1:4] = 7  # isolated island
        ws.orientation[ws.matrix == 7] = (1.0, 0.0, 0.0)
        bar_mask = np.zeros_like(ws.matrix, dtype=bool)
        bar_mask[:, 5:8, 5:8] = True
        island_mask = np.zeros_like(ws.matrix, dtype=bool)
        island_mask[1:4, 1:4, 1:4] = True

        cleaned = puma.experimental.remove_floating_components(ws, 0, 'any')

        np.testing.assert_array_equal(cleaned.matrix[bar_mask], 7)
        np.testing.assert_array_equal(cleaned.matrix[island_mask], 0)
        np.testing.assert_array_equal(cleaned.orientation[bar_mask],
                                      np.tile([1.0, 0.0, 0.0], (bar_mask.sum(), 1)))
        np.testing.assert_array_equal(cleaned.orientation[island_mask], 0.0)

    def test_remove_floating_components_void_id_nonzero(self):
        # void_id=5 with solid voxels labelled 1: the void keeps its value 5
        ws = puma.Workspace.from_shape_value((8, 8, 8), 5)
        ws.matrix[:, 3:5, 3:5] = 1  # x-spanning bar
        cleaned = puma.experimental.remove_floating_components(ws, 5, 'x')
        bar_mask = np.zeros_like(ws.matrix, dtype=bool)
        bar_mask[:, 3:5, 3:5] = True
        np.testing.assert_array_equal(cleaned.matrix[~bar_mask], 5)
        np.testing.assert_array_equal(cleaned.matrix[bar_mask], 1)

    def test_remove_floating_components_direction_any_vs_x(self):
        # z-spanning bar with no x or y span. direction='any' retains it;
        # direction='x' would leave nothing and must raise ValueError.
        ws = puma.Workspace.from_shape_value((8, 8, 8), 0)
        ws.matrix[3:5, 3:5, :] = 1  # z-spanning bar
        cleaned_any = puma.experimental.remove_floating_components(ws, 0, 'any')
        bar_mask = np.zeros_like(ws.matrix, dtype=bool)
        bar_mask[3:5, 3:5, :] = True
        np.testing.assert_array_equal(cleaned_any.matrix[bar_mask], 1)
        with self.assertRaises(ValueError):
            puma.experimental.remove_floating_components(ws, 0, 'x')

    def test_remove_floating_components_periodic(self):
        # a bar along x crossing the y boundary twice (three pieces in the box, joined through the boundaries) and a
        # stepped bar touching both x faces without joining its periodic image
        ws = puma.Workspace.from_shape_value((8, 8, 8), 0)
        ws.matrix[:3, 7, 4] = ws.matrix[2:6, 0, 4] = ws.matrix[5:, 7, 4] = 1
        ws.matrix[:4, 2, 1] = ws.matrix[3:, 3, 1] = 2
        periodic = puma.experimental.remove_floating_components(ws, 0, 'x')
        symmetric = puma.experimental.remove_floating_components(ws, 0, 'x', side_bc='s')
        np.testing.assert_array_equal(periodic.matrix, np.where(ws.matrix == 1, 1, 0))
        np.testing.assert_array_equal(symmetric.matrix, np.where(ws.matrix == 2, 2, 0))

    def test_remove_floating_components_method(self):
        # two bar segments along x joined only through edges, on a slice (its one-voxel axis is ignored)
        ws = puma.Workspace.from_shape_value((8, 8, 1), 0)
        ws.matrix[:4, 3] = 1
        ws.matrix[4:, 4] = 1
        cleaned = puma.experimental.remove_floating_components(ws, 0, 'any', method='fe')
        np.testing.assert_array_equal(cleaned.matrix, ws.matrix)
        with self.assertRaises(ValueError):
            puma.experimental.remove_floating_components(ws, 0, 'any', method='fv')

    def test_remove_floating_components_empty_result_message(self):
        # Single 4^3 floating cube in a 24^3 void domain, well separated
        # from every face. direction='any' has nothing to retain and must
        # raise with a message naming the direction.
        ws = puma.Workspace.from_shape_value((24, 24, 24), 0)
        ws.matrix[10:14, 10:14, 10:14] = 1
        with self.assertRaises(ValueError) as ctx:
            puma.experimental.remove_floating_components(ws, 0, 'any')
        self.assertIn("'any'", str(ctx.exception))

    def test_compute_elasticity_after_explicit_clean_baseline(self):
        # 24^3 x-spanning bar and three floating islands.
        # After explicit cleanup, FE compute_elasticity converges; this
        # documents the recommended user workflow.
        ws = puma.Workspace.from_shape_value((24, 24, 24), 0)
        mid = 12
        ws.matrix[:, mid - 2:mid + 3, mid - 2:mid + 3] = 1
        ws.matrix[2:6, 2:6, 2:6] = 1
        ws.matrix[18:22, 2:6, 18:22] = 1
        ws.matrix[2:5, 19:22, 2:5] = 1

        ws_clean = puma.experimental.remove_floating_components(ws, 0, 'any')

        emap = puma.experimental.ElasticityMap()
        emap.add_isotropic_material((0, 0), 1e-3, 0.20)
        emap.add_isotropic_material((1, 1), 200.0, 0.30)
        Ceff, _, _, _ = puma.experimental.compute_elasticity(
            ws_clean, emap, 'x', 'p', solver_type='cg', method='fe',
            tolerance=1e-6, display_iter=False)
        self.assertGreater(Ceff[0], 0.0)
        self.assertTrue(np.all(np.isfinite(Ceff)))


if __name__ == '__main__':
    unittest.main()
