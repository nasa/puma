"""
Copyright @ 2017-2026 United States Government as represented by the Administrator of the National Aeronautics and Space Administration. All Rights Reserved.
This software may be used, reproduced, and provided to others only as permitted under the terms of the agreement under which it was acquired from the U.S. Government. Neither title to, nor ownership of, the software is hereby transferred. This notice shall remain on all copies of the software.
This file is available under the terms of the NASA Open Source Agreement (NOSA), and further subject to the additional disclaimer below:
Disclaimer:
THE SOFTWARE AND/OR TECHNICAL DATA ARE PROVIDED "AS IS" WITHOUT ANY WARRANTY OF ANY KIND, EITHER EXPRESSED, IMPLIED, OR STATUTORY, INCLUDING, BUT NOT LIMITED TO, ANY WARRANTY THAT THE SOFTWARE AND/OR TECHNICAL DATA WILL CONFORM TO SPECIFICATIONS, ANY IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, OR FREEDOM FROM INFRINGEMENT, ANY WARRANTY THAT THE SOFTWARE AND/OR TECHNICAL DATA WILL BE ERROR FREE, OR ANY WARRANTY THAT TECHNICAL DATA, IF PROVIDED, WILL CONFORM TO THE SOFTWARE. IN NO EVENT SHALL THE UNITED STATES GOVERNMENT, OR ITS CONTRACTORS OR SUBCONTRACTORS, BE LIABLE FOR ANY DAMAGES, INCLUDING, BUT NOT LIMITED TO, DIRECT, INDIRECT, SPECIAL OR CONSEQUENTIAL DAMAGES, ARISING OUT OF, RESULTING FROM, OR IN ANY WAY CONNECTED WITH THIS SOFTWARE AND/OR TECHNICAL DATA, WHETHER OR NOT BASED UPON WARRANTY, CONTRACT, TORT, OR OTHERWISE, WHETHER OR NOT INJURY WAS SUSTAINED BY PERSONS OR PROPERTY OR OTHERWISE, AND WHETHER OR NOT LOSS WAS SUSTAINED FROM, OR AROSE OUT OF THE RESULTS OF, OR USE OF, THE SOFTWARE AND/OR TECHNICAL DATA.
THE UNITED STATES GOVERNMENT DISCLAIMS ALL WARRANTIES AND LIABILITIES REGARDING THIRD PARTY COMPUTER SOFTWARE, DATA, OR DOCUMENTATION, IF SAID THIRD PARTY COMPUTER SOFTWARE, DATA, OR DOCUMENTATION IS PRESENT IN THE NASA SOFTWARE AND/OR TECHNICAL DATA, AND DISTRIBUTES IT "AS IS."
RECIPIENT AGREES TO WAIVE ANY AND ALL CLAIMS AGAINST THE UNITED STATES GOVERNMENT AND ITS CONTRACTORS AND SUBCONTRACTORS, AND SHALL INDEMNIFY AND HOLD HARMLESS THE UNITED STATES GOVERNMENT AND ITS CONTRACTORS AND SUBCONTRACTORS FOR ANY LIABILITIES, DEMANDS, DAMAGES, EXPENSES OR LOSSES THAT MAY ARISE FROM RECIPIENT'S USE OF THE SOFTWARE AND/OR TECHNICAL DATA, INCLUDING ANY DAMAGES FROM PRODUCTS BASED ON, OR RESULTING FROM, THE USE THEREOF.
IF RECIPIENT FURTHER RELEASES OR DISTRIBUTES THE NASA SOFTWARE AND/OR TECHNICAL DATA, RECIPIENT AGREES TO OBTAIN THIS IDENTICAL WAIVER OF CLAIMS, INDEMNIFICATION AND HOLD HARMLESS, AGREEMENT WITH ANY ENTITIES THAT ARE PROVIDED WITH THE SOFTWARE AND/OR TECHNICAL DATA.

Root directory for the pumapy package.
Please refer to this publication for a detailed software architecture explanation:

@article{ferguson2021update,
  title={Update 3.0 to "puma: The porous microstructure analysis software",(pii: s2352711018300281)},
  author={Ferguson, Joseph C and Semeraro, Federico and Thornton, John M and Panerai, Francesco and Borner, Arnaud and Mansour, Nagi N},
  journal={SoftwareX},
  volume={15},
  pages={100775},
  year={2021},
  publisher={Elsevier}
}
"""


# setup.py and doc/source/conf.py read the version below; cpp/CMakeLists.txt (project(PuMA VERSION ...)) and the
# GUI window title (gui/src/mainwindow.ui) hold their own copies.
#
# To publish a new version (pre-requisite: conda install gh -c conda-forge):
# - bump the version below, in cpp/CMakeLists.txt and in gui/src/mainwindow.ui
# - git add python/pumapy/__init__.py cpp/CMakeLists.txt gui/src/mainwindow.ui
# - git commit -m 'Version bumped'
# - git push nasa main  (nasa: the github.com/nasa/puma remote)
# - git tag -a v<version> -m 'INPUT DESCRIPTION'
# - git push nasa v<version>
# - gh release create v<version> --verify-tag -R nasa/puma
__version__ = "3.3.0"

import importlib
import warnings

# experimental submodule:
from . import experimental

# utilities
from pumapy.utilities.workspace import Workspace
from pumapy.utilities.timer import Timer
from pumapy.physics_models.utils.property_maps import IsotropicConductivityMap, AnisotropicConductivityMap
from pumapy.physics_models.utils.boundary_conditions import IsotropicConductivityBC, AnisotropicConductivityBC
from pumapy.utilities.example_files import path_to_example_file, list_example_files
from pumapy.utilities.generic_checks import estimate_max_memory, set_random_seed

# input/output
from pumapy.io.input import (import_3Dtiff, import_bin, import_weave_vtu, import_vti, import_scalar_field_from_chfem,
                             import_vector_field_from_chfem, import_stress_field_from_chfem)
from pumapy.io.output import export_vti, export_3Dtiff, export_bin, export_stl, export_for_chfem
try:
    importlib.import_module("TexGen.Core")  # optional: warns if TexGen is missing or fails to load
except ImportError as e:
    warnings.warn("'import TexGen.Core' failed: {} (TexGen is only made available when installing puma with conda on "
                  "UNIX).".format(e))
else:
    from pumapy.io.export_texgen_weave import export_weave_vtu

# material properties
from pumapy.material_properties.surface_area import compute_surface_area
from pumapy.material_properties.volume_fraction import compute_volume_fraction
from pumapy.material_properties.mean_intercept_length import compute_mean_intercept_length
from pumapy.material_properties.orientation import compute_orientation_st, compute_angular_differences
from pumapy.material_properties.conductivity import (compute_thermal_conductivity, compute_electrical_conductivity,
                                                     compute_thermal_analysis, compute_electrical_analysis,
                                                     plot_conductivity_fields, export_conductivity_fields_vti)
from pumapy.material_properties.tortuosity import compute_continuum_tortuosity
from pumapy.material_properties.permeability import compute_permeability

# filtering
from pumapy.filters.filters import (filter_median, filter_gaussian, filter_edt, filter_mean,
                                    filter_erode, filter_dilate, filter_opening, filter_closing)

# generation
from pumapy.generation.tpms import generate_tpms
from pumapy.generation.random_spheres import generate_random_spheres
from pumapy.generation.single_sphere import generate_sphere
from pumapy.generation.cylinder_square_array import generate_cylinder_square_array
from pumapy.generation.random_fibers import (generate_random_fibers, generate_random_fibers_isotropic,
                                             generate_random_fibers_transverseisotropic, generate_random_fibers_1D)
try:
    from pumapy.generation.weave_3mdcp.weave_3mdcp import generate_3mdcp
except ModuleNotFoundError as e:  # optional add-on, import it only if installed
    if e.name != "pumapy.generation.weave_3mdcp":
        raise

# visualization
from pumapy.visualization.render import (render_volume, render_contour, render_orientation, render_warp,
                                         render_contour_multiphase)
from pumapy.visualization.slicer import plot_slices, compare_slices

# segmentation
from pumapy.segmentation.ccl import identify_porespace, fill_closed_pores

# global settings: log_location is the folder of the log files, None or "" turns logging off
settings = {"log_location": 'logs'}
