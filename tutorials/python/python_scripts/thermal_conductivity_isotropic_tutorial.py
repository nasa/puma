import numpy as np
import pumapy as puma
import pyvista as pv

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

notebook = False  # when running locally, actually open pyvista window

# ## Tutorial
# 
# In this tutorial we demonstrate how to compute the effective thermal conductivity of a material based on its
# microstructure and constituent properties. In this example, we compute the thermal conductivity of FiberForm, a
# carbon fiber based material.
# 
# Note: The sample is much smaller than a representative volume of the material.

# ### Isotropic conductivity

# We will show a thermal conductivity simulation based on a non-segmented representation of the material. In the example
# material used, the void phase is contained in grayscale range [0,89] and the solid phase is contained in the grayscale
# range of [90,255]. This range varies for each tomography sample.
# 
# Each solve returns (keff, T, q): one column of the effective conductivity tensor, the temperature field with shape
# (X, Y, Z), and the flux field with shape (X, Y, Z, 3). The flux convention is q = +K grad(T); physical heat flux is
# -q. Here we use conjugate gradient with a matrix-free operator, which applies matrix-vector products without
# assembling the sparse system matrix.

# Import an example tomography file of size 200^3 and voxel length 1.3e-6
ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)

# Cropping the 200x200x200 image into a 100x100x100 sample
ws_fiberform.matrix = ws_fiberform.matrix[50:150, 50:150, 50:150]

# Generating a conductivity map. This stores the conductivity values for each phase of the material
cond_map = puma.IsotropicConductivityMap()
# First, we set the conductivity of the void phase to be 0.0257 (air at STP)
cond_map.add_material((0, 89), 0.0257)
# Next we set the conductivity of the solid phase to be 12 (typical value for carbon fiber)
cond_map.add_material((90, 255), 12)

# The thermal conductivity calculation needs to be run for each of the three simulation directions. 
# For each simulation, a temperature gradient is forced in the simulation direction, and converged to steady state

# Important simulation inputs: 
#.  1. workspace - the computational domain for the simulation, containing your material microstructure
#.  2. cond_map - an IsotropicConductivityMap assigning a conductivity to every voxel
#.  3. direction - the simulation direction, 'x','y','z', or '' for prescribed_bc
#.  4. side_bc - 'p' (default) solves a periodic cell; 's' holds the two loaded faces at 0 and 1 with insulated sides.
#.     These are different problems and generally give different results on heterogeneous samples
#.  5. tolerance - relative tolerance of the iterative solver, defaults to 1e-5
#.  6. maxiter - iteration limit passed to the iterative solver, defaults to 10,000
#.  7. solver_type - the linear solver used. Can be 'cg' (default), 'bicgstab', 'gmres', or 'direct'
#.  8. matrix_free - apply the operator without assembling the matrix (True, default), or assemble it (False).
#.     This option applies to iterative isotropic FV and FE solves
#.  9. method - 'fv' selects isotropic FV for this map; 'fv-mpfa' selects MPFA; 'fe' selects FE
#.  10. prescribed_bc - an IsotropicConductivityBC with fixed temperatures on selected voxels, used with
#.      direction='' and the isotropic FV solver (see below)

# Before solving, every solver prints an estimate of the extra memory it needs. The same estimate can be computed in
# advance with puma.estimate_max_memory, which returns it in bytes, e.g. to check whether a larger domain fits:

puma.estimate_max_memory('isotropic_conductivity', (500, 500, 500), solver_type='cg')

# Here we solve the plate problem (side_bc='s'):
k_eff_x, T_x, q_x = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', 's', tolerance=1e-4, solver_type='cg', matrix_free=True, method='fv')
k_eff_y, T_y, q_y = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'y', 's', tolerance=1e-4, solver_type='cg', matrix_free=True, method='fv')
k_eff_z, T_z, q_z = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', 's', tolerance=1e-4, solver_type='cg', matrix_free=True, method='fv')

print("Effective thermal conductivity tensor:")
print("[", k_eff_x[0], k_eff_y[0], k_eff_z[0], "]")
print("[", k_eff_x[1], k_eff_y[1], k_eff_z[1], "]")
print("[", k_eff_x[2], k_eff_y[2], k_eff_z[2], "]")

# Visualize both the temperature field and the fibers
p = pv.Plotter(notebook=notebook)
p.add_text("Fibers with Temperature field for x simulation")
puma.render_contour(ws_fiberform, cutoff=(90, 255), notebook=notebook, add_to_plot=p, plot_directly=False)
puma.render_volume(T_x[:, :2*T_x.shape[1]//3], solid_color=None, cmap='jet', notebook=notebook, add_to_plot=p, plot_directly=False)
p.show()

# Visualizing the flux magnitude: 
puma.render_volume(np.linalg.norm(q_x, axis=3), notebook=notebook, cmap='jet')

# ### Prescribed temperatures
#
# Instead of a simulation direction, temperatures can be prescribed on any set of voxels with an
# IsotropicConductivityBC, passed as prescribed_bc with direction=''. Its dirichlet array has the shape of the domain:
# each voxel holds its prescribed temperature, or np.inf (the default) if the solver has to compute it. All domain
# faces are insulated under side_bc='s' or periodic under side_bc='p'. The periodic seam connects opposite boundary
# voxels even when their temperatures are prescribed. The plate problem above uses side_bc='s', with the first x
# layer held at 0 and the last at 1. Here a square heater in the first x layer is held at 1, and the last layer at 0:

bc = puma.IsotropicConductivityBC(ws_fiberform)
bc.dirichlet[0, 30:70, 30:70] = 1  # a heater covering 16% of the x -ve face is held at 1
bc.dirichlet[-1] = 0  # the x +ve face is held at 0
_, T_bc, q_bc = puma.compute_thermal_conductivity(
    ws_fiberform, cond_map, '', 's', prescribed_bc=bc, tolerance=1e-4, solver_type='cg')

# Only the temperature and flux fields are used here: prescribed temperatures do not, in general, define an
# effective material conductivity, and the returned keff is not normalized by their temperature difference. We compare
# the total x flux through the middle slice with the plate problem; the absolute value accounts for reversed loading.
# About a third of the voxels under this heater are carbon fibers, which spread heat sideways. The heater passes
# about 79% of the plate problem's heat despite covering 16% of the face. The same square on the opposite face covers
# only air and passes about 5%, so contact with the fibers matters, not just heater area.

print("Heat flow with the heater, relative to the plate problem:", abs(q_bc[50, :, :, 0].sum() / q_x[50, :, :, 0].sum()))

# Visualizing the temperature field:
puma.render_volume(T_bc, solid_color=None, notebook=notebook, cmap='jet')

# Below is an example of a thermal conductivity simulation, but now performed on a segmented image in order to show an
# alternative option. Segmenting with the same threshold gives every voxel the same conductivity as above, but this
# time we compute the effective conductivity of the periodic cell (side_bc='p'): the differences from the tensor above
# come from the boundary conditions.

# Segments the image. All values >= 90 are set to 1, and all values <90 are set to 0.
ws_fiberform.binarize(90)

# Generating a conductivity map. This stores the conductivity values for each phase of the material
cond_map = puma.IsotropicConductivityMap()
# First, we set the conductivity of the void phase to be 0.0257 (air at STP)
cond_map.add_material((0, 0), 0.0257)
# Next we set the conductivity of the solid phase to be 12 (typical value for carbon fiber)
cond_map.add_material((1, 1), 12)
# Note that the grayscale ranges have changed relative to the last example, since this image is already segmented

# The thermal conductivity calculation needs to be run for each of the three simulation directions. 
# For each simulation, a temperature gradient is forced in the simulation direction, and converged to steady state
k_eff_x, T_x, q_x = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', 'p', tolerance=1e-4, solver_type='cg')
k_eff_y, T_y, q_y = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'y', 'p', tolerance=1e-4, solver_type='cg')
k_eff_z, T_z, q_z = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', 'p', tolerance=1e-4, solver_type='cg')

print("Effective thermal conductivity tensor:")
print("[", k_eff_x[0], k_eff_y[0], k_eff_z[0], "]")
print("[", k_eff_x[1], k_eff_y[1], k_eff_z[1], "]")
print("[", k_eff_x[2], k_eff_y[2], k_eff_z[2], "]")

# Visualizing the temperature field: 
puma.render_volume(T_y, solid_color=None, notebook=notebook, cmap='jet')


# Visualizing the flux magnitude: 
puma.render_volume(np.linalg.norm(q_y, axis=3), notebook=notebook, cmap='jet')
