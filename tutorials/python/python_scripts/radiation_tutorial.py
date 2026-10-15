import numpy as np
import pumapy as puma
import os

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

# ## Tutorial
#
# In this tutorial we demonstrate how to compute the radiative extinction coefficient of a porous material by ray
# casting. Rays travel in straight lines through the void phase until they hit the solid, which is treated as opaque
# (geometric optics, valid when the pores and fibers are much larger than the wavelength of the radiation). When the
# distances that the rays travel before hitting the solid are exponentially distributed, the fraction of rays that
# travel at least a distance s is exp(-beta s), and beta is the extinction coefficient, in 1/m. The ray casting
# functions are experimental (puma.experimental): their interface may still change.
#
# The extinction coefficient describes how far radiation travels through the pores before it meets the solid. It is
# not a radiative conductivity, which also depends on the temperature and on how the solid absorbs, emits and scatters
# the radiation.
#
# Note: the sample size used in this example is very small, well below the size needed for a representative volume of
# the sample.

# We import the example FiberForm tomography, whose void phase is the grayscale range [0,89], and create the folder
# where the plots are saved:

ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)

export_path = "out"  # CHANGE THIS PATH
if not os.path.exists(export_path):
    os.makedirs(export_path)

# ### Rays in all directions
#
# puma.experimental.compute_radiation draws sources, void voxels picked at random, and emits from the center of each
# the same set of rays, spread evenly over all directions. A ray that has not hit the solid after twice the domain
# diagonal (or, with boundary_behavior=0, when it leaves the domain) is censored: its length counts as travel without a
# hit. The function returns beta, the number of hits divided by the total length travelled by the rays, its standard
# error, the length of every ray in meters, and a mask that is True for the rays that hit the solid.

# Inputs:
#.  1. workspace - the computational domain, containing the material microstructure
#.  2. void_cutoff - the grayscale range of the void phase, in which the rays travel
#.  3. sources_number - the number of sources
#.  4. particles_number - the number of rays emitted by each source
#.  5. boundary_behavior (optional) - rays leaving the domain continue through the opposite face (1, periodic, default)
#.     or stop there (0)
#.  6. export_pathname (optional) - path of a plot of the fraction of rays still travelling against exp(-beta s),
#.     nothing is saved if None (default)
#.  7. random_seed (optional) - the seed of the source selection, to make the result reproducible
beta, beta_std, ray_lengths, hit_mask = puma.experimental.compute_radiation(
    ws_fiberform, (0, 89), 200, 500, export_pathname=os.path.join(export_path, "radiation_spherical.png"), random_seed=1)

print("Extinction coefficient (1/m): {:.4g} +/- {:.2g}".format(beta, beta_std))
print("Fraction of censored rays: {:.2g}".format(1 - hit_mask.mean()))

# The standard error measures only the uncertainty from sampling the source locations: more sources improve this
# precision, and more rays per source improve the angular sampling. It does not include the angular-discretization or
# voxelization errors: the features should span many voxels, and voxelization can bias the result, particularly for
# oblique rays.
#
# compute_radiation returns one value for all directions. When the direction matters, as in this anisotropic material,
# the rays can be cast along each axis instead.

# ### Rays along the axes
#
# puma.experimental.compute_radiation_axial casts one ray from each source along the positive direction of one axis.
# The domain is periodic along the ray, so a ray that meets no solid within one domain length never does: it is
# censored at the domain length, and a warning reports the fraction of censored rays when it exceeds 1%. It returns
# the same four values as compute_radiation.

# Inputs:
#.  1. workspace - the computational domain, containing the material microstructure
#.  2. void_cutoff - the grayscale range of the void phase, in which the rays travel
#.  3. direction - the direction of the rays, 'x', 'y' or 'z'
#.  4. sources_number - the number of sources, each casting one ray
#.  5. export_pathname (optional) - path of a plot as for compute_radiation, nothing is saved if None (default)
#.  6. random_seed (optional) - the seed of the source selection, to make the result reproducible
beta_x, beta_x_std, ray_lengths_x, hit_mask_x = puma.experimental.compute_radiation_axial(
    ws_fiberform, (0, 89), 'x', 10000, random_seed=1)
beta_y, beta_y_std, ray_lengths_y, hit_mask_y = puma.experimental.compute_radiation_axial(
    ws_fiberform, (0, 89), 'y', 10000, export_pathname=os.path.join(export_path, "radiation_y.png"), random_seed=1)
beta_z, beta_z_std, ray_lengths_z, hit_mask_z = puma.experimental.compute_radiation_axial(
    ws_fiberform, (0, 89), 'z', 10000, random_seed=1)

print("Extinction coefficients along x, y, z (1/m): {:.4g}, {:.4g}, {:.4g}".format(beta_x, beta_y, beta_z))
print("Standard errors (1/m): {:.2g}, {:.2g}, {:.2g}".format(beta_x_std, beta_y_std, beta_z_std))
print("Fractions of censored rays: {:.2g}, {:.2g}, {:.2g}".format(1 - hit_mask_x.mean(), 1 - hit_mask_y.mean(),
                                                                  1 - hit_mask_z.mean()))

# Rays along z meet the fibers soonest and rays along y travel furthest. The returned rays can be refitted over a
# shorter observation length, the rays longer than it counting as censored there. With exponential free paths the
# estimates should remain consistent within sampling uncertainty:

half = 100 * ws_fiberform.voxel_length  # half the domain length
print("Over half the domain length, x and y (1/m): {:.4g}, {:.4g}".format(
    np.count_nonzero(hit_mask_x & (ray_lengths_x <= half)) / np.minimum(ray_lengths_x, half).sum(),
    np.count_nonzero(hit_mask_y & (ray_lengths_y <= half)) / np.minimum(ray_lengths_y, half).sum()))

# Along x the estimates agree within sampling uncertainty. Along y the shorter-window estimate is higher, illustrating
# that this effective rate depends on the observation window for this sample. The plot saved for y compares the
# fraction of its rays still travelling with exp(-beta s).
