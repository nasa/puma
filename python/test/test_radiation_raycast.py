import unittest
from unittest.mock import patch
import numpy as np
import pumapy as puma

from pumapy.physics_models.particle.axial_raycasting import AxialRayCasting
from pumapy.physics_models.particle.raycasting import RayCasting
from pumapy.physics_models.particle.radiation_solver import AxialRadiationSolver
from pumapy.physics_models.particle.extinction_fit import (_fit_single_direction_impl,
                                                           _compute_curves_and_fit)


class TestRadiation(unittest.TestCase):

    def test_novoid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        try:
            puma.experimental.compute_radiation(ws, (0, 0), 1, 50)
        except:
            print("Correctly caught exception.")
            return
        self.assertTrue(False)


    def test_nosolid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 0)
        try:
            puma.experimental.compute_radiation(ws, (0, 0), 1, 50)
        except:
            print("Correctly caught exception.")
            return
        self.assertTrue(False)

    def test_basic(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        ws[4, 4, 4] = 0
        self.assertTrue(puma.experimental.compute_radiation(ws, (0, 0), 1, 100) is not False)

    def test_sphere(self):
        ws_sphere = puma.import_3Dtiff(puma.path_to_example_file("100_sphere_r40.tif"), 1e-6)
        beta, beta_std, rays_distances = puma.experimental.compute_radiation(ws_sphere, (128, 255), 1000, 100)
        print(beta)
        np.testing.assert_approx_equal(beta[0], beta[1], 2)
        np.testing.assert_approx_equal(beta[0], beta[2], 2)
        np.testing.assert_approx_equal(beta[1], beta[2], 2)

    def test_void_cutoff_respected(self):
        # void_cutoff (not the raw grayscale value) must drive source placement
        # and sanity checks. Build a ws with no raw zeros: solid=20, void=7.
        ws = puma.Workspace.from_shape_value((20, 20, 20), 20)
        ws.matrix[:, :, :5] = 7
        beta, beta_std, rays = puma.experimental.compute_radiation(ws, (5, 10), 4, 20)
        self.assertTrue(np.all(np.isfinite(beta)))
        self.assertTrue(np.all(np.asarray(beta) >= 0))

    def test_spherical_fit_uses_data_driven_support(self):
        # thin medium: distances exceed the domain diagonal on every axis and
        # the public fit must match the full-support refit of its own data
        rng = np.random.default_rng(3)
        ws = puma.Workspace.from_array((rng.random((40, 40, 40)) < 0.015).astype(np.uint16))
        beta, beta_std, rays = puma.experimental.compute_radiation(
            ws, (0, 0), 20, 200, boundary_behavior=1, random_seed=0)
        diag = float(np.sqrt(3.0) * 40.0)
        for dim in range(3):
            finite = rays[:, dim][np.isfinite(rays[:, dim])]
            self.assertGreater(float(finite.max()), diag)
            _, _, _, b_ref, b_std_ref = _compute_curves_and_fit(
                finite, float(finite.max()) * 1.01, 10000)
            np.testing.assert_allclose(beta[dim], b_ref / ws.voxel_length, rtol=1e-9)
            np.testing.assert_allclose(beta_std[dim], b_std_ref / ws.voxel_length, rtol=1e-9)


class TestAxialRadiation(unittest.TestCase):

    def test_novoid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        try:
            puma.experimental.compute_radiation_axial(ws, (0, 0), 'z', 10)
        except:
            print("Correctly caught exception.")
            return
        self.assertTrue(False)


    def test_nosolid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 0)
        try:
            puma.experimental.compute_radiation_axial(ws, (0, 0), 'z', 10)
        except:
            print("Correctly caught exception.")
            return
        self.assertTrue(False)

    def test_basic(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        ws[4, 4, 4] = 0
        try:
            puma.experimental.compute_radiation_axial(ws, (1, 1), 'z', 1000)
        except:
            self.assertTrue(False)
            return

    def test_sphere(self):
        betas = []
        for direction in ('x', 'y', 'z'):
            ws = puma.import_3Dtiff(puma.path_to_example_file("100_sphere_r40.tif"), 1e-6)
            beta, beta_std, _ = puma.experimental.compute_radiation_axial(
                ws, (128, 255), direction, 10000, random_seed=42,
            )
            betas.append(beta)
        print(betas)
        np.testing.assert_approx_equal(betas[0], betas[1], 2)
        np.testing.assert_approx_equal(betas[0], betas[2], 2)
        np.testing.assert_approx_equal(betas[1], betas[2], 2)

    def test_void_cutoff_above_old_sentinel(self):
        # The pre-PR-12 axial path used a 1e4 sentinel during binarization;
        # cutoffs above 1e4 silently broke. The new mask-based binarization
        # must run cleanly with void_cutoff=(10000, 20000).
        ws = puma.Workspace.from_shape_value((20, 20, 20), 5000)
        ws.matrix[:, :, :8] = 15000
        beta, beta_std, _ = puma.experimental.compute_radiation_axial(
            ws, (10000, 20000), 'z', 50, random_seed=42,
        )
        self.assertTrue(np.isfinite(beta))
        self.assertTrue(beta >= 0)

    def test_orthotropic_assembly_via_three_calls(self):
        # On an isotropic random fixture, the per-direction axial betas
        # should agree within sampling noise. Documents the
        # build-orthotropic-from-3-calls workflow.
        rng = np.random.default_rng(0)
        ws = puma.Workspace.from_shape_value((50, 50, 50), 0)
        ws.voxel_length = 1e-6
        ws.matrix = rng.choice([0, 1], size=(50, 50, 50), p=[0.7, 0.3]).astype(np.uint16)
        betas = []
        for direction in ('x', 'y', 'z'):
            beta, _, _ = puma.experimental.compute_radiation_axial(
                ws, (0, 0), direction, 500, random_seed=42,
            )
            betas.append(beta)
        # Sampling noise on an isotropic 70/30 fixture should keep the three
        # values within ~15% of each other.
        mean = np.mean(betas)
        for b in betas:
            self.assertLess(abs(b - mean) / mean, 0.15)

    def test_source_sampling_without_replacement(self):
        # Direct-instantiate AxialRadiationSolver and exercise
        # _select_sources without running the full fit; assert all source
        # locations are unique.
        rng = np.random.default_rng(0)
        ws = puma.Workspace.from_shape_value((20, 20, 20), 0)
        ws.voxel_length = 1e-6
        ws.matrix = rng.choice([0, 1], size=(20, 20, 20), p=[0.5, 0.5]).astype(np.uint16)
        solver = AxialRadiationSolver(ws, (0, 0), 'z', 200, 1000, None, random_seed=42)
        solver.error_check()
        solver._select_sources()
        unique = np.unique(solver.source_locations, axis=0)
        np.testing.assert_equal(unique.shape, solver.source_locations.shape)

    def test_transparent_direction_returns_zero_beta(self):
        # solid wall at y=0 only: casting 'x' never hits and must report
        # beta = 0 with all-positive-infinity distances, not raise
        ws = puma.Workspace.from_array(np.zeros((10, 8, 6), dtype=np.uint16))
        ws.matrix[:, 0, :] = 1
        beta, beta_std, rays = puma.experimental.compute_radiation_axial(
            ws, (0, 0), 'x', 50, random_seed=0)
        self.assertEqual((beta, beta_std), (0.0, 0.0))
        self.assertTrue(np.isposinf(rays).all())
        beta_y, _, _ = puma.experimental.compute_radiation_axial(
            ws, (0, 0), 'y', 50, random_seed=0)
        self.assertTrue(np.isfinite(beta_y) and beta_y > 0)


class TestSphericalRayCastingPrimitive(unittest.TestCase):

    def test_periodic_walls_block_wrapped_rays(self):
        # solid walls on the three zero-planes: under periodic wrap every exit
        # re-enters into a wall, so no path may exceed the void-box diagonal
        n = 20
        mat = np.zeros((n, n, n), dtype=np.uint16)
        mat[0, :, :] = 1
        mat[:, 0, :] = 1
        mat[:, :, 0] = 1
        rc = RayCasting(mat, 500, np.array([[10, 10, 10]]), 0, boundary_behavior=1)
        rc.error_check()
        rc.generate_spherical_walkers()
        rc.expand_sources()
        total = np.linalg.norm(rc.rays_distances, axis=1)
        self.assertLess(float(total.max()), np.sqrt(3) * (n - 1) + 2)


class TestAxialRayCastingPrimitive(unittest.TestCase):

    def test_class_isolation(self):
        # Build a ws-shape matrix with a solid plane at z=3; rays from any
        # in-plane source should hit at offset 3 (or fewer with periodic wrap).
        m = np.zeros((4, 4, 6), dtype=np.uint16)
        m[:, :, 3] = 1
        sources = np.array([[0, 0, 0], [2, 2, 0], [3, 3, 1]])
        tracer = AxialRayCasting(m, sources, 'z')
        tracer.error_check()
        tracer.expand_sources()
        np.testing.assert_array_equal(tracer.ray_distances, [3.0, 3.0, 2.0])

    def test_all_void_slice_yields_inf(self):
        # A column with no solid at the source's in-plane coordinate must
        # report np.inf (periodic continuation never hits solid).
        m = np.zeros((1, 1, 8), dtype=np.uint16)
        sources = np.array([[0, 0, 4]])
        tracer = AxialRayCasting(m, sources, 'z')
        tracer.error_check()
        tracer.expand_sources()
        self.assertTrue(np.isinf(tracer.ray_distances[0]))


class TestExtinctionFitPrimitive(unittest.TestCase):

    def test_returns_finite_beta(self):
        # Synthetic exponentials with rate beta_true=0.05/voxel; voxel_length
        # converts to physical units.
        rng = np.random.default_rng(42)
        samples = rng.exponential(scale=20.0, size=10000)
        beta, beta_std = _fit_single_direction_impl(samples, voxel_length=1e-6)
        # Expected: beta_voxels=0.05 / 1e-6 = 50000 (1/m). Allow ~10% MC noise.
        self.assertTrue(np.isfinite(beta))
        self.assertGreater(beta, 45000)
        self.assertLess(beta, 55000)

    def test_all_posinf_returns_zero_beta(self):
        # the tracer's no-hit sentinel: a fully transparent direction
        with patch('pumapy.physics_models.particle.extinction_fit.print_warning') as mock_warn:
            beta, beta_std = _fit_single_direction_impl(np.full(10, np.inf), voxel_length=1.0)
        mock_warn.assert_called_once()
        self.assertEqual((beta, beta_std), (0.0, 0.0))

    def test_invalid_all_nonfinite_raises(self):
        # NaN or negative infinity are corrupt inputs, not no-hit sentinels
        with self.assertRaises(ValueError):
            _fit_single_direction_impl(np.full(10, np.nan), voxel_length=1.0)
        with self.assertRaises(ValueError):
            _fit_single_direction_impl(np.full(10, -np.inf), voxel_length=1.0)

    def test_support_truncation_inflates_beta(self):
        # a support clipped below the data range drops the free-path tail and
        # inflates the fitted rate; the data-driven support recovers it
        rng = np.random.default_rng(7)
        diag = float(np.sqrt(3.0) * 40.0)
        samples = rng.exponential(scale=0.7 * diag, size=200000)
        _, _, _, b_trunc, _ = _compute_curves_and_fit(samples[samples < diag], diag, 10000)
        _, _, _, b_full, _ = _compute_curves_and_fit(samples, float(samples.max()) * 1.01, 10000)
        true_rate = 1.0 / (0.7 * diag)
        self.assertGreater(b_trunc / true_rate, 1.4)
        self.assertLess(abs(b_full / true_rate - 1.0), 0.05)

    def test_mixed_inf_warns_and_fits(self):
        rng = np.random.default_rng(42)
        samples = rng.exponential(scale=20.0, size=10000)
        finite_only_beta, _ = _fit_single_direction_impl(samples, voxel_length=1.0)
        mixed = np.concatenate([samples, np.full(1000, np.inf)])
        with patch('pumapy.physics_models.particle.extinction_fit.print_warning') as mock_warn:
            mixed_beta, _ = _fit_single_direction_impl(mixed, voxel_length=1.0)
        mock_warn.assert_called_once()
        # Conditional-on-hit: dropping the inf entries should give a fit
        # numerically equivalent to the finite-only fit.
        np.testing.assert_allclose(mixed_beta, finite_only_beta, rtol=1e-12)


if __name__ == '__main__':
    unittest.main()
