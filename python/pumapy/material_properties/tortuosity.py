from pumapy.material_properties.volume_fraction import compute_volume_fraction
from pumapy.physics_models.utils.property_maps import IsotropicConductivityMap
from pumapy.physics_models.finite_volume.isotropic_conductivity import IsotropicConductivity
from pumapy.utilities.logger import print_warning
from scipy import ndimage
import numpy as np


def compute_continuum_tortuosity(workspace, cutoff, direction, side_bc='p',
                                 tolerance=1e-4, maxiter=10000, solver_type='cg', display_iter=True, matrix_free=True):
    """ Compute the tortuosity modelling the local conductivity as isotropic

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param cutoff: cutoff to binarize domain specifying the void phase
        :type cutoff: (int, int)
        :param direction: direction for solve ('x','y', or 'z')
        :type direction: string
        :param side_bc: side boundary conditions (string) can be symmetric ('s') or periodic ('p'); the two values
            select the same loading ensembles as compute_thermal_conductivity ('p' computes the affine-periodic
            effective property, 's' the plate sandwich response). Under 'p' the returned concentration field in
            solid (zero-diffusivity) cells is a gauge artifact of the periodic lifting and should be masked when
            visualized
        :type side_bc: string
        :param tolerance: tolerance for iterative solver
        :type tolerance: float
        :param maxiter: maximum Iterations for solver
        :type maxiter: int
        :param solver_type: solver type, options: 'cg' (default), 'bicgstab', 'gmres', 'direct'. An
            unsupported request raises a ValueError
        :type solver_type: string
        :param display_iter: display iterations and residual
        :type display_iter: bool
        :param matrix_free: if True, then use matrix-free method
        :type matrix_free: bool
        :return: tortuosity (only the entry of the loaded direction is a tortuosity: the other two are the
            porosity divided by the signed cross fluxes of that load), effective diffusivity column normalized by
            the void diffusivity, porosity, concentration field
        :rtype: ((float, float, float), (float, float, float), float, numpy.ndarray)

        If the void phase does not percolate along the requested direction (a
        face-joining component under 's', a path winding around the periodic
        cell under 'p'), the direction is blocked: the returned diffusivity
        is exactly zero and the tortuosity infinite.

        :Example:

        >>> import pumapy as puma
        >>> ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
        Importing ...
        >>> n_eff_x, Deff_x, poro, C_x = puma.compute_continuum_tortuosity(ws_fiberform, (0, 89), 'x', side_bc='s', tolerance=1e-4)
        Approximate memory requirement for simulation...
    """

    direction = str(direction).lower()
    if direction not in ('x', 'y', 'z'):
        raise Exception("Invalid simulation direction, it can only be 'x', 'y' or 'z'.")

    cond_map = IsotropicConductivityMap()
    cond_map.add_material(cutoff, 1)  # assigning void k=1

    if cutoff[0] > 0:  # assigning the solid k=0
        cond_map.add_material((0, cutoff[0]-1),0)
    if cutoff[1] < 65535:
        cond_map.add_material((cutoff[1]+1,65535),0)

    solver = IsotropicConductivity(workspace, cond_map, direction, side_bc, None,
                                   tolerance, maxiter, solver_type, display_iter, matrix_free)

    solver.error_check()

    percolating = _percolates(
        np.logical_and(workspace.matrix >= cutoff[0], workspace.matrix <= cutoff[1]),
        'xyz'.index(solver.direction), solver.side_bc == 'p')

    solver.log_input()
    solver.compute()
    if not percolating:
        print_warning("Void phase does not percolate along '" + solver.direction +
                      "': returning zero diffusivity and infinite tortuosity")
        solver.keff = [0.0, 0.0, 0.0]
    solver.log_output()

    porosity = compute_volume_fraction(workspace, cutoff)
    keff = np.asarray(solver.keff, dtype=float)
    eta = np.full(3, float('inf'))
    np.divide(porosity, keff, out=eta, where=keff != 0)

    return eta.tolist(), solver.keff, porosity, solver.T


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
