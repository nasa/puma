import unittest
import numpy as np
import pumapy as puma
import os
test_dir = os.path.dirname(os.path.abspath(__file__))


class TestOrientationST(unittest.TestCase):

    def test_artfib(self):
        ws1 = puma.import_vti(os.path.join(test_dir, "testdata", "artifib.vtk"))
        puma.compute_orientation_st(ws1, (128, 255), 0.7, 1.1)
        ws2 = puma.import_vti(os.path.join(test_dir, "testdata", "artifib_orient.vtk"))
        error, mean, std = puma.compute_angular_differences(ws1.matrix, ws1.orientation, ws2.orientation, (128, 255))
        self.assertTrue(mean < 5 and std < 10)

    def test_artfib_edt(self):
        ws1 = puma.import_vti(os.path.join(test_dir, "testdata", "artifib.vtk"))
        puma.compute_orientation_st(ws1, (128, 255), 0.7, 1.1, edt=True)
        ws2 = puma.import_vti(os.path.join(test_dir, "testdata", "artifib_orient.vtk"))
        error, mean, std = puma.compute_angular_differences(ws1.matrix, ws1.orientation, ws2.orientation, (128, 255))
        self.assertTrue(mean < 6 and std < 10)

    def test_segmented_beam(self):
        # 0/1 domain: the default (non-edt) path must keep sub-unit gradient
        # content; the beam is z-invariant so its axis is exactly +-z
        ws = puma.Workspace.from_shape_value((30, 30, 30), 0)
        ws.matrix[13:17, 13:17, :] = 1
        puma.compute_orientation_st(ws, cutoff=(1, 1), sigma=0.7, rho=1.4)
        mean_oz = np.abs(ws.orientation[ws.matrix == 1][:, 2]).mean()
        self.assertGreater(mean_oz, 0.9)

    def test_small_sigma(self):
        # below sigma 0.125 the derivative kernel has no nonzero samples
        ws = puma.Workspace.from_shape_value((20, 20, 20), 0)
        ws.matrix[10, :, 10] = 1
        with self.assertRaises(Exception):
            puma.compute_orientation_st(ws, cutoff=(1, 1), sigma=0.124, rho=1.1)
        # likewise rho: below 0.125 the smoothing is the identity
        with self.assertRaises(Exception):
            puma.compute_orientation_st(ws, cutoff=(1, 1), sigma=0.7, rho=0.124)
        puma.compute_orientation_st(ws, cutoff=(1, 1), sigma=0.125, rho=1.1)
        np.testing.assert_allclose(np.abs(ws.orientation[10, :, 10]), [[0., 1., 0.]] * 20, atol=1e-12)


class TestAngularDifferences(unittest.TestCase):

    def test_non_unit_and_zero_vectors(self):
        # angles must not depend on the input magnitudes; zero vectors fold
        # to 90 degrees
        mat = np.ones((4, 4, 4), dtype=np.uint16)
        o_x_half = np.zeros((4, 4, 4, 3))
        o_x_half[..., 0] = 0.5
        o_x = np.zeros((4, 4, 4, 3))
        o_x[..., 0] = 1.0
        o_y = np.zeros((4, 4, 4, 3))
        o_y[..., 1] = 1.0
        o_zero = np.zeros((4, 4, 4, 3))
        _, mean_parallel, _ = puma.compute_angular_differences(mat, o_x_half, o_x, (1, 1))
        _, mean_ortho, _ = puma.compute_angular_differences(mat, o_x, o_y, (1, 1))
        _, mean_zero, _ = puma.compute_angular_differences(mat, o_zero, o_x, (1, 1))
        np.testing.assert_allclose(mean_parallel, 0.0, atol=1e-9)
        np.testing.assert_allclose(mean_ortho, 90.0, atol=1e-9)
        np.testing.assert_allclose(mean_zero, 90.0, atol=1e-9)


if __name__ == '__main__':
    unittest.main()
