import tempfile
import unittest
import numpy as np
import pumapy as puma
import os
import tifffile
from vtkmodules.vtkCommonDataModel import vtkImageData
from vtkmodules.vtkIOXML import vtkXMLImageDataWriter
from vtkmodules.util.numpy_support import numpy_to_vtk
from pumapy.io.input import import_vector_field_from_chfem
test_dir = os.path.dirname(os.path.abspath(__file__))


class TestImportExportVTKI(unittest.TestCase):

    def test_io_vti_ws(self):
        ws = puma.Workspace.from_shape_value((10, 11, 12), 34)
        ws.matrix[0, -1, 0] = 1
        ws.matrix[0, 0, -1] = 2
        ws.matrix[-1, -1, -1] = 3
        ws.matrix[-1, 0, 0] = 4
        puma.export_vti(os.path.join(test_dir, "out", "ws1"), ws)
        np.testing.assert_equal("ws1.vti" in os.listdir(os.path.join(test_dir, "out")), True)
        ws2 = ws.copy()
        ws = puma.import_vti(os.path.join(test_dir, "out", "ws1.vti"))
        np.testing.assert_equal(ws.matrix, ws2.matrix)

    def test_io_vti_nparray(self):
        nparray = np.full((10, 11, 12), 34, dtype=np.uint16)
        nparray[0, -1, 0] = 1
        nparray[0, 0, -1] = 2
        nparray[-1, -1, -1] = 3
        nparray[-1, 0, 0] = 4
        puma.export_vti(os.path.join(test_dir, "out", "nparray1"), nparray)
        np.testing.assert_equal("nparray1.vti" in os.listdir(os.path.join(test_dir, "out")), True)
        nparray2 = nparray.copy()
        nparray = puma.import_vti(os.path.join(test_dir, "out", "nparray1.vti"), import_ws=False)["data"]
        np.testing.assert_equal(nparray, nparray2)

    def test_io_vti_2Dnparray(self):
        nparray = np.full((10, 11), 34, dtype=np.uint16)
        nparray[0, -1] = 1
        nparray[-1, -1] = 3
        nparray[-1, 0] = 4
        puma.export_vti(os.path.join(test_dir, "out", "nparray2"), nparray)
        np.testing.assert_equal("nparray2.vti" in os.listdir(os.path.join(test_dir, "out")), True)
        nparray2 = np.expand_dims(nparray.copy(), axis=2)
        nparray = puma.import_vti(os.path.join(test_dir, "out", "nparray2.vti"), import_ws=False)["data"]
        np.testing.assert_equal(nparray, nparray2)

    def test_io_vti_nparray_orientation(self):
        nparray = np.tile((1, 0, 0), (5, 10, 20, 1)).astype(float)
        nparray[0, -1, 0] = [0, 1, 0]
        nparray[0, 0, -1] = [0, 0, 1]
        nparray[-1, -1, -1] = [10, 10, 10]
        nparray[-1, 0, 0] = [10, 0, 1]
        puma.export_vti(os.path.join(test_dir, "out", "nparray3"), nparray)
        np.testing.assert_equal("nparray3.vti" in os.listdir(os.path.join(test_dir, "out")), True)
        nparray2 = nparray.copy()
        nparray = puma.import_vti(os.path.join(test_dir, "out", "nparray3.vti"), import_ws=False)["data_orient"]
        np.testing.assert_equal(nparray, nparray2)

    def test_io_vti_orientation(self):
        ws = puma.Workspace.from_shape_value_vector((5, 10, 20), 47, (1, 0, 0))
        ws.orientation[0, -1, 0] = [0, 1, 0]
        ws.orientation[0, 0, -1] = [0, 0, 1]
        ws.orientation[-1, -1, -1] = [10, 10, 10]
        ws.orientation[-1, 0, 0] = [10, 0, 1]
        puma.export_vti(os.path.join(test_dir, "out", "ws2"), ws)
        np.testing.assert_equal("ws2.vti" in os.listdir(os.path.join(test_dir, "out")), True)
        ws2 = ws.copy()
        ws = puma.import_vti(os.path.join(test_dir, "out", "ws2.vti"))
        np.testing.assert_equal(ws.orientation, ws2.orientation)
        np.testing.assert_equal(ws.matrix, ws2.matrix)

    def test_io_vtk_ws(self):
        # Created as:
        # puma::MatVec3<double> dirs(10, 11, 7, puma::Vec3<double>(1, 0, 0));
        # dirs.at(1, 2, 3) = puma::Vec3<double>(1, 2, 3);
        # dirs.at(7, 6, 5) = puma::Vec3<double>(7, 6, 5);
        # dirs.at(3, 10, 2) = puma::Vec3<double>(3, 10, 2);
        orient_test = puma.import_vti(os.path.join(test_dir, "testdata", "orient_test.vtk"), import_ws=False)["PuMA_Vec3"]
        nparray = np.tile((1, 0, 0), (10, 11, 7, 1)).astype(float)
        nparray[1, 2, 3] = [1, 2, 3]
        nparray[7, 6, 5] = [7, 6, 5]
        nparray[3, 10, 2] = [3, 10, 2]
        np.testing.assert_equal(orient_test, nparray)

    def test_io_vti_ws_point_data(self):
        n = 5
        img = vtkImageData()
        img.SetDimensions(n, n, n)
        img.SetSpacing(1.0, 1.0, 1.0)
        arr = np.arange(n * n * n, dtype=np.uint16)
        vtk_arr = numpy_to_vtk(arr, deep=True)
        vtk_arr.SetName("matrix")
        img.GetPointData().AddArray(vtk_arr)
        out = os.path.join(test_dir, "out", "point_data.vti")
        writer = vtkXMLImageDataWriter()
        writer.SetFileName(out)
        writer.SetInputData(img)
        writer.Write()

        ws = puma.import_vti(out)
        np.testing.assert_equal(ws.matrix.shape, (n, n, n))
        np.testing.assert_equal(ws.matrix.ravel(order="F"), arr)

    def test_io_vti_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(Exception, "one shape"):
                puma.export_vti(os.path.join(tmp, "mismatch"), {"a": np.ones((3, 3, 3)), "b": np.ones((4, 4, 4))})
            self.assertFalse(os.path.exists(os.path.join(tmp, "mismatch.vti")))

            # anisotropic spacing, orientation stored before the scalar field
            img = vtkImageData()
            img.SetDimensions(4, 4, 4)
            img.SetSpacing(1.0, 2.0, 3.0)
            labels = np.arange(27, dtype=np.uint16)
            orient = np.tile([0., 0., 1.], (27, 1))
            for name, values in (("orient", orient), ("labels", labels)):
                vtk_arr = numpy_to_vtk(values, deep=True)
                vtk_arr.SetName(name)
                img.GetCellData().AddArray(vtk_arr)
            out = os.path.join(tmp, "aniso.vti")
            writer = vtkXMLImageDataWriter()
            writer.SetFileName(out)
            writer.SetInputData(img)
            writer.Write()
            with self.assertRaisesRegex(Exception, "anisotropic"):
                puma.import_vti(out)
            ws = puma.import_vti(out, voxel_length=1e-6)
            np.testing.assert_equal(ws.matrix.ravel(order="F"), labels)
            np.testing.assert_equal(ws.orientation.reshape(-1, 3, order="F"), orient)


class TestImportExport3Dtiff(unittest.TestCase):

    def test_export_3Dtiff_ws(self):
        ws = puma.Workspace.from_shape_value((10, 11, 12), 34)
        ws.matrix[0, -1, 0] = 1
        ws.matrix[0, 0, -1] = 2
        ws.matrix[-1, -1, -1] = 3
        ws.matrix[-1, 0, 0] = 4
        puma.export_3Dtiff(os.path.join(test_dir, "out", "ws"), ws)
        np.testing.assert_equal("ws.tif" in os.listdir(os.path.join(test_dir, "out")), True)

    def test_import_3Dtiff_ws(self):
        ws = puma.import_3Dtiff(os.path.join(test_dir, "out", "ws.tif"))
        ws2 = puma.Workspace.from_shape_value((10, 11, 12), 34)
        ws2.matrix[0, -1, 0] = 1
        ws2.matrix[0, 0, -1] = 2
        ws2.matrix[-1, -1, -1] = 3
        ws2.matrix[-1, 0, 0] = 4
        np.testing.assert_equal(ws.matrix, ws2.matrix)

    def test_export_3Dtiff_nparray(self):
        nparray = np.full((10, 11, 12), 34, dtype=np.uint16)
        nparray[0, -1, 0] = 1
        nparray[0, 0, -1] = 2
        nparray[-1, -1, -1] = 3
        nparray[-1, 0, 0] = 4
        puma.export_3Dtiff(os.path.join(test_dir, "out", "nparray"), nparray)
        np.testing.assert_equal("nparray.tif" in os.listdir(os.path.join(test_dir, "out")), True)

    def test_import_3Dtiff_nparray(self):
        nparray = puma.import_3Dtiff(os.path.join(test_dir, "out", "nparray.tif"), import_ws=False)
        nparray2 = np.full((10, 11, 12), 34, dtype=np.uint16)
        nparray2[0, -1, 0] = 1
        nparray2[0, 0, -1] = 2
        nparray2[-1, -1, -1] = 3
        nparray2[-1, 0, 0] = 4
        np.testing.assert_equal(nparray, nparray2)

    def test_3Dtiff_thin_domains_roundtrip(self):
        # axes of size 3 or 4 must stay grayscale pages, never RGB(A) samples
        cases = [(np.arange(360).reshape(3, 12, 10) % 200, True), (np.arange(360).reshape(10, 12, 3) % 200, True),
                 (np.arange(480).reshape(10, 12, 4) % 200, True), (np.arange(30).reshape(3, 10), True),
                 (np.arange(360).reshape(10, 12, 3) * 150, False)]
        with tempfile.TemporaryDirectory() as tmp:
            for k, (data, to8bit) in enumerate(cases):
                data = data.astype(np.uint16)
                expected = data if data.ndim == 3 else data[:, :, np.newaxis]
                f = os.path.join(tmp, "thin{}.tif".format(k))
                puma.export_3Dtiff(f, data, to8bit=to8bit)
                with tifffile.TiffFile(f) as tif:
                    self.assertEqual((tif.pages[0].photometric, tif.pages[0].samplesperpixel, len(tif.pages)),
                                     (tifffile.PHOTOMETRIC.MINISBLACK, 1, expected.shape[2]))
                np.testing.assert_equal(puma.import_3Dtiff(f, import_ws=False), expected)

    def test_import_3Dtiff_rejects_inexact_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, "in.tif")
            for data, kwargs, message in [(np.full((2, 5, 6), 0.25, dtype=np.float32), {}, "0-65535"),
                                          (np.full((2, 5, 6), 70000, dtype=np.int32), {}, "0-65535"),
                                          (np.zeros((5, 6, 3), dtype=np.uint8), {"photometric": "rgb"}, "samples")]:
                tifffile.imwrite(f, data, **kwargs)
                with self.assertRaisesRegex(Exception, message):
                    puma.import_3Dtiff(f)
            with tifffile.TiffWriter(f) as tw:
                tw.write(np.zeros((2, 5, 6), dtype=np.uint8))
                tw.write(np.zeros((2, 5, 6), dtype=np.uint8))
            with self.assertRaisesRegex(Exception, "2 images"):
                puma.import_3Dtiff(f)
            labels = np.arange(60, dtype=np.float32).reshape(2, 5, 6)
            tifffile.imwrite(f, labels)
            np.testing.assert_equal(puma.import_3Dtiff(f, import_ws=False), labels.transpose(2, 1, 0))

    def test_export_3Dtiff_rejects_inexact_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, "out.tif")
            for data in (np.full((2, 5, 6), 0.25), np.full((2, 5, 6), -5), np.full((2, 5, 6), 70000)):
                for to8bit in (True, False):
                    with self.assertRaisesRegex(Exception, "0-65535"):
                        puma.export_3Dtiff(f, data, to8bit=to8bit)
            self.assertFalse(os.path.exists(f))
            labels = np.arange(60, dtype=np.float64).reshape(2, 5, 6)
            puma.export_3Dtiff(f, labels)
            np.testing.assert_equal(puma.import_3Dtiff(f, import_ws=False), labels)

    def test_import_3Dtiff_reads_every_page(self):
        ws = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform_segmented.tif"))
        self.assertEqual(ws.get_shape(), (200, 200, 200))


class TestImportExportbin(unittest.TestCase):

    def test_export_bin_ws(self):
        ws = puma.Workspace.from_shape_value((10, 11, 12), 34)
        ws.matrix[0, -1, 0] = 1
        ws.matrix[0, 0, -1] = 2
        ws.matrix[-1, -1, -1] = 3
        ws.matrix[-1, 0, 0] = 4
        puma.export_bin(os.path.join(test_dir, "out", "ws"), ws)
        np.testing.assert_equal("ws.pumapy" in os.listdir(os.path.join(test_dir, "out")), True)

    def test_import_bin_ws(self):
        ws = puma.import_bin(os.path.join(test_dir, "out", "ws.pumapy"), trusted=True)
        ws2 = puma.Workspace.from_shape_value((10, 11, 12), 34)
        ws2.matrix[0, -1, 0] = 1
        ws2.matrix[0, 0, -1] = 2
        ws2.matrix[-1, -1, -1] = 3
        ws2.matrix[-1, 0, 0] = 4
        np.testing.assert_equal(ws.matrix, ws2.matrix)


class TestImportExportSparta(unittest.TestCase):

    def test_sparta_export_does_not_mutate_ws(self):
        ws = puma.Workspace.from_shape_value((4, 4, 4), 5)
        puma.experimental.export_sparta_implicit_surfaces(os.path.join(test_dir, "out", "sparta_mut"), ws)
        np.testing.assert_equal(ws.matrix, np.full((4, 4, 4), 5, dtype=np.uint16))

    def test_sparta_roundtrip_large_dim(self):
        ws = puma.Workspace.from_shape_value((300, 10, 10), 1)
        out = os.path.join(test_dir, "out", "sparta_big")
        puma.experimental.export_sparta_implicit_surfaces(out, ws)
        arr = puma.experimental.import_sparta_implicit_surfaces(
            out + ".pumapy.isurf", dimension=3, voxel_length=1e-6, import_ws=False)
        np.testing.assert_equal(arr.shape, (300, 10, 10))


class TestChfemVectorImport(unittest.TestCase):

    def test_layout_and_frame_conversion(self):
        # file layout is (z, x, y) with interleaved (x, y, z) components;
        # 'x'/'y'/'z' convert that direction solve into PuMA's frame
        # (the chfem frame is x-reflected)
        rng = np.random.default_rng(5)
        nx, ny, nz = 3, 4, 5
        field_zxy = rng.random((nz, nx, ny, 3))
        with tempfile.TemporaryDirectory(prefix='chfem_io_') as tmp:
            f = os.path.join(tmp, 'v.bin')
            field_zxy.ravel().tofile(f)

            raw = import_vector_field_from_chfem(f, (nx, ny, nz), rotate_domain=True)
            np.testing.assert_array_equal(raw, field_zxy.transpose(1, 2, 0, 3))

            corx = import_vector_field_from_chfem(f, (nx, ny, nz), rotate_domain=True,
                                                  correct_direction='x')
            np.testing.assert_array_equal(corx[..., 0], raw[..., 0])
            np.testing.assert_array_equal(corx[..., 1], -raw[..., 1])
            np.testing.assert_array_equal(corx[..., 2], -raw[..., 2])

            for d in ('y', 'z'):
                cor = import_vector_field_from_chfem(f, (nx, ny, nz), rotate_domain=True,
                                                     correct_direction=d)
                np.testing.assert_array_equal(cor[..., 0], -raw[..., 0])
                np.testing.assert_array_equal(cor[..., 1:], raw[..., 1:])

            with self.assertRaises(ValueError):
                import_vector_field_from_chfem(f, (nx, ny, nz), correct_direction='foo')


if __name__ == '__main__':
    unittest.main()
