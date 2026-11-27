from pumapy.material_properties.volume_fraction import compute_volume_fraction
from pumapy.physics_models.utils.property_maps import IsotropicConductivityMap
from pumapy.physics_models.finite_volume.isotropic_conductivity import IsotropicConductivity
from pumapy.utilities.generic_checks import check_ws_cutoff
from pumapy.utilities.logger import print_warning
from scipy import ndimage
import gc
import numpy as np


def compute_continuum_tortuosity(workspace, cutoff, direction, side_bc='p',
                                 tolerance=1e-4, maxiter=10000, solver_type='cg', display_iter=True, matrix_free=True,
                                 output_fields=True):
    """ Compute a phase's continuum tortuosity factor from its effective diffusivity with isotropic FV

        :param workspace: domain (at least 3x3x3 voxels)
        :type workspace: pumapy.Workspace
        :param cutoff: inclusive range (low, high) of the diffusing phase
        :type cutoff: (int, int)
        :param direction: loaded direction, 'x', 'y' or 'z', or 'all' to solve the three in turn
        :type direction: str
        :param side_bc: 'p' for a periodic cell, or 's' for prescribed concentrations on the two loaded faces
            and no flux through the side faces, as in compute_thermal_conductivity
        :type side_bc: str
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver ('gmres' counts restart cycles of 20 iterations)
        :type maxiter: int
        :param solver_type: 'cg' (default), 'bicgstab', 'gmres' or 'direct'
        :type solver_type: str
        :param display_iter: display iteration progress
        :type display_iter: bool
        :param matrix_free: use the matrix-free operator (iterative solvers only)
        :type matrix_free: bool
        :param output_fields: return C, or None in its place. With direction='all', False also saves the memory of
            keeping each direction's field
        :type output_fields: bool
        :return: ``(eta, D, porosity, C)``:

            * eta: porosity divided by each entry of D. Only the entry along the loaded axis is a tortuosity
              factor; the other two are ratios involving transverse fluxes.
            * D: three entries of the effective diffusivity tensor column for the loaded direction, relative
              to the diffusivity of the selected phase.
            * porosity: volume fraction of the selected phase.
            * C: concentration field, shape (X, Y, Z), for a unit concentration drop along the loaded direction.

            With direction='all', eta and D have shape (3, 3), one column per loaded direction (x, y, z), so the
            diagonal of eta holds the three tortuosity factors; C is a tuple of the three concentration fields.
        :rtype: (list, list, float, numpy.ndarray), or (numpy.ndarray, numpy.ndarray, float, tuple) with
            direction='all'
        :raises ValueError: if solver_type is unsupported
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        Values of C outside the selected phase and in closed pores are not physical. Transport requires a
        face-connected path joining the two loaded faces (side_bc='s') or winding around the periodic cell along
        the loaded axis (side_bc='p'). Without such a path, a warning is printed and the returned D is zero and
        eta is infinite (that direction's column with direction='all'). The loaded entry is a dimensionless
        transport factor, not a geometric path-length ratio.

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((10, 8, 6), 1)
        >>> ws[:, 2:6, 2:4] = 0  # a straight diffusing channel along x
        >>> eta, D, porosity, C = puma.compute_continuum_tortuosity(
        ...     ws, (0, 0), 'x', side_bc='s', tolerance=1e-10, display_iter=False)
        Approximate memory requirement for simulation...
        >>> round(eta[0], 6), C.shape
        (1.0, (10, 8, 6))

        For a tomographic image, select the pore phase by its grayscale range. This central FiberForm crop
        retains the image's voxel resolution but is only a workflow example, not a representative-volume study.

        >>> ws = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
        Importing ...
        >>> ws.matrix = ws.matrix[75:125, 75:125, 75:125].copy()
        >>> eta, D, porosity, C = puma.compute_continuum_tortuosity(
        ...     ws, (0, 89), 'x', side_bc='s', tolerance=1e-6, display_iter=False)
        Approximate memory requirement for simulation...
        >>> print("Porosity: {:.3f}; tortuosity along x: {:.3f}".format(porosity, eta[0]))
        Porosity: 0.784; tortuosity along x: 1.254
        >>> C.shape
        (50, 50, 50)
    """

    direction = str(direction).lower()
    if direction not in ('x', 'y', 'z', 'all'):
        raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z' or 'all'.")

    check_ws_cutoff(workspace, cutoff)

    cond_map = IsotropicConductivityMap()
    cond_map.add_material(cutoff, 1)  # the diffusing phase
    # the other values present conduct nothing
    if workspace.matrix.min() < cutoff[0]:
        cond_map.add_material((0, cutoff[0] - 1), 0)
    if workspace.matrix.max() > cutoff[1]:
        cond_map.add_material((cutoff[1] + 1, 65535), 0)

    def solve_direction(loaded, estimate_directions):
        solver = IsotropicConductivity(workspace, cond_map, loaded, side_bc, None,
                                       tolerance, maxiter, solver_type, display_iter, matrix_free)
        solver.estimate_property = "tortuosity"
        solver.estimate_directions, solver.estimate_fields = estimate_directions, output_fields

        solver.error_check()

        percolating = _percolates(
            np.logical_and(workspace.matrix >= cutoff[0], workspace.matrix <= cutoff[1]),
            'xyz'.index(solver.direction), solver.side_bc == 'p')

        solver.log_input()
        solver.compute()
        if not percolating:
            print_warning("The diffusing phase does not percolate along '" + solver.direction +
                          "': returning zero diffusivity and infinite tortuosity")
            solver.keff = [0.0, 0.0, 0.0]
        solver.log_output()
        return solver.keff, (solver.T if output_fields else None)

    if direction != 'all':
        D, C = solve_direction(direction, 1)
    else:
        D, C = np.zeros((3, 3)), [None] * 3
        for i, loaded in enumerate('xyz'):
            print('Running {} direction'.format(loaded))
            D[:, i], C[i] = solve_direction(loaded, 3 if i == 0 else 0)
            gc.collect()  # solvers hold reference cycles: free this one before the next direction
        C = tuple(C)

    porosity = compute_volume_fraction(workspace, cutoff)
    keff = np.asarray(D, dtype=float)
    eta = np.full(keff.shape, float('inf'))
    np.divide(porosity, keff, out=eta, where=keff != 0)

    return (eta if direction == 'all' else eta.tolist()), D, porosity, C


def _percolates(void, axis, periodic):
    # Non-periodic: a 6-connected void component must join the two loaded
    # faces. Periodic: the phase must wind around the loaded axis on the
    # torus, detected by a union-find over the cut-domain labels carrying an
    # integer winding offset per node (wrap-face edges weigh 1 across the
    # loaded seam, 0 across the transverse faces; a cycle closing with a
    # nonzero residual is a winding path).
    void = np.moveaxis(void, axis, 0)
    labels, n_labels = ndimage.label(void)
    if n_labels == 0:
        return False

    if not periodic:
        lo = np.unique(labels[0])
        hi = np.unique(labels[-1])
        return bool(np.intersect1d(lo[lo > 0], hi[hi > 0]).size)

    parent = np.arange(n_labels + 1)
    offset = np.zeros(n_labels + 1, dtype=np.int64)

    def find(i):
        # root of i and the winding offset of i relative to that root
        root, w = i, 0
        while parent[root] != root:
            w += offset[root]
            root = parent[root]
        node, w_node = i, w
        while parent[node] != node:
            nxt = parent[node]
            nxt_w = w_node - offset[node]
            parent[node] = root
            offset[node] = w_node
            node = nxt
            w_node = nxt_w
        return root, w

    def union(a, b, w_edge):
        # edge stating pos(a) = pos(b) + w_edge; True on a winding cycle
        ra, wa = find(a)
        rb, wb = find(b)
        if ra == rb:
            return wa - wb != w_edge
        parent[ra] = rb
        offset[ra] = w_edge + wb - wa
        return False

    winding = False
    for face_axis, w_edge in ((0, 1), (1, 0), (2, 0)):
        lo = np.take(labels, 0, axis=face_axis)
        hi = np.take(labels, -1, axis=face_axis)
        both = (lo > 0) & (hi > 0)
        for a, b in np.unique(np.stack((lo[both], hi[both]), axis=1), axis=0):
            winding = union(a, b, w_edge) or winding
    return winding
