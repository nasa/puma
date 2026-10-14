"""
User-facing radiation extinction wrappers: compute_radiation runs the
spherical-sampling solver, and compute_radiation_axial runs the
axial-sampling solver for one direction.
"""
import numbers

from pumapy.physics_models.particle.radiation_solver import (
    SphericalRadiationSolver, AxialRadiationSolver,
)


def _validate_bin_density(bin_density):
    if (not isinstance(bin_density, numbers.Integral)
            or isinstance(bin_density, bool)
            or bin_density < 2):
        raise ValueError(
            "bin_density must be an integer >= 2, got {!r}.".format(bin_density)
        )


def compute_radiation(workspace, void_cutoff, sources_number, particles_number,
                      boundary_behavior=1, bin_density=10000,
                      export_pathname=None, random_seed=None):
    """ Compute the radiative extinction coefficient via spherical ray casting

        Each source emits ``particles_number`` rays along a deterministic
        quasi-uniform Fibonacci spherical lattice; ray distances are projected
        onto x/y/z and ``beta`` is fit per axis. Best for media expected to be
        isotropic (the three returned values should agree within sampling
        noise) or whenever a thorough statistical coverage per source is desired.

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param void_cutoff: inclusive (low, high) range that defines the void phase
        :type void_cutoff: (int, int)
        :param sources_number: number of light sources sampled without replacement
            from the void phase
        :type sources_number: int
        :param particles_number: number of particles emitted per source
        :type particles_number: int
        :param boundary_behavior: how to treat particles exiting the domain:
            0=kill, 1=periodic (default)
        :type boundary_behavior: int
        :param bin_density: number of bins used to histogram the ray distances
        :type bin_density: int
        :param export_pathname: path to save a 3-panel plot of the empirical and
            fitted attenuation curves; None skips plotting
        :type export_pathname: string or None
        :param random_seed: optional seed for source-voxel selection (the rays
            themselves are deterministic). None (default) draws from a
            non-seeded numpy default Generator.
        :type random_seed: int or None
        :return: per-axis extinction coefficient in inverse physical units, its
            standard deviation, and the (N * particles_number, 3) array of
            per-axis ray distances in voxel units. N equals sources_number
            unless the void phase has fewer voxels, in which case it falls
            back to all of them.
        :rtype: (list, list, numpy.ndarray)

        Distance convention: each recorded value is the per-axis accumulated
        projection of a walk starting at the source-voxel center; walks stop
        when their total travel reaches twice the domain diagonal (the final
        step can overshoot slightly). The fit support is derived from the
        data. Boundary-killed (boundary_behavior=0) and cap-terminated walks
        enter the fit as if they were collisions: the estimator is not
        censor-aware, so betas on very optically thin media remain biased.
        The axial solver uses a different ray ensemble and distance origin
        (whole voxels from the source voxel, 0.5 voxel longer on an
        axis-aligned ray), so the two betas are not directly interchangeable.

        :Example:

        >>> import pumapy as puma
        >>> ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 0.65e-6)
        Importing ...
        >>> beta, beta_std, rays_distances = puma.experimental.compute_radiation(ws_fiberform, (0, 89), 100, 500)
         Number of particles in Ray Tracing simulation...
    """
    _validate_bin_density(bin_density)
    solver = SphericalRadiationSolver(
        workspace, void_cutoff, sources_number, particles_number,
        boundary_behavior, bin_density, export_pathname,
        random_seed=random_seed,
    )
    solver.error_check()
    solver.log_input()
    rays_distances = solver.compute()
    solver.log_output()
    return solver.beta, solver.beta_std, rays_distances


def compute_radiation_axial(workspace, void_cutoff, direction, sources_number,
                            bin_density=10000, export_pathname=None,
                            random_seed=None):
    """ Compute the radiative extinction coefficient along a single axis

        One ray per source is cast strictly along the +direction axis until
        it hits a solid voxel; periodic boundary continuation is applied
        within the cast slice. The resulting 1-D distance distribution is fit
        with ``exp(-beta * x)`` to give the global-frame extinction coefficient
        along ``direction``. Call three times (with ``direction='x'``, ``'y'``,
        ``'z'``) to assemble an orthotropic (beta_x, beta_y, beta_z) triple,
        matching the per-direction pattern used by other PuMA solvers.

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param void_cutoff: inclusive (low, high) range that defines the void phase
        :type void_cutoff: (int, int)
        :param direction: cast axis, one of 'x', 'y', 'z'
        :type direction: string
        :param sources_number: number of light sources sampled without replacement
            from the void phase
        :type sources_number: int
        :param bin_density: number of bins used to histogram the ray distances
        :type bin_density: int
        :param export_pathname: path to save a single-panel plot of the empirical
            and fitted attenuation curves; None skips plotting
        :type export_pathname: string or None
        :param random_seed: optional seed for source-voxel selection. None
            (default) draws from a non-seeded numpy default Generator.
        :type random_seed: int or None
        :return: scalar extinction coefficient in inverse physical units, its
            standard deviation, and the 1-D length-N array of ray distances in
            voxel units (with np.inf for sources whose slice never hits a solid
            voxel). N equals sources_number unless the void phase has fewer
            voxels, in which case it falls back to all of them. Rays that never
            hit solid are excluded from the fit with a warning, so beta is
            conditional on a hit. A direction along which no sampled ray hits
            solid returns beta = 0 with zero standard deviation and a warning
            (and saves no plot). Distances
            count whole voxels from the source voxel; the spherical solver
            measures per-axis projections from voxel centers instead, so the
            two betas are different conventions and not directly
            interchangeable.
        :rtype: (float, float, numpy.ndarray)

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape((10, 10, 10))
        >>> ws[5, :, :] = 1  # a solid plane that every ray along x hits
        >>> beta_x, beta_x_std, _ = puma.experimental.compute_radiation_axial(ws, (0, 0), 'x', 20, random_seed=0)
    """
    _validate_bin_density(bin_density)
    solver = AxialRadiationSolver(
        workspace, void_cutoff, direction, sources_number,
        bin_density, export_pathname,
        random_seed=random_seed,
    )
    solver.error_check()
    solver.log_input()
    ray_distances = solver.compute()
    solver.log_output()
    return solver.beta, solver.beta_std, ray_distances
