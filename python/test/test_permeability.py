import unittest
import numpy as np
import pumapy as puma


class TestPermeability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # FE regression pins at 100^3 (staggered array = a rotated square
        # lattice, cylinder radius 10 voxels), not literature anchors: the
        # Drummond-Tahir continuum values are k_perp = 2.807e-2 and
        # k_par = 5.630e-2 (-3.6% / -2.6%, the voxel-wall discretization gap)
        cls.ws_an = puma.generate_cylinder_square_array(100, 1. - 2. * np.pi * (0.1 ** 2.))
        cls.ws_an.voxel_length = 1. / cls.ws_an.matrix.shape[0]
        cls.analytical_answer = np.array([[2.70691990e-02, 0., 0.], [0., 2.70691990e-02, 0.], [0., 0., 5.48134246e-02]])

        # 20 x 21 x 16 voxel fixture
        img = np.zeros((20, 21, 16))
        x_ind = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 16, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 17, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 18, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19, 19]
        y_ind = [0, 0, 0, 0, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 5, 6, 6, 6, 7, 7, 7, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 14, 14, 14, 14, 15, 15, 15, 15, 16, 16, 17, 17, 17, 17, 17, 17, 17, 17, 17, 18, 18, 18, 18, 19, 19, 20, 0, 0, 1, 1, 2, 2, 2, 2, 3, 3, 4, 4, 4, 4, 5, 5, 5, 6, 7, 7, 7, 7, 8, 8, 8, 9, 9, 9, 10, 10, 10, 11, 12, 12, 12, 12, 12, 12, 12, 12, 12, 13, 13, 14, 15, 15, 15, 16, 16, 16, 17, 17, 17, 18, 19, 19, 19, 19, 20, 20, 20, 0, 0, 0, 0, 1, 1, 1, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 6, 6, 6, 6, 6, 7, 7, 7, 7, 8, 8, 8, 9, 9, 10, 10, 10, 10, 10, 10, 10, 11, 12, 12, 12, 14, 14, 14, 14, 14, 15, 15, 16, 16, 17, 17, 17, 17, 18, 19, 19, 19, 20, 20, 20, 0, 0, 1, 1, 3, 4, 4, 4, 5, 5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 8, 8, 8, 8, 9, 9, 9, 9, 10, 10, 10, 11, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 14, 14, 14, 14, 15, 15, 15, 15, 15, 16, 16, 17, 18, 18, 19, 20, 20, 20, 20, 20, 20, 0, 0, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 5, 5, 5, 5, 5, 6, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 9, 10, 10, 10, 10, 11, 11, 11, 11, 11, 11, 12, 12, 12, 13, 13, 14, 14, 14, 15, 15, 15, 15, 15, 16, 16, 16, 16, 17, 17, 18, 18, 18, 19, 19, 19, 19, 19, 19, 20, 20, 20, 20, 20, 0, 0, 0, 0, 0, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 5, 5, 5, 5, 6, 8, 8, 8, 9, 9, 9, 10, 10, 10, 10, 10, 10, 11, 11, 11, 12, 12, 12, 12, 12, 12, 13, 13, 14, 14, 15, 15, 15, 15, 15, 16, 16, 17, 17, 17, 17, 18, 18, 18, 18, 19, 20, 20, 20, 20, 0, 0, 1, 1, 1, 2, 2, 2, 4, 4, 4, 4, 5, 5, 6, 6, 6, 6, 6, 7, 7, 7, 8, 8, 8, 8, 8, 9, 9, 9, 10, 10, 10, 10, 10, 11, 11, 12, 12, 12, 12, 13, 13, 13, 13, 14, 14, 14, 14, 15, 15, 17, 17, 17, 17, 18, 18, 18, 19, 19, 19, 19, 20, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 3, 3, 4, 4, 5, 5, 5, 5, 5, 5, 6, 6, 6, 7, 7, 8, 8, 8, 8, 9, 10, 11, 11, 11, 11, 12, 12, 13, 13, 13, 14, 14, 14, 14, 14, 14, 15, 15, 15, 15, 16, 16, 16, 17, 17, 17, 17, 18, 18, 18, 18, 19, 19, 19, 19, 19, 19, 20, 20, 20, 20, 0, 0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 5, 5, 5, 5, 5, 5, 5, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 9, 9, 9, 9, 9, 9, 10, 10, 10, 11, 11, 11, 11, 11, 11, 12, 13, 13, 13, 13, 14, 14, 15, 15, 15, 15, 15, 16, 17, 17, 18, 18, 18, 19, 20, 20, 0, 0, 0, 1, 1, 1, 2, 2, 3, 3, 3, 3, 3, 3, 4, 4, 4, 5, 5, 6, 6, 6, 6, 7, 7, 7, 8, 8, 9, 9, 9, 9, 9, 10, 11, 11, 11, 12, 13, 13, 13, 14, 14, 15, 15, 15, 15, 16, 16, 16, 16, 17, 17, 18, 18, 18, 18, 18, 19, 19, 19, 20, 20, 20, 20, 0, 0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 5, 5, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 8, 9, 9, 9, 10, 10, 10, 10, 10, 10, 11, 11, 11, 11, 12, 12, 12, 12, 13, 13, 14, 14, 14, 14, 15, 15, 15, 15, 15, 16, 16, 16, 16, 17, 17, 17, 17, 17, 17, 18, 18, 18, 19, 19, 19, 20, 20, 20, 20, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 4, 5, 5, 5, 5, 6, 6, 7, 7, 7, 8, 8, 9, 9, 9, 9, 10, 10, 10, 10, 10, 10, 10, 10, 10, 11, 11, 11, 11, 11, 12, 12, 12, 12, 13, 13, 13, 14, 14, 14, 15, 15, 16, 16, 16, 17, 17, 18, 18, 18, 18, 19, 19, 19, 19, 19, 20, 20, 20, 0, 0, 0, 0, 0, 0, 1, 2, 2, 2, 2, 2, 3, 4, 5, 5, 5, 6, 6, 6, 7, 7, 7, 7, 7, 8, 9, 9, 9, 9, 10, 10, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 14, 14, 14, 15, 15, 15, 16, 16, 16, 16, 16, 16, 17, 17, 17, 18, 19, 20, 20, 20, 0, 1, 1, 2, 2, 2, 3, 3, 4, 5, 5, 5, 5, 6, 6, 6, 6, 7, 8, 9, 9, 9, 9, 10, 10, 11, 11, 11, 11, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 13, 14, 14, 14, 14, 14, 15, 15, 15, 16, 16, 16, 16, 17, 18, 18, 18, 18, 19, 19, 20, 20, 20, 0, 1, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 5, 6, 6, 7, 7, 7, 7, 7, 7, 8, 8, 8, 8, 9, 9, 9, 9, 9, 10, 10, 11, 11, 11, 12, 12, 12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 16, 16, 16, 17, 17, 17, 17, 17, 17, 18, 19, 19, 20, 20, 20, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 7, 7, 8, 9, 9, 9, 9, 9, 10, 10, 10, 11, 12, 12, 12, 12, 13, 13, 13, 13, 13, 14, 14, 14, 15, 15, 15, 15, 15, 15, 15, 16, 16, 16, 16, 17, 17, 17, 17, 17, 17, 17, 18, 18, 18, 18, 18, 18, 19, 19, 20, 20, 20, 20, 20, 20, 20, 0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 5, 5, 5, 5, 6, 7, 8, 8, 8, 8, 8, 9, 9, 10, 10, 10, 11, 11, 11, 11, 11, 11, 12, 12, 12, 13, 13, 13, 13, 13, 14, 14, 14, 15, 15, 15, 15, 16, 16, 16, 16, 17, 17, 18, 18, 18, 18, 19, 19, 19, 20, 20, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 9, 9, 10, 10, 10, 11, 11, 11, 11, 11, 11, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 14, 14, 14, 14, 14, 15, 16, 16, 17, 17, 17, 17, 17, 18, 18, 19, 19, 20, 20, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 5, 6, 6, 6, 6, 6, 6, 7, 7, 7, 8, 8, 8, 8, 9, 9, 9, 11, 11, 11, 11, 11, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 14, 14, 14, 14, 14, 15, 15, 15, 16, 16, 17, 17, 17, 17, 18, 18, 18, 19, 19, 19, 19, 20, 20, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 7, 7, 7, 8, 8, 8, 9, 9, 9, 9, 9, 9, 9, 10, 10, 10, 10, 10, 10, 11, 11, 11, 11, 11, 11, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 14, 14, 14, 14, 14, 15, 15, 15, 15, 16, 16, 17, 17, 17, 17, 17, 18, 18, 18, 18, 18, 18, 19, 19, 19, 19, 20, 20, 20, 20]
        z_ind = [5, 9, 11, 15, 4, 1, 2, 4, 10, 12, 9, 10, 13, 14, 9, 10, 5, 7, 13, 15, 2, 6, 9, 0, 2, 4, 3, 8, 10, 4, 12, 7, 10, 0, 2, 4, 15, 9, 10, 11, 14, 9, 14, 0, 3, 7, 8, 10, 11, 12, 14, 15, 2, 7, 10, 15, 2, 3, 4, 8, 11, 0, 6, 2, 7, 11, 13, 4, 11, 10, 12, 13, 14, 1, 2, 6, 6, 4, 5, 11, 14, 1, 11, 12, 6, 8, 10, 5, 6, 12, 8, 1, 3, 4, 6, 8, 10, 12, 14, 15, 5, 10, 13, 0, 7, 10, 2, 6, 8, 9, 10, 14, 11, 3, 4, 7, 15, 3, 4, 11, 1, 2, 5, 6, 0, 1, 7, 1, 12, 2, 3, 4, 8, 11, 0, 1, 5, 7, 11, 15, 5, 14, 5, 6, 7, 10, 12, 2, 3, 7, 11, 4, 7, 10, 4, 15, 3, 4, 5, 7, 11, 12, 15, 9, 6, 8, 12, 1, 2, 5, 7, 8, 8, 11, 9, 12, 2, 7, 11, 13, 9, 4, 12, 15, 1, 8, 15, 6, 13, 3, 7, 7, 4, 6, 8, 2, 8, 9, 2, 9, 12, 14, 1, 7, 8, 10, 0, 3, 12, 15, 0, 4, 11, 15, 3, 6, 8, 12, 1, 4, 5, 6, 1, 3, 4, 9, 13, 14, 0, 2, 5, 10, 4, 7, 8, 9, 13, 4, 15, 6, 8, 12, 7, 4, 5, 6, 11, 13, 15, 3, 11, 0, 3, 10, 14, 15, 0, 4, 9, 11, 12, 3, 1, 4, 6, 14, 15, 2, 12, 15, 6, 9, 12, 3, 9, 13, 2, 10, 11, 4, 7, 8, 12, 1, 2, 6, 8, 10, 14, 6, 8, 9, 1, 8, 2, 5, 14, 3, 5, 9, 11, 13, 0, 5, 10, 15, 0, 10, 7, 12, 13, 2, 3, 7, 8, 10, 13, 0, 7, 8, 11, 12, 1, 3, 5, 13, 15, 3, 2, 9, 13, 1, 4, 13, 1, 5, 6, 7, 10, 0, 7, 11, 13, 12, 0, 13, 15, 4, 6, 7, 4, 5, 8, 9, 10, 12, 8, 10, 14, 2, 3, 5, 7, 10, 12, 0, 3, 9, 14, 4, 10, 11, 14, 15, 4, 6, 0, 5, 8, 14, 2, 5, 8, 11, 2, 1, 3, 4, 7, 1, 12, 0, 4, 10, 2, 6, 12, 1, 2, 7, 12, 2, 14, 1, 5, 9, 10, 15, 5, 10, 12, 1, 8, 11, 14, 15, 0, 4, 6, 0, 4, 6, 10, 15, 5, 11, 0, 3, 8, 9, 3, 4, 6, 11, 6, 8, 12, 15, 1, 6, 3, 4, 6, 7, 5, 7, 8, 2, 7, 11, 15, 1, 1, 9, 11, 15, 8, 10, 8, 10, 2, 8, 14, 15, 7, 15, 0, 1, 2, 8, 9, 10, 0, 4, 6, 9, 13, 0, 6, 7, 14, 0, 12, 2, 5, 9, 11, 0, 9, 1, 2, 12, 0, 3, 5, 8, 13, 14, 1, 3, 7, 8, 8, 10, 11, 0, 6, 8, 14, 0, 1, 7, 14, 0, 2, 4, 11, 13, 14, 6, 8, 12, 15, 3, 5, 15, 5, 8, 10, 3, 5, 8, 15, 2, 3, 5, 10, 15, 3, 8, 0, 2, 4, 6, 8, 9, 13, 5, 14, 0, 5, 11, 5, 9, 15, 0, 1, 5, 6, 10, 13, 14, 15, 1, 4, 10, 1, 2, 9, 10, 14, 15, 0, 4, 7, 8, 13, 3, 5, 2, 4, 11, 14, 15, 10, 5, 11, 0, 2, 3, 2, 11, 12, 0, 3, 8, 7, 8, 15, 7, 8, 0, 2, 3, 4, 11, 14, 6, 9, 14, 3, 14, 3, 6, 7, 12, 3, 11, 14, 3, 7, 1, 2, 3, 10, 11, 14, 2, 4, 9, 6, 0, 3, 15, 10, 14, 3, 4, 5, 11, 0, 1, 5, 14, 1, 6, 6, 7, 9, 11, 13, 0, 4, 5, 1, 5, 12, 14, 5, 9, 13, 14, 3, 14, 3, 5, 10, 2, 7, 9, 13, 1, 8, 12, 5, 7, 1, 3, 6, 7, 12, 0, 4, 7, 11, 12, 14, 6, 0, 4, 5, 0, 4, 5, 13, 14, 15, 0, 10, 11, 12, 1, 2, 7, 9, 10, 13, 2, 3, 6, 12, 6, 7, 9, 12, 13, 3, 7, 8, 11, 0, 1, 6, 10, 11, 14, 2, 9, 12, 3, 7, 11, 5, 6, 13, 15, 0, 7, 1, 4, 6, 9, 1, 8, 9, 11, 2, 1, 3, 8, 14, 9, 14, 2, 6, 12, 9, 11, 6, 12, 13, 14, 0, 1, 2, 3, 6, 8, 11, 12, 15, 1, 6, 11, 12, 15, 1, 2, 6, 7, 2, 7, 12, 3, 4, 13, 1, 8, 9, 12, 15, 1, 10, 3, 6, 7, 8, 6, 9, 13, 14, 15, 1, 7, 13, 0, 2, 3, 7, 11, 14, 15, 0, 5, 8, 10, 13, 2, 1, 0, 13, 15, 2, 9, 14, 0, 2, 3, 6, 8, 11, 0, 2, 8, 14, 3, 5, 8, 9, 9, 14, 3, 7, 1, 4, 1, 6, 7, 10, 12, 3, 5, 7, 0, 1, 8, 9, 14, 15, 1, 5, 10, 15, 13, 3, 12, 15, 2, 2, 15, 6, 8, 14, 1, 7, 11, 2, 5, 13, 14, 6, 9, 10, 11, 0, 13, 3, 6, 7, 14, 10, 14, 1, 6, 10, 15, 1, 6, 9, 12, 13, 0, 3, 7, 9, 10, 12, 14, 0, 2, 6, 8, 10, 4, 10, 12, 3, 5, 6, 13, 0, 3, 4, 8, 15, 7, 15, 1, 11, 13, 4, 9, 0, 1, 8, 9, 11, 1, 8, 15, 12, 14, 15, 1, 8, 10, 15, 2, 3, 1, 3, 4, 8, 9, 13, 1, 6, 11, 12, 0, 1, 7, 8, 15, 8, 13, 3, 5, 14, 0, 3, 5, 15, 4, 6, 11, 14, 15, 8, 11, 6, 15, 1, 7, 12, 7, 8, 9, 10, 12, 13, 15, 0, 7, 1, 4, 5, 3, 5, 10, 12, 15, 1, 10, 5, 13, 4, 11, 14, 1, 13, 14, 1, 6, 7, 8, 11, 14, 0, 3, 11, 13, 14, 5, 9, 6, 0, 1, 8, 9, 12, 0, 4, 10, 8, 4, 8, 10, 12, 0, 4, 6, 7, 14, 2, 9, 13, 5, 6, 7, 9, 10, 12, 15, 1, 2, 8, 13, 2, 3, 4, 6, 7, 10, 14, 4, 6, 7, 9, 10, 12, 14, 15, 1, 2, 4, 7, 9, 14, 15, 3, 4, 8, 1, 6, 10, 13, 15, 0, 6, 9, 11, 13, 14, 1, 7, 11, 14, 3, 4, 7, 8, 12, 10, 11, 3, 6, 7, 9, 14, 6, 11, 0, 3, 14, 0, 3, 8, 10, 11, 15, 6, 14, 15, 1, 4, 6, 8, 12, 1, 6, 9, 1, 3, 13, 15, 0, 2, 9, 14, 1, 3, 0, 3, 10, 13, 4, 13, 14, 8, 9, 0, 2, 4, 6, 10, 12, 1, 2, 9, 13, 2, 6, 8, 12, 14, 15, 3, 11, 14, 1, 2, 3, 5, 6, 9, 10, 1, 4, 6, 8, 0, 3, 1, 2, 7, 1, 5, 7, 3, 5, 7, 15, 1, 6, 7, 0, 1, 7, 9, 13, 14, 0, 4, 5, 6, 11, 0, 1, 3, 4, 14, 3, 4, 10, 12, 14, 2, 8, 12, 7, 12, 13, 14, 15, 2, 7, 9, 10, 2, 13, 0, 2, 7, 15, 1, 6, 10, 15, 0, 6, 10, 14, 3, 14, 8, 1, 3, 4, 6, 10, 12, 0, 6, 11, 2, 4, 5, 7, 1, 4, 15, 0, 3, 4, 6, 9, 4, 6, 8, 9, 11, 13, 14, 2, 7, 8, 9, 10, 14, 0, 6, 8, 10, 14, 3, 10, 11, 7, 15, 0, 5, 7, 11, 0, 4, 10, 1, 5, 10, 12, 2, 11, 1, 5, 9, 0, 10, 11, 15, 3, 4, 6, 10, 11, 1, 3, 14, 3, 6, 7, 8, 2, 10, 2, 8, 14, 0, 3, 9, 1, 5, 6, 10, 12, 14, 15, 1, 2, 4, 8, 9, 13, 5, 6, 7, 9, 10, 13, 0, 2, 4, 7, 12, 15, 0, 1, 2, 5, 9, 2, 3, 5, 11, 12, 3, 5, 6, 9, 12, 15, 4, 7, 9, 10, 14, 1, 2, 3, 6, 9, 13, 1, 9, 11, 13, 3, 4, 13, 15]
        img[x_ind, y_ind, z_ind] = 1
        cls.ws_chpack = puma.Workspace.from_array(img)
        cls.ws_chpack.voxel_length = 1
        # Q1 regression tensor of the voxel fixture, in the workspace frame
        cls.chpack_answer = [[4.580053380478e-2, -7.7489806869e-4, -9.8181854337e-4],
                             [-7.7489806869e-4, 4.416968011501e-2, -4.3242020792e-4],
                             [-9.8181854337e-4, -4.3242020792e-4, 4.528418993486e-2]]

    def test_analytical_direct(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_an, (1, 1), 'all', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, self.analytical_answer, decimal=6)
        self.check_velocity_fields(self.ws_an, keff, u_x, u_y, u_z)

    def test_analytical_minres_noprec(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_an, (1, 1), 'all', solver_type='minres', tol=1e-8, maxiter=10000, precondition=False)
        np.testing.assert_array_almost_equal(keff, self.analytical_answer, decimal=6)
        self.check_velocity_fields(self.ws_an, keff, u_x, u_y, u_z)

    def test_analytical_minres_nomf_noprec(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_an, (1, 1), 'all', solver_type='minres', tol=1e-8, maxiter=10000, matrix_free=False, precondition=False)
        np.testing.assert_array_almost_equal(keff, self.analytical_answer, decimal=6)
        self.check_velocity_fields(self.ws_an, keff, u_x, u_y, u_z)

    def test_analytical_minres(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_an, (1, 1), 'all', solver_type='minres', tol=1e-7, maxiter=10000)
        np.testing.assert_array_almost_equal(keff, self.analytical_answer, decimal=6)
        self.check_velocity_fields(self.ws_an, keff, u_x, u_y, u_z)

    def test_analytical_minres_nomf(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_an, (1, 1), 'all', solver_type='minres', tol=1e-7, maxiter=10000, matrix_free=False)
        np.testing.assert_array_almost_equal(keff, self.analytical_answer, decimal=6)
        self.check_velocity_fields(self.ws_an, keff, u_x, u_y, u_z)


    def test_chpack_direct(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_chpack, (1, 1), 'all', solver_type='direct')
        np.testing.assert_array_almost_equal(keff, self.chpack_answer, decimal=6)
        self.check_velocity_fields(self.ws_chpack, keff, u_x, u_y, u_z)

    def test_chpack_minres_noprec(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_chpack, (1, 1), 'all', solver_type='minres', tol=1e-8, maxiter=10000, precondition=False)
        np.testing.assert_array_almost_equal(keff, self.chpack_answer, decimal=6)
        self.check_velocity_fields(self.ws_chpack, keff, u_x, u_y, u_z)

    def test_chpack_minres_nomf_noprec(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_chpack, (1, 1), 'all', solver_type='minres', tol=1e-8, maxiter=10000, matrix_free=False, precondition=False)
        np.testing.assert_array_almost_equal(keff, self.chpack_answer, decimal=6)
        self.check_velocity_fields(self.ws_chpack, keff, u_x, u_y, u_z)

    def test_chpack_minres(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_chpack, (1, 1), 'all', solver_type='minres', tol=1e-7, maxiter=10000)
        np.testing.assert_array_almost_equal(keff, self.chpack_answer, decimal=6)
        self.check_velocity_fields(self.ws_chpack, keff, u_x, u_y, u_z)

    def test_chpack_minres_nomf(self):
        keff, (u_x, u_y, u_z) = puma.compute_permeability(self.ws_chpack, (1, 1), 'all', solver_type='minres', tol=1e-7, maxiter=10000, matrix_free=False)
        np.testing.assert_array_almost_equal(keff, self.chpack_answer, decimal=6)
        self.check_velocity_fields(self.ws_chpack, keff, u_x, u_y, u_z)

    def test_velocity_fields_route_independent(self):
        # every route returns element-mean velocities: the direct and assembled
        # fields equal the matrix-free ones (field means alone cannot tell
        # element means from corner samples)
        rng = np.random.RandomState(5)
        ws = puma.Workspace.from_array((rng.rand(10, 8, 7) < 0.3).astype(np.uint16))
        ws.voxel_length = 1.0
        _, ref = puma.compute_permeability(ws, (1, 1), 'all', solver_type='minres', tol=1e-12, display_iter=False)
        scale = max(np.abs(u).max() for u in ref)
        for opts in (dict(solver_type='direct'), dict(solver_type='minres', tol=1e-12, matrix_free=False)):
            _, fields = puma.compute_permeability(ws, (1, 1), 'all', display_iter=False, **opts)
            for u, u_ref in zip(fields, ref):
                np.testing.assert_allclose(u, u_ref, rtol=0, atol=1e-8 * scale)

    @staticmethod
    def check_velocity_fields(ws, keff, u_x, u_y, u_z):
        np.testing.assert_equal(u_x.shape[:3], ws.get_shape())
        np.testing.assert_equal(u_y.shape[:3], ws.get_shape())
        np.testing.assert_equal(u_z.shape[:3], ws.get_shape())
        np.testing.assert_almost_equal(np.sum(u_x, axis=(0, 1, 2)) / (ws.get_size()), keff[:, 0])
        np.testing.assert_almost_equal(np.sum(u_y, axis=(0, 1, 2)) / (ws.get_size()), keff[:, 1])
        np.testing.assert_almost_equal(np.sum(u_z, axis=(0, 1, 2)) / (ws.get_size()), keff[:, 2])

class TestPermeabilityControls(unittest.TestCase):
    # small images with exact answers: closed, contact-only and blocked pores carry no flow, MINRES keeps its budget,
    # direct solves fall back to MINRES, and the scaling and the matrix-free product hold on short periodic grids

    routes = (dict(solver_type='direct'), dict(solver_type='minres', tol=1e-10, maxiter=20000),
              dict(solver_type='minres', tol=1e-10, maxiter=20000, matrix_free=False))

    @staticmethod
    def solve(matrix, direction='all', **options):
        ws = puma.Workspace.from_array(np.asarray(matrix, dtype=np.uint16))
        ws.voxel_length = 1.
        return puma.compute_permeability(ws, (1, 1), direction, display_iter=False, **options)

    def test_closed_and_contact_pores_carry_no_flow(self):
        cavity = np.ones((6, 6, 5))
        cavity[1:4, 2:4, 1:3] = 0
        ring = np.ones((8, 8, 7))  # cubes touching only along edges, closed through the periodic boundary
        for i in range(0, 8, 2):
            ring[i:i + 2, i:i + 2, 1:4] = 0
        for matrix in (cavity, ring):
            for route in self.routes:
                keff, fields = self.solve(matrix, **route)
                self.assertLess(np.abs(keff).max(), 1e-8)
                self.assertLess(max(np.abs(u).max() for u in fields), 1e-8)

    def test_minres_budget_and_true_residual(self):
        from pumapy.physics_models.finite_element.fe_permeability import Permeability
        ws = puma.Workspace.from_array((np.random.default_rng(0).random((5, 4, 4)) < 0.2).astype(np.uint16))
        ws.voxel_length = 1.
        with self.assertRaisesRegex(Exception, 'maxiter'):  # the budget cannot reach this tolerance
            puma.compute_permeability(ws, (1, 1), direction='x', tol=1e-12, maxiter=20, display_iter=False)
        solver = Permeability(ws, (1, 1), 'x', 1e-10, 400, 'minres', False, True, False, False)
        solver.error_check()
        solver.compute()
        record = solver.solve_records[-1]
        self.assertLessEqual(record['iterations'], 400)
        self.assertLessEqual(record['relative_residual'], 1e-10)

    def test_direct_options_without_unknowns(self):
        lone = np.ones((3, 3, 3))
        lone[1, 1, 1] = 0
        pore = np.ones((4, 3, 3))
        pore[1:3, 1, 1] = 0
        channel = np.ones((4, 3, 3))
        channel[:, 1, 1] = 0  # one voxel wide: no velocity node is free
        for matrix in (lone, pore, channel):
            for precondition in (False, True):
                for matrix_free in (True, False):
                    keff, _ = self.solve(matrix, solver_type='direct', precondition=precondition,
                                         matrix_free=matrix_free)
                    self.assertTrue(np.all(keff == 0))

    def test_direct_fallback_recovers(self):
        from unittest import mock
        from pumapy.physics_models.utils.linear_solvers import PropertySolver
        matrix = np.ones((6, 8, 8))
        matrix[:, 1:4, 1:4] = 0
        matrix[1:3, 5:7, 5:7] = 0
        reference, reference_fields = self.solve(matrix, solver_type='direct', tol=1e-10)
        speed = max(np.abs(v).max() for v in reference_fields)  # the blocked loads' fields are zero

        def fails(solver):
            raise RuntimeError('factorization failed')

        def inaccurate(solver):
            solver.x = np.zeros((solver.Amat.shape[0], 3))

        def non_finite(solver):
            solver.x = np.full((solver.Amat.shape[0], 3), np.nan)
        for backend in (fails, inaccurate, non_finite):
            with mock.patch.object(PropertySolver, 'solve', backend):
                keff, fields = self.solve(matrix, solver_type='direct', tol=1e-10, maxiter=20000)
            np.testing.assert_allclose(keff, reference, rtol=0, atol=1e-8 * np.abs(reference).max())
            for u, v in zip(fields, reference_fields):
                np.testing.assert_allclose(u, v, rtol=0, atol=1e-8 * speed)
        with mock.patch.object(PropertySolver, 'solve', fails):
            with self.assertRaisesRegex(Exception, 'maxiter'):
                self.solve(matrix, solver_type='direct', tol=1e-10, maxiter=1)

    def test_positive_scaling(self):
        from pumapy.physics_models.finite_element.fe_permeability import Permeability
        duct = np.ones((5, 7, 7))
        duct[:, 1:4, 1:4] = 0
        duct[2, 5, 5] = 0  # a closed pore: its pressure has no fluid face
        thin = np.zeros((4, 3, 1))  # a period of one cell: a cell's corners share unknowns
        thin[1, 1, 0] = 1
        short = np.zeros((2, 5, 4))
        short[0, 2, 1] = short[1, 4, 3] = 1
        for matrix in (duct, thin, short):
            reference, _ = self.solve(matrix, solver_type='direct')
            for matrix_free in (True, False):
                ws = puma.Workspace.from_array(np.asarray(matrix, dtype=np.uint16))
                ws.voxel_length = 1.
                solver = Permeability(ws, (1, 1), 'all', 1e-10, 20000, 'minres', False, matrix_free, True, False)
                solver.error_check()
                solver.compute()
                scaling = 1. / solver.M.diagonal()
                self.assertTrue(np.all(np.isfinite(scaling)) and np.all(scaling > 0))
                for record in solver.solve_records:
                    self.assertLessEqual(record['iterations'], 20000)
                    self.assertLessEqual(record['relative_residual'], 1e-10)
                np.testing.assert_allclose(solver.keff, reference, rtol=0, atol=1e-8 * np.abs(reference).max())

    def test_blocked_direction_carries_no_flow(self):
        rng = np.random.default_rng(2)
        for axis, shape in enumerate(((5, 6, 4), (6, 4, 5), (4, 5, 6))):
            matrix = (rng.random(shape) < 0.3).astype(float)
            plate = [slice(None)] * 3
            plate[axis] = 2
            matrix[tuple(plate)] = 1  # a solid slice across the loaded axis
            for route in self.routes:
                keff, fields = self.solve(matrix, **route)
                self.assertLess(np.abs(keff[:, axis]).max(), 1e-8)
                self.assertLess(np.abs(fields[axis]).max(), 1e-8)

    def test_all_directions_match_single_directions(self):
        from unittest import mock
        from pumapy.physics_models.finite_element import fe_permeability
        matrix = (np.random.default_rng(3).random((6, 5, 4)) < 0.3).astype(float)
        options = dict(solver_type='minres', tol=1e-10, maxiter=20000)
        keff, fields = self.solve(matrix, 'ALL', **options)
        for i, direction in enumerate('xyz'):
            keff_i, fields_i = self.solve(matrix, direction, **options)
            np.testing.assert_array_equal(keff[:, i], keff_i[:, i])
            np.testing.assert_array_equal(fields[i], fields_i[i])
        keff_nf, fields_nf = self.solve(matrix, output_fields=False, **options)
        np.testing.assert_array_equal(keff_nf, keff)
        self.assertEqual(fields_nf, (None, None, None))
        for direction, directions in (('all', 3), ('y', 1)):  # one estimate, with the fields of the earlier loads
            with mock.patch.object(fe_permeability, 'estimate_max_memory') as estimate:
                self.solve(matrix, direction, **options)
            estimate.assert_called_once()
            self.assertEqual(estimate.call_args.kwargs['directions'], directions)
        with mock.patch.object(fe_permeability, 'estimate_max_memory') as estimate:
            self.solve(matrix, 'all', solver_type='direct')
        args, kwargs = estimate.call_args  # the printed estimate equals the public one for a direct 'all' call
        self.assertEqual(fe_permeability.estimate_max_memory(*args, **kwargs),
                         fe_permeability.estimate_max_memory(*args, **dict(kwargs, directions=3)))
        for direction in ('xyz', 'xy'):
            with self.assertRaisesRegex(Exception, "'x', 'y', 'z' or 'all'"):
                self.solve(matrix, direction, **options)
        with self.assertRaises(TypeError):  # no default direction
            puma.compute_permeability(puma.Workspace.from_array(matrix.astype(np.uint16)), (1, 1))

    def test_cellwise_product_matches_face_form(self):
        from unittest import mock
        from pumapy.physics_models.finite_element import fe_permeability
        from pumapy.physics_models.finite_element.fe_permeability import Permeability
        rng = np.random.default_rng(1)
        thin = np.zeros((4, 3, 1))
        thin[1, 1, 0] = 1
        porous = (rng.random((6, 5, 4)) < 0.3).astype(float)
        for matrix, block in ((thin, fe_permeability.BLOCK), (porous, fe_permeability.BLOCK), (thin, 3), (porous, 7)):
            ws = puma.Workspace.from_array(np.asarray(matrix, dtype=np.uint16))
            solver = Permeability(ws, (1, 1), 'x', 1e-10, 20000, 'minres', False, True, False, False)
            solver.error_check()
            solver.create_element_matrices()
            solver.initialize()
            with mock.patch.object(fe_permeability, 'BLOCK', block):  # several blocks of cells
                solver.assemble_Amatrix()
            n = solver.Amat.shape[0]
            x = rng.standard_normal(n)
            velocity = x[solver.el_dof_v] * solver.only_fluid
            face = np.bincount(solver.el_dof_v.ravel(), ((solver.k @ velocity + solver.g @ x[solver.el_dof_p])
                                                         * solver.only_fluid).ravel(), n)
            face += np.bincount(solver.el_dof_p.ravel(), (solver.g.T @ velocity).ravel(), n)
            for (axis, lower, upper), jump in zip(solver.mf_face_pairs, solver.face_jump):
                ids = np.vstack((solver.el_dof_p[:, lower], solver.el_dof_p[:, upper]))
                face -= np.bincount(ids.ravel(), (jump @ x[ids]).ravel(), n)
            np.testing.assert_allclose(solver.Amat @ x, face, rtol=0, atol=1e-12 * np.abs(face).max())


if __name__ == '__main__':
    unittest.main()
