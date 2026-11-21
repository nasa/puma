import unittest
import pumapy as puma
import numpy as np
from scipy.ndimage import gaussian_filter


class TestFilters(unittest.TestCase):

    def test_median(self):
        # a single bright voxel is removed, a slab three voxels thick is kept
        ws = puma.Workspace.from_shape_value((9, 9, 9), 100)
        ws[2:5] = 200
        ws[7, 4, 4] = 200
        expected = ws.matrix.copy()
        expected[7, 4, 4] = 100
        puma.filter_median(ws, size=3)
        np.testing.assert_equal(ws.matrix, expected)

    def test_gaussian(self):
        ws = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"), 1.3e-6)
        puma.compute_orientation_st(ws, cutoff=(90, 255))
        matrix, orientation = ws.matrix.astype(float), ws.orientation.copy()
        puma.filter_gaussian(ws, sigma=2, apply_on_orientation=True)
        np.testing.assert_allclose(ws.matrix, gaussian_filter(matrix, 2, mode='nearest'), atol=0.5)
        self.assertFalse(np.allclose(ws.orientation, orientation))
        oriented = np.linalg.norm(orientation, axis=3) > 0
        np.testing.assert_allclose(np.linalg.norm(ws.orientation[oriented], axis=1), 1)

    def test_edt(self):
        # one voxel outside the cutoff: every other voxel holds its Euclidean distance to it
        ws = puma.Workspace.from_shape_value((9, 9, 9), 1)
        ws[4, 4, 4] = 0
        puma.filter_edt(ws, cutoff=(1, 1))
        np.testing.assert_allclose(ws.matrix, np.sqrt(((np.indices((9, 9, 9)) - 4) ** 2).sum(axis=0)))

    def test_mean(self):
        # a single voxel of 2690 spreads over its 3x3x3 window: 99.6 rounds to 100
        ws = puma.Workspace.from_shape((9, 9, 9))
        ws[4, 4, 4] = 2690
        puma.filter_mean(ws, size=3)
        expected = np.zeros((9, 9, 9))
        expected[3:6, 3:6, 3:6] = 100
        np.testing.assert_equal(ws.matrix, expected)

    def test_erode(self):
        # a cube shrinks by the ball radius on each face
        ws = puma.Workspace.from_shape((11, 11, 11))
        ws[2:9, 2:9, 2:9] = 1
        puma.filter_erode(ws, (1, 1), size=2)
        expected = np.zeros((11, 11, 11))
        expected[4:7, 4:7, 4:7] = 1
        np.testing.assert_equal(ws.matrix, expected)

    def test_dilate(self):
        # a single voxel grows into the ball of the given radius
        ws = puma.Workspace.from_shape((15, 15, 15))
        ws[7, 7, 7] = 1
        puma.filter_dilate(ws, cutoff=(1, 1), size=3)
        np.testing.assert_equal(ws.matrix, ((np.indices((15, 15, 15)) - 7) ** 2).sum(axis=0) <= 9)

    def test_opening(self):
        # a 5^3 cube loses its edges and corners, an isolated voxel is removed
        ws = puma.Workspace.from_shape((11, 11, 11))
        ws[1:6, 1:6, 1:6] = 1
        ws[8, 8, 8] = 1
        puma.filter_opening(ws, (1, 1), size=1)
        idx = np.indices((11, 11, 11))
        on_faces = np.logical_or(idx == 1, idx == 5).sum(axis=0)
        np.testing.assert_equal(ws.matrix, np.all((idx >= 1) & (idx <= 5), axis=0) & (on_faces <= 1))

    def test_closing(self):
        # a one-voxel hole in a cube is filled, the cube is kept
        ws = puma.Workspace.from_shape((11, 11, 11))
        ws[2:9, 2:9, 2:9] = 1
        ws[5, 5, 5] = 0
        puma.filter_closing(ws, (1, 1), size=1)
        expected = np.zeros((11, 11, 11))
        expected[2:9, 2:9, 2:9] = 1
        np.testing.assert_equal(ws.matrix, expected)


if __name__ == '__main__':
    unittest.main()
