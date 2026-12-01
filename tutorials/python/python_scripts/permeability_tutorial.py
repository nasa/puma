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
# In this tutorial we introduce pumapy's permeability module. The numerical method behind the permeability homogenization
# function relies on a Finite Element method, which approximates both the velocity and pressure fields with first-order
# elements (i.e. Q1-Q1) and imposing a unit body force in each Cartesian direction. More details about the specifics of
# this method can be found in [this publication](https://www.mdpi.com/2311-5521/5/1/16), which was the starting point of
# the PuMA implementation.
# 
# In this section of the tutorials, we will run two different cases: the first one simulates the flow through a square
# array of cylinders, for which the permeability can be computed analytically; the second one solves the Stokes equation
# for the flow around artificial fiber domains, whose fiber orientation is varied.
# 
# <font size="3">**Important notes on the use of the compute_permeability function:**</font>
# 
# 
# The permeability is one of the most demanding material property computations in PuMA, both in memory and in runtime
# (every solver prints an estimate of its memory requirement before starting, and puma.estimate_max_memory computes it
# in advance). For this reason, several solver types and options are available to tailor the use of this function to
# the specific requirement. Two solver types can be used: a direct sparse solver (solver_type='direct') and the
# iterative MINimum RESidual solver (solver_type='minres', the default). The system solved is symmetric but
# indefinite, which rules out the Conjugate Gradient method. MINRES stops on its own error estimate, so the solution is
# checked against the system and corrected until its true residual meets the requested tolerance; if maxiter iterations
# are not enough, an error is raised.
# The direct solver solves the discretized system by sparse factorization, and it does
# not need to be called three times for the three directions, since the factorization of the sparse A matrix is reused
# for the three $b$ forcing vectors. However, the factorization needs far more memory than the assembly of A alone
# (which already needs about 9 GB at $64^3$ for a sample with 89% porosity), so it is only practical on small domains,
# such as the 2D array of cylinders below. Its solution is checked too, and a direct solve that does not meet the
# tolerance falls back to MINRES with a warning. The iterative solver is what needs to be used for production runs on
# larger domains. For it, a crucial flag is the matrix_free parameter, which tells the solver whether to assemble the
# large A sparse matrix (matrix_free=False) or to apply the matrix-vector operation element by element instead
# (matrix_free=True, the default). The assembled route is usually faster, but it requires far more memory: about 9 GB
# against 0.4 GB at $64^3$ with MINRES, for a sample with 89% porosity (the memory grows with the fluid fraction), so
# keep the matrix-free default for large domains.
# Finally, the system is scaled by a positive diagonal by default (precondition=True), which usually reduces the
# number of MINRES iterations (to about half on the fibrous samples tested) at the cost of extra storage for the
# diagonal scaling; direct solves ignore it. For very large runs where only the effective permeability is needed, the
# following options reduce memory: matrix_free=True, output_fields=False.
#
# Note also that narrow channels and throats need to be resolved by several voxels: a slit 10 voxels wide reads about 1%
# below its analytical permeability, while curved walls, staircased by the voxels, converge more slowly (a circular
# tube 10 voxels wide reads about 15% low). Closed pores and blocked directions carry no flow, but a throat only one or
# two voxels wide is not resolved, and its flow can be far from the true one.

# ### Transverse flow through a square array of cylinders
# 
# The analytical solution for this case can be found in section 11 of
# [this paper](https://www.sciencedirect.com/science/article/abs/pii/030193228490079X) (equation 29).
# It describes the homogenized permeability of a square domain containing cylinders. In our case, we will consider a
# domain with equal unit sides, discretized with 100 voxels in each direction, and with cylinders with 0.1 radius:

r = 0.1  # cylinder radius
vf = 2. * np.pi * (r ** 2.)  # solid volume fraction

# The analytical solution can now be computed as:

keff_analytical = ((r ** 2) / (8 * vf)) * (-np.log(vf) - 1.47633597 + 2 * vf - 1.77428264 * vf ** 2 + 4.07770444 * vf ** 3 - 4.84227402 * vf ** 4)
print(f"Analytical diagonal permeability: {keff_analytical}")

# We can create the square array of cylinders by running the following cell:

ws = puma.generate_cylinder_square_array(100, 1. - vf)  # 100x100x1 domain with porosity = 1 - vf
ws.voxel_length = 1./ws.matrix.shape[0]  # i.e. side length = 1
print(f"Domain solid VF: {puma.compute_volume_fraction(ws, (1, 1))}")

puma.render_volume(ws, (1, 1), solid_color=(255,255,255), style='edges', notebook=notebook)

# Finally, we can compute the numerical permeability in the three directions using the sparse direct solver by running:

keff, (u_x, u_y, u_z) = puma.compute_permeability(ws, (1, 1), direction='all', solver_type='direct')
print(f"Numerical diagonal permeability (x, y): {keff[0, 0]}, {keff[1, 1]}")
print(f"Difference from the analytical solution: {(keff[0, 0] - keff_analytical) / keff_analytical * 100.:.1f}%")

# The remaining difference comes from the voxel discretization of the cylinders (see the note on accuracy above).
#
# Each of u_x, u_y and u_z is a full velocity vector field for a different loading direction, not one velocity
# component. Its domain mean is the corresponding column of keff. The loading direction is required: direction='all'
# solves the three in turn, while direction='x', 'y' or 'z' solves only that one (the other columns of keff are then
# zero and the other fields None). The direct solver always solves all three directions.
#
# We can also visualize the output velocity fields as:

p = pv.Plotter(shape=(1, 2), notebook=notebook)
ws.voxel_length = 1  # the voxel_length is converted to 1 for plotting the workspace together with the velocity
p.subplot(0, 0)
p.add_text("Body force in x, velocity")
puma.render_orientation(u_x, scale_factor=1e2, add_to_plot=p, plot_directly=False, notebook=notebook)
puma.render_volume(ws, (1, 1), solid_color=(255,255,255), style='surface', add_to_plot=p, plot_directly=False, notebook=notebook)
p.subplot(0, 1)
p.add_text("Body force in y, velocity")
puma.render_orientation(u_y, scale_factor=1e2, add_to_plot=p, plot_directly=False, notebook=notebook)
puma.render_volume(ws, (1, 1), solid_color=(255,255,255), style='surface', add_to_plot=p, plot_directly=False, notebook=notebook)
p.show()

# ### Flow through artificial fibers with variable orientation
# 
# In this section, we are going to showcase how to compute the permeability of a couple of artificial fiber samples.
# We set the orientation of the first one to be completely random, whereas we align the fibers of the second one with
# the XZ plane, i.e. a transverse isotropic sample whose fibers are all orthogonal to the y axis (see the generation
# tutorial).
# 
# This is how we can generate them:

ws1 = puma.generate_random_fibers_isotropic(shape=(50, 50, 50), radius=2, porosity=0.7, length=200, max_iter=6)
ws2 = puma.generate_random_fibers_transverseisotropic(shape=(50, 50, 50), radius=2, porosity=0.7, direction='y',
                                                      variation=0, length=200, max_iter=6)

p = pv.Plotter(shape=(1, 2), notebook=notebook)
p.subplot(0, 0)
p.add_text("Random orientation")
puma.render_volume(ws1, (1, ws1.max()), solid_color=None, cmap='jet', style='surface', add_to_plot=p, plot_directly=False, notebook=notebook)
p.subplot(0, 1)
p.add_text("Aligned with the XZ plane")
puma.render_volume(ws2, (1, ws2.max()), solid_color=None, cmap='jet', style='surface', add_to_plot=p, plot_directly=False, notebook=notebook)
p.show()

# Now, we compute their permeabilities using the MINRES iterative solver, since the sparse system is significantly
# larger. At this small size, we assemble the sparse A matrix (matrix_free=False) to make the solve faster; for large
# domains, keep the default matrix-free operator (matrix_free=True), which needs far less memory (refer to the notes at
# the beginning of this tutorial or to the documentation for more specs on the solver types and options):

keff1, (u_x1, u_y1, u_z1) = puma.compute_permeability(ws1, (1, ws1.max()), direction='all', maxiter=10000,
                                                      matrix_free=False)
keff2, (u_x2, u_y2, u_z2) = puma.compute_permeability(ws2, (1, ws2.max()), direction='all', maxiter=10000,
                                                      matrix_free=False)

print("Porosity of the two samples:", ws1.porosity(), ws2.porosity())
print("Diagonal permeabilities, random orientation:", np.diag(keff1))
print("Diagonal permeabilities, aligned with the XZ plane:", np.diag(keff2))

# As you can see, the diagonal permeabilities in the first case are similar to each other, whereas the permeability in
# the y direction for the second sample, i.e. across the planes of the fibers, is significantly lower than in the other
# two directions, which is a direct consequence of the fiber orientation. Since the two samples have about the same
# porosity, their permeabilities can also be compared with each other, keeping in mind that at this small size the
# random fiber placement also differs between them.
#
# We can now visualize their output velocity fields as:

p = pv.Plotter(shape=(2, 3), notebook=notebook)
ws1.voxel_length = 1  # the voxel_length is converted to 1 for plotting the workspace together with the velocity
ws2.voxel_length = 1
p.subplot(0, 0)
p.add_text("u_x for fibers with random orientation")
puma.render_orientation(u_x1, add_to_plot=p, scale_factor=1e12, plot_directly=False, sampling=5000)
puma.render_volume(ws1, cutoff=(1, ws1.max()), cmap='jet', add_to_plot=p, plot_directly=False, notebook=notebook)
p.subplot(0, 1)
p.add_text("u_y")
puma.render_orientation(u_y1, add_to_plot=p, scale_factor=1e12, plot_directly=False, sampling=5000)
puma.render_volume(ws1, cutoff=(1, ws1.max()), cmap='jet', add_to_plot=p, plot_directly=False, notebook=notebook)
p.subplot(0, 2)
p.add_text("u_z")
puma.render_orientation(u_z1, add_to_plot=p, scale_factor=1e12, plot_directly=False, sampling=5000)
puma.render_volume(ws1, cutoff=(1, ws1.max()), cmap='jet', add_to_plot=p, plot_directly=False, notebook=notebook)
p.subplot(1, 0)
p.add_text("u_x for fibers aligned with the XZ plane")
puma.render_orientation(u_x2, add_to_plot=p, scale_factor=1e12, plot_directly=False, sampling=5000)
puma.render_volume(ws2, cutoff=(1, ws2.max()), cmap='jet', add_to_plot=p, plot_directly=False, notebook=notebook)
p.subplot(1, 1)
p.add_text("u_y")
puma.render_orientation(u_y2, add_to_plot=p, scale_factor=1e12, plot_directly=False, sampling=5000)
puma.render_volume(ws2, cutoff=(1, ws2.max()), cmap='jet', add_to_plot=p, plot_directly=False, notebook=notebook)
p.subplot(1, 2)
p.add_text("u_z")
puma.render_orientation(u_z2, add_to_plot=p, scale_factor=1e12, plot_directly=False, sampling=5000)
puma.render_volume(ws2, cutoff=(1, ws2.max()), cmap='jet', add_to_plot=p, plot_directly=False, notebook=notebook)
p.show()
