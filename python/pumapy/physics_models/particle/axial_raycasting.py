"""Axial 1-D ray tracer for radiation extinction along a single axis."""
import numpy as np


_CHUNK_SIZE = 1024


class AxialRayCasting:
    """Cast one ray per source along the +direction axis from the centre of
    the source voxel; record the distance in voxels to the face of the first
    solid voxel encountered.

    The matrix is expected to be binarized with ``0`` marking void voxels
    and any non-zero value marking solid. Periodic continuation: a ray that
    meets no solid within one domain length along the cast axis never does;
    it is recorded as censored at that length (``hit_mask`` False). Source
    voxels must lie inside the matrix and must be void; both conditions are
    enforced by ``error_check``.
    """

    def __init__(self, matrix, source_locations, direction):
        self.matrix = matrix
        self.source_locations = source_locations
        self.direction = direction
        self.ray_lengths = None
        self.hit_mask = None

    def error_check(self):
        if not isinstance(self.matrix, np.ndarray) or self.matrix.ndim != 3:
            raise Exception("matrix must be a 3-D numpy ndarray, got "
                            + str(type(self.matrix)) + " with ndim "
                            + str(getattr(self.matrix, 'ndim', None)))
        if (not isinstance(self.source_locations, np.ndarray)
                or self.source_locations.ndim != 2
                or self.source_locations.shape[1] != 3):
            raise Exception("source_locations must be a 2-D numpy ndarray "
                            "with shape (N, 3), got shape "
                            + str(getattr(self.source_locations, 'shape', None)))
        if self.source_locations.shape[0] == 0:
            raise Exception("source_locations must contain at least one source.")
        if not np.issubdtype(self.source_locations.dtype, np.integer):
            raise Exception("source_locations must have integer dtype, got "
                            + str(self.source_locations.dtype))
        if self.direction not in ('x', 'y', 'z'):
            raise Exception("direction must be 'x', 'y', or 'z', got "
                            + repr(self.direction))
        nx, ny, nz = self.matrix.shape
        src = self.source_locations
        if (np.any(src < 0)
                or np.any(src[:, 0] >= nx)
                or np.any(src[:, 1] >= ny)
                or np.any(src[:, 2] >= nz)):
            raise Exception("source_locations must lie within matrix shape "
                            + str(self.matrix.shape) + ".")
        if np.any(self.matrix[src[:, 0], src[:, 1], src[:, 2]] != 0):
            raise Exception("source_locations must point to void voxels "
                            "(matrix value 0).")

    def expand_sources(self):
        matrix = self.matrix
        src = self.source_locations
        direction = self.direction
        nx, ny, nz = matrix.shape
        n_total = src.shape[0]

        if direction == 'x':
            axis_dim = nx
        elif direction == 'y':
            axis_dim = ny
        else:  # 'z'
            axis_dim = nz

        offsets = np.arange(axis_dim)
        self.ray_lengths = np.empty(n_total, dtype=float)
        self.hit_mask = np.empty(n_total, dtype=bool)

        for start in range(0, n_total, _CHUNK_SIZE):
            end = min(start + _CHUNK_SIZE, n_total)
            n_chunk = end - start
            xi = src[start:end, 0]
            yi = src[start:end, 1]
            zi = src[start:end, 2]

            if direction == 'x':
                rolled = matrix[(xi[:, None] + offsets[None, :]) % nx,
                                yi[:, None], zi[:, None]]
            elif direction == 'y':
                rolled = matrix[xi[:, None],
                                (yi[:, None] + offsets[None, :]) % ny,
                                zi[:, None]]
            else:  # 'z'
                rolled = matrix[xi[:, None], yi[:, None],
                                (zi[:, None] + offsets[None, :]) % nz]

            hit_mask = rolled > 0
            hit_idx = np.argmax(hit_mask, axis=1)
            no_hit = ~hit_mask[np.arange(n_chunk), hit_idx]

            chunk_lengths = hit_idx - 0.5
            chunk_lengths[no_hit] = axis_dim
            self.ray_lengths[start:end] = chunk_lengths
            self.hit_mask[start:end] = ~no_hit
