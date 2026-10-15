import numpy as np
import pumapy as puma

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

notebook = False  # when running locally, actually open pyvista window

# ### Finite Element Elasticity
# 
# An extra method to compute the elasticity was recently added, which leverages a Finite Element solver based on
# trilinear Q1 elements with an element-by-element implementation. To learn more about the element-by-element approach,
# please refer to the permeability tutorial.
# In order to use it, a user can simply run similar options as for the MPSA examples, adding a flag specifying that the
# method to be used is 'fe'. Some details on the solver:
#
# - Only periodic boundary conditions are available: side_bc must be 'p' (the default), any other value raises an error
# - Like the MPSA solver with side_bc='p', it computes the effective response of the periodic cell, loaded by a unit
#   displacement drop across the domain in the requested direction
# - The matrix-free approach (default) handles both isotropic and oriented materials, and it needs far less memory than
#   assembling the sparse matrix (matrix_free=False): for large domains, method='fe' is the low-memory choice (an
#   estimated 26 GB at 300^3, against 221 GB for MPSA)
# - The default solver is 'cg'. 'minres' is also available, but it should be avoided for high-contrast materials (more
#   than 100:1, such as the fibers and the air of the FiberForm example below): its convergence test can stop far from
#   the solution

dim = 50
ws = puma.generate_cylinder_square_array(dim, 0.44)
ws.matrix = np.repeat(ws.matrix, 5, axis=2)
puma.render_volume(ws, notebook=notebook)

mat_elast = puma.experimental.ElasticityMap()
mat_elast.add_isotropic_material((0, 0), 68.3, 0.3)
mat_elast.add_isotropic_material((1, 1), 379.3, 0.1)

C = np.zeros((6, 6))
C[:, 0], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='x',  method='fe')
C[:, 1], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='y',  method='fe')
C[:, 2], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='z',  method='fe')
C[:, 3], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='yz', method='fe')
C[:, 4], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='xz', method='fe')
C[:, 5], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='xy', method='fe')

print(C)
# the shear diagonal of C (C44, C55, C66) holds 2G, twice the engineering shear modulus (halve these three entries to
# compare with codes that store G); get_E_nu_from_elasticity takes C as it is, and prints the engineering constants
coeffs = puma.experimental.get_E_nu_from_elasticity(C)

# #### Example: FiberForm elasticity
# Now let's compute the elasticity of FiberForm. This is a long-running example: the strong contrast between the fibers
# and the air needs many cg iterations, so the six solves below take about a quarter of an hour on a single core.

ws = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)  # import example file

# scale down domain to speed up computations
ws.rescale(0.25, segmented=False)

# compute orientation
puma.compute_orientation_st(ws, cutoff=(90, 255), sigma=0.7, rho=1.4)

# threshold it to binary, 0=void 1=fibers
ws.binarize_range((90, 255))

# remove floating components, unconnected in a specific direction, since they would create singularities
ws = puma.experimental.remove_floating_components(ws, 0, 'x')

# visualize it
puma.render_volume(ws, cutoff=(1, ws.max()), cmap='jet', style='edges', notebook=notebook)

# assign material
mat_elast = puma.experimental.ElasticityMap()
mat_elast.add_isotropic_material((0, 0), 1e-5, 0)
mat_elast.add_material_to_orient((1, 1), 10, 8, 0.3, 0.3, 5)

# long-running: about a quarter of an hour for the six directions on a single core
C = np.zeros((6, 6))
C[:, 0], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='x', method='fe')
u[ws.matrix == 0] = 0  # set air to zero, i.e. no displacement
puma.experimental.warp_elasticity_fields(ws, u, s, t, scale_factor=1, notebook=notebook)

C[:, 1], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='y', method='fe')
C[:, 2], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='z', method='fe')
C[:, 3], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='yz', method='fe')
C[:, 4], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='xz', method='fe')
C[:, 5], u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='xy', method='fe')

print(C)
coeffs = puma.experimental.get_E_nu_from_elasticity(C)



