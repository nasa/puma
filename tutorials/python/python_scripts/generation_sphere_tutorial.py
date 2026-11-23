import pumapy as puma

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

notebook = False  # when running locally, actually open pyvista window

# ## Tutorial: Generating Random Sphere Structures
# In this tutorial we demonstrate how to generate a microstructure of random intersecting spheres
# We generate the sphere structure and store it into the PuMA workspace class. 

size = (400, 400, 400)  # size of the domain, in voxels. 
diameter = 20  # diameter of the spheres to be generated, in voxels
porosity = 0.8  # porosity of the overall structure
allow_intersections = True # flag on whether to allow intersections between spheres. 
segmented = True  # assign unique IDs to each sphere (if set to False, range will be from 0-255)
# Note: If allow_intersections is set to false, it will be significantly slower to generate,
#       and will usually require a fairly high porosity value to be generated

ws_spheres = puma.generate_random_spheres(size, diameter, porosity, allow_intersections, segmented=segmented)

# The material is now stored in the puma workspace, ws_spheres. Since segmented=True, the void space has a value of 0
# and each sphere its own ID from 1 (not contiguous: some IDs do not appear in the domain). With segmented=False, the
# domain holds grayscales instead, with the void in [0,127] and the material in [128,255].
#
# Next we will visualize the domain:

# visualizing the solid domain, i.e. the IDs from 1 to the maximum
puma.render_volume(ws_spheres, cutoff=(1, ws_spheres.max()), cmap='jet', notebook=notebook)
