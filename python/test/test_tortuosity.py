import unittest
from unittest import mock
import numpy as np
import pumapy as puma


class TestTortuosity(unittest.TestCase):

    def setUp(self):
        self.X = 30
        self.Y = 46
        self.Z = 35

        self.ws_channel_x = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        self.ws_channel_x.matrix[:, [0, -1]] = 1
        self.ws_channel_x.matrix[:, :, [0, -1]] = 1

        self.ws_channel_y = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        self.ws_channel_y.matrix[[0, -1]] = 1
        self.ws_channel_y.matrix[:, :, [0, -1]] = 1

        self.ws_channel_z = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z)))
        self.ws_channel_z.matrix[[0, -1]] = 1
        self.ws_channel_z.matrix[:, [0, -1]] = 1

    def test_channel_x_periodic_default(self):
        # the public default side_bc='p' is the affine-periodic ensemble:
        # the straight void channel stays exact with finite fields
        n_eff, _, _, C = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'x',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[0], 1, decimal=8)
        self.assertTrue(np.all(np.isfinite(C)))

    def test_channel_x(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'x', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[0], 1, decimal=8)

        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'y', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf'), float('inf'), float('inf')])

        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'z', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf'), float('inf'), float('inf')])

    def test_channel_y(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_y, (0, 0), 'x', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf'), float('inf'), float('inf')])

        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_y, (0, 0), 'y', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[1], 1, decimal=8)

        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_y, (0, 0), 'z', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf'), float('inf'), float('inf')])

    def test_channel_z(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_z, (0, 0), 'x', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf'), float('inf'), float('inf')])

        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_z, (0, 0), 'y', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf'), float('inf'), float('inf')])

        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_z, (0, 0), 'z', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[2], 1, decimal=8)

    def test_channel_x_bicgstab(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'x', side_bc='s', tolerance=1e-5,
                                                           solver_type='bicgstab', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[0], 1, decimal=5)

    def test_channel_y_bicgstab(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_y, (0, 0), 'y', side_bc='s', tolerance=1e-5,
                                                           solver_type='bicgstab', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[1], 1, decimal=5)

    def test_channel_z_bicgstab(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_z, (0, 0), 'z', side_bc='s', tolerance=1e-5,
                                                           solver_type='bicgstab', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[2], 1, decimal=5)

    def test_channel_x_bicgstab_mf(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'x', side_bc='s', tolerance=1e-5,
                                                           solver_type='bicgstab', matrix_free=True)
        np.testing.assert_array_almost_equal(n_eff[0], 1, decimal=5)

    def test_channel_y_bicgstab_mf(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_y, (0, 0), 'y', side_bc='s', tolerance=1e-5,
                                                           solver_type='bicgstab', matrix_free=True)
        np.testing.assert_array_almost_equal(n_eff[1], 1, decimal=5)

    def test_channel_z_bicgstab_mf(self):
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_z, (0, 0), 'z', side_bc='s', tolerance=1e-5,
                                                           solver_type='bicgstab', matrix_free=True)
        np.testing.assert_array_almost_equal(n_eff[2], 1, decimal=5)

    def test_fiberform(self):
        ws = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"), 1.3e-6)
        n_eff_x, Deff_x, poro, C_x = puma.compute_continuum_tortuosity(ws, (0, 89), 'x', side_bc='s', tolerance=1e-10,
                                                                       solver_type='cg', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff_x, [1.3133462187223128, 51.08294587718097, -19.31396731435837], decimal=4)
        np.testing.assert_array_almost_equal(Deff_x, [0.634151138616173, 0.016304071460609384, -0.04312216058172762], decimal=4)

    def test_high_material_id(self):
        # Solid ids above 32000 must be covered by the tortuosity property map.
        ws = puma.Workspace.from_array(np.zeros((self.X, self.Y, self.Z), dtype=np.uint16))
        ws.matrix[:, [0, -1]] = 40000
        ws.matrix[:, :, [0, -1]] = 40000
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(ws, (0, 0), 'x', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[0], 1, decimal=8)

    def test_blocked_direction_iterative_inf(self):
        # iterative noise on a topologically blocked direction: exact zero
        # diffusivity and infinite tortuosity
        n_eff, keff, _, _ = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'y',
                                                              solver_type='cg', tolerance=1e-4)
        np.testing.assert_array_equal(n_eff, [float('inf')] * 3)
        np.testing.assert_array_equal(keff, [0.0, 0.0, 0.0])

    def test_full_range_void_cutoff(self):
        # a void cutoff ending at 65535 must not register an inverted solid range
        recorded = []
        original = puma.IsotropicConductivityMap.add_material

        def spy(map_self, cutoff, k):
            recorded.append(cutoff)
            return original(map_self, cutoff, k)

        with mock.patch.object(puma.IsotropicConductivityMap, 'add_material', spy):
            ws = puma.Workspace.from_array(np.zeros((10, 8, 6)))
            n_eff, _, _, _ = puma.compute_continuum_tortuosity(ws, (0, 65535), 'x',
                                                               solver_type='direct', matrix_free=False)
        np.testing.assert_array_almost_equal(n_eff[0], 1, decimal=8)
        self.assertTrue(all(lo <= hi for lo, hi in recorded))

    def test_serpentine_high_tortuosity_finite(self):
        # a connected boustrophedon with tortuosity above 1e4 must never be
        # classified as blocked
        mat = np.ones((16, 241, 3), dtype=np.uint16)
        for i in range(120):
            y = 1 + 2 * i
            mat[1:15, y, 1] = 0
            if i < 119:
                mat[14 if i % 2 == 0 else 1, y + 1, 1] = 0
        mat[0, 1, 1] = 0
        mat[15, 239, 1] = 0
        ws = puma.Workspace.from_array(mat)
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(ws, (0, 0), 'x', side_bc='s',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_allclose(n_eff[0], 13409.945833122165, rtol=1e-10)

    def test_periodic_winding_vs_plate_percolation(self):
        # a path touching both faces at different transverse columns carries
        # plate transport under 's' but has no winding under 'p'
        mat = np.ones((8, 6, 3), dtype=np.uint16)
        mat[0:4, 1, 1] = 0
        mat[3, 2, 1] = 0
        mat[3:8, 3, 1] = 0
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(
            puma.Workspace.from_array(mat), (0, 0), 'x', side_bc='s',
            solver_type='direct', matrix_free=False)
        np.testing.assert_allclose(n_eff[0], 1.6071428571428572, rtol=1e-10)
        n_eff, keff, _, _ = puma.compute_continuum_tortuosity(
            puma.Workspace.from_array(mat), (0, 0), 'x', side_bc='p',
            solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf')] * 3)
        np.testing.assert_array_equal(keff, [0.0, 0.0, 0.0])

    def test_multi_seam_winding_finite(self):
        # two cut components joined only through two periodic seam crossings
        # (winding 2): genuine transport that a single-seam check would erase
        mat = np.ones((6, 6, 5), dtype=np.uint16)
        for c in [(0, 1, 1), (1, 1, 1), (2, 1, 1), (3, 1, 1), (3, 2, 1),
                  (3, 3, 1), (4, 3, 1), (5, 3, 1),
                  (0, 3, 1), (0, 3, 2), (0, 3, 3), (1, 3, 3), (2, 3, 3),
                  (3, 3, 3), (4, 3, 3), (4, 2, 3), (4, 1, 3), (5, 1, 3),
                  (5, 1, 2), (5, 1, 1)]:
            mat[c] = 0
        ws = puma.Workspace.from_array(mat)
        n_eff, _, _, _ = puma.compute_continuum_tortuosity(ws, (0, 0), 'x', side_bc='p',
                                                           solver_type='direct', matrix_free=False)
        np.testing.assert_allclose(n_eff[0], 2.7777777777777772, rtol=1e-10)

    def test_blocked_symmetric_concentration_field(self):
        # blocked plates: zero diffusivity and infinite tortuosity, while the
        # concentration field keeps the valid per-component plate solutions
        mat = np.ones((10, 6, 5), dtype=np.uint16)
        mat[:2] = 0
        mat[8:] = 0
        ws = puma.Workspace.from_array(mat)
        n_eff, keff, _, C = puma.compute_continuum_tortuosity(ws, (0, 0), 'x', side_bc='s',
                                                              solver_type='direct', matrix_free=False)
        np.testing.assert_array_equal(n_eff, [float('inf')] * 3)
        np.testing.assert_array_equal(keff, [0.0, 0.0, 0.0])
        np.testing.assert_allclose(C[:2], 0, atol=1e-10)
        np.testing.assert_allclose(C[8:], 1, rtol=1e-10)

    def test_all_directions(self):
        # the single-direction solves in turn, under one memory estimate; the x channel blocks y and z
        from pumapy.physics_models.finite_volume import isotropic_conductivity
        porous = puma.Workspace.from_array((np.random.default_rng(4).random((10, 9, 8)) < 0.3).astype(np.uint16))
        for ws in (porous, self.ws_channel_x):
            eta, D, porosity, C = puma.compute_continuum_tortuosity(ws, (0, 0), 'all', side_bc='s', tolerance=1e-8,
                                                                    display_iter=False)
            self.assertEqual((eta.shape, D.shape, len(C)), ((3, 3), (3, 3), 3))
            for i, direction in enumerate('xyz'):
                eta_i, D_i, porosity_i, C_i = puma.compute_continuum_tortuosity(
                    ws, (0, 0), direction, side_bc='s', tolerance=1e-8, display_iter=False)
                np.testing.assert_array_equal(eta[:, i], eta_i)
                np.testing.assert_array_equal(D[:, i], D_i)
                np.testing.assert_array_equal(C[i], C_i)
                self.assertEqual(porosity, porosity_i)
        self.assertTrue(np.all(D[:, 1:] == 0) and np.all(np.isinf(eta[:, 1:])))  # the x channel, solved last
        with mock.patch.object(isotropic_conductivity, 'estimate_max_memory') as estimate:
            _, D_nf, _, C_nf = puma.compute_continuum_tortuosity(self.ws_channel_x, (0, 0), 'ALL', side_bc='s',
                                                                 tolerance=1e-8, display_iter=False,
                                                                 output_fields=False)
        np.testing.assert_array_equal(D_nf, D)
        self.assertEqual(C_nf, (None, None, None))
        estimate.assert_called_once()
        self.assertEqual((estimate.call_args.args[0], estimate.call_args.kwargs['directions'],
                          estimate.call_args.kwargs['output_fields']), ('tortuosity', 3, False))
