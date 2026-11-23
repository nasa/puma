import pumapy as puma

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

notebook = False  # when running locally, actually open pyvista window

# ## Tutorial: Generating Fiber Structures
# In this part of the tutorial we demonstrate how to generate a microstructure of random intersecting fibers

# There are three types of random fiber structures that can be generated: 
# 1. fully isotropic fibers
# 2. transverse isotropic fibers
# 3. 1D fiber structures
# 
# Each of these fiber structures has a separate function call. Below we will demonstrate the generation of each of these fiber types:

size = (200, 200, 200)  # size of the domain, in voxels. 
radius = 8  # radius of the fibers to be generated, in voxels
nFibers = None  # Can specify either the number of fibers or the porosity
porosity = 0.8  # porosity of the overall structure
length = 200 # Length of the fibers to be generated
max_iter = 5  # optional (default=5, at least 3), the number of batches the first fiber estimate is spread over
allow_intersect = True  # optional (default=True), allow intersection between the fibers: if equal to False, the function runs considerably more slowly because
                        # randomly proposed fibers are rejected if they intersect any other fiber - use with relatively high porosity for reasonable runtimes
segmented = True  # assign unique IDs to each fiber (if set to False, range will be from 0-255)

puma.set_random_seed(1)  # optional: calling it with the same seed before a generator gives the same structure again
ws_fibers_isotropic = puma.generate_random_fibers_isotropic(size, radius, nFibers, porosity, length, max_iter=max_iter,
                                                            allow_intersect=allow_intersect, segmented=segmented)


direction = 'z' # Direction orthogonal to the fibers. For example, 'z' means fibers are oriented in the XY plane.
variation = 0  # Variability for the angle, relative to the XY plane. Should be between 0 and 90.

ws_fibers_trans_iso = puma.generate_random_fibers_transverseisotropic(size, radius, nFibers, porosity, direction, variation, length,
                                                                      max_iter=max_iter, allow_intersect=allow_intersect,
                                                                      segmented=segmented)

direction = 'z' # Direction of the 1D fibers.
ws_fibers_1D = puma.generate_random_fibers_1D(size, radius, nFibers, porosity, direction, length, max_iter=max_iter,
                                              allow_intersect=allow_intersect, segmented=segmented)

# The materials are now stored in the puma workspaces. Since segmented=True, the void space has a value of 0 and each
# fiber its own ID, from 1 to the number of fibers (with segmented=False, the domain holds grayscales instead, with the
# void in [0,127] and the material in [128,255]). The generators also store each fiber's direction in the
# workspace orientation.
# 
# Next we will visualize the domain: 

# visualizing the solid domain
puma.render_volume(ws_fibers_isotropic, cutoff=(1, ws_fibers_isotropic.max()), solid_color=None, cmap='jet', notebook=notebook)
puma.render_volume(ws_fibers_trans_iso, cutoff=(1, ws_fibers_trans_iso.max()), solid_color=None, cmap='jet', notebook=notebook)
puma.render_volume(ws_fibers_1D, cutoff=(1, ws_fibers_1D.max()), solid_color=None, cmap='jet', notebook=notebook)

# If you would like to visualize the individual slices, this can be done using the plot_slices function

puma.plot_slices(ws_fibers_isotropic)
puma.plot_slices(ws_fibers_trans_iso)
puma.plot_slices(ws_fibers_1D)
