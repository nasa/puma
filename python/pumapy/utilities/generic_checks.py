from pumapy.utilities.workspace import Workspace
from pumapy.utilities.logger import print_warning
import math
import numbers
import numpy as np


def size_check(size):
    if not (isinstance(size, tuple) and len(size) == 3):
        raise Exception("Error, invalid size, must be tuple of size 3")
    if size[0] <= 0:
        raise Exception("Error, invalid size, must be > 0")
    if size[1] <= 0:
        raise Exception("Error, invalid size, must be > 0")
    if size[2] <= 0:
        raise Exception("Error, invalid size, must be > 0")


def range_exc(var, var_range, var_name):
    if var <= var_range[0] or var >= var_range[1]:
        raise Exception("Error, invalid " + str(var_name) + ", must be between " + str(var_range[0]) + " and " + str(
            var_range[1]) + ", exclusive")


def greater_than_exc(var, lim, var_name):
    if var <= lim:
        raise Exception("Error, invalid " + str(var_name) + ", must be greater than " + str(lim) + ", exclusive")


def normalize_side_bc(side_bc):
    """ Canonicalize a side-boundary-condition string to 'p' or 's',
        raising on anything else.
    """
    side = side_bc.lower() if isinstance(side_bc, str) else None
    if side in ["periodic", "p"]:
        return "p"
    if side in ["symmetric", "s"]:
        return "s"
    raise Exception("Invalid side boundary conditions. Must be 'p' (periodic) or 's' (symmetric).")


def check_bc_shapes(prescribed_bc, shapes):
    """ Raise unless each array of a prescribed boundary-condition object has
        the shape the workspace needs ({attribute name: shape}).
    """
    for name, shape in shapes.items():
        found = np.shape(getattr(prescribed_bc, name))
        if found != shape:
            raise Exception("prescribed_bc was built for another workspace: its {} has shape {}, this workspace "
                            "needs {}.".format(name, found, shape))


def check_ws_cutoff(workspace, cutoff):
    if not isinstance(workspace, Workspace):
        raise Exception("Need to pass pumapy.Workspace.")
    if workspace.matrix.shape == (1, 1, 1):
        raise Exception("Workspace is empty (a single voxel).")
    if len(cutoff) != 2:
        raise Exception("Cutoff should be of length 2. Ex: (128,255)")
    if min(cutoff[0], cutoff[1]) < 0:
        raise Exception("Invalid cutoff. Must be >= 0.")
    if max(cutoff[0], cutoff[1]) > 65535:
        raise Exception("Invalid cutoff. Cannot exceed 65535 (uint16 max).")
    if cutoff[0] > cutoff[1]:
        raise Exception("Invalid cutoff. cutoff[0] should be <= cutoff[1].")


def validate_and_normalize_orientation(workspace, low, high, err_msg):
    """ Raise err_msg unless the orientation has the matrix shape and [low, high] holds voxels whose vectors have
        lengths of 0.9 to 1.1 (a non-finite vector raises its own message). If any of these lengths is off 1 by
        more than 1e-6, all the vectors of the range are normalized in place: the solvers pass their own copy.
    """
    if workspace.orientation.shape[:3] != workspace.matrix.shape:
        raise Exception(err_msg)
    mask = (workspace.matrix >= low) & (workspace.matrix <= high)
    orient_vecs = workspace.orientation[mask]
    finite_rows = np.isfinite(orient_vecs).all(axis=1)
    if not finite_rows.all():
        raise Exception("Orientation contains {0} non-finite vector(s) (NaN or Inf) in the "
                        "material range [{1}, {2}]; every oriented voxel needs a finite unit "
                        "vector.".format(int((~finite_rows).sum()), low, high))
    norms = np.linalg.norm(orient_vecs, axis=1)
    if norms.size == 0 or np.min(norms) < 0.9 or np.max(norms) > 1.1:
        raise Exception(err_msg)
    if not np.allclose(norms, 1.0, rtol=0.0, atol=1e-6):
        print_warning("Orientation vectors not unit length: normalized for the solve (the workspace is not modified).")
        workspace.orientation[mask] = orient_vecs / norms[:, np.newaxis]


def validate_material_coverage(workspace_matrix, map_ranges, map_name):
    """ Validate that every workspace voxel value falls inside a map range,
        raising on uncovered values and warning on unused ranges. Returns
        a dict {(int(low), int(high)): bool} so callers can skip work for
        ranges with no voxels in the workspace.
    """
    covered = np.zeros_like(workspace_matrix, dtype=bool)
    range_has_voxels = {}
    for low, high in map_ranges:
        in_range = (workspace_matrix >= low) & (workspace_matrix <= high)
        range_has_voxels[(int(low), int(high))] = bool(np.any(in_range))
        covered |= in_range
    if not covered.all():
        uncovered_values = np.unique(workspace_matrix[~covered])
        raise Exception("Workspace contains values not covered by " +
                        str(map_name) + ": " + str(uncovered_values.tolist()) + ".")
    unused = [r for r, has in range_has_voxels.items() if not has]
    if unused:
        print_warning(str(map_name) + " contains range(s) not present in the "
                      "workspace: " + str(unused) +
                      ". These entries will be ignored.")
    return range_has_voxels


def estimate_max_memory(material_property, workspace_shape, solver_type='iterative', need_to_orient=False,
                        mf=True, perm_fluid_vf=1., directions=1, output_fields=True):
    """ Estimate the extra peak memory required to run a material property
        simulation on a domain: the maximum over the run's phases (assembly,
        sparse conversion, solve, recovery) for the selected route, above the
        memory in use before the call. Sparse finite-volume buffers are
        counted with every stencil entry nonzero, so strongly diagonal media
        can peak below the estimate. For 'direct' the estimate covers
        assembly only: the factorization fill-in is geometry-dependent and
        comes on top.

        :param material_property: property to estimate, options:
            'anisotropic_conductivity', 'isotropic_conductivity', 'tortuosity', 'elasticity',
            'conductivity_fe', 'elasticity_fe', 'permeability'
        :type material_property: str
        :param workspace_shape: size of the domain to compute
        :type workspace_shape: (int, int, int)
        :param solver_type: solver, options: 'cg', 'bicgstab', 'gmres', 'direct', and 'minres' for permeability
            (any other value is sized like 'bicgstab')
        :type solver_type: str
        :param need_to_orient: domain with orientation (needed for anisotropic conductivity and elasticity)
        :type need_to_orient: bool
        :param mf: using matrix-free construction of the system (FE and isotropic FV methods)
        :type mf: bool
        :param perm_fluid_vf: fluid (open) volume fraction assumed by the permeability estimate, which scales
            almost linearly with it (the default 1 is the upper bound)
        :type perm_fluid_vf: float
        :param directions: loaded directions solved by one call: 3 for direction='all' (6 for elasticity). The direct
            permeability solve takes the three loads at once and adds nothing
        :type directions: int
        :param output_fields: whether the call returns the fields of every direction, which then stay in memory
            while the later directions are solved
        :type output_fields: bool
        :return: number of Bytes (the printed estimate uses binary multiples: 1 KB = 1024 B, 1 MB = 1024^2 B, ...)
        :rtype: int
    """

    # missing properties: 'orientation', 'radiation'
    mat_properties = ['anisotropic_conductivity', 'isotropic_conductivity', 'tortuosity', 'elasticity', 'elasticity_fe',
                      'conductivity_fe', 'permeability']

    if material_property not in mat_properties:
        raise Exception("material_property input can only be one of the following types: {}".format(mat_properties))
    if not (isinstance(workspace_shape, (tuple, list)) and len(workspace_shape) == 3
            and all(isinstance(s, numbers.Integral) and not isinstance(s, bool) and s > 0 for s in workspace_shape)):
        raise Exception("workspace_shape must be three positive integers, got {}".format(workspace_shape))
    if not (isinstance(directions, numbers.Integral) and not isinstance(directions, bool) and directions >= 1):
        raise Exception("directions must be a positive integer, got {}".format(directions))

    def convert_bytes_size(size_bytes):
        if size_bytes == 0:
            return "0B"
        size_name = ("B", "KB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB")
        i = int(math.floor(math.log(size_bytes, 1024)))
        p = math.pow(1024, i)
        s = round(size_bytes / p, 2)
        return "%s %s" % (s, size_name[i])

    len_x, len_y, len_z = (int(s) for s in workspace_shape)
    N = len_x * len_y * len_z
    direct = solver_type == 'direct'
    # workspace vectors each Krylov solver keeps alive (solution and rhs
    # copies included); unknown names get the bicgstab count
    kry = 0 if direct else {'cg': 5, 'bicgstab': 8, 'minres': 10, 'gmres': 26}.get(solver_type, 8)
    phases = {}
    allowance = 0  # small matrix-free FE domains, see below

    # Constants below are bytes per voxel (or per entry) of the arrays each
    # phase holds simultaneously, including the library transients: bincount
    # casts non-native index arrays to int64 (8 B per index entry), COO
    # construction copies uint32 indices to int32, and COO->CSR/CSC
    # conversion holds the triplets, the raw compressed copy and the
    # duplicate-summed canonical matrix at once.

    if material_property in ("conductivity_fe", "elasticity_fe"):
        dof = 1 if material_property == "conductivity_fe" else 3
        slots = 8 * dof                    # element DOF slots
        ent = slots * slots                # raw triplet entries per element
        canon = 27 * dof * dof * N         # canonical node-stencil entries
        # workspace copy + DOF table + material map + rhs (+ orientation copies)
        base = (10 + 4 * slots + 8 * dof) * N + (48 * N if need_to_orient else 0)
        oriented_mf = need_to_orient and mf and not direct
        field = (72 if dof == 1 else 288) * N if oriented_mf else 0
        assembled = (not mf) or direct
        phases['rhs'] = base + field + (0 if need_to_orient else 16 * slots * N)
        if assembled:
            phases['assemble'] = base + field + 28 * ent * N + 12 * canon
            amat = 12 * canon
            spmv = 16 * dof * N
        else:
            phases['assemble'] = base + field + (4 * slots + 8 * dof + 16 * slots) * N
            amat = (4 * slots + 8 * dof) * N
            spmv = ((16 if need_to_orient else 24) * slots + 8 * dof) * N
        if not direct:
            phases['solve'] = base + field + amat + 16 * dof * N + (kry + 1) * 8 * dof * N + spmv
        out_fields = 56 * N if dof == 1 else 120 * N
        phases['recovery'] = base + field + amat + out_fields + 8 * dof * N
        # allow for the higher peaks measured on small matrix-free FE domains (element-slot arrays under 64 MiB)
        if not assembled and 8 * slots * N < 64 * 1024 ** 2:
            allowance = 64 * 1024 ** 2

    elif material_property in ("anisotropic_conductivity", "elasticity"):
        dof = 1 if material_property == "anisotropic_conductivity" else 3
        sten = 27 * dof * dof              # triplet entries per voxel
        # the solve frame puts the loading axis first; the per-layer
        # interaction-volume machinery spans the two remaining axes
        b, c = sorted((len_x, len_y, len_z))[1:]
        A = (b + 1) * (c + 1)
        Np = (len_x + 2) * (len_y + 2) * (len_z + 2)
        base = 2 * N + 4 * Np + (24 * N + 24 * Np if need_to_orient else 0) \
            + (8 * dof * N if not direct else 0)
        # two rolling transmissibility layers plus the batched-solve copies
        if dof == 1:
            layer = 4248 * A + 96 * (b + 2) * (c + 2)
            layer_tr = 2016 * A + 216 * b * c
        else:
            layer = 35352 * A + 336 * (b + 2) * (c + 2)
            layer_tr = 24480 * A + 1944 * b * c
        tri = (16 * sten + 8 * dof) * N
        phases['assembly'] = base + tri + layer + layer_tr
        phases['compaction'] = base + tri + 9 * sten * N
        phases['conversion'] = base + 38 * sten * N
        amat = (12 * sten + 4 * dof) * N
        if not direct:
            phases['solve'] = base + amat + 16 * dof * N + (kry + 1) * 8 * dof * N + 16 * dof * N
        out = 32 * N if dof == 1 else 72 * N
        phases['recovery'] = base + out + layer + layer_tr + 8 * dof * N

    elif material_property in ("isotropic_conductivity", "tortuosity"):
        base = 10 * N                      # workspace copy + conductivity field
        guess = 0 if direct else 8 * N
        if material_property == "tortuosity":
            phases['classifier'] = 7 * N   # percolation labeling before the solve
        if mf and not direct:
            # solve: the held-cell mask and the Jacobi inverse (9 B), the Krylov vectors with the right-hand side
            # (bicgstab one more) and the progress display's A x and A x - b
            vecs = kry + (1 if solver_type in ('cg', 'minres', 'gmres') else 2)
            phases['assemble'] = base + guess + 33 * N  # right-hand side, prescribed values and two work vectors
            phases['solve'] = base + guess + 9 * N + vecs * 8 * N + 16 * N
            phases['recovery'] = base + 56 * N  # temperature, flux, and the flux copy of directions y and z
        else:
            phases['assemble'] = base + guess + 284 * N
            phases['solve'] = base + guess + 84 * N + 16 * N + (kry + 1) * 8 * N + 16 * N
            phases['recovery'] = base + 84 * N + 40 * N

    elif material_property == "permeability":
        nf = perm_fluid_vf * N             # fluid elements
        ndof_red = 4.0 * nf                # reduced velocity + pressure unknowns
        base = 50 * N + 224 * nf           # connectivity, DOF tables, preconditioner
        phases['initialize'] = base + 64 * N
        if mf and not direct:
            # bytes per fluid element: 900 while a solver vector is under 32 MiB, then 690, the term held at its
            # value there until 690 catches up, so that the estimate never falls as the fluid fraction grows
            limit = 32 * 1024 ** 2 / 32  # fluid elements whose 4 unknowns fill a 32 MiB solver vector
            fluid = 900 * nf if nf < limit else max(690 * nf, 900 * limit)
            phases['solve'] = base + 32 * N + (kry + 1) * 8 * ndof_red + fluid
        else:
            ent = 1024 * nf                # raw triplet entries (K, G, G^T, P blocks)
            phases['assemble'] = base + 28 * ent
            # the system reduction slices run as extractor-matrix products
            phases['reduce'] = base + 41 * ent
            phases['solve'] = base + 12 * ent + 32 * N + (kry + 1) * 8 * ndof_red

    # fields kept from the earlier directions while the later ones are solved (bytes per voxel): temperature and
    # flux, concentration, displacement and stresses, velocity; the direct permeability solve takes the three loads
    # at once
    kept = {'isotropic_conductivity': 32, 'anisotropic_conductivity': 32, 'conductivity_fe': 32, 'tortuosity': 8,
            'elasticity': 72, 'elasticity_fe': 72, 'permeability': 24}[material_property]
    carry = (directions - 1) * kept * N if output_fields and not (direct and material_property == 'permeability') else 0

    # interpreter and allocator pool floor
    total_bytes = math.ceil(max(phases.values()) + carry) + 16 * 1024 ** 2 + allowance

    est_str = convert_bytes_size(total_bytes)
    if direct:
        est_str += (" (assembly only: the direct-solver factorization is not included"
                    " and can need many times more)")
    print("Approximate memory requirement for simulation: {0}".format(est_str))
    return total_bytes


def set_random_seed(seed):
    """ Set the seed of numpy's global random generator, used by the pumapy generators, to make results
        reproducible (generate_pitting draws from Python's random module instead: seed it with random.seed).
        To generate the same material twice in one process, set the seed again before the second call (see the
        example).

        :param seed: random seed
        :type seed: int
        :return: None
        :rtype: None

        :Example:

        >>> import pumapy as puma
        >>> puma.set_random_seed(1)
        >>> ws = puma.generate_random_spheres((100, 100, 100), 20, 0.5, allow_intersect=True, segmented=False)
        Approximately ... spheres to be generated...
        >>> # puma.render_volume(ws)  # to visualize it
        >>> puma.set_random_seed(1)  # need to call it again to get the same domain!
        >>> ws = puma.generate_random_spheres((100, 100, 100), 20, 0.5, allow_intersect=True, segmented=False)
        Approximately ... spheres to be generated...
        >>> # puma.render_volume(ws)
    """
    np.random.seed(seed)
