import pumapy as puma
import pyvista as pv

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

notebook = False  # when running locally, actually open pyvista window

# ## Tutorial
#
# In this section, we discuss how to automatically detect the orientation in a raw grayscale micro-CT image.
# In the PuMA C++ library, there are three different algorithms to detect it: the artificial flux, the ray casting
# approach, and the structure tensor. Each one of these methods has its pros and cons, but latter one is widely considered
# the state-of-the-art for detecting the local orientation directly from the raw image grayscales (please refer to
# [this paper](https://www.sciencedirect.com/science/article/abs/pii/S0927025620301221) for more details on the three
# PuMA methods). For this reason, the structure tensor method was implemented in pumapy, using Numpy's vectorized eigen
# value analysis routines.
#
# The structure tensor is an image processing approach that directly operates on the grayscale values of a 3D image.
# Effectively, what the algorithm looks for is the direction of least grayscale gradient change at each voxel throughout
# the domain. It does so by applying a Derivative of Gaussian (DoG) filter, followed by an extra Gaussian smoothing of the gradients.
#
# The pumapy function to compute the orientation can be used in the following way:

size = (100, 100, 100)  # size of the domain, in voxels.
radius = 6  # radius of the fibers to be generated, in voxels
porosity = 0.8  # porosity of the overall structure
length = 100  # length of the fibers to be generated
segmented = False  # grayscales from 0 to 255, as in a raw tomography (if True, each fiber gets a unique ID)

ws_fibers = puma.generate_random_fibers_isotropic(size, radius, porosity=porosity, length=length, segmented=segmented)

# The fiber generators store the exact direction of each fiber in the workspace orientation: we keep a copy of it
# to check the detected orientation against it
fiber_directions = ws_fibers.orientation.copy()

# sigma is the std of the DoG, i.e. the scale at which the grayscale gradients are computed, whereas rho is the std of
# the second Gaussian smoothing, i.e. the size of the neighborhood over which the gradients are averaged:
# rho should be larger than sigma (the defaults are sigma=0.7 and rho=1.4)
puma.compute_orientation_st(ws_fibers, cutoff=(128, 255), sigma=0.7, rho=1.4)

# The orientation field is automatically added to the workspace.orientation Numpy array. We can now visualize it by running:


p = pv.Plotter(shape=(1, 2), notebook=notebook)
p.subplot(0, 0)
p.add_text("Microstructure")
puma.render_contour(ws_fibers, (128, 255), notebook=notebook, add_to_plot=p, plot_directly=False)
p.subplot(0, 1)
p.add_text("Detected fiber orientation")
puma.render_orientation(ws_fibers, notebook=notebook, add_to_plot=p, plot_directly=False)
p.show()

# Since we know the exact fiber directions, we can also measure the accuracy of the detection. The
# compute_angular_differences function returns the angle between the two orientation fields in each voxel of the
# cutoff, together with its mean and standard deviation:

angle_errors, mean_error, std_error = puma.compute_angular_differences(ws_fibers.matrix, fiber_directions,
                                                                       ws_fibers.orientation, cutoff=(128, 255))
print("Angular error of the detected orientation: mean {:.1f} degrees, standard deviation {:.1f} degrees".format(
    mean_error, std_error))

# The local material orientation is an important input to the functions to compute the effective conductivity and elasticity,
# when treating the local phases as anisotropic.

# ### Orientation Detection on Segmented Images
#
# The structure tensor can also be run directly on segmented images. For these, an optional pre-processing step can
# be activated by setting the edt=True flag: it applies a Euclidean Distance Transform to the material before running
# the structure tensor, which replaces the sharp 0-1 edges with smooth distance gradients and usually improves the
# detected orientation. An example is shown below for a segmented random fiber structure, where we first binarize the
# fibers to 0 for the void and 1 for the material, as for a segmented tomography

ws_fibers = puma.generate_random_fibers_isotropic(size, radius, porosity=porosity, length=length, segmented=True)
fiber_directions = ws_fibers.orientation.copy()
ws_fibers.binarize(1)

puma.compute_orientation_st(ws_fibers, cutoff=(1, 1), edt=True)

# The orientation field is automatically added to the workspace.orientation Numpy array. We can now visualize it by running:

p = pv.Plotter(shape=(1, 2), notebook=notebook)
p.subplot(0, 0)
p.add_text("Microstructure")
puma.render_contour(ws_fibers, (1, 1), notebook=notebook, add_to_plot=p, plot_directly=False)
p.subplot(0, 1)
p.add_text("Detected fiber orientation")
puma.render_orientation(ws_fibers, notebook=notebook, add_to_plot=p, plot_directly=False)
p.show()

angle_errors, mean_error, std_error = puma.compute_angular_differences(ws_fibers.matrix, fiber_directions,
                                                                       ws_fibers.orientation, cutoff=(1, 1))
print("Angular error of the detected orientation: mean {:.1f} degrees, standard deviation {:.1f} degrees".format(
    mean_error, std_error))
