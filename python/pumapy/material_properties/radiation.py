"""
User-facing radiation extinction wrappers: compute_radiation runs the
spherical-sampling solver, and compute_radiation_axial runs the
axial-sampling solver for one direction.
"""
from pumapy.physics_models.particle.radiation_solver import (
    SphericalRadiationSolver, AxialRadiationSolver,
)


def compute_radiation(workspace, void_cutoff, sources_number, particles_number,
                      boundary_behavior=1, export_pathname=None, random_seed=None):
    """ Compute an effective radiative extinction coefficient by spherical ray casting

        Each source, a void voxel drawn at random, emits ``particles_number``
        rays from its centre along evenly spread directions. A ray stops on the
        face of the first solid voxel (a hit), or is censored at the travel
        limit of twice the domain diagonal or, with boundary_behavior=0, where
        it leaves the domain. beta is the number of hits divided by the total
        observed travel: the extinction coefficient for exponential free paths,
        otherwise an effective rate that can depend on the travel limit. It is
        one value for all directions, neither an extinction tensor (see
        compute_radiation_axial) nor a radiative conductivity. Features should
        span many voxels; voxelization can bias the result, particularly for
        oblique rays.

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param void_cutoff: inclusive (low, high) range that defines the void phase
        :type void_cutoff: (int, int)
        :param sources_number: number of sources, drawn without replacement from
            the void voxels (all of them if there are fewer)
        :type sources_number: int
        :param particles_number: number of rays emitted per source
        :type particles_number: int
        :param boundary_behavior: rays leaving the domain are stopped there and
            censored (0) or continue through the opposite face (1, periodic, default)
        :type boundary_behavior: int
        :param export_pathname: path to save a plot of the ray survival curve
            against exp(-beta s); None skips plotting
        :type export_pathname: string or None
        :param random_seed: optional seed for source-voxel selection (the rays
            themselves are deterministic). None (default) draws from a
            non-seeded numpy default Generator.
        :type random_seed: int or None
        :return: beta in inverse physical units (0 without hits); its standard
            error from the source sampling only (0 when every void voxel is a
            source, NaN without hits or with fewer than two sources); the
            observed length of every ray in physical units, ordered by source;
            the hit mask of the rays
        :rtype: (float, float, numpy.ndarray, numpy.ndarray)

        :Example:

        >>> import pumapy as puma
        >>> ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 0.65e-6)
        Importing ...
        >>> beta, beta_std, ray_lengths, hit_mask = puma.experimental.compute_radiation(ws_fiberform, (0, 89), 100, 500)
         Number of particles in Ray Tracing simulation...
    """
    solver = SphericalRadiationSolver(
        workspace, void_cutoff, sources_number, particles_number,
        boundary_behavior, export_pathname, random_seed=random_seed,
    )
    solver.error_check()
    solver.log_input()
    solver.compute()
    solver.log_output()
    return solver.beta, solver.beta_std, solver.ray_lengths, solver.hit_mask


def compute_radiation_axial(workspace, void_cutoff, direction, sources_number,
                            export_pathname=None, random_seed=None):
    """ Compute an effective radiative extinction coefficient along one axis by ray casting

        One ray per source, a void voxel drawn at random, travels from its
        centre along the positive axis to the face of the first solid voxel.
        With the periodic continuation, a ray that meets no solid within one
        domain length never does: it is censored at that length. beta is
        computed as for compute_radiation. Censored rays mean a sample short
        along this axis, or straight open channels: beta then depends on the
        domain length. Features should span many voxels. Call it with 'x', 'y'
        and 'z' for the three axes.

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param void_cutoff: inclusive (low, high) range that defines the void phase
        :type void_cutoff: (int, int)
        :param direction: cast axis, one of 'x', 'y', 'z'
        :type direction: string
        :param sources_number: number of sources, one ray each, drawn without
            replacement from the void voxels (all of them if there are fewer)
        :type sources_number: int
        :param export_pathname: path to save a plot of the ray survival curve
            against exp(-beta s); None skips plotting
        :type export_pathname: string or None
        :param random_seed: optional seed for source-voxel selection. None
            (default) draws from a non-seeded numpy default Generator.
        :type random_seed: int or None
        :return: beta in inverse physical units (0 without hits); its standard
            error, as for compute_radiation; the observed length of every ray in
            physical units (the domain length when censored); the hit mask of
            the rays
        :rtype: (float, float, numpy.ndarray, numpy.ndarray)

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape((10, 10, 10))
        >>> ws[5, :, :] = 1  # a solid plane that every ray along x hits
        >>> beta_x, beta_x_std, ray_lengths, hit_mask = puma.experimental.compute_radiation_axial(ws, (0, 0), 'x', 20, random_seed=0)
    """
    solver = AxialRadiationSolver(
        workspace, void_cutoff, direction, sources_number,
        export_pathname, random_seed=random_seed,
    )
    solver.error_check()
    solver.log_input()
    solver.compute()
    solver.log_output()
    return solver.beta, solver.beta_std, solver.ray_lengths, solver.hit_mask
