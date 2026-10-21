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
    """ Estimate one effective radiative extinction coefficient by casting rays in all directions

        Each source is a randomly selected void voxel. It emits particles_number rays from its center in fixed,
        evenly spread directions. A ray stops at the first solid voxel, or is censored at the observation limit:
        the domain boundary for boundary_behavior=0, or twice the domain diagonal for boundary_behavior=1.

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param void_cutoff: inclusive range (low, high) of the void phase; it must select some, but not all, voxels
        :type void_cutoff: (int, int)
        :param sources_number: number of sources (at least 1), drawn without replacement from the void voxels;
            capped at the number of void voxels
        :type sources_number: int
        :param particles_number: number of rays per source (at least 1)
        :type particles_number: int
        :param boundary_behavior: rays leaving the domain are stopped there and censored (0) or continue through
            the opposite face (1, periodic, default)
        :type boundary_behavior: int
        :param export_pathname: path to save a plot of the fraction of rays travelling at least s against
            exp(-beta s); None skips plotting
        :type export_pathname: string or None
        :param random_seed: seed of the source selection (the ray directions are fixed); None (default) draws a
            new selection on each call, independent of numpy.random.seed
        :type random_seed: int or None
        :return: ``(beta, beta_std, ray_lengths, hit_mask)``:

            * beta: extinction coefficient, in the inverse length unit of workspace.voxel_length; zero if no
              ray hits a solid voxel.
            * beta_std: source-sampling standard error, in the same units as beta; NaN with no hits or one source.
            * ray_lengths: one-dimensional array of observed travel lengths, grouped by source, in the length
              unit of workspace.voxel_length.
            * hit_mask: boolean array with the same shape as ray_lengths; True for a hit, False for a censored ray.
        :rtype: (float, float, numpy.ndarray, numpy.ndarray)

        beta is the number of hits divided by the total observed travel, including censored rays. For exponential
        free paths this estimates the extinction coefficient; otherwise the effective rate can depend on the
        observation window. It is one value for all directions, not a radiative conductivity. Use
        compute_radiation_axial for individual axes.

        The standard error accounts only for source sampling, not angular discretization or voxelization.
        Features must span many voxels: voxelization biases the result, particularly for oblique rays.

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape((20, 20, 20))
        >>> ws[10:, :, :] = 1
        >>> beta, beta_std, ray_lengths, hit_mask = puma.experimental.compute_radiation(
        ...     ws, (0, 0), 20, 100, random_seed=0)
        Number of particles in Ray Tracing simulation...
        >>> ray_lengths.shape, hit_mask.shape
        ((2000,), (2000,))

        For a FiberForm crop, set the voxel length in meters to obtain beta and beta_std in inverse meters.
        The crop and ray counts below illustrate the workflow; material estimates need a representative volume
        and checks of source sampling, angular sampling and voxel resolution.

        >>> ws = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
        Importing ...
        >>> ws.matrix = ws.matrix[75:125, 75:125, 75:125].copy()
        >>> beta, beta_std, ray_lengths, hit_mask = puma.experimental.compute_radiation(
        ...     ws, (0, 89), 100, 200, random_seed=1)
        Number of particles in Ray Tracing simulation...
        >>> print("Extinction: {:.2e} /m; source-sampling standard error: {:.1e} /m".format(beta, beta_std))
        Extinction: 2.15e+04 /m; source-sampling standard error: 4.8e+02 /m
        >>> print("Censored rays: {:.2%}".format(1 - hit_mask.mean()))
        Censored rays: 1.49%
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
    """ Estimate an effective radiative extinction coefficient by casting rays along one axis

        Each source is a randomly selected void voxel. It casts one ray from its center along the positive axis
        to the first solid voxel. The domain is periodic along the ray. A ray that meets no solid within one
        domain length is censored there.

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param void_cutoff: inclusive range (low, high) of the void phase; it must select some, but not all, voxels
        :type void_cutoff: (int, int)
        :param direction: axis of the rays, 'x', 'y' or 'z'
        :type direction: string
        :param sources_number: number of sources (at least 1), one ray each, drawn without replacement from the
            void voxels; capped at the number of void voxels
        :type sources_number: int
        :param export_pathname: path to save a plot of the fraction of rays travelling at least s against
            exp(-beta s); None skips plotting
        :type export_pathname: string or None
        :param random_seed: seed of the source selection; None (default) draws a new selection on each call,
            independent of numpy.random.seed
        :type random_seed: int or None
        :return: ``(beta, beta_std, ray_lengths, hit_mask)``:

            * beta: extinction coefficient along the axis, in the inverse length unit of workspace.voxel_length;
              zero if no ray hits a solid voxel.
            * beta_std: source-sampling standard error, in the same units as beta; NaN with no hits or one source.
            * ray_lengths: one-dimensional array with one observed travel length per source, in the length unit
              of workspace.voxel_length. Censored rays have the domain length along the chosen axis.
            * hit_mask: boolean array with the same shape as ray_lengths; True for a hit, False for a censored ray.
        :rtype: (float, float, numpy.ndarray, numpy.ndarray)

        As in compute_radiation, beta is the number of hits divided by the total
        observed travel, including censored rays. For non-exponential free paths, the effective rate can depend
        on the observation window. The standard error accounts only for source sampling, not voxelization.
        Features must span many voxels: voxelization biases the result.

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape((10, 10, 10))
        >>> ws[5, :, :] = 1  # a solid plane that every ray along x hits
        >>> beta, beta_std, ray_lengths, hit_mask = puma.experimental.compute_radiation_axial(
        ...     ws, (0, 0), 'x', 20, random_seed=0)
        >>> ray_lengths.shape, bool(hit_mask.all())
        ((20,), True)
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
