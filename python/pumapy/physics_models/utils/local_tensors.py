"""Construction of per-voxel material tensors from property map entries and orientation vectors."""
import numpy as np


def orient_conductivity_tensor(k_axial, k_radial, orientation):
    """ Transversely isotropic conductivity tensor(s) for unit axial
        direction(s): K = k_radial * I + (k_axial - k_radial) * o o^T,
        equal to R diag(k_axial, k_radial, k_radial) R^T for any rotation R
        taking x to o. orientation shape (..., 3) -> tensors (..., 3, 3). """
    o = np.asarray(orientation, dtype=float)
    K = (k_axial - k_radial) * (o[..., :, np.newaxis] * o[..., np.newaxis, :])
    K += k_radial * np.eye(3)
    return K
