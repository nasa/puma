import unittest
import warnings
from unittest.mock import patch
import numpy as np
import pumapy as puma
from pumapy.physics_models.finite_volume.mpfa_conductivity import AnisotropicConductivity
from pumapy.physics_models.finite_volume.mpsa_elasticity import Elasticity
from pumapy.physics_models.finite_element.fe_conductivity import ConductivityFE
from pumapy.physics_models.finite_element.fe_elasticity import ElasticityFE
from pumapy.physics_models.finite_element.fe_permeability import Permeability
from pumapy.physics_models.utils.linear_solvers import PropertySolver
from pumapy.utilities.generic_checks import check_ws_cutoff
from scipy.sparse import csc_matrix


class TestPropertyMapValidation(unittest.TestCase):

    def test_overlap_rejected(self):
        existing = (10, 20)
        cases = [
            ("partial_left",  (5, 15),  True),
            ("partial_right", (15, 25), True),
            ("contained",     (12, 18), True),
            ("containing",    (0, 30),  True),
            ("touching",      (20, 30), True),
            ("adjacent",      (21, 30), False),
        ]
        for label, new_range, should_raise in cases:
            with self.subTest(case=label):
                cmap = puma.IsotropicConductivityMap()
                cmap.add_material(existing, 1.0)
                if should_raise:
                    with self.assertRaises(Exception):
                        cmap.add_material(new_range, 2.0)
                else:
                    cmap.add_material(new_range, 2.0)
                    self.assertEqual(cmap.get_size(), 2)

    def test_nan_inf_property_rejected(self):
        cases = [
            ("scalar_nan",      puma.IsotropicConductivityMap, (float("nan"),)),
            ("scalar_pos_inf",  puma.IsotropicConductivityMap, (float("inf"),)),
            ("scalar_neg_inf",  puma.IsotropicConductivityMap, (-float("inf"),)),
            ("tuple_nan",       puma.AnisotropicConductivityMap, (2.0, float("nan"), 3.0, 0.0, 0.0, 0.0)),
            ("tuple_inf",       puma.AnisotropicConductivityMap, (2.0, 3.0, float("inf"), 0.0, 0.0, 0.0)),
        ]
        for label, map_cls, args in cases:
            with self.subTest(case=label):
                cmap = map_cls()
                with self.assertRaises(Exception):
                    cmap.add_material((1, 1), *args)

    def test_show_scalar_property(self):
        cmap = puma.IsotropicConductivityMap()
        cmap.add_material((1, 10), 2.5)
        cmap.add_material((11, 20), 7.0)
        cmap.show()  # must not raise TypeError for scalar properties

    def test_subset_coverage_accepted_and_warns(self):
        # Workspace uses only material 0 but the map declares 0 and 1.
        # Solver should not raise; a warning should announce the unused range.
        ws = puma.Workspace.from_shape_value((4, 4, 4), 0)
        emap = puma.experimental.ElasticityMap()
        emap.add_isotropic_material((0, 0), 1.0, 0.2)
        emap.add_isotropic_material((1, 1), 200.0, 0.3)
        with patch("pumapy.utilities.generic_checks.print_warning") as mock_warn:
            puma.experimental.compute_elasticity(ws, emap, 'x', 'p', solver_type='direct')
        mock_warn.assert_called_once()
        msg = mock_warn.call_args[0][0]
        self.assertIn("(1, 1)", msg)

    def test_uncovered_value_still_raises(self):
        # Workspace contains a value (2) that no map range covers.
        ws = puma.Workspace.from_shape_value((4, 4, 4), 2)
        emap = puma.experimental.ElasticityMap()
        emap.add_isotropic_material((1, 1), 200.0, 0.3)
        with self.assertRaises(Exception) as ctx:
            puma.experimental.compute_elasticity(ws, emap, 'x', 'p', solver_type='direct')
        self.assertIn("not covered", str(ctx.exception))
        self.assertIn("2", str(ctx.exception))

    def test_unused_oriented_entry_handled(self):
        # Workspace contains only an isotropic material (id=1). Map also
        # declares an unused oriented entry (id=2). The solver must not
        # raise on the empty-orientation mask, and the unused 5-entry
        # range must not be added to mat_elast (would later poison FE
        # element-matrix paths).
        ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        emap = puma.experimental.ElasticityMap()
        emap.add_isotropic_material((1, 1), 200.0, 0.3)
        emap.add_material_to_orient((2, 2), 200.0, 150.0, 0.23, 0.30, 50.0)
        solver = Elasticity(ws, emap, 'x', 'p', 1e-4, 100, 'bicgstab', False, dirichlet_bc=None)
        solver.error_check()
        self.assertNotIn(2, solver.mat_elast)
        self.assertIn(1, solver.mat_elast)

    def test_aniso_map_psd_validation(self):
        # valid SPD tensor with negative off-diagonal components must be accepted
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_material((1, 1), 10, 11, 12, -0.5, 0.2, 0.4)
        low, high, k = cond_map.get_material(0)
        self.assertEqual((low, high), (1, 1))
        self.assertEqual(tuple(k), (10, 11, 12, -0.5, 0.2, 0.4))
        # all-positive but non-positive-semi-definite tensor must be rejected
        with self.assertRaises(Exception):
            puma.AnisotropicConductivityMap().add_material((1, 1), 1, 1, 1, 5, 5, 5)
        # oriented entries keep element-wise non-negativity
        with self.assertRaises(Exception):
            puma.AnisotropicConductivityMap().add_material_to_orient((1, 1), -1., 1.)
        # degenerate all-zero tensor (void phase) stays accepted
        puma.AnisotropicConductivityMap().add_material((1, 1), 0, 0, 0, 0, 0, 0)

    def test_elasticity_map_psd_validation(self):
        # PSD stiffness with negative couplings must be accepted
        emap = puma.experimental.ElasticityMap()
        emap.add_material((1, 1), 10., -2., -2., 0., 0., 0.,
                          10., -2., 0., 0., 0.,
                          10., 0., 0., 0.,
                          8., 0., 0.,
                          8., 0.,
                          8.)
        low, high, c = emap.get_material(0)
        self.assertEqual((low, high), (1, 1))
        self.assertEqual(c[1], -2.)
        # auxetic isotropic inside the documented -1 < nu < 0.5 range
        puma.experimental.ElasticityMap().add_isotropic_material((1, 1), 100.0, -0.3)
        # oriented entry with a valid negative Poisson ratio
        puma.experimental.ElasticityMap().add_material_to_orient(
            (1, 1), 200.0, 100.0, -0.2, 0.3, 50.0)
        # nu_23 < -1 with delta > 0 is still indefinite
        with self.assertRaises(Exception):
            puma.experimental.ElasticityMap().add_material_to_orient((1, 1), 100.0, 100.0, 1.2, -1.5, 30.0)
        # all-positive but non-positive-semi-definite tuple must be rejected
        with self.assertRaises(Exception):
            puma.experimental.ElasticityMap().add_material(
                (1, 1), 1., 5., 5., 0., 0., 0.,
                1., 5., 0., 0., 0.,
                1., 0., 0., 0.,
                1., 0., 0.,
                1., 0.,
                1.)
        # degenerate all-zero tuple (void phase) stays accepted
        puma.experimental.ElasticityMap().add_material((1, 1), *([0.0] * 21))

    def test_psd_boundary_tolerance_scale_invariant(self):
        # boundary-degenerate tensors sit at lambda_min = 0 up to eigensolver
        # roundoff, so acceptance must not depend on the unit system
        for s in (1e-6, 1.0, 1e6):
            with self.subTest(tensor="rank1_K", scale=s):
                puma.AnisotropicConductivityMap().add_material((1, 1), s, s, s, s, s, s)
        for lam in (1e-9, 1.0, 1e9):
            c21 = (lam, lam, lam, 0., 0., 0.,
                   lam, lam, 0., 0., 0.,
                   lam, 0., 0., 0.,
                   0., 0., 0.,
                   0., 0.,
                   0.)
            with self.subTest(tensor="zero_shear_C", scale=lam):
                puma.experimental.ElasticityMap().add_material((1, 1), *c21)
        # materially indefinite tensors stay rejected at every scale
        for s in (1e-12, 1.0, 1e12):
            with self.subTest(tensor="indefinite_K", scale=s):
                with self.assertRaises(Exception):
                    puma.AnisotropicConductivityMap().add_material(
                        (1, 1), s, s, s, 5 * s, 5 * s, 5 * s)
            with self.subTest(tensor="indefinite_C", scale=s):
                with self.assertRaises(Exception):
                    puma.experimental.ElasticityMap().add_material(
                        (1, 1), s, 5 * s, 5 * s, 0., 0., 0.,
                        s, 5 * s, 0., 0., 0.,
                        s, 0., 0., 0.,
                        s, 0., 0.,
                        s, 0.,
                        s)

    def test_map_accepts_numpy_scalar_dtypes(self):
        # entries must be stored as built-in floats for the solvers'
        # isinstance scalar-vs-tensor dispatch
        iso_map = puma.IsotropicConductivityMap()
        iso_map.add_material((1, 1), np.float32(10))
        _, _, k = iso_map.get_material(0)
        self.assertIs(type(k), float)
        aniso_map = puma.AnisotropicConductivityMap()
        aniso_map.add_material((1, 1), np.float32(10), np.int64(11), 12, 0, 0, 0)
        _, _, kt = aniso_map.get_material(0)
        self.assertTrue(all(type(v) is float for v in kt))
        # end-to-end through the FE dispatch
        ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        keff, _, _ = puma.compute_thermal_conductivity(
            ws, iso_map, 'x', 'p', solver_type='direct', method='fe', display_iter=False)
        self.assertAlmostEqual(keff[0], 10.0, places=8)

    def test_isotropic_fv_rejects_uncovered_material(self):
        ws = puma.Workspace.from_shape_value((5, 5, 5), 1)
        ws[3:, :, :] = 2  # value 2 not covered
        cond_map = puma.IsotropicConductivityMap()
        cond_map.add_material((1, 1), 10)
        with self.assertRaises(Exception):
            puma.compute_thermal_conductivity(ws, cond_map, 'x', 'p', solver_type='direct', method='fv')

    def test_mpfa_rejects_positional_match_uncovered(self):
        # keys=[0,10], unique=[0,5]: a positional comparison would miss this
        ws = puma.Workspace.from_shape_value((5, 5, 5), 0)
        ws[3:, :, :] = 5  # value 5 not covered by key 10
        cond_map = puma.AnisotropicConductivityMap()
        cond_map.add_isotropic_material((0, 0), 1.)
        cond_map.add_isotropic_material((10, 10), 1.)
        with self.assertRaises(Exception):
            puma.compute_thermal_conductivity(ws, cond_map, 'x', 'p', solver_type='direct')

    def test_mpsa_rejects_uncovered_material(self):
        ws = puma.Workspace.from_shape_value((5, 5, 5), 1)
        ws[3:, :, :] = 2  # value 2 not covered
        elast_map = puma.experimental.ElasticityMap()
        elast_map.add_isotropic_material((1, 1), 200, 0.3)
        with self.assertRaises(Exception):
            puma.experimental.compute_elasticity(ws, elast_map, 'x', 'p')

    def test_elasticity_map_nu_bounds(self):
        cases = [
            ("nu_0.5_singular",   0.5,  True),
            ("nu_above_0.5",      0.6,  True),
            ("nu_minus_1",       -1.0,  True),
            ("nu_below_minus_1", -1.5,  True),
            ("nu_valid",          0.3,  False),
        ]
        for label, nu, should_raise in cases:
            with self.subTest(case=label):
                emap = puma.experimental.ElasticityMap()
                if should_raise:
                    with self.assertRaises(Exception):
                        emap.add_isotropic_material((1, 1), 200.0, nu)
                else:
                    emap.add_isotropic_material((1, 1), 200.0, nu)

    def test_elasticity_map_E_positive(self):
        for label, E in [("E_zero", 0.0), ("E_negative", -100.0)]:
            with self.subTest(case=label):
                emap = puma.experimental.ElasticityMap()
                with self.assertRaises(Exception):
                    emap.add_isotropic_material((1, 1), E, 0.3)

    def test_orthotropic_delta_positivity(self):
        # Large off-diagonal Poisson ratios drive the orthotropic delta <= 0,
        # making the stiffness matrix non-positive-definite.
        emap = puma.experimental.ElasticityMap()
        with self.assertRaises(Exception):
            emap.add_orthotropic_material((1, 1), 1.0, 1.0, 1.0,
                                          0.9, 0.9, 0.9, 1.0, 1.0, 1.0)


class TestCutoffValidation(unittest.TestCase):

    def test_empty_workspace_rejected(self):
        ws = puma.Workspace.from_shape_value((1, 1, 1), 0)
        with self.assertRaises(Exception):
            check_ws_cutoff(ws, (0, 0))

    def test_cutoff_invalid(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        cases = [
            ("inverted",       (20, 10), True),
            ("negative",       (-1, 5),  True),
            ("above_uint16",   (0, 70000), True),
            ("valid",          (0, 255), False),
        ]
        for label, cutoff, should_raise in cases:
            with self.subTest(case=label):
                if should_raise:
                    with self.assertRaises(Exception):
                        check_ws_cutoff(ws, cutoff)
                else:
                    check_ws_cutoff(ws, cutoff)


class TestUint16Overflow(unittest.TestCase):

    def test_set_material_id_rejects_overflow(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 50)
        with self.assertRaises(Exception):
            ws.set_material_id((0, 100), 70000)

    def test_set_material_id_accepts_boundary(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 50)
        ws.set_material_id((0, 100), 65535)
        self.assertEqual(int(ws.matrix[0, 0, 0]), 65535)

    def test_workspace_values_convert_exactly(self):
        # values a uint16 workspace cannot hold raise instead of wrapping or truncating
        for bad in (70000, -1, 1.7, np.nan, np.random.default_rng(0).random((2, 2, 2))):
            with self.assertRaisesRegex(Exception, "0-65535"):
                puma.Workspace.from_array(np.broadcast_to(bad, (2, 2, 2)).copy())
        ws = puma.Workspace.from_shape_value((2, 2, 2), 5)
        with self.assertRaisesRegex(Exception, "0-65535"):
            ws.set_matrix(np.full((3, 3, 3), 1.7))
        with self.assertRaisesRegex(Exception, "single number"):
            ws.set_material_id((0, 10), np.ones((2, 1, 1, 1), dtype=np.uint16))
        np.testing.assert_equal(ws.matrix, np.full((2, 2, 2), 5))
        np.testing.assert_equal(puma.Workspace.from_array(np.full((2, 2, 2), 1.0)).matrix, 1)
        np.testing.assert_equal(puma.Workspace.from_array(np.ones((2, 2, 2), dtype=bool)).matrix, 1)
        ws.voxel_length = np.float32(0.5)
        self.assertEqual(ws.voxel_length, 0.5)
        for bad in (np.longdouble("1e400"), np.longdouble("1e-400")):
            with self.assertRaisesRegex(Exception, "finite positive"):
                ws.voxel_length = bad
        self.assertEqual(ws.voxel_length, 0.5)


class TestOrientationValidation(unittest.TestCase):

    def _make_solver(self, ws):
        cmap = puma.AnisotropicConductivityMap()
        cmap.add_material_to_orient((1, 1), 2.0, 1.0)
        return AnisotropicConductivity(ws, cmap, 'x', 'p', None, 1e-4, 100, 'bicgstab', False)

    def test_orientation_in_range_normalized(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        ws.orientation = np.zeros(ws.matrix.shape + (3,))
        ws.orientation[..., 2] = 1.05
        solver = self._make_solver(ws)
        solver.error_check()
        norms = np.linalg.norm(solver.ws.orientation.reshape(-1, 3), axis=1)
        np.testing.assert_allclose(norms, 1.0, atol=1e-10)

    def test_orientation_out_of_range_rejected(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        ws.orientation = np.zeros(ws.matrix.shape + (3,))
        ws.orientation[..., 2] = 2.0
        solver = self._make_solver(ws)
        with self.assertRaises(Exception):
            solver.error_check()

    def test_orientation_shape_mismatch_rejected(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        ws.orientation = np.zeros((5, 5, 5, 3))  # wrong shape vs matrix (4,4,4)
        ws.orientation[..., 2] = 1.0
        solver = self._make_solver(ws)
        with self.assertRaises(Exception):
            solver.error_check()

    def test_orientation_nonfinite_rejected(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        ws.orientation = np.zeros(ws.matrix.shape + (3,))
        ws.orientation[..., 2] = 1.0
        ws.orientation[2, 2, 2] = (np.nan, 0., 0.)
        solver = self._make_solver(ws)
        with self.assertRaises(Exception):
            solver.error_check()


class TestSolverSelection(unittest.TestCase):

    def setUp(self):
        self.ws = puma.Workspace.from_shape_value((4, 4, 4), 1)
        self.em = puma.experimental.ElasticityMap()
        self.em.add_isotropic_material((1, 1), 200, 0.3)
        self.am = puma.AnisotropicConductivityMap()
        self.am.add_isotropic_material((1, 1), 1.0)

    def test_unsupported_request_raises(self):
        with self.assertRaisesRegex(ValueError, r"Solver 'cg' is not available.*'bicgstab'"):
            Elasticity(self.ws, self.em, 'x', 'p', 1e-5, 1000, 'cg', False, None)
        with self.assertRaises(ValueError):
            AnisotropicConductivity(self.ws, self.am, 'x', 'p', None, 1e-5, 1000, 'cg', False)
        with self.assertRaises(ValueError):
            Permeability(self.ws, (1, 1), 'x', 1e-8, 1000, 'bicgstab', False, True, False, True)
        with self.assertRaises(ValueError):
            ConductivityFE(self.ws, self.am, 'x', 1e-5, 1000, 'minres', False, True)
        with self.assertRaises(ValueError):
            ElasticityFE(self.ws, self.em, 'x', 1e-5, 1000, 'minres', False, True)

    def test_allowed_request_constructs(self):
        solver = Elasticity(self.ws, self.em, 'x', 'p', 1e-5, 1000, 'bicgstab', False, None)
        self.assertEqual(solver.solver_type, 'bicgstab')

    def test_post_construction_mutation_caught(self):
        solver = Elasticity(self.ws, self.em, 'x', 'p', 1e-5, 1000, 'bicgstab', False, None)
        solver.solver_type = 'cg'
        with self.assertRaises(ValueError):
            solver.solve()

    def test_direct_backend_non_finite_cleanup_raises(self):
        def cleaned_solution(*args, **kwargs):
            warnings.warn("Zeroing nan and inf entries...", RuntimeWarning)
            return np.zeros(2)

        solver = PropertySolver(self.ws, 'direct', ['direct'], 1e-8, 50, False)
        solver.Amat = csc_matrix([[1., 1.], [1., 1.]])
        solver.bvec = np.array([1., 2.])
        with patch('pumapy.physics_models.utils.linear_solvers.spsolve', side_effect=cleaned_solution):
            with self.assertRaisesRegex(Exception, 'non-finite'):
                solver.solve()

    def test_direct_backend_other_warning_is_preserved(self):
        def finite_solution(*args, **kwargs):
            warnings.warn("(almost) singular matrix!", RuntimeWarning)
            return np.array([0.5, 0.5])

        solver = PropertySolver(self.ws, 'direct', ['direct'], 1e-8, 50, False)
        solver.Amat = csc_matrix([[2., 0.], [0., 2.]])
        solver.bvec = np.ones(2)
        with patch('pumapy.physics_models.utils.linear_solvers.spsolve', side_effect=finite_solution):
            with self.assertWarnsRegex(RuntimeWarning, 'singular matrix'):
                solver.solve()
        np.testing.assert_allclose(solver.x, [0.5, 0.5])

    def test_non_finite_solution_raises(self):
        # a singular direct solve and a NaN iterative solve must raise, not return NaN
        cases = (('direct', [[1., 1.], [1., 1.]], [1., 2.]),
                 ('cg', [[2., np.nan], [np.nan, 2.]], [1., 1.]))
        for solver_type, A, b in cases:
            with self.subTest(solver_type=solver_type):
                solver = PropertySolver(puma.Workspace.from_shape((2, 1, 1)), solver_type, ['direct', 'cg'],
                                        1e-8, 50, False)
                solver.Amat, solver.bvec = csc_matrix(A), np.array(b)
                with self.assertRaisesRegex(Exception, 'non-finite'):
                    solver.solve()


if __name__ == '__main__':
    unittest.main()
