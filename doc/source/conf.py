import os
import sys
import glob
import shutil
import subprocess
sys.path.insert(0, os.path.abspath('../..'))
sys.path.insert(0, os.path.abspath('../../python'))

# generated sources are rebuilt from scratch so files left by an older layout cannot be picked up
for generated in ("python_tutorials", "python_api"):
    shutil.rmtree(generated, ignore_errors=True)

# tutorial notebooks are rendered from copies next to the sources (never executed)
os.makedirs("python_tutorials")
for filepathname in glob.glob("../../tutorials/python/jupyter_notebooks/*.ipynb"):
    shutil.copy(filepathname, "python_tutorials")

# module reference of the solver internals only: python_api.md documents the public API
public = ["experimental", "filters", "generation", "io", "material_properties", "segmentation", "utilities",
          "visualization", "*.pyx"]
subprocess.run([sys.executable, "-m", "sphinx.ext.apidoc", "-fMT", "-o", "python_api", "--templatedir=template",
                "../../python/pumapy"] + ["../../python/pumapy/" + p for p in public], check=True)


# -- Project information -----------------------------------------------------

project = 'PuMA'
copyright = '2017-2026, PuMA Team'
author = 'PuMA Team'

# The full version, parsed from the package the same way setup.py does
import re
import ast
with open('../../python/pumapy/__init__.py', 'rb') as f:
    release = str(ast.literal_eval(re.search(r'__version__\s+=\s+(.*)', f.read().decode('utf-8')).group(1)))


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.autosummary',
    'sphinx.ext.mathjax',
    'sphinx.ext.viewcode',
    'nbsphinx',
    'myst_parser',
]

myst_enable_extensions = [
    "dollarmath",
    "amsmath",
    "deflist",
    "html_admonition",
    "html_image",
    "colon_fence",
    "smartquotes",
    "replacements",
    "substitution",
    "tasklist",
]

# avoid running the notebook's cells
nbsphinx_execute = 'never'

# Add any paths that contain templates here, relative to this directory.
templates_path = ['_templates']

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
# The C++ API pages are not generated (no breathe/exhale run): skip them and older builds' leftovers.
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store', 'python_api/pumapy.rst', '**.ipynb_checkpoints', 'cpp_api.md',
                    'cpp_api', 'doxyoutput']

from unittest import mock
MOCK_MODULES = ['TexGen.Core', 'dolfin', 'matplotlib', 'pyvista', 
                'vtkmodules', 'vtkmodules.util', 'vtkmodules.util.numpy_support', 'vtkmodules.vtkIOXML', 'vtkmodules.vtkIOLegacy',
                'skimage', 'skimage.transform', 'skimage.filters', 'skimage.morphology', 'skimage.segmentation', 'skimage.io',  
                'scipy', 'scipy.ndimage', 'scipy.sparse', 'scipy.sparse.linalg', 'scipy.sparse.csgraph',
                'scipy.spatial', 'scipy.spatial.transform', 'scipy.optimize', 'tifffile',
                # Cython kernels: internal, so the documentation needs no compiled extensions
                'pumapy.generation.tpms_utils', 'pumapy.physics_models.finite_volume.isotropic_conductivity_utils',
                'pumapy.physics_models.finite_volume.anisotropic_conductivity_utils',
                'pumapy.physics_models.finite_volume.elasticity_utils']

for module_name in MOCK_MODULES:
    sys.modules[module_name] = mock.Mock()


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
html_theme = 'sphinx_rtd_theme'

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
# html_static_path = ['_static']
html_logo = "puma_logo.png"
html_theme_options = {
    'logo_only': True,
}

# Tell sphinx what the primary language being documented is.
primary_domain = 'py'

# Tell sphinx what the pygments highlight language should be.
highlight_language = 'python3'
