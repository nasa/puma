import os
import shutil
import tempfile
import unittest
import numpy as np
import pumapy as puma


class TestWorkspace(unittest.TestCase):

    def setUp(self) -> None:
        self.ws = puma.Workspace.from_shape((10, 11, 12))

    def test_WScreation(self):
        ws = puma.Workspace.from_shape((10, 11, 12))
        np.testing.assert_equal(ws.matrix, np.zeros((10, 11, 12), dtype=np.uint16))

        ws = puma.Workspace.from_shape_value((10, 11, 12), 34)
        np.testing.assert_equal(ws.matrix, np.full((10, 11, 12), 34, dtype=np.uint16))

        ws = puma.Workspace.from_array(np.full((10, 11, 12), 34))
        np.testing.assert_equal(ws.matrix, np.full((10, 11, 12), 34, dtype=np.uint16))

        ws = puma.Workspace()
        np.testing.assert_equal(ws.matrix, np.zeros((1, 1, 1), dtype=np.uint16))

        ws = puma.Workspace.from_shape((10, 11, 12), orientation=True)
        np.testing.assert_equal(ws.orientation, np.zeros((10, 11, 12, 3), dtype=np.uint16))

        ws = puma.Workspace.from_shape_vector((10, 11, 12), (1, 0, 0))
        test = np.zeros((10, 11, 12, 3), dtype=float)
        test[:] = list((1, 0, 0))
        np.testing.assert_equal(ws.orientation, test)

        ws = puma.Workspace.from_shape_value_vector((10, 11, 12), 4, (1, 0, 0))
        np.testing.assert_equal(ws.matrix, np.full((10, 11, 12), 4, dtype=np.uint16))
        test = np.zeros((10, 11, 12, 3), dtype=float)
        test[:] = list((1, 0, 0))
        np.testing.assert_equal(ws.orientation, test)

        # wrong shape
        try:
            ws = puma.Workspace.from_shape((1, 1))
        except:
            print("Correctly caught exception.")

        # wrong nparray dims
        try:
            ws = puma.Workspace.from_array(np.full((10, 12), 34))
        except:
            print("Correctly caught exception.")

        # wrong nparray type
        try:
            ws = puma.Workspace.from_array([10, 19])
        except:
            print("Correctly caught exception.")

        # wrong keyword
        try:
            ws = puma.Workspace(wrong=[10, 12])
        except:
            print("Correctly caught exception.")

        # wrong keyword
        try:
            ws = puma.Workspace(size=(20, 11, 12))
        except:
            print("Correctly caught exception.")
            return
        self.assertTrue(False)

    def test_set_voxel_length(self):
        self.ws.set_voxel_length(12)
        np.testing.assert_equal(self.ws.voxel_length, 12)

        # invalid type (incl. bool), non-positive, and non-finite are all rejected
        for bad_value in [(10, 12), True, False, 0, -1.0, float('inf'), float('nan')]:
            with self.assertRaises(Exception):
                self.ws.set_voxel_length(bad_value)
            np.testing.assert_equal(self.ws.voxel_length, 12)

        # direct attribute assignment is guarded too
        for bad_value in [True, False, 0, -1.0, float('inf'), float('nan')]:
            with self.assertRaises(Exception):
                self.ws.voxel_length = bad_value
            np.testing.assert_equal(self.ws.voxel_length, 12)

    def test_set_matrix(self):
        matrix = np.random.randint(0, 255, size=self.ws.get_shape(), dtype=np.uint16)
        self.ws.set_matrix(matrix)
        np.testing.assert_equal(self.ws.matrix, matrix)

        # wrong numpy array input
        try:
            self.ws.set_matrix([1, 2, 3])
        except:
            print("Correctly caught exception.")
            np.testing.assert_equal(self.ws.matrix, matrix)

        # wrong numpy array dims
        try:
            ws2 = np.random.randint(0, 255, size=(self.ws.get_shape()[0], self.ws.get_shape()[1]), dtype=np.uint16)
            self.ws.set_matrix(ws2)
        except:
            print("Correctly caught exception.")
            np.testing.assert_equal(self.ws.matrix, matrix)
            return
        self.assertTrue(False)

    def test_copy(self):
        ws = puma.Workspace.from_shape_value((10, 11, 12), 34)
        ws2 = ws.copy()
        np.testing.assert_equal(ws.matrix, ws2.matrix)

    def test_getset(self):
        self.ws[-1, -1, -1] = 77
        np.testing.assert_equal(self.ws[-1, -1, -1], 77)

    def test_get_size(self):
        np.testing.assert_equal(self.ws.get_size(),
                                self.ws.matrix.shape[0] *
                                self.ws.matrix.shape[1] *
                                self.ws.matrix.shape[2])

    def test_len_x(self):
        np.testing.assert_equal(self.ws.len_x(), self.ws.matrix.shape[0])

    def test_len_y(self):
        np.testing.assert_equal(self.ws.len_y(), self.ws.matrix.shape[1])

    def test_len_z(self):
        np.testing.assert_equal(self.ws.len_z(), self.ws.matrix.shape[2])

    def test_get_shape(self):
        np.testing.assert_equal(self.ws.get_shape(), self.ws.matrix.shape)

    def test_min(self):
        np.testing.assert_equal(self.ws.min(), self.ws.matrix.min())

    def test_max(self):
        np.testing.assert_equal(self.ws.max(), self.ws.matrix.max())

    def test_average(self):
        np.testing.assert_equal(self.ws.average(), self.ws.matrix.mean())

    def test_resize_matrix(self):
        self.ws.resize_new_matrix((12, 3, 5))
        np.testing.assert_equal(self.ws.matrix, np.zeros((12, 3, 5), dtype=np.uint16))

    def test_resize_matrixwithval(self):
        self.ws.resize_new_matrix((12, 3, 5), 4)
        np.testing.assert_equal(self.ws.matrix, np.full((12, 3, 5), 4, dtype=np.uint16))

    def test_resize_orientation(self):
        self.ws.resize_new_orientation((12, 3, 5))
        np.testing.assert_equal(self.ws.orientation, np.zeros((12, 3, 5, 3), dtype=np.uint16))

    def test_resize_orientationwithval(self):
        self.ws.resize_new_orientation((12, 3, 5), (1, 0, 0))
        np.testing.assert_equal(self.ws.orientation, np.tile([1, 0, 0], (12, 3, 5, 1)).astype(float))

    def test_set(self):
        self.ws.set(matrix_value=36, orientation_value=(1, 0, 0))
        np.testing.assert_equal(self.ws.matrix, np.full((10, 11, 12), 36, dtype=np.uint16))
        np.testing.assert_equal(self.ws.orientation, np.tile([1, 0, 0], (10, 11, 12, 1)).astype(float))

    def test_set_material_id(self):
        matrix = np.random.randint(0, 255, size=self.ws.get_shape())
        self.ws.matrix = matrix.copy()
        self.ws.set_material_id((0, 127), 0)
        self.ws.set_material_id((128, 255), 1)
        matrix[matrix <= 127] = 0
        matrix[matrix >= 128] = 1
        np.testing.assert_equal(self.ws.matrix, matrix)

    def test_binarize(self):
        matrix = np.random.randint(0, 255, size=self.ws.get_shape())
        self.ws.matrix = matrix.copy()
        self.ws.binarize(128)
        matrix[matrix < 128] = 0
        matrix[matrix >= 128] = 1
        np.testing.assert_equal(self.ws.matrix, matrix)

    def test_set_material_id_vector(self):
        test = np.zeros((10, 11, 12, 3), dtype=float)
        test[:] = list((1, 0, 0))
        self.ws = puma.Workspace.from_shape_vector((10, 11, 12), (1, 0, 0))
        self.ws.set_material_id((0, 127), 0)
        np.testing.assert_equal(self.ws.orientation, test)

    def test_binarize_vector(self):
        test = np.zeros((10, 11, 12, 3), dtype=float)
        test[:] = list((1, 0, 0))
        self.ws = puma.Workspace.from_shape_vector((10, 11, 12), (1, 0, 0))
        self.ws.binarize(128)
        np.testing.assert_equal(self.ws.orientation, test)

    def test_porosity(self):
        ws = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"), 1.3e-6)
        np.testing.assert_almost_equal(ws.porosity(cutoff=(0, 89)), 0.83286)

    def test_rescale(self):
        puma.set_random_seed(1)
        ws = puma.generate_random_fibers_1D(shape=(200, 200, 200), radius=8, porosity=0.8, direction='x', length=200, allow_intersect=True, segmented=False)
        ws_cp = ws.copy()
        ws_cp.rescale(0.5, segmented=False)
        np.testing.assert_almost_equal(ws_cp.matrix.shape, (100, 100, 100))
        porosity_original = ws.porosity(cutoff=(0, 128))
        porosity_scaled = ws_cp.porosity(cutoff=(0, 128))
        porosity_diff = abs(porosity_original - porosity_scaled)
        self.assertLess(porosity_diff, 0.005)

        # invalid scale fails fast and leaves the workspace untouched
        for bad_scale in [(1, 2), True, 0, -0.5, float('inf'), float('nan')]:
            guarded = ws.copy()
            shape_before = guarded.matrix.shape
            voxel_before = guarded.voxel_length
            with self.assertRaises(Exception):
                guarded.rescale(bad_scale, segmented=False)
            np.testing.assert_equal(guarded.matrix.shape, shape_before)
            np.testing.assert_equal(guarded.voxel_length, voxel_before)

    def test_rescale_unit_dimensions(self):
        # unit axes stay 1 and the orientation must follow the matrix, for
        # every unit-axis pattern including the single-voxel workspace
        n = 50
        for shape in [(1, n, n), (n, 1, n), (n, n, 1), (1, 1, n), (1, n, 1), (n, 1, 1), (1, 1, 1)]:
            ws = puma.Workspace.from_shape_value(shape, 1)
            ws.set(orientation_value=(1., 0., 0.))
            voxel_before = ws.voxel_length
            ws.rescale(0.5, segmented=True)
            expected = tuple(1 if s == 1 else s // 2 for s in shape)
            self.assertEqual(ws.matrix.shape, expected)
            self.assertEqual(ws.orientation.shape, expected + (3,))
            np.testing.assert_allclose(ws.orientation[..., 0], 1.0)
            np.testing.assert_allclose(ws.orientation[..., 1:], 0.0)
            np.testing.assert_allclose(ws.voxel_length, voxel_before / 0.5)

    def test_resize(self):
        ws = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
        ws_cp = ws.copy()
        ws_cp.resize((150, 100, 79), segmented=False)
        np.testing.assert_almost_equal(ws_cp.matrix.shape, (150, 100, 79))
        porosity_diff = abs(ws_cp.porosity(cutoff=(0, 89)) - ws.porosity(cutoff=(0, 89)))
        self.assertLess(porosity_diff, 0.001)

    def test_rotate(self):
        ws = puma.Workspace.from_shape((30, 10, 40))
        ws.matrix[0:ws.matrix.shape[0] // 2] = 1

        ws_cp = ws.copy()
        ws_cp.rotate(90, 'z')
        self.assertEqual((10, 30, 40), ws_cp.matrix.shape)
        self.assertEqual(ws.porosity(), ws_cp.porosity())

        ws_cp = ws.copy()
        ws_cp.rotate(90, 'z', reshape=False)
        self.assertEqual((30, 10, 40), ws_cp.matrix.shape)
        self.assertEqual(ws.porosity(), ws_cp.porosity())

        ws_cp = ws.copy()
        ws_cp.rotate(90, 'x')
        self.assertEqual((30, 40, 10), ws_cp.matrix.shape)
        self.assertEqual(ws.porosity(), ws_cp.porosity())

        ws_cp = ws.copy()
        ws_cp.rotate(90, 'y')
        self.assertEqual((40, 10, 30), ws_cp.matrix.shape)
        self.assertEqual(ws.porosity(), ws_cp.porosity())

    def test_rotate_reshape_true_preserves_orientation(self):
        # non-square grid so a 90 deg z rotation changes the matrix shape
        ws = puma.Workspace.from_shape_value((10, 20, 5), 1)
        ws.orientation = np.zeros(ws.matrix.shape + (3,))
        ws.orientation[..., 0] = 1.0

        ws.rotate(90, 'z', reshape=True)

        self.assertEqual(ws.matrix.shape, (20, 10, 5))
        self.assertEqual(ws.orientation.shape[:3], ws.matrix.shape)
        mid = tuple(s // 2 for s in ws.matrix.shape)
        np.testing.assert_allclose(ws.orientation[mid], [0.0, 1.0, 0.0], atol=1e-6)

    def test_rotate_orientation_vectorized_matches_reference(self):
        # Per-voxel-varying orientation field rotated by a non-aligned angle.
        # Compare against the two-step reference: vector rotation via R @ v
        # einsum, then the same scipy.ndimage.rotate spatial permutation
        # Workspace.rotate uses internally. The reference rotates about -y
        # to match the left-handed axes=(0, 2) geometry.
        from scipy.ndimage import rotate as ndi_rotate
        from scipy.spatial.transform import Rotation

        nx, ny, nz = 6, 6, 6
        ws = puma.Workspace.from_shape_value((nx, ny, nz), 1)
        rng = np.random.default_rng(seed=0)
        raw = rng.standard_normal((nx, ny, nz, 3))
        raw /= np.linalg.norm(raw, axis=-1, keepdims=True)
        ws.orientation = raw.copy()

        degrees = 37.0
        ws.rotate(degrees, 'y', reshape=False,
                  boundary_mode='reflect', apply_to_orientation=True)

        R = Rotation.from_rotvec(np.radians(degrees) * np.array([0, -1, 0])).as_matrix()
        rotated_vectors = np.einsum('ij,xyzj->xyzi', R, raw)
        expected = ndi_rotate(rotated_vectors, angle=degrees, axes=(0, 2),
                              mode='reflect', reshape=False, order=0)

        np.testing.assert_allclose(ws.orientation, expected, rtol=0, atol=1e-12)

    def test_rotate_orientation_follows_geometry(self):
        # after a +90 deg rotation the marker blob and its parallel
        # orientation field must land on the same side, for every axis
        cases = {'x': ((slice(9, 12), slice(16, 19), slice(9, 12)), (0., 1., 0.), 2),
                 'y': ((slice(16, 19), slice(9, 12), slice(9, 12)), (1., 0., 0.), 2),
                 'z': ((slice(16, 19), slice(9, 12), slice(9, 12)), (1., 0., 0.), 1)}
        for axis, (blob, direction, comp) in cases.items():
            ws = puma.Workspace.from_shape_value((21, 21, 21), 0)
            ws.matrix[blob] = 1
            ws.set(orientation_value=direction)
            ws.rotate(90, axis, reshape=False, boundary_mode='constant', apply_to_orientation=True)
            com = np.argwhere(ws.matrix > 0).mean(axis=0) - 10.0
            ovec = ws.orientation[ws.matrix > 0].mean(axis=0)
            self.assertGreater(abs(com[comp]), 3.0)
            self.assertGreater(abs(ovec[comp]), 0.9)
            self.assertEqual(np.sign(com[comp]), np.sign(ovec[comp]))

    def test_rotate_malformed_orientation_raises(self):
        # If the orientation array's spatial dims match but the component
        # dim is not 3, the vectorized reshape(-1, 3) path could silently
        # scramble values when total size is divisible by 3. Raise instead.
        ws = puma.Workspace.from_shape_value((4, 4, 6), 1)
        ws.orientation = np.zeros((4, 4, 6, 2))  # 4*4*6*2 = 192, divisible by 3
        with self.assertRaises(Exception):
            ws.rotate(37, 'y', reshape=False, apply_to_orientation=True)

class TestLogger(unittest.TestCase):

    def test_unique_log_paths(self):
        # pid + counter suffix: paths must stay unique within one second
        prev = puma.settings['log_location']
        tmp = tempfile.mkdtemp(prefix='pumapy_log_test_')
        try:
            puma.settings['log_location'] = tmp
            paths = [puma.Workspace.from_shape((2, 2, 2)).log.location for _ in range(20)]
            self.assertEqual(len(set(paths)), 20)
        finally:
            puma.settings['log_location'] = prev
            shutil.rmtree(tmp, ignore_errors=True)

    def test_log_survives_chdir_and_removed_folder(self):
        # writing the log never fails the logged operation
        cwd, prev = os.getcwd(), puma.settings['log_location']
        tmp = tempfile.mkdtemp(prefix='pumapy_log_test_')
        try:
            puma.settings['log_location'] = 'logs'
            os.makedirs(os.path.join(tmp, 'a'))
            os.chdir(os.path.join(tmp, 'a'))
            ws = puma.Workspace.from_array(np.arange(8, dtype=np.uint16).reshape(2, 2, 2))
            os.chdir(tmp)  # no logs/ here
            ws.binarize(4)
            shutil.rmtree(os.path.join(tmp, 'a', 'logs'))
            ws.set_material_id((1, 1), 2)
            np.testing.assert_array_equal(ws.matrix, (np.arange(8).reshape(2, 2, 2) >= 4) * 2)
        finally:
            os.chdir(cwd)
            puma.settings['log_location'] = prev
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
