"""Spherical and axial radiation extinction solvers."""
import numbers
import numpy as np

from pumapy.utilities.generic_checks import check_ws_cutoff
from pumapy.utilities.logger import print_warning
from pumapy.physics_models.particle.raycasting import RayCasting
from pumapy.physics_models.particle.axial_raycasting import AxialRayCasting
from pumapy.physics_models.particle.extinction_fit import censored_exponential_rate, plot_survival

# censored fraction above which a warning is printed
_CENSORED_WARNING_FRACTION = 0.01


def _binarize_void(matrix, void_cutoff):
    """Return a binarized copy with cutoff voxels as void (0), others solid (1)."""
    void_mask = (matrix >= void_cutoff[0]) & (matrix <= void_cutoff[1])
    return np.where(void_mask, 0, 1).astype(matrix.dtype)


def _check_count(name, value):
    if not isinstance(value, numbers.Integral) or isinstance(value, bool) or value < 1:
        raise Exception("{} must be an integer >= 1, got {!r}.".format(name, value))
    return int(value)  # a NumPy integer would set the dtype of the derived array sizes


def _warn_censoring(hit_mask, limit):
    censored = 1. - np.count_nonzero(hit_mask) / hit_mask.size
    if censored == 1.:
        print_warning("No ray hit the solid within {}: returning beta = 0 (no extinction observed).".format(limit))
    elif censored > _CENSORED_WARNING_FRACTION:
        print_warning("{:.2%} of the rays did not hit the solid within {}: beta depends on this limit unless the "
                      "free paths are exponential.".format(censored, limit))


class SphericalRadiationSolver:
    """Spherical-sampling radiation extinction.

    Each source emits ``particles_number`` rays along a deterministic
    quasi-uniform Fibonacci/golden-ratio spherical lattice; their full
    lengths give one censored exponential rate for all directions. The only
    randomness in this mode is the selection of source voxels from the void
    phase, which is driven by a per-solver ``np.random.Generator`` so a
    fixed ``random_seed`` makes runs reproducible.
    """

    def __init__(self, workspace, void_cutoff, sources_number, particles_number,
                 boundary_behavior, export_pathname, random_seed=None):
        self.workspace = workspace
        self.matrix = None
        self.void_cutoff = void_cutoff
        self.sources_number = sources_number
        self.particles_number = particles_number
        self.boundary_behavior = boundary_behavior
        self.export_pathname = export_pathname
        self.rng = np.random.default_rng(random_seed)
        self.X = None
        self.Y = None
        self.Z = None
        self.beta = None
        self.beta_std = None
        self.ray_lengths = None
        self.hit_mask = None

    def error_check(self):
        check_ws_cutoff(self.workspace, self.void_cutoff)
        if self.boundary_behavior not in (0, 1):
            raise Exception("boundary_behavior must be 0 (kill) or 1 (periodic), got {!r}.".format(
                self.boundary_behavior))
        self.sources_number = _check_count("sources_number", self.sources_number)
        self.particles_number = _check_count("particles_number", self.particles_number)
        self.X = self.workspace.matrix.shape[0]
        self.Y = self.workspace.matrix.shape[1]
        self.Z = self.workspace.matrix.shape[2]

        self.matrix = _binarize_void(self.workspace.matrix, self.void_cutoff)

        if np.count_nonzero(self.matrix == 0) == 0:
            raise Exception("All voxels are solid, cannot run radiation ray tracing.")
        if np.count_nonzero(self.matrix == 1) == 0:
            raise Exception("All voxels are void, cannot run radiation ray tracing.")

    def generate_sources(self):
        void_voxels_number = np.count_nonzero(self.matrix == 0)
        source_locations = np.array(np.where(self.matrix == 0)).transpose()
        if void_voxels_number <= self.sources_number:
            if void_voxels_number < self.sources_number:
                print_warning("Too many sources, limiting it to the number of void voxels: {}"
                              .format(void_voxels_number))
            return source_locations
        choices = self.rng.choice(source_locations.shape[0],
                                  size=self.sources_number, replace=False)
        return source_locations[choices]

    def log_input(self):
        self.workspace.log.log_section("Computing Radiation")
        self.workspace.log.log_line("Domain Size: " + str(self.workspace.get_shape()))
        self.workspace.log.log_line("Sources: " + str(self.sources_number))
        self.workspace.log.log_line("Number of emitted particles: " + str(self.particles_number))
        self.workspace.log.write_log()

    def compute(self):
        sources = self.generate_sources()
        simulation = RayCasting(self.matrix, self.particles_number, sources, 0,
                                self.boundary_behavior)
        simulation.error_check()
        simulation.generate_spherical_walkers()
        simulation.expand_sources()

        voxel_length = self.workspace.voxel_length
        per_source = (sources.shape[0], self.particles_number)
        beta, beta_std = censored_exponential_rate(simulation.hit_mask.reshape(per_source).sum(axis=1),
                                                   simulation.ray_lengths.reshape(per_source).sum(axis=1),
                                                   np.count_nonzero(self.matrix == 0))
        self.beta = beta / voxel_length
        self.beta_std = beta_std / voxel_length
        self.ray_lengths = simulation.ray_lengths * voxel_length
        self.hit_mask = simulation.hit_mask

        _warn_censoring(self.hit_mask, "the travel limit (twice the domain diagonal)" if self.boundary_behavior == 1
                        else "the travel limit or before leaving the domain")
        if self.export_pathname is not None:
            plot_survival(self.ray_lengths, self.hit_mask, self.beta, self.beta_std, self.export_pathname,
                          "{} sources x {} rays".format(sources.shape[0], self.particles_number))

    def log_output(self):
        self.workspace.log.log_section("Finished Radiation Simulation")
        self.workspace.log.log_line("Extinction coefficient beta: {} +/- {}".format(self.beta, self.beta_std))
        self.workspace.log.write_log()


class AxialRadiationSolver:
    """Axial-sampling radiation extinction along a single direction.

    One ray per source is cast along the +direction axis until it hits a
    solid voxel under periodic boundary conditions, or is censored after one
    domain length. Source-voxel selection is driven by a per-solver
    ``np.random.Generator`` so a fixed ``random_seed`` makes runs
    reproducible.
    """

    def __init__(self, workspace, void_cutoff, direction, sources_number,
                 export_pathname, random_seed=None):
        self.workspace = workspace
        self.matrix = None
        self.void_cutoff = void_cutoff
        self.direction = str(direction).lower()
        self.sources_number = sources_number
        self.export_pathname = export_pathname
        self.rng = np.random.default_rng(random_seed)
        self.source_locations = None
        self.beta = None
        self.beta_std = None
        self.ray_lengths = None
        self.hit_mask = None

    def error_check(self):
        check_ws_cutoff(self.workspace, self.void_cutoff)
        if self.direction not in ('x', 'y', 'z'):
            raise Exception("direction must be 'x', 'y', or 'z', got "
                            + repr(self.direction))
        self.sources_number = _check_count("sources_number", self.sources_number)

        self.matrix = _binarize_void(self.workspace.matrix, self.void_cutoff)

        if np.count_nonzero(self.matrix == 0) == 0:
            raise Exception("All voxels are solid, cannot run radiation ray tracing.")
        if np.count_nonzero(self.matrix == 1) == 0:
            raise Exception("All voxels are void, cannot run radiation ray tracing.")

    def _select_sources(self):
        void_voxels_number = np.count_nonzero(self.matrix == 0)
        source_locations = np.array(np.where(self.matrix == 0)).transpose()
        if void_voxels_number <= self.sources_number:
            if void_voxels_number < self.sources_number:
                print_warning("Too many sources, limiting it to the number of void voxels: {}"
                              .format(void_voxels_number))
            self.source_locations = source_locations.astype(np.int64)
            return
        choices = self.rng.choice(source_locations.shape[0],
                                  size=self.sources_number, replace=False)
        self.source_locations = source_locations[choices].astype(np.int64)

    def log_input(self):
        self.workspace.log.log_section(
            "Computing Axial Radiation ({})".format(self.direction))
        self.workspace.log.log_line("Domain Size: " + str(self.workspace.get_shape()))
        self.workspace.log.log_line("Direction: " + self.direction)
        self.workspace.log.log_line("Sources: " + str(self.sources_number))
        self.workspace.log.write_log()

    def compute(self):
        self._select_sources()

        tracer = AxialRayCasting(self.matrix, self.source_locations, self.direction)
        tracer.error_check()
        tracer.expand_sources()

        voxel_length = self.workspace.voxel_length
        beta, beta_std = censored_exponential_rate(tracer.hit_mask, tracer.ray_lengths,
                                                   np.count_nonzero(self.matrix == 0))
        self.beta = beta / voxel_length
        self.beta_std = beta_std / voxel_length
        self.ray_lengths = tracer.ray_lengths * voxel_length
        self.hit_mask = tracer.hit_mask

        _warn_censoring(self.hit_mask, "one domain length along {} (the sample is short along this axis, or has "
                                       "straight open channels)".format(self.direction))
        if self.export_pathname is not None:
            plot_survival(self.ray_lengths, self.hit_mask, self.beta, self.beta_std, self.export_pathname,
                          "direction {}, {} rays".format(self.direction, self.source_locations.shape[0]))

    def log_output(self):
        self.workspace.log.log_section(
            "Finished Axial Radiation Simulation ({})".format(self.direction))
        self.workspace.log.log_line(
            "Extinction coefficient beta ({}): {} +/- {}"
            .format(self.direction, self.beta, self.beta_std))
        self.workspace.log.write_log()
