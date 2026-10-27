import pumapy as puma
import os

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

notebook = False  # when running locally, actually open pyvista window
export_path = "out"  # CHANGE THIS PATH
if not os.path.exists(export_path):
    os.makedirs(export_path)

# ## Tutorial
# In this tutorial we demonstrate the use of the compute_elasticity and compute_stress_analysis functions.
# These functions rely on a stress analysis solver that uses the finite volume Multi-Point Stress Approximation (MPSA) method.

# ### MPSA Elasticity
# #### Example: harmonic averaging, two materials in series along x
# We consider two equal-thickness layers of different materials, stacked along x. Repeated periodically, they form a
# laminate whose effective C11 is the harmonic average of the two phases' C11.

export_name = 'halfmat'
X = 20
Y = 22
Z = 22
ws = puma.Workspace.from_shape_value((X, Y, Z), 1)
ws[int(X / 2):] = 2

puma.render_volume(ws, solid_color=(255,255,255), notebook=notebook, style='edges', cmap='jet')

# We can assign the elasticity of the two materials and compute the resulting overall elasticity of the two phases combined as follows:
elast_map = puma.experimental.ElasticityMap()
elast_map.add_isotropic_material((1, 1), 200, 0.3)
elast_map.add_isotropic_material((2, 2), 400, 0.1)

#  In this example, we use the compute_elasticity function, which is useful specifically to compute the homogenized
#  (or effective) elasticity of a multi-phase material. It loads the domain with a unit displacement drop across it in
#  the specified direction. With side_bc='p' (periodic, the default) it computes the effective response of the periodic
#  cell, while with side_bc='s' (symmetric) it computes the response of the sample between two displaced faces, with
#  symmetric side faces. method='fv' selects MPSA; method='fe' selects the finite element solver, which supports only
#  side_bc='p' and needs far less memory, so prefer it for large domains. To study the deformation of a specimen under
#  prescribed boundary displacements, use compute_stress_analysis, as in the beam and plate examples.

C, u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='x', side_bc='p', solver_type="direct", method='fv')

# C11 is each phase's uniaxial-strain modulus E (1 - nu) / ((1 + nu) (1 - 2 nu)), not its Young's modulus; the two
# layers have equal thickness
c11_phases = [E * (1 - nu) / ((1 + nu) * (1 - 2 * nu)) for E, nu in ((200, 0.3), (400, 0.1))]
print("C11:", C[0], "harmonic average of the phases' C11:", 2 / (1 / c11_phases[0] + 1 / c11_phases[1]))

# Now we can visualize the displacement and stress fields as:

puma.experimental.warp_elasticity_fields(ws, u, s, t, 20, show_original=0., show_edges=False, notebook=notebook)

# Finally, we can export all of this data (domain, displacement, direct stress, shear stress) in a single .vti file as: 

puma.experimental.export_elasticity_fields_vti(os.path.join(export_path, export_name), ws, u, s, t)
