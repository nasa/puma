import os
import tempfile
import unittest
import pumapy as puma


# pumapy leaves the export out when TexGen is missing or its core fails to load
@unittest.skipUnless(hasattr(puma, "export_weave_vtu"), "TexGen is not available")
class TestWeaveIO(unittest.TestCase):

    def test_weave_io(self):
        from TexGen.Core import (CDomainPlanes, CInterpolationCubic, CNode, CSectionEllipse, CTextile, CYarn,
                                 CYarnSectionConstant, XYZ)

        # Create a textile
        Textile = CTextile()

        # Create a python list containing 4 yarns
        Yarns = [CYarn(), CYarn(), CYarn(), CYarn()]

        # Add nodes to the yarns to describe their paths
        Yarns[0].AddNode(CNode(XYZ(0, 0, 0)))
        Yarns[0].AddNode(CNode(XYZ(0.22, 0, 0.05)))
        Yarns[0].AddNode(CNode(XYZ(0.44, 0, 0)))

        Yarns[1].AddNode(CNode(XYZ(0, 0.22, 0.05)))
        Yarns[1].AddNode(CNode(XYZ(0.22, 0.22, 0)))
        Yarns[1].AddNode(CNode(XYZ(0.44, 0.22, 0.05)))

        Yarns[2].AddNode(CNode(XYZ(0, 0, 0.05)))
        Yarns[2].AddNode(CNode(XYZ(0, 0.22, 0)))
        Yarns[2].AddNode(CNode(XYZ(0, 0.44, 0.05)))

        Yarns[3].AddNode(CNode(XYZ(0.22, 0, 0)))
        Yarns[3].AddNode(CNode(XYZ(0.22, 0.22, 0.05)))
        Yarns[3].AddNode(CNode(XYZ(0.22, 0.44, 0)))

        # Loop over all the yarns in the list
        for Yarn in Yarns:
            # Set the interpolation function
            Yarn.AssignInterpolation(CInterpolationCubic())

            # Assign a constant cross-section all along the yarn of elliptical shape
            Yarn.AssignSection(CYarnSectionConstant(CSectionEllipse(0.18, 0.04)))

            # Set the resolution of the surface mesh created
            Yarn.SetResolution(20)

            # Add repeat vectors to the yarn
            Yarn.AddRepeat(XYZ(0.44, 0, 0))
            Yarn.AddRepeat(XYZ(0, 0.44, 0))

            # Add the yarn to our textile
            Textile.AddYarn(Yarn)

        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(puma.export_weave_vtu(os.path.join(tmp, "weavetest"), Textile,
                                                   CDomainPlanes(XYZ(0, 0, -0.02), XYZ(0.44, 0.44, 0.07)), 100),
                             os.path.join(tmp, "weavetest_100_100_21"))
            ws = puma.import_weave_vtu(os.path.join(tmp, "weavetest_100_100_21.vtu"))
        self.assertEqual(ws.matrix.shape, (100, 100, 21))

    def test_voxel_grid_shape(self):
        from TexGen.Core import CDomainPlanes, CNode, CSectionEllipse, CTextile, CYarn, CYarnSectionConstant, XYZ

        textile = CTextile()
        yarn = CYarn()
        yarn.AddNode(CNode(XYZ(0, 0.22, 0.05)))
        yarn.AddNode(CNode(XYZ(0.44, 0.22, 0.05)))
        yarn.AssignSection(CYarnSectionConstant(CSectionEllipse(0.18, 0.04)))
        textile.AddYarn(yarn)

        # whole numbers of voxels (the second ratio computes just below 6), and a grid far from the origin, where
        # TexGen's rounded coordinates make the voxel widths uneven
        cases = (((0, 0, 0), (0.44, 0.44, 0.11), 20, True, (20, 20, 5)),
                 ((0, 0, 0.01), (0.44, 0.44, 0.142), 20, False, (20, 20, 6)),
                 ((10.2, 10, 0), (10.2312, 10.0325, 0.00375), 26, True, (25, 26, 3)))
        with tempfile.TemporaryDirectory() as tmp:
            for low, high, nvox, round_up, shape in cases:
                name = puma.export_weave_vtu(os.path.join(tmp, "w"), textile,
                                             CDomainPlanes(XYZ(*low), XYZ(*high)), nvox, round_up)
                self.assertEqual(name, os.path.join(tmp, "w_{}_{}_{}".format(*shape)))
                # the import reads the shape from the written grid
                self.assertEqual(puma.import_weave_vtu(name).matrix.shape, shape)


if __name__ == '__main__':
    unittest.main()
