import unittest
import numpy as np
import pumapy as puma
from pumapy.physics_models.finite_volume.mpfa_conductivity import AnisotropicConductivity
from pumapy.utilities.generic_checks import check_ws_cutoff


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


if __name__ == '__main__':
    unittest.main()
