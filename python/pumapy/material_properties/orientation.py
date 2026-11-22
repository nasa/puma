"""
Further explained in publication:
Semeraro, F., Ferguson, J.C., Panerai, F., King, R.J. and Mansour, N.N., 2020.
Anisotropic analysis of fibrous and woven materials part 1: Estimation of local orientation.
Computational Materials Science, 178, p.109631.
(https://www.sciencedirect.com/science/article/abs/pii/S0927025620301221)
"""

import sys
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from pumapy.utilities.generic_checks import check_ws_cutoff
from pumapy.utilities.workspace import Workspace


def compute_angular_differences(matrix, orientation1, orientation2, cutoff):
    """ Compute the angular difference between two orientation fields, folded to [0, 90] degrees since a vector
        and its opposite give the same orientation (vectors are normalized internally; zero vectors count as 90
        degrees)

        :param matrix: domain matrix (X, Y, Z)
        :type matrix: numpy.ndarray
        :param orientation1: orientation field (X, Y, Z, 3)
        :type orientation1: numpy.ndarray
        :param orientation2: orientation field (X, Y, Z, 3)
        :type orientation2: numpy.ndarray
        :param cutoff: grayscale range of the voxels to compare (it must select at least one voxel)
        :type cutoff: (int, int)
        :return: the angle differences in degrees (X, Y, Z), 0 outside the cutoff, with their mean and standard
            deviation over the cutoff voxels
        :rtype: (numpy.ndarray, float, float)
    """

    if not isinstance(matrix, np.ndarray) or not isinstance(orientation1, np.ndarray) or not isinstance(orientation2, np.ndarray):
        raise Exception("Inputs must be ndarrays.")
    if not isinstance(cutoff, tuple) or not len(cutoff) == 2:
        raise Exception("Cutoff must be a tuple(int, int).")
    if not (orientation1.ndim == 4 and orientation2.ndim == 4 and matrix.ndim == 3 and orientation1.shape[3] == 3 and
            orientation1.shape == orientation2.shape and orientation1.shape[0] == matrix.shape[0] and
            orientation1.shape[1] == matrix.shape[1] and orientation1.shape[2] == matrix.shape[2]):
        raise Exception("Incorrect dimensions in input ndarrays.")

    mask = np.logical_and(matrix >= cutoff[0], matrix <= cutoff[1])
    if not mask.any():
        raise Exception("No voxel of matrix is in the cutoff range.")
    unit_vectors_1 = orientation1[mask]
    unit_vectors_2 = orientation2[mask]

    norms_1 = np.linalg.norm(unit_vectors_1, axis=1)
    norms_2 = np.linalg.norm(unit_vectors_2, axis=1)
    unit_vectors_1 = unit_vectors_1 / np.where(norms_1 > 0, norms_1, 1)[:, np.newaxis]
    unit_vectors_2 = unit_vectors_2 / np.where(norms_2 > 0, norms_2, 1)[:, np.newaxis]

    radians_diff = np.einsum('ij,ij->i', unit_vectors_1, unit_vectors_2)
    diff = np.zeros((unit_vectors_1.shape[0], 2), dtype=float)
    diff[:, 0] = np.degrees(np.arccos(np.clip(radians_diff, -1, 1)))
    diff[:, 1] = 180 - diff[:, 0]
    diff = np.min(diff, axis=1)

    angle_diff = np.zeros_like(matrix, dtype=float)
    angle_diff[mask] = diff

    return angle_diff, diff.mean(), diff.std()


def compute_orientation_st(ws, cutoff, sigma=0.7, rho=1.4, edt=False):
    """ Compute orientation of the material by the structure tensor algorithm. Sets ws.orientation to unit
        vectors along the local fiber axis inside the cutoff range and to zero vectors elsewhere.

        :param ws: domain
        :type ws: pumapy.Workspace
        :param cutoff: which grayscales to consider
        :type cutoff: (int, int)
        :param sigma: kernel size parameter for Gaussian derivatives (at least 0.125, should be lower than rho)
        :type sigma: float
        :param rho: kernel size parameter for Gaussian filter of derivatives of grayscales (at least 0.125, should be
            higher than sigma)
        :type rho: float
        :param edt: indicating if we need to apply Euclidean Distance Transform before computing ST
        :type edt: bool
        :return: True (errors raise)
        :rtype: bool

        :Example:

        >>> import pumapy as puma
        >>> import pyvista as pv
        >>> ws = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"), 1.3e-6)  # import example file
        Importing ...
        >>> puma.compute_orientation_st(ws, cutoff=(90, 255), sigma=0.7, rho=1.4)  # compute orientation
        First gradient computation ...
        >>> # p = pv.Plotter(shape=(1, 2))  # to visualize the orientation field
        >>> # p.subplot(0, 0)
        >>> # p.add_text("Microstructure")
        >>> # puma.render_contour(ws, (90, 255), add_to_plot=p, plot_directly=False)
        >>> # p.subplot(0, 1)
        >>> # p.add_text("Detected fiber orientation")
        >>> # puma.render_orientation(ws, add_to_plot=p, plot_directly=False)
        >>> # p.show()  # to visualize it
    """
    solver = OrientationST(ws, sigma, rho, cutoff, edt)

    solver.error_check()

    solver.log_input()
    check = solver.compute()
    solver.log_output()
    return check


class OrientationST:
    def __init__(self, ws, sigma, rho, cutoff, edt):
        if not isinstance(ws, Workspace):
            raise Exception("Need to pass pumapy.Workspace.")
        self.ws = ws.copy()
        self.ws.log = ws.log
        self.ws_in = ws

        self.sigma = sigma
        self.rho = rho
        self.cutoff = cutoff
        self.edt = edt

        self.mask = None
        self.st = None

    def compute(self):
        self.__compute_structuretensor()
        self.__eigenvalue_analysis()
        return True

    def __compute_structuretensor(self):
        # gaussian_filter outputs in the input dtype: integer input truncates the derivatives
        self.ws.matrix = self.ws.matrix.astype(float)
        self.mask = np.logical_and(self.ws.matrix >= self.cutoff[0], self.ws.matrix <= self.cutoff[1])

        sys.stdout.write("First gradient computation ... ")
        if self.edt:
            self.st = np.empty((self.ws.matrix.shape[0], self.ws.matrix.shape[1], self.ws.matrix.shape[2], 3, 3), dtype=float)
            tmp = np.empty(self.ws.matrix.shape, dtype=float)
            distance = distance_transform_edt(self.mask)
            Vx = gaussian_filter(distance, self.sigma, order=[1, 0, 0], mode='nearest')
            Vy = gaussian_filter(distance, self.sigma, order=[0, 1, 0], mode='nearest')
            Vz = gaussian_filter(distance, self.sigma, order=[0, 0, 1], mode='nearest')
        else:
            self.st = np.empty((self.ws.matrix.shape[0], self.ws.matrix.shape[1], self.ws.matrix.shape[2], 3, 3), dtype=float)
            tmp = np.empty(self.ws.matrix.shape, dtype=float)
            Vx = gaussian_filter(self.ws.matrix, self.sigma, order=[1, 0, 0], mode='nearest')
            Vy = gaussian_filter(self.ws.matrix, self.sigma, order=[0, 1, 0], mode='nearest')
            Vz = gaussian_filter(self.ws.matrix, self.sigma, order=[0, 0, 1], mode='nearest')
        print("Done")

        # blur the gradient products with a Gaussian filter and assemble structure tensor
        sys.stdout.write("Blurring of gradients ... ")
        np.multiply(Vx, Vx, out=tmp)
        self.st[:, :, :, 0, 0] = gaussian_filter(tmp, self.rho, mode='nearest')
        np.multiply(Vy, Vy, out=tmp)
        self.st[:, :, :, 1, 1] = gaussian_filter(tmp, self.rho, mode='nearest')
        np.multiply(Vz, Vz, out=tmp)
        self.st[:, :, :, 2, 2] = gaussian_filter(tmp, self.rho, mode='nearest')
        np.multiply(Vx, Vy, out=tmp)
        self.st[:, :, :, 0, 1] = gaussian_filter(tmp, self.rho, mode='nearest')
        self.st[:, :, :, 1, 0] = self.st[:, :, :, 0, 1]
        np.multiply(Vx, Vz, out=tmp)
        self.st[:, :, :, 0, 2] = gaussian_filter(tmp, self.rho, mode='nearest')
        self.st[:, :, :, 2, 0] = self.st[:, :, :, 0, 2]
        np.multiply(Vy, Vz, out=tmp)
        self.st[:, :, :, 1, 2] = gaussian_filter(tmp, self.rho, mode='nearest')
        self.st[:, :, :, 2, 1] = self.st[:, :, :, 1, 2]
        print("Done")

    def __eigenvalue_analysis(self):
        sys.stdout.write("Computing eigenvalue analysis ... ")
        self.ws_in.set_orientation(np.zeros((self.ws.matrix.shape[0], self.ws.matrix.shape[1], self.ws.matrix.shape[2], 3), dtype=float))
        self.ws_in.orientation[self.mask] = np.linalg.eigh(self.st[self.mask])[1][:, :, 0]
        print("Done")

    def log_input(self):
        self.ws.log.log_section("Detecting Orientation using the Structure Tensor (ST) method")
        self.ws.log.log_value("Sigma", self.sigma)
        self.ws.log.log_value("Rho", self.rho)
        self.ws.log.log_value("Cutoff", self.cutoff)
        self.ws.log.log_value("Apply EDT before computation", self.edt)
        self.ws.log.write_log()

    def log_output(self):
        self.ws.log.log_section("Finished Orientation ST computation")
        self.ws.log.write_log()

    def error_check(self):
        check_ws_cutoff(self.ws, self.cutoff)
        # both Gaussian kernels have radius int(4 s + 0.5), zero below 0.125
        if not (np.isfinite(self.sigma) and self.sigma >= 0.125):
            raise Exception("Invalid sigma. Must be finite and >= 0.125")
        if not (np.isfinite(self.rho) and self.rho >= 0.125):
            raise Exception("Invalid rho. Must be finite and >= 0.125")
