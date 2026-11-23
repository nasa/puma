import pumapy as puma

# The objective of this notebook is to familiarize new users with the main datastructures that stand at the basis of the
# PuMA project, and outline the functions to compute material properties (please refer to these papers
# ([1](https://www.sciencedirect.com/science/article/pii/S2352711018300281),
# [2](https://www.sciencedirect.com/science/article/pii/S235271102100090X)) for more details on the software).

# ## Tutorial
# 
# In this tutorial we demonstrate how to calculate the surface area and the mean intercept length of a microstructure

# We import or generate the microstructure

ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)

# The calculation of the surface area requires the value for the voxel length to be set. The voxel length can be set
# during import, as shown above. The voxel length can also be set for the workspace directly, as shown below:

ws_fiberform.voxel_length = 1.3e-6  # setting the voxel length in meters

# For an accurate calculation of the surface area, it is recommended to use an unsegmented domain. In a segmented domain,
# each phase is defined by a single grayscale value (i.e. 0 for void and 1 for solid). In an unsegmented domain, the
# material phases are specified by a range of grayscale value. In the case of the imported tomography, the void range is
# [0,89] and the solid range is [90,255], as shown by the plotted slice below:

puma.plot_slices(ws_fiberform)

# An unsegmented domain is recommended because the surface area relies on the marching cubes triangulation of the
# isosurface: when the original grayscale image has a clear interface, marching cubes can use those values to locate the
# surface between voxel centers.
# 
# To calculate the surface area, we use the puma.compute_surface_area function: The function returns both the raw area
# and the specific surface area. The specific surface area is the more often used quantity, and defines the surface area
# divided by the volume spanned by the voxel centers, (len_x - 1) (len_y - 1) (len_z - 1) voxel_length^3, with units
# of 1/m.

cutoff = (90, 255)  # specifying the grayscale range of the phase of interest

area_us, specific_area_us = puma.compute_surface_area(ws_fiberform, cutoff)
print("Unsegmented:",area_us,specific_area_us)

# If a segmented image must be used, a Gaussian blur can be utilized to help smooth out the triangulation for the surface
# area calculation. Note, however, that this blurring would smear any sharp features present in the microstructure.
# It is more appropriate for segmented images of microstructures with smooth features. As an example, the above domain is
# segmented and the surface area calculated with and without the Gaussian blur.

ws_fiberform.binarize(90)  # segmenting the domain. [0,89] --> 0 and [90,255] --> 1
cutoff = (1, 1)  # updating the cutoff now that the domain is segmented

area, specific_area = puma.compute_surface_area(ws_fiberform, cutoff, flag_gaussian=False)
print("Segmented:",area,specific_area)
print("Percent difference from unsegmented: ", (specific_area - specific_area_us)/specific_area_us * 100.)

area, specific_area = puma.compute_surface_area(ws_fiberform, cutoff, flag_gaussian=True)
print("Segmented Gaussian:",area,specific_area)
print("Percent difference from unsegmented: ", (specific_area - specific_area_us)/specific_area_us * 100.)

# ### Mean intercept length
#
# The mean intercept length is the average length of the void segments that lines along x, y or z cross between two
# solid walls, a measure of the pore size in each direction. It is computed from the void range only, with
# puma.compute_mean_intercept_length, and returned in meters:

porosity = puma.compute_volume_fraction(ws_fiberform, (0, 0))  # the domain is segmented now: the void is 0
mil = puma.compute_mean_intercept_length(ws_fiberform, (0, 0))
print("Mean intercept length in x, y, z:", mil)

# The mean intercept length is linked to the specific surface area by stereology: a line crosses the solid surface
# 2 * porosity / MIL times per unit length, and the specific surface area is twice the number of crossings per unit
# length averaged over all directions. Averaging over the three axes instead gives an estimate: exact on average for
# randomly oriented surfaces, only approximate for anisotropic samples such as this one:

specific_area_mil = 4. / 3. * porosity * (1. / mil[0] + 1. / mil[1] + 1. / mil[2])
print("Specific surface area from the mean intercept lengths:", specific_area_mil)
print("Percent difference from unsegmented: ", (specific_area_mil - specific_area_us)/specific_area_us * 100.)

