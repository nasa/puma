"""Construction of per-voxel material tensors from property map entries and orientation vectors.

Elasticity helpers use standard engineering Voigt notation:
stress = C6 @ [eps_xx, eps_yy, eps_zz, gamma_yz, gamma_xz, gamma_xy], with the
shear diagonal storing G. PuMA's material-map and reporting convention (see
ElasticityMap) stores 2G on the shear diagonal instead; these helpers convert
map entries to engineering units on input so rotations act on the physical
tensor, and callers re-apply the 2G convention on reported outputs.
"""
import numpy as np

VOIGT_PAIRS = ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))


def orient_conductivity_tensor(k_axial, k_radial, orientation):
    """ Transversely isotropic conductivity tensor(s) for unit axial
        direction(s): K = k_radial * I + (k_axial - k_radial) * o o^T,
        equal to R diag(k_axial, k_radial, k_radial) R^T for any rotation R
        taking x to o. orientation shape (..., 3) -> tensors (..., 3, 3). """
    o = np.asarray(orientation, dtype=float)
    K = (k_axial - k_radial) * (o[..., :, np.newaxis] * o[..., np.newaxis, :])
    K += k_radial * np.eye(3)
    return K


def ti_params_to_c6_engineering(E_axial, E_radial, nu_axial, nu_radial, G_axial):
    """ Engineering-Voigt stiffness of a transversely isotropic material with
        the axial direction along x. Parameters follow
        ElasticityMap.add_material_to_orient: nu_axial is nu_12 == nu_13,
        nu_radial is nu_23, G_axial is G_12 == G_13; G_23 follows from the
        transverse normal block. """
    E1 = float(E_axial)
    E2 = float(E_radial)
    v12 = float(nu_axial)
    v23 = float(nu_radial)
    G12 = float(G_axial)

    v21 = v12 * E2 / E1
    delta = 1.0 - 2.0 * v12 * v21 - v23 * v23 - 2.0 * v21 * v12 * v23
    if delta <= 0.0:
        raise ValueError("Invalid transverse-isotropic elasticity: stiffness is not positive definite.")

    c11 = ((1.0 - v23 * v23) * E1) / delta
    c12 = (v21 * (1.0 + v23) * E1) / delta
    c22 = ((1.0 - v12 * v21) * E2) / delta
    c23 = ((v23 + v21 * v12) * E2) / delta
    g23 = 0.5 * (c22 - c23)

    return np.array([[c11, c12, c12, 0.0, 0.0, 0.0],
                     [c12, c22, c23, 0.0, 0.0, 0.0],
                     [c12, c23, c22, 0.0, 0.0, 0.0],
                     [0.0, 0.0, 0.0, g23, 0.0, 0.0],
                     [0.0, 0.0, 0.0, 0.0, G12, 0.0],
                     [0.0, 0.0, 0.0, 0.0, 0.0, G12]], dtype=float)


def c21_to_c6_engineering(values, input_two_g_convention=False):
    """ Symmetric 6x6 stiffness from 21 upper-triangular entries. With
        input_two_g_convention, the entries follow PuMA's material-map
        convention (only the shear diagonal C44/C55/C66 stores 2G, couplings
        already engineering) and those three entries are halved. """
    values = np.asarray(values, dtype=float)
    if values.shape != (21,):
        raise ValueError("Expected 21 upper-triangular stiffness entries.")

    c6 = np.zeros((6, 6), dtype=float)
    rows, cols = np.triu_indices(6)
    c6[rows, cols] = values
    c6[cols, rows] = values
    if input_two_g_convention:
        c6[3, 3] *= 0.5
        c6[4, 4] *= 0.5
        c6[5, 5] *= 0.5
    return c6


def orientation_to_local_basis(orientation):
    """ PuMA's local material basis for an orientation vector: rows are the
        local axes in global coordinates, row 0 along the fibre direction and
        rows 1-2 spanning the transverse plane with the azimuth/elevation
        construction shared by the oriented solvers. """
    orient = np.asarray(orientation, dtype=float)
    if orient.shape != (3,):
        raise ValueError("Expected a 3-component orientation vector.")
    norm = float(np.linalg.norm(orient))
    if norm <= 0.0:
        raise ValueError("Orientation vector has zero length.")
    orient = orient / norm

    theta = np.arctan2(orient[1], orient[0])
    a21 = -np.sin(theta)
    a22 = np.cos(theta)
    beta = np.arcsin(np.clip(orient[2], -1.0, 1.0))
    a13 = np.sin(beta)
    a33 = np.cos(beta)

    return np.array([[a22 * a33, -a21 * a33, a13],
                     [a21, a22, 0.0],
                     [-a22 * a13, a21 * a13, a33]], dtype=float)


def orientation_to_local_basis_batch(orientations):
    """ Vectorized orientation_to_local_basis for an (N, 3) array of
        orientation vectors; returns (N, 3, 3). """
    orient = np.asarray(orientations, dtype=float)
    if orient.ndim != 2 or orient.shape[1] != 3:
        raise ValueError("Expected an array with shape (N, 3).")
    norms = np.linalg.norm(orient, axis=1)
    if np.any(norms <= 0.0):
        raise ValueError("Orientation vector has zero length.")
    orient = orient / norms[:, np.newaxis]

    theta = np.arctan2(orient[:, 1], orient[:, 0])
    a21 = -np.sin(theta)
    a22 = np.cos(theta)
    beta = np.arcsin(np.clip(orient[:, 2], -1.0, 1.0))
    a13 = np.sin(beta)
    a33 = np.cos(beta)

    basis = np.zeros((orient.shape[0], 3, 3), dtype=float)
    basis[:, 0, 0] = a22 * a33
    basis[:, 0, 1] = -a21 * a33
    basis[:, 0, 2] = a13
    basis[:, 1, 0] = a21
    basis[:, 1, 1] = a22
    basis[:, 2, 0] = -a22 * a13
    basis[:, 2, 1] = a21 * a13
    basis[:, 2, 2] = a33
    return basis


def c6_engineering_to_c4(c6):
    """ Fourth-order stiffness C_ijkl from engineering-Voigt C6. The shear
        factor belongs to the strain vector, so each Voigt coefficient is
        copied unscaled into all minor-symmetry slots. """
    c6 = np.asarray(c6, dtype=float)
    if c6.shape != (6, 6):
        raise ValueError("Expected a 6x6 stiffness matrix.")

    c4 = np.zeros((3, 3, 3, 3), dtype=float)
    for a, (i, j) in enumerate(VOIGT_PAIRS):
        for b, (k, l) in enumerate(VOIGT_PAIRS):
            c4[i, j, k, l] = c4[j, i, k, l] = c4[i, j, l, k] = c4[j, i, l, k] = c6[a, b]
    return c4


def c4_to_c6_engineering(c4):
    """ Engineering-Voigt C6 from fourth-order stiffness C_ijkl. """
    c4 = np.asarray(c4, dtype=float)
    if c4.shape != (3, 3, 3, 3):
        raise ValueError("Expected a 3x3x3x3 stiffness tensor.")
    c6 = np.zeros((6, 6), dtype=float)
    for a, (i, j) in enumerate(VOIGT_PAIRS):
        for b, (k, l) in enumerate(VOIGT_PAIRS):
            c6[a, b] = c4[i, j, k, l]
    return c6


def rotate_c6_engineering(c6, orientation):
    """ Rotate an engineering-Voigt stiffness so its local x-axis aligns with
        the orientation vector, via the physical fourth-order tensor. """
    basis = orientation_to_local_basis(orientation)
    c4 = c6_engineering_to_c4(c6)
    rotated = np.einsum("pi,rj,sk,tl,prst->ijkl", basis, basis, basis, basis, c4, optimize=True)
    return c4_to_c6_engineering(rotated)


def rotate_c6_engineering_batch(c6, orientations):
    """ Rotate one engineering-Voigt stiffness onto many orientation vectors
        at once; returns (N, 6, 6). Call in bounded chunks: the einsum
        intermediates scale with N. """
    basis = orientation_to_local_basis_batch(orientations)
    c4 = c6_engineering_to_c4(c6)
    rotated = np.einsum("npi,nrj,nsk,ntl,prst->nijkl", basis, basis, basis, basis, c4, optimize=True)
    c6_rotated = np.empty((basis.shape[0], 6, 6), dtype=float)
    for a, (i, j) in enumerate(VOIGT_PAIRS):
        for b, (k, l) in enumerate(VOIGT_PAIRS):
            c6_rotated[:, a, b] = rotated[:, i, j, k, l]
    return c6_rotated


def material_to_c6_engineering(material, orientation=None, input_two_g_convention=False):
    """ Engineering-Voigt stiffness for one ElasticityMap entry: a 21-entry
        stiffness tuple (input_two_g_convention selects the PuMA map
        convention) or a 5-entry oriented-TI tuple, rotated onto the
        orientation vector when one is given. """
    material = np.asarray(material, dtype=float)
    if material.shape == (21,):
        return c21_to_c6_engineering(material, input_two_g_convention=input_two_g_convention)
    if material.shape == (5,):
        c6 = ti_params_to_c6_engineering(*material)
        if orientation is None:
            return c6
        return rotate_c6_engineering(c6, orientation)
    raise ValueError("Elasticity material entries must contain either 21 stiffness values or 5 TI parameters.")
