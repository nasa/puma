import unittest
import pumapy as puma
import numpy as np
np.random.seed(0)


class TestCylinderSquareArray(unittest.TestCase):

    def test_2d_square_array(self):
        ws = puma.generate_cylinder_square_array(300, 0.8, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (300, 300, 1))
        np.testing.assert_almost_equal(ws.porosity(), 0.8, 3)

        ws = puma.generate_cylinder_square_array(300, 0.8, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (300, 300, 1))
        np.testing.assert_almost_equal(ws.porosity(cutoff=(0, 127)), 0.8, 3)


class TestSphere(unittest.TestCase):

    def test_sphere(self):
        ws = puma.generate_sphere((100, 100, 100), (50, 50, 50), 80, segmented=True)
        analytical_porosity = (100. ** 3 - (4./3.) * np.pi * (40. ** 3)) / (100. ** 3)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        np.testing.assert_almost_equal(ws.porosity(), analytical_porosity, 4)

        ws = puma.generate_sphere((100, 100, 100), (50, 50, 50), 80, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        np.testing.assert_almost_equal(ws.porosity(cutoff=(0, 127)), analytical_porosity, 4)

    def test_sphere_near_faces_and_float_diameter(self):
        # every documented-valid center must generate, including centers
        # within the stamp reach of a face, for both diameter parities
        for diameter, center in [(20, (0, 25, 25)), (20, (49, 25, 25)), (21, (0, 25, 25)),
                                 (20, (25, 0, 25)), (20, (25, 25, 49))]:
            ws = puma.generate_sphere((50, 50, 50), center, diameter, segmented=True)
            np.testing.assert_equal(ws.matrix.shape, (50, 50, 50))
            self.assertGreater(np.count_nonzero(ws.matrix), 100)

        ws = puma.generate_sphere((50, 50, 50), (25, 25, 25), 10.0, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (50, 50, 50))
        analytical = 4. / 3. * np.pi * 5. ** 3
        self.assertLess(abs(np.count_nonzero(ws.matrix) - analytical) / analytical, 0.1)

    def test_sphere_center(self):
        # odd diameters center on the voxel, even ones on the corner half a voxel below it
        for diameter, offset in [(11, 0.), (21, 0.), (10, -0.5), (20, -0.5)]:
            ws = puma.generate_sphere((40, 36, 44), (20, 17, 23), diameter)
            np.testing.assert_array_equal(np.argwhere(ws.matrix).mean(axis=0), np.add((20, 17, 23), offset))


class TestRandomSpheres(unittest.TestCase):

    def test_random_spheres(self):
        ws = puma.generate_random_spheres(shape=(100, 100, 100), diameter=4, porosity=0.75,
                                          allow_intersect=True, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity() - 0.75), 0.001)

        ws = puma.generate_random_spheres(shape=(100, 100, 100), diameter=8, porosity=0.8,
                                          allow_intersect=True, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity(cutoff=(0, 127)) - 0.8), 0.001)

        ws = puma.generate_random_spheres(shape=(50, 50, 50), diameter=4, porosity=0.8,
                                          allow_intersect=False, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (50, 50, 50))
        self.assertLess(abs(ws.porosity(cutoff=(0, 127)) - 0.8), 0.001)


class TestPitting(unittest.TestCase):

    def test_pitting_smoke(self):
        # half-void block: pits must remove material and hand back a
        # uint16 contiguous matrix of the original shape
        import random
        ws = puma.Workspace.from_shape_value((30, 30, 30), 255)
        ws.matrix[:15] = 0
        void_before = ws.porosity(cutoff=(0, 127))
        random.seed(0)
        puma.experimental.generate_pitting(ws, 128, 4, 3, 0.005)
        np.testing.assert_equal(ws.matrix.shape, (30, 30, 30))
        self.assertGreater(ws.porosity(cutoff=(0, 127)), void_before)
        self.assertEqual(ws.matrix.dtype, np.uint16)
        self.assertTrue(ws.matrix.flags['C_CONTIGUOUS'])

        # a fractional threshold selects the same solid as its ceiling and removes as much
        pitted = []
        for threshold in (127.5, 128):
            ws = puma.Workspace.from_shape_value((30, 30, 30), 255)
            ws.matrix[:15] = 127
            random.seed(0)
            puma.experimental.generate_pitting(ws, threshold, 2, 0, 0.0011)
            pitted.append(ws.matrix)
        np.testing.assert_array_equal(pitted[0], pitted[1])


class TestRandomFibers(unittest.TestCase):

    def test_random_fibers(self):
        ws = puma.generate_random_fibers(shape=(100, 100, 100), radius=2, porosity=0.8, length=50, max_iter=6,
                                         allow_intersect=True, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)

        ws = puma.generate_random_fibers(shape=(100, 100, 100), radius=2, nfibers=100, phi=20, theta=90, length=100,
                                         max_iter=6, allow_intersect=True, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertEqual(ws.max(), 100)

        ws = puma.generate_random_fibers(shape=(50, 50, 50), radius=2, porosity=0.8, length=50, max_iter=6,
                                         allow_intersect=False, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (50, 50, 50))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)

        ws = puma.generate_random_fibers(shape=(100, 100, 100), radius=2, porosity=0.8, length=50, max_iter=6,
                                         allow_intersect=True, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity(cutoff=(0, 127)) - 0.8), 0.01)
        
        
    def test_random_fibers_isotropic(self):
        ws = puma.generate_random_fibers_isotropic(shape=(100, 100, 100), radius=4, porosity=0.8, length=50, max_iter=7,
                                         allow_intersect=True, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)

        ws = puma.generate_random_fibers_isotropic(shape=(50, 50, 50), radius=2, porosity=0.8, length=50, max_iter=7,
                                         allow_intersect=False, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (50, 50, 50))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)

        ws = puma.generate_random_fibers_isotropic(shape=(100, 100, 100), radius=2, porosity=0.8, length=50, max_iter=7,
                                         allow_intersect=True, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity(cutoff=(0, 127)) - 0.8), 0.01)

    def test_random_fibers_transverseisotropic(self):
        ws = puma.generate_random_fibers_transverseisotropic(shape=(100, 100, 100), radius=4, porosity=0.8, direction='x', variation=0, length=50, max_iter=7,allow_intersect=True, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)

        ws = puma.generate_random_fibers_transverseisotropic(shape=(50, 50, 50), radius=2, porosity=0.8, direction='z', variation=15, length=50, max_iter=7,allow_intersect=False, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (50, 50, 50))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)

        ws = puma.generate_random_fibers_transverseisotropic(shape=(100, 100, 100), radius=2, porosity=0.8, direction='y', variation=30, length=50, max_iter=7, allow_intersect=True, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity(cutoff=(0, 127)) - 0.8), 0.01)
        
    def test_random_fibers_1d(self):
        ws = puma.generate_random_fibers_1D(shape=(100, 100, 100), radius=4, porosity=0.8, direction='x', length=50, max_iter=7,allow_intersect=True, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)
        self.assertEqual(ws.orientation.dtype, np.float64)

        ws = puma.generate_random_fibers_1D(shape=(50, 50, 50), radius=2, porosity=0.8, direction='z', length=50, max_iter=7,allow_intersect=False, segmented=True)
        np.testing.assert_equal(ws.matrix.shape, (50, 50, 50))
        self.assertLess(abs(ws.porosity() - 0.8), 0.01)

        ws = puma.generate_random_fibers_1D(shape=(100, 100, 100), radius=2, porosity=0.8, direction='y', length=50, max_iter=7, allow_intersect=True, segmented=False)
        np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
        self.assertLess(abs(ws.porosity(cutoff=(0, 127)) - 0.8), 0.01)

    def test_51x44x87fibers_nfibers(self):
        nfibers = 100
        shape = (51, 44, 87)
        ws = puma.generate_random_fibers(shape=shape, radius=3, nfibers=nfibers, phi=20, theta=90, length=200,
                                         allow_intersect=True)

        self.assertEqual(ws.get_shape(), shape)
        self.assertEqual(ws.unique_values().shape[0], nfibers + 1)

    def test_fibers_porosity(self):
        porosity = 0.8
        ws = puma.generate_random_fibers(shape=(100, 100, 100), radius=3, porosity=porosity, phi=20, theta=90, length=200,
                                         allow_intersect=True, max_iter=20)

        self.assertLess(abs(puma.compute_volume_fraction(ws, (0, 0)) - porosity), 1e-2)

    def test_fibers_nfibers_nointersection(self):
        nfibers = 100
        ws = puma.generate_random_fibers(shape=(100, 100, 100), radius=3, nfibers=nfibers, phi=20, theta=90, length=200,
                                         allow_intersect=False)

        self.assertEqual(ws.unique_values().shape[0], nfibers + 1)

    def test_fibers_porosity_nointersection(self):
        porosity = 0.9
        ws = puma.generate_random_fibers(shape=(100, 100, 100), radius=3, porosity=porosity, phi=20, theta=90, length=200,
                                         allow_intersect=False, max_iter=20)

        self.assertLess(abs(puma.compute_volume_fraction(ws, (0, 0)) - porosity), 1e-2)

    def test_fibers_porosity_labels_never_reused(self):
        # a fully overwritten fiber must not free its ID for the next pass:
        # with unique labels the printed counter is strictly increasing
        import io
        import re
        from contextlib import redirect_stdout
        puma.set_random_seed(2)
        buf = io.StringIO()
        with redirect_stdout(buf):
            puma.generate_random_fibers_isotropic(shape=(30, 30, 30), radius=3, porosity=0.2,
                                                  length=6, max_iter=5, allow_intersect=True, segmented=True)
        counts = [int(m) for m in re.findall(r"Fibers created: (\d+)", buf.getvalue())]
        self.assertGreater(len(counts), 10)
        self.assertTrue(all(b > a for a, b in zip(counts, counts[1:])))

    def test_fibers_porosity_long_fibers_small_domain(self):
        # long fibers clipped by a small domain: the volume each fiber adds inside it varies widely
        for seed in (0, 4, 8):
            puma.set_random_seed(seed)
            ws = puma.generate_random_fibers_isotropic(shape=(50, 50, 50), radius=2, porosity=0.7, length=200,
                                                       max_iter=6)
            self.assertLess(abs(ws.porosity() - 0.7), 0.01)


class TestTPMS(unittest.TestCase):

    def test_tpms(self):
        shape = (100, 100, 100)  # size of the domain, in voxels.
        w = 0.08  # angular frequency, in radians per voxel
        q = 0.2  # offset added to the field
        for equation, porosity in enumerate((0.816441, 0.737627, 0.616221)):
            ws = puma.generate_tpms(shape, w, q, equation=equation)
            np.testing.assert_equal(ws.matrix.shape, (100, 100, 100))
            self.assertAlmostEqual(ws.porosity(), porosity, places=4)

    def test_tpms_cyclic_invariance(self):
        # all three nodal equations are invariant under the cyclic axis
        # permutation (x,y,z) -> (y,z,x): the field must equal its transpose
        for equation in (0, 1, 2):
            ws = puma.generate_tpms((48, 48, 48), 0.08, 0.2, equation=equation, segmented=False)
            a = ws.matrix.astype(float)
            residual = np.abs(a - np.transpose(a, (1, 2, 0))).max()
            self.assertLessEqual(residual, 1e-12, "equation={}".format(equation))


if __name__ == '__main__':
    unittest.main()
