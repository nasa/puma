import unittest
from unittest.mock import patch
import numpy as np
import pumapy as puma

from pumapy.physics_models.particle.axial_raycasting import AxialRayCasting
from pumapy.physics_models.particle.raycasting import RayCasting
from pumapy.physics_models.particle.radiation_solver import AxialRadiationSolver
from pumapy.physics_models.particle.extinction_fit import censored_exponential_rate, survival_curve


def plate_gap(a, side):
    # void gap of a voxels between solid planes normal to z, periodic in x and y
    m = np.zeros((side, side, a + 2), dtype=np.uint16)
    m[:, :, 0] = 1
    m[:, :, -1] = 1
    ws = puma.Workspace.from_array(m)
    ws.voxel_length = 1.
    return ws


class TestRadiation(unittest.TestCase):

    def test_novoid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        with self.assertRaises(Exception):
            puma.experimental.compute_radiation(ws, (0, 0), 1, 50)

    def test_nosolid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 0)
        with self.assertRaises(Exception):
            puma.experimental.compute_radiation(ws, (0, 0), 1, 50)

    def test_basic(self):
        # one void voxel in solid: each ray leaves it at the face its direction reaches first
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        ws[4, 4, 4] = 0
        beta, _, ray_lengths, hit_mask = puma.experimental.compute_radiation(ws, (0, 0), 1, 100)
        tracer = RayCasting(ws.matrix, 100, np.argwhere(ws.matrix == 0), 0)
        tracer.generate_spherical_walkers()
        exact = 0.5 / np.abs(tracer.spherical_walkers[:, :3]).max(axis=1)
        self.assertTrue(hit_mask.all())
        np.testing.assert_allclose(ray_lengths / ws.voxel_length, exact, rtol=1e-9)
        np.testing.assert_allclose(beta, hit_mask.size / ray_lengths.sum(), rtol=1e-12)

    def test_sphere(self):
        # spherical cavity, R = 40 voxels: forward distances from interior points average 3R/4, beta = 4 / (3R)
        ws_sphere = puma.import_3Dtiff(puma.path_to_example_file("100_sphere_r40.tif"), 1e-6)
        beta, beta_std, _, hit_mask = puma.experimental.compute_radiation(ws_sphere, (128, 255), 1000, 100,
                                                                          random_seed=0)
        self.assertTrue(hit_mask.all())
        np.testing.assert_allclose(beta, 4. / (3. * 40e-6), rtol=0.03)
        self.assertLess(beta_std, 0.02 * beta)

    def test_void_cutoff_respected(self):
        # void_cutoff (not the raw grayscale value) must drive source placement
        # and sanity checks. Build a ws with no raw zeros: solid=20, void=7.
        ws = puma.Workspace.from_shape_value((20, 20, 20), 20)
        ws.matrix[:, :, :5] = 7
        beta, _, _, _ = puma.experimental.compute_radiation(ws, (5, 10), 4, 20)
        self.assertTrue(np.isfinite(beta))
        self.assertTrue(beta >= 0)

    def test_plate_gap_exact(self):
        # every void voxel a source: lengths exact from each source height and direction, no sampling error
        a, side, particles = 10, 4, 100
        ws = plate_gap(a, side)
        beta, beta_std, ray_lengths, hit_mask = puma.experimental.compute_radiation(ws, (0, 0), side * side * a,
                                                                                    particles)
        sources = np.argwhere(ws.matrix == 0)
        tracer = RayCasting(ws.matrix, particles, sources, 0)
        tracer.generate_spherical_walkers()
        s_z = np.tile(tracer.spherical_walkers[:, 2], sources.shape[0])
        z_c = np.repeat(sources[:, 2] + 0.5, particles)
        exact = np.where(s_z > 0, (a + 1 - z_c) / np.where(s_z > 0, s_z, 1), (z_c - 1) / np.where(s_z < 0, -s_z, 1))
        limit = 2. * np.sqrt(side ** 2 + side ** 2 + (a + 2) ** 2)
        np.testing.assert_allclose(ray_lengths, np.minimum(exact, limit), rtol=0, atol=1e-9)
        np.testing.assert_array_equal(hit_mask, exact <= limit)
        np.testing.assert_allclose(beta, np.count_nonzero(exact <= limit) / np.minimum(exact, limit).sum(), rtol=1e-12)
        self.assertEqual(beta_std, 0.)

    def test_physical_units(self):
        ws = plate_gap(6, 4)
        b1, s1, l1, h1 = puma.experimental.compute_radiation(ws, (0, 0), 20, 50, random_seed=0)
        ws.voxel_length = 2.
        b2, s2, l2, h2 = puma.experimental.compute_radiation(ws, (0, 0), 20, 50, random_seed=0)
        np.testing.assert_allclose([b2, s2], [b1 / 2., s1 / 2.], rtol=1e-12)
        np.testing.assert_allclose(l2, 2. * l1, rtol=1e-12)
        np.testing.assert_array_equal(h1, h2)


class TestAxialRadiation(unittest.TestCase):

    def test_novoid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        with self.assertRaises(Exception):
            puma.experimental.compute_radiation_axial(ws, (0, 0), 'z', 10)

    def test_nosolid(self):
        ws = puma.Workspace.from_shape_value((10, 10, 10), 0)
        with self.assertRaises(Exception):
            puma.experimental.compute_radiation_axial(ws, (0, 0), 'z', 10)

    def test_basic(self):
        # one solid voxel: only the nine sources in its column hit it, along +z across the periodic boundary; the
        # other rays are censored at the domain length
        ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        ws[4, 4, 4] = 0
        beta, _, ray_lengths, hit_mask = puma.experimental.compute_radiation_axial(ws, (1, 1), 'z', 1000)
        np.testing.assert_allclose(np.sort(ray_lengths[hit_mask]), np.arange(0.5, 9.) * ws.voxel_length, rtol=1e-12)
        np.testing.assert_allclose(ray_lengths[~hit_mask], 10. * ws.voxel_length, rtol=1e-12)
        np.testing.assert_allclose(beta, 9. / ray_lengths.sum(), rtol=1e-12)

    def test_sphere(self):
        # spherical cavity, R = 40 voxels: forward distances average 3R/4 along any fixed direction too
        for direction in ('x', 'y', 'z'):
            ws = puma.import_3Dtiff(puma.path_to_example_file("100_sphere_r40.tif"), 1e-6)
            beta, _, _, hit_mask = puma.experimental.compute_radiation_axial(
                ws, (128, 255), direction, 10000, random_seed=42,
            )
            self.assertTrue(hit_mask.all())
            np.testing.assert_allclose(beta, 4. / (3. * 40e-6), rtol=0.03)

    def test_large_void_cutoff(self):
        ws = puma.Workspace.from_shape_value((20, 20, 20), 5000)
        ws.matrix[:, :, :8] = 15000
        beta, _, _, _ = puma.experimental.compute_radiation_axial(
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
            beta, _, _, _ = puma.experimental.compute_radiation_axial(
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
        solver = AxialRadiationSolver(ws, (0, 0), 'z', 200, None, random_seed=42)
        solver.error_check()
        solver._select_sources()
        unique = np.unique(solver.source_locations, axis=0)
        np.testing.assert_equal(unique.shape, solver.source_locations.shape)

    def test_transparent_direction_returns_zero_beta(self):
        # solid wall at y=0 only: along x every ray is censored, beta = 0 and its error undefined
        ws = puma.Workspace.from_array(np.zeros((10, 8, 6), dtype=np.uint16))
        ws.voxel_length = 1.
        ws.matrix[:, 0, :] = 1
        with patch('pumapy.physics_models.particle.radiation_solver.print_warning') as mock_warn:
            beta, beta_std, ray_lengths, hit_mask = puma.experimental.compute_radiation_axial(
                ws, (0, 0), 'x', 50, random_seed=0)
        mock_warn.assert_called_once()
        self.assertEqual(beta, 0.)
        self.assertTrue(np.isnan(beta_std))
        np.testing.assert_array_equal(ray_lengths, 10.)
        self.assertFalse(hit_mask.any())
        beta_y, _, _, _ = puma.experimental.compute_radiation_axial(
            ws, (0, 0), 'y', 50, random_seed=0)
        self.assertTrue(np.isfinite(beta_y) and beta_y > 0)

    def test_misses_censored_at_the_domain_length(self):
        # half of the x-columns are open: their rays are censored at the domain length, so beta falls as the cell
        # is repeated along x
        cell = np.zeros((10, 10, 10), dtype=np.uint16)
        cell[0:2, 0:5, :] = 1
        betas = []
        for tiles in (1, 2):
            ws = puma.Workspace.from_array(np.tile(cell, (tiles, 1, 1)))
            ws.voxel_length = 1.
            with patch('pumapy.physics_models.particle.radiation_solver.print_warning') as mock_warn:
                beta, _, ray_lengths, hit_mask = puma.experimental.compute_radiation_axial(
                    ws, (0, 0), 'x', 500, random_seed=0)
            mock_warn.assert_called_once()
            np.testing.assert_array_equal(ray_lengths[~hit_mask], 10. * tiles)
            np.testing.assert_array_equal(np.unique(ray_lengths[hit_mask]), np.arange(0.5, 8., 1.))
            np.testing.assert_allclose(beta, np.count_nonzero(hit_mask) / ray_lengths.sum(), rtol=1e-12)
            betas.append(beta)
        self.assertLess(betas[1], betas[0])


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
        self.assertTrue(rc.hit_mask.all())
        self.assertLess(float(rc.ray_lengths.max()), np.sqrt(3) * (n - 1) + 2)

    def test_exact_ties(self):
        # rays through voxel edges and corners, some across the periodic faces: exact lengths to the solid plane x = 10
        plane = np.zeros((20, 20, 3), dtype=np.uint16)
        plane[10, :, :] = 1
        cases = [(plane, source, direction, x_travel * np.linalg.norm(direction))
                 for source, direction, x_travel in (((2, 2, 1), (1, 1, 0), 7.5), ((12, 15, 1), (1, 1, 0), 17.5),
                                                     ((17, 2, 1), (-1, 1, 0), 6.5), ((2, 2, 1), (1, 1, 1), 7.5))]
        # a ray only touching the edge of a solid voxel passes it, in either orientation, and enters (5, 5)
        edge = np.zeros((10, 10, 3), dtype=np.uint16)
        edge[3, 2, :] = edge[5, 5, :] = 1
        cases += [(m, (2, 2, 1), (1, 1, 0), 2.5 * np.sqrt(2)) for m in (edge, edge.transpose(1, 0, 2).copy())]
        # likewise along (3, 1, 0), from two starting points: it passes (4, 2) and enters (7, 4)
        edge = np.zeros((12, 12, 3), dtype=np.uint16)
        edge[4, 2, :] = edge[7, 4, :] = 1
        cases += [(np.roll(edge, dy, axis=1), (2, 2 + dy, 1), (3, 1, 0), 1.5 * np.sqrt(10)) for dy in (0, 2)]
        for mat, source, direction, length in cases:
            rc = RayCasting(mat, 1, np.array([source]), 0, boundary_behavior=1)
            rc.error_check()
            rc.generate_spherical_walkers()
            rc.spherical_walkers[:, :3] = direction
            rc.expand_sources()
            self.assertTrue(rc.hit_mask.all())
            np.testing.assert_allclose(rc.ray_lengths, length, rtol=1e-12)


class TestAxialRayCastingPrimitive(unittest.TestCase):

    def test_class_isolation(self):
        # Build a ws-shape matrix with a solid plane at z=3; rays from any
        # in-plane source travel from the voxel centre to the plane's face.
        m = np.zeros((4, 4, 6), dtype=np.uint16)
        m[:, :, 3] = 1
        sources = np.array([[0, 0, 0], [2, 2, 0], [3, 3, 1]])
        tracer = AxialRayCasting(m, sources, 'z')
        tracer.error_check()
        tracer.expand_sources()
        np.testing.assert_array_equal(tracer.ray_lengths, [2.5, 2.5, 1.5])
        self.assertTrue(tracer.hit_mask.all())

    def test_all_void_slice_is_censored(self):
        # A column with no solid at the source's in-plane coordinate never hits
        # under periodic continuation: censored at the domain length.
        m = np.zeros((1, 1, 8), dtype=np.uint16)
        sources = np.array([[0, 0, 4]])
        tracer = AxialRayCasting(m, sources, 'z')
        tracer.error_check()
        tracer.expand_sources()
        self.assertEqual(tracer.ray_lengths[0], 8.)
        self.assertFalse(tracer.hit_mask[0])


class TestCensoredExponentialRate(unittest.TestCase):

    def test_recovers_rate_with_censoring(self):
        # exponential lengths of rate 0.05 censored at 30, 400 sources of 25 rays: the rate is recovered within its
        # sampling uncertainty and its standard error covers it about 95 percent of the time
        rng = np.random.default_rng(0)
        rate, limit, replicates = 0.05, 30., 200
        estimates, covered = [], 0
        for _ in range(replicates):
            free = rng.exponential(1. / rate, size=(400, 25))
            beta, beta_std = censored_exponential_rate((free <= limit).sum(axis=1),
                                                       np.minimum(free, limit).sum(axis=1), 10 ** 9)
            estimates.append(beta)
            covered += abs(beta - rate) <= 1.96 * beta_std
        self.assertLess(abs(np.mean(estimates) / rate - 1.), 0.01)
        self.assertGreater(covered / replicates, 0.9)
        self.assertLess(covered / replicates, 0.99)

    def test_degenerate_inputs(self):
        beta, beta_std = censored_exponential_rate([0, 0], [5., 7.], 10)
        self.assertEqual(beta, 0.)
        self.assertTrue(np.isnan(beta_std))
        beta, beta_std = censored_exponential_rate([3], [6.], 10)
        self.assertEqual(beta, 0.5)
        self.assertTrue(np.isnan(beta_std))
        # every void voxel a source: nothing is left to sample
        self.assertEqual(censored_exponential_rate([1, 2, 0], [2., 3., 4.], 3)[1], 0.)

    def test_survival_curve_reaches_the_longest_length(self):
        # censored rays keep the curve at its last value up to the longest observed length
        s, survival = survival_curve(np.array([1., 2., 10.]), np.array([True, True, False]))
        np.testing.assert_allclose(s, [0., 1., 2., 10.])
        np.testing.assert_allclose(survival, [1., 2. / 3., 1. / 3., 1. / 3.])
        s, survival = survival_curve(np.array([5., 7.]), np.array([False, False]))
        np.testing.assert_allclose(s, [0., 7.])
        np.testing.assert_allclose(survival, [1., 1.])


if __name__ == '__main__':
    unittest.main()
