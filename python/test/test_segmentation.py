import unittest
import numpy as np
import pumapy as puma


class TestSegmentation(unittest.TestCase):

    def test_identify_porespace(self):
        ws = puma.generate_sphere((100, 100, 100), (50, 50, 50), 40, segmented=False)
        ws_cp = ws.copy()
        ws_cp.binarize_range((1, 255))

        ws.binarize_range((1, 253))
        pores = puma.identify_porespace(ws, (1, 1))

        np.testing.assert_equal(np.where(pores == 0), np.where(ws.matrix == 1))
        np.testing.assert_equal(np.where(pores == 1, 1, 0).sum(), np.where(ws_cp.matrix == 0, 1, 0).sum())

    def test_fill_closed_pores(self):
        ws = puma.generate_random_spheres((100, 100, 100), diameter=20, porosity=0.8, allow_intersect=True, segmented=False)
        ws_cp = ws.copy()
        ws_cp.binarize_range((1, 250))

        ws.binarize_range((1, 250))
        filled_ws, pores = puma.fill_closed_pores(ws, (1, 1), fill_value=2, return_pores=True)

        np.testing.assert_equal(np.where(pores == 0), np.where(ws.matrix == 1))
        np.testing.assert_equal(np.where(pores >= 1, 1, 0).sum(), np.where(ws_cp.matrix == 0, 1, 0).sum())
        np.testing.assert_equal(np.where(pores >= 2), np.where(filled_ws.matrix == 2))

    def test_fill_closed_pores_open_channel(self):
        # a pore is open when it reaches a domain face, whatever its size
        ws = puma.Workspace.from_shape_value((20, 20, 20), 1)
        ws[0:10, 5, 5] = 0  # open channel of 10 voxels
        ws[12:15, 12:15, 12:15] = 0  # closed pocket of 27 voxels
        filled_ws, pores = puma.fill_closed_pores(ws, (1, 1), fill_value=2, return_pores=True)

        np.testing.assert_equal(pores[0:10, 5, 5], 1)
        np.testing.assert_equal(pores[12:15, 12:15, 12:15], 2)
        np.testing.assert_equal(filled_ws[0:10, 5, 5], 0)
        np.testing.assert_equal(filled_ws[12:15, 12:15, 12:15], 2)

    def test_fill_closed_pores_2d(self):
        # the faces of an axis one voxel long are ignored: in a 2D image a pore is open when it reaches an edge
        ws = puma.Workspace.from_shape_value((10, 10, 1), 1)
        ws[0:3, 5, 0] = 0  # reaches the x = 0 edge
        ws[5:8, 5:8, 0] = 0  # enclosed in the plane
        filled_ws, pores = puma.fill_closed_pores(ws, (1, 1), fill_value=2, return_pores=True)

        np.testing.assert_equal(pores[0:3, 5, 0], 1)
        np.testing.assert_equal(pores[5:8, 5:8, 0], 2)
        np.testing.assert_equal(filled_ws[0:3, 5, 0], 0)
        np.testing.assert_equal(filled_ws[5:8, 5:8, 0], 2)


if __name__ == '__main__':
    unittest.main()
