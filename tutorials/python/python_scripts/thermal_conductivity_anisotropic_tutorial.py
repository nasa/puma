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
# Note: The sample is much smaller than a representative volume of the material.

# ### Anisotropic conductivity
# For anisotropic phases, method='fv' uses the Multi-Point Flux Approximation (MPFA). Its formulation is described in
# [this paper](https://www.sciencedirect.com/science/article/abs/pii/S092702562030447X). We halve the resolution
# to keep this example's runtime manageable. As in the isotropic example, each solve returns one tensor column,
# a temperature field and q = +K grad(T), the opposite of the physical heat flux.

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
#.  2. cond_map - an AnisotropicConductivityMap covering every voxel.
#.     Axial/radial definitions require workspace.orientation
#.  3. direction - the simulation direction, 'x','y','z', or '' for prescribed_bc
#.  4. side_bc - 'p' (default) solves a periodic cell; 's' holds the two loaded faces at 0 and 1 with insulated sides
#.  5. tolerance (optional) - relative tolerance of the iterative solver, defaults to 1e-5
#.  6. maxiter (optional) - iteration limit passed to the iterative solver, defaults to 10,000
#.  7. solver_type (optional) - 'bicgstab' (default), 'gmres' or 'direct' for MPFA
#.  8. method - 'fv' selects MPFA for this map; 'fv-mpfa' selects MPFA for either map type; 'fe' selects FE
#.  9. prescribed_bc - an AnisotropicConductivityBC with fixed temperatures on boundary-face vertices, used with
#.     direction='' and MPFA (see below)

# With method='fv', the anisotropic map selects MPFA
k_eff_x, T_x, q_x = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', 'p', tolerance=1e-4, solver_type='bicgstab', method='fv')
k_eff_y, T_y, q_y = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'y', 'p', tolerance=1e-4, solver_type='bicgstab', method='fv')
k_eff_z, T_z, q_z = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', 'p', tolerance=1e-4, solver_type='bicgstab', method='fv')

print("Effective thermal conductivity tensor:")
print("[", k_eff_x[0], k_eff_y[0], k_eff_z[0], "]")
print("[", k_eff_x[1], k_eff_y[1], k_eff_z[1], "]")
print("[", k_eff_x[2], k_eff_y[2], k_eff_z[2], "]")

# The MPFA solver also accepts prescribed temperatures, through an AnisotropicConductivityBC passed as prescribed_bc
# with direction=''. Unlike the isotropic solver, it fixes values at boundary-face vertices: xfaces has shape
# (2, Y+1, Z+1) and holds the x -ve and x +ve faces, and yfaces and zfaces are analogous. The vertices left at np.nan
# (the default) keep the side_bc. Here a square heater in the middle of the x -ve face is held at 1, the rest of that
# face is insulated (side_bc='s'), and the x +ve face is held at 0. We use only T and q: the returned keff is not,
# in general, an effective material conductivity for prescribed temperatures.

bc = puma.AnisotropicConductivityBC(ws_fiberform)
bc.xfaces[0, 30:71, 30:71] = 1  # 41 x 41 vertices: the corners of the 40 x 40 voxels of the heater
bc.xfaces[1] = 0
_, T_bc, q_bc = puma.compute_thermal_conductivity(
    ws_fiberform, cond_map, '', 's', prescribed_bc=bc, tolerance=1e-4)

# Visualizing the temperature field:
puma.render_volume(T_bc, solid_color=None, notebook=notebook, cmap='jet')

# MPFA also accepts isotropic phase conductivities. For isotropic phases on this voxel grid, MPFA reduces to the
# isotropic FV scheme. Here we compare the two on the same periodic sample. Setting the axial and radial
# conductivities equal makes a phase isotropic, regardless of its orientation.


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

# The small differences between the printed tensors come from the iterative solver tolerance (1e-4).
# Tighten the tolerance for closer agreement.

# ### Finite Element Conductivity
#
# Select method='fe' to use trilinear Q1 finite elements with an element-by-element implementation. The permeability
# tutorial explains the element-by-element approach. The main options and constraints are:
#
# - Only periodic conditions are available: side_bc must be 'p' (the default); any other value raises an error
# - Like the FV solvers with side_bc='p', it computes the effective conductivity of the periodic cell, loaded
#   by a unit temperature drop across the domain in the requested direction
# - The matrix-free operator (default) supports isotropic and oriented materials. Set matrix_free=False to assemble
#   the sparse matrix instead; see the README for memory guidance
# - The default solver is 'cg'. At high conductivity contrast, 'minres' can stop far from the solution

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




