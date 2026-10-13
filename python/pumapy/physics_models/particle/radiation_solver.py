"""Spherical and axial radiation extinction solvers."""
import numpy as np
from matplotlib import pyplot as plt

from pumapy.utilities.workspace import Workspace
from pumapy.utilities.logger import print_warning
from pumapy.physics_models.particle.raycasting import RayCasting
from pumapy.physics_models.particle.axial_raycasting import AxialRayCasting
from pumapy.physics_models.particle.extinction_fit import (
    _fit_single_direction_impl, _compute_curves_and_fit,
)


def _binarize_void(matrix, void_cutoff):
    """Return a binarized copy with cutoff voxels as void (0), others solid (1)."""
    void_mask = (matrix >= void_cutoff[0]) & (matrix <= void_cutoff[1])
    return np.where(void_mask, 0, 1).astype(matrix.dtype)


class SphericalRadiationSolver:
    """Spherical-sampling radiation extinction.

    Each source emits ``particles_number`` rays along a deterministic
    quasi-uniform Fibonacci/golden-ratio spherical lattice. Ray distances
    are projected onto x/y/z and beta is fit per axis via the shared
    Beer-Lambert primitive. The only randomness in this mode is the
    selection of source voxels from the void phase, which is driven by a
    per-solver ``np.random.Generator`` so a fixed ``random_seed`` makes
    runs reproducible.
    """

    def __init__(self, workspace, void_cutoff, sources_number, particles_number,
                 boundary_behavior, bin_density, export_pathname,
                 random_seed=None):
        self.workspace = workspace
        self.matrix = np.copy(workspace.matrix)
        self.void_cutoff = void_cutoff
        self.sources_number = sources_number
        self.particles_number = particles_number
        self.boundary_behavior = boundary_behavior
        self.bin_density = bin_density
        self.export_pathname = export_pathname
        self.rng = np.random.default_rng(random_seed)
        self.X = None
        self.Y = None
        self.Z = None
        self.beta = [None, None, None]
        self.beta_std = [None, None, None]

    def error_check(self):
        if not isinstance(self.workspace, Workspace):
            raise Exception("workspace must be a puma.Workspace.")
        if self.boundary_behavior not in (0, 1):
            raise Exception("boundary_behavior must be 0 (kill) or 1 (periodic), got {!r}.".format(
                self.boundary_behavior))
        self.X = self.workspace.matrix.shape[0]
        self.Y = self.workspace.matrix.shape[1]
        self.Z = self.workspace.matrix.shape[2]

        self.matrix = _binarize_void(self.matrix, self.void_cutoff)

        if np.count_nonzero(self.matrix == 0) == 0:
            raise Exception("All voxels are solid, cannot run radiation ray tracing.")
        if np.count_nonzero(self.matrix == 1) == 0:
            raise Exception("All voxels are void, cannot run radiation ray tracing.")

    def generate_sources(self):
        void_voxels_number = np.count_nonzero(self.matrix == 0)
        source_locations = np.array(np.where(self.matrix == 0)).transpose()
        if void_voxels_number <= self.sources_number:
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

        rays_distances = simulation.rays_distances
        per_axis_curves = []
        for dim in range(3):
            finite = rays_distances[:, dim][np.isfinite(rays_distances[:, dim])]
            # support derived from the data, matching the axial fitter (walks
            # accumulate up to twice the domain diagonal)
            support = float(finite.max()) * 1.01
            if support <= 0.0:
                support = 1.0
            bins, midpoints, exp_curve_rays, beta_voxels, beta_std_voxels = (
                _compute_curves_and_fit(finite, support, self.bin_density)
            )
            self.beta[dim] = beta_voxels / self.workspace.voxel_length
            self.beta_std[dim] = beta_std_voxels / self.workspace.voxel_length
            per_axis_curves.append((bins, midpoints, exp_curve_rays, beta_voxels))

        if self.export_pathname is not None:
            self._render_three_panel_plot(per_axis_curves)

        return rays_distances

    def _render_three_panel_plot(self, per_axis_curves):
        dirs = ['x', 'y', 'z']
        fig, ax = plt.subplots(1, 3, figsize=(13, 4))
        fig.tight_layout(pad=4, w_pad=3, h_pad=0)
        for dim in range(3):
            bins, midpoints, exp_curve_rays, beta_voxels = per_axis_curves[dim]
            exp_curve_fit = np.exp(-beta_voxels * bins)
            ax[dim].plot(midpoints, exp_curve_rays, 'k-', label="Ray lengths " + dirs[dim])
            ax[dim].plot(bins, exp_curve_fit, 'r-', label="Exp. fit " + dirs[dim])
            ax[dim].set_xlim(0, 0.7 * bins[-1])
            ax[dim].set_ylim(0, 1)
            ax[dim].set_aspect(1.0 / ax[dim].get_data_ratio())
            ax[dim].set_xlabel("Ray length (voxels)")
            ax[dim].set_ylabel("I(s)/I_0")
            ax[dim].grid()
            ax[dim].legend(loc="upper right")
            ax[dim].set_title("beta: {:.1f} +/- {:.1f}"
                              .format(self.beta[dim], self.beta_std[dim]))
        fig.suptitle("Radiation simulation with {} sources and {} rays"
                     .format(self.sources_number, self.particles_number))
        fig.savefig(self.export_pathname)
        plt.close(fig)

    def log_output(self):
        self.workspace.log.log_section("Finished Radiation Simulation")
        self.workspace.log.log_line(
            "Extinction coefficient beta: ["
            + str(self.beta[0]) + " +/- " + str(self.beta_std[0]) + ", "
            + str(self.beta[1]) + " +/- " + str(self.beta_std[1]) + ", "
            + str(self.beta[2]) + " +/- " + str(self.beta_std[2]) + "]"
        )
        self.workspace.log.write_log()


class AxialRadiationSolver:
    """Axial-sampling radiation extinction along a single direction.

    One ray per source is cast along the +direction axis until it hits a
    solid voxel under periodic boundary conditions. Distances feed
    ``_fit_single_direction_impl``, which returns ``(beta, beta_std)`` in
    inverse physical units. Source-voxel selection is driven by a
    per-solver ``np.random.Generator`` so a fixed ``random_seed`` makes
    runs reproducible.
    """

    def __init__(self, workspace, void_cutoff, direction, sources_number,
                 bin_density, export_pathname, random_seed=None):
        self.workspace = workspace
        self.matrix = np.copy(workspace.matrix)
        self.void_cutoff = void_cutoff
        self.direction = direction
        self.sources_number = sources_number
        self.bin_density = bin_density
        self.export_pathname = export_pathname
        self.rng = np.random.default_rng(random_seed)
        self.source_locations = None
        self.beta = None
        self.beta_std = None

    def error_check(self):
        if not isinstance(self.workspace, Workspace):
            raise Exception("workspace must be a puma.Workspace.")
        if self.direction not in ('x', 'y', 'z'):
            raise Exception("direction must be 'x', 'y', or 'z', got "
                            + repr(self.direction))

        self.matrix = _binarize_void(self.matrix, self.void_cutoff)

        if np.count_nonzero(self.matrix == 0) == 0:
            raise Exception("All voxels are solid, cannot run radiation ray tracing.")
        if np.count_nonzero(self.matrix == 1) == 0:
            raise Exception("All voxels are void, cannot run radiation ray tracing.")

    def _select_sources(self):
        void_voxels_number = np.count_nonzero(self.matrix == 0)
        source_locations = np.array(np.where(self.matrix == 0)).transpose()
        if void_voxels_number <= self.sources_number:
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
        ray_distances = tracer.ray_distances

        self.beta, self.beta_std = _fit_single_direction_impl(
            ray_distances, self.workspace.voxel_length,
            bin_density=self.bin_density,
            export_pathname=self.export_pathname,
            title="direction " + self.direction,
        )
        return ray_distances

    def log_output(self):
        self.workspace.log.log_section(
            "Finished Axial Radiation Simulation ({})".format(self.direction))
        self.workspace.log.log_line(
            "Extinction coefficient beta ({}): {} +/- {}"
            .format(self.direction, self.beta, self.beta_std))
        self.workspace.log.write_log()
