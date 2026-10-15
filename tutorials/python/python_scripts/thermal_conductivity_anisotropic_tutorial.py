import pumapy as puma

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
# Note: The sample size used in this example is very small, well below the size needed for a representative volume of the sample.

# ### Anisotropic conductivity
# Next we show how to compute the conductivity if the constituent phases are anisotropic themselves. This solver is
# significantly slower because of the higher complexity of the numerical scheme used, namely the Multi-Point Flux
# Approximation (MPFA) (please refer to [this paper](https://www.sciencedirect.com/science/article/abs/pii/S092702562030447X)
# for more details on the anisotropic conductivity solver in PuMA). For this reason, we scale the domain by half in order
# to keep the runtime reasonable.

# Import an example tomography file of size 200^3 and voxel length 1.3e-6, and rescale it by half to 100^3
ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
ws_fiberform.rescale(0.5, False)

# detect the fiber orientation using the Structure Tensor (see the orientation tutorial)
puma.compute_orientation_st(ws_fiberform, cutoff=(90, 255))

# visualize the detected orientation field
puma.render_orientation(ws_fiberform, notebook=notebook)

# Generating a conductivity map. This stores the conductivity values for each phase of the material
cond_map = puma.AnisotropicConductivityMap()
# First, we set the conductivity of the void phase to be 0.0257 (air at STP)
cond_map.add_isotropic_material((0, 89), 0.0257)
# Next we set the conductivity of the fiber phase to be 12 along the fiber and 0.7 across it
cond_map.add_material_to_orient((90, 255), 12., 0.7)

# Simulation inputs: 
#.  1. workspace - the computational domain for the simulation, containing your material microstructure
#.  2. cond_map - the conductivity values for each material phase. To use the anisotropic solver, it has to be of type: AnisotropicConductivityMap
#.  3. direction - the simulation direction, 'x','y','z', or '' for prescribed_bc
#.  4. side_bc - boundary condition in the non-simulation direction. Can be 'p' - periodic (default) or 's' - symmetric,
#.     which select the periodic cell or the plate problem as for the isotropic solver
#.  5. tolerance (optional) - accuracy of the numerical solver, defaults to 1e-5
#.  6. maxiter (optional) - maximum number of iterations, defaults to 10,000
#.  7. solver_type (optional) - the linear solver used. The MPFA solver supports 'bicgstab' (default), 'gmres', or 'direct'
#.  8. method - whether to use finite volume ("fv", default: the isotropic solver for an IsotropicConductivityMap, MPFA
#.     for an AnisotropicConductivityMap), MPFA for either map ("fv-mpfa") or finite element ("fe") solver
#.  9. prescribed_bc - has to be of type AnisotropicConductivityBC, and it provides a more flexible way of specifying
#.     dirichlet BC: the temperatures are given on the vertices of the boundary faces (direction has to be set to '')

# When an anisotropic conductivity map is fed, the solver automatically uses the MPFA finite volume method
k_eff_x, T_x, q_x = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', 'p', tolerance=1e-4, solver_type='bicgstab', method='fv')
k_eff_y, T_y, q_y = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'y', 'p', tolerance=1e-4, solver_type='bicgstab', method='fv')
k_eff_z, T_z, q_z = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', 'p', tolerance=1e-4, solver_type='bicgstab', method='fv')

print("Effective thermal conductivity tensor:")
print("[", k_eff_x[0], k_eff_y[0], k_eff_z[0], "]")
print("[", k_eff_x[1], k_eff_y[1], k_eff_z[1], "]")
print("[", k_eff_x[2], k_eff_y[2], k_eff_z[2], "]")

# The MPFA solver also accepts prescribed temperatures, through an AnisotropicConductivityBC passed as prescribed_bc
# with direction=''. Unlike the isotropic solver, it takes them on the vertices of the boundary faces: xfaces has shape
# (2, Y+1, Z+1) and holds the x -ve and x +ve faces, and yfaces and zfaces are analogous. The vertices left at np.nan
# (the default) keep the side_bc. Here a square heater in the middle of the x -ve face is held at 1, the rest of that
# face is insulated (side_bc='s'), and the x +ve face is held at 0:

bc = puma.AnisotropicConductivityBC(ws_fiberform)
bc.xfaces[0, 30:71, 30:71] = 1  # 41 x 41 vertices: the corners of the 40 x 40 voxels of the heater
bc.xfaces[1] = 0
k_eff_bc, T_bc, q_bc = puma.compute_thermal_conductivity(ws_fiberform, cond_map, '', 's', prescribed_bc=bc, tolerance=1e-4)

# Visualizing the temperature field:
puma.render_volume(T_bc, solid_color=None, notebook=notebook, cmap='jet')

# If the local phases are isotropic, the anisotropic solver can still be used (although it would not be convenient
# because it is slower). As proof that the two solvers are actually giving the same answer, we could run the following case,
# in which we compute the orientation and then set the same conductivity to both the conductivity components (i.e. along
# and across a fiber):


ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
ws_fiberform.rescale(0.5, segmented=False)

cond_map = puma.IsotropicConductivityMap()
cond_map.add_material((0, 89), 0.0257)
cond_map.add_material((90, 255), 12)

print("\nIsotropic solver")
k_eff_x, T_x, q_x = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', 'p', tolerance=1e-4)
k_eff_y, T_y, q_y = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'y', 'p', tolerance=1e-4)
k_eff_z, T_z, q_z = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', 'p', tolerance=1e-4)

puma.compute_orientation_st(ws_fiberform, cutoff=(90, 255))

cond_map = puma.AnisotropicConductivityMap()
cond_map.add_isotropic_material((0, 89), 0.0257)
cond_map.add_material_to_orient((90, 255), 12., 12)

print("\nAnisotropic solver")
k_eff_x_ani, T_x_ani, q_x_ani = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', 'p', tolerance=1e-4)
k_eff_y_ani, T_y_ani, q_y_ani = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'y', 'p', tolerance=1e-4)
k_eff_z_ani, T_z_ani, q_z_ani = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', 'p', tolerance=1e-4)

print("\nEffective conductivity using isotropic solver")
print("[", k_eff_x[0], k_eff_y[0], k_eff_z[0], "]")
print("[", k_eff_x[1], k_eff_y[1], k_eff_z[1], "]")
print("[", k_eff_x[2], k_eff_y[2], k_eff_z[2], "]")

print("\nEffective conductivity using anisotropic solver")
print("[", k_eff_x_ani[0], k_eff_y_ani[0], k_eff_z_ani[0], "]")
print("[", k_eff_x_ani[1], k_eff_y_ani[1], k_eff_z_ani[1], "]")
print("[", k_eff_x_ani[2], k_eff_y_ani[2], k_eff_z_ani[2], "]")

# As you can see, the tensors that have been estimated are very similar. The slight differences come from the loose
# solver tolerance used here (1e-4): with a tolerance of 1e-7, the two tensors agree to about one part in a million.

# ### Finite Element Conductivity
#
# An extra method to compute the thermal conductivity was recently added, which leverages a Finite Element solver based
# on trilinear Q1 elements with an element-by-element implementation. To learn more about the element-by-element
# approach, please refer to the permeability tutorial.
# In order to use it, a user can simply run similar options as for the anisotropic case above, adding a flag specifying
# that the method to be used is 'fe'. Some details on the solver:
#
# - Only periodic boundary conditions are available: side_bc must be 'p' (the default), any other value raises an error
# - Like the finite volume solvers with side_bc='p', it computes the effective conductivity of the periodic cell, loaded
#   by a unit temperature drop across the domain in the requested direction
# - The matrix-free approach (default) handles both isotropic and oriented materials, and it needs far less memory than
#   assembling the sparse matrix (matrix_free=False): for large domains with anisotropic or oriented phases,
#   method='fe' is the low-memory choice (an estimated 8.9 GB at 300^3, against 25 GB for MPFA)
# - The default solver is 'cg'. 'minres' is also available, but it should be avoided for high-contrast materials (more
#   than 100:1, such as the carbon fibers and the air below): its convergence test can stop far from the solution

ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"), 1.3e-6)

puma.compute_orientation_st(ws_fiberform, cutoff=(90, 255))

cond_map = puma.AnisotropicConductivityMap()
cond_map.add_isotropic_material((0, 89), 0.0257)
cond_map.add_material_to_orient((90, 255), 12., 12)

print("\nFinite element solver")
k_eff_x_ani_fe, T_x_ani, q_x_ani = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', method='fe')
k_eff_y_ani_fe, T_y_ani, q_y_ani = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'y', method='fe')
k_eff_z_ani_fe, T_z_ani, q_z_ani = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', method='fe')

print("\nEffective conductivity using the finite element solver")
print("[", k_eff_x_ani_fe[0], k_eff_y_ani_fe[0], k_eff_z_ani_fe[0], "]")
print("[", k_eff_x_ani_fe[1], k_eff_y_ani_fe[1], k_eff_z_ani_fe[1], "]")
print("[", k_eff_x_ani_fe[2], k_eff_y_ani_fe[2], k_eff_z_ani_fe[2], "]")




