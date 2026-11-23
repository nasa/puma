from setuptools import setup, Command, find_packages, Extension
import numpy as np
from Cython.Build import cythonize
import os
import re
import ast


class CleanCommand(Command):
    """Custom clean command to tidy up the project root."""
    user_options = []
    def initialize_options(self):
        pass
    def finalize_options(self):
        pass
    def run(self):
        os.system('rm -vrf build dist python/*.egg-info')


# add cython code to the pumapy extensions
extensions = cythonize([
    Extension("pumapy.generation.tpms_utils", [os.path.join("python", "pumapy", "generation", "tpms_utils.pyx")]),
    Extension("pumapy.physics_models.finite_volume.isotropic_conductivity_utils", [os.path.join("python", "pumapy", "physics_models", "finite_volume", "isotropic_conductivity_utils.pyx")]),
    Extension("pumapy.physics_models.finite_volume.anisotropic_conductivity_utils", [os.path.join("python", "pumapy", "physics_models", "finite_volume", "anisotropic_conductivity_utils.pyx")]),
    Extension("pumapy.physics_models.finite_volume.elasticity_utils", [os.path.join("python", "pumapy", "physics_models", "finite_volume", "elasticity_utils.pyx")]),
])

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

# automatically update version according to __init__.py
_version_re = re.compile(r'__version__\s+=\s+(.*)')
with open('python/pumapy/__init__.py', 'rb') as f:
    version = str(ast.literal_eval(_version_re.search(
        f.read().decode('utf-8')).group(1)))

setup(
    name="pumapy",
    version=version,
    author="PuMA team",
    maintainer_email="sergio.fraile.izquierdo@nasa.gov, joseph.c.ferguson@nasa.gov",
    description="A package to compute material properties from micro-CT data.",
    license="NASA Open Source Agreement 1.3",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/nasa/puma",
    project_urls={
        "Bug Tracker": "https://github.com/nasa/puma/issues",
    },
    platforms=["Linux", "Mac", "Windows"],
    package_dir={"": "python"},
    packages=find_packages(where="python"),
    ext_modules=extensions,
    cmdclass={'clean': CleanCommand},
    install_requires=[  # TexGen also required, but it can be installed as add-on
        "numpy >=1.23",
        "scikit-image >=0.22",  # filter_gaussian: older versions smooth an (X, Y, 3) volume as an RGB image
        "scipy >=1.14",
        "tifffile",
        "matplotlib",
        "pyvista >=0.40",  # in order to have pv.ImageData
    ],
    python_requires=">=3.10",
    package_data={'': [os.path.join('data', '*')]},  # copy over all the example data
    classifiers=[
        'Development Status :: 5 - Production/Stable',
        'Operating System :: OS Independent',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
        'Programming Language :: Python :: 3.14',
        'Topic :: Scientific/Engineering',
        'Topic :: Scientific/Engineering :: Physics',
    ],
    include_dirs=[np.get_include()]
)
