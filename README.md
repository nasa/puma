<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://github.com/nasa/puma/raw/main/doc/source/puma_logo_text_dark.png">
    <img src="https://github.com/nasa/puma/raw/main/doc/source/puma_logo_text.png" width="64%"></img>
  </picture>
</p>

[![Documentation Status](https://readthedocs.org/projects/puma-nasa/badge/?version=latest)](https://puma-nasa.readthedocs.io/en/latest/?badge=latest)
![pumapy Tests](https://github.com/nasa/puma/actions/workflows/test-pumapy.yml/badge.svg)
[![GitHub Discussions](https://img.shields.io/github/discussions/nasa/puma)](https://github.com/nasa/puma/discussions)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/nasa/puma/main)
[![Anaconda-Server Badge](https://anaconda.org/conda-forge/puma/badges/version.svg)](https://anaconda.org/conda-forge/puma)

-----

# Porous Microstructure Analysis (PuMA)

Both the stable releases and the latest development of PuMA can be found on the
[official NASA Github repository](https://github.com/nasa/puma).

A few useful resources: 
- Install [TomoSAM](https://github.com/fsemerar/SlicerTomoSAM) to perform tomography segmentation within 3D Slicer
- [Documentation](https://puma-nasa.readthedocs.io) detailing the use of each function 
- [GitHub Discussions](https://github.com/nasa/puma/discussions)
  to ask questions or to get in touch
- [YouTube channel](https://www.youtube.com/channel/UCBp_QC6ctwzdyxfZn7uHj0w/playlists) with the video tutorials
- [Tutorials](https://github.com/nasa/puma/tree/main/tutorials) with examples for both python and C++

## Software description

PuMA, winner of the [2022 NASA Software of the Year prize](https://www.nasa.gov/offices/otps/Winning_NASA_Technologies_Land_Spacecraft_Share_Agency_Innovations), has been developed to compute effective material properties and perform material response simulations on
digitized microstructures of porous media. PuMA is able to import digital three-dimensional
images obtained from X-ray microtomography or to generate artificial microstructures
that mimic real materials. PuMA also provides a module for interactive 3D visualizations.
Version 3 includes modules to compute simple morphological properties such as porosity,
volume fractions, pore diameter, and specific surface area. Additional capabilities include
the determination of effective thermal and electrical conductivity (both radiative and solid conduction - 
including the ability to simulate local anisotropy for the latter); effective diffusivity and 
tortuosity from the continuum to the rarefied regime; techniques to determine the local material orientation, 
as well as the mechanical properties (elasticity coefficient), and the permeability of a material.

Some examples of microstructures that have been run in the past are shown in the pictures below,
together with PuMA's software architecture schematic. See the [publications](https://github.com/nasa/puma/blob/main/publications.md) 
for more information about the software and its capabilities.

<p align="center">
  <img src="https://github.com/nasa/puma/raw/main/doc/source/puma_description.png" width="100%"></img>
</p>

## System requirements
UNIX (MacOS, Ubuntu and other Linux distributions), where the full installation is available
(PuMA C++ library, pumapy python package and GUI). On Windows, only the python package (pumapy)
is available. Python 3.10 or newer is required.

### Memory requirements

The memory needed depends strongly on the material property, the solver and the options used,
so a single rule of thumb is not possible. Instead, the conductivity, elasticity and
permeability solvers print an estimate of the extra peak memory they need before starting to
allocate it (it can also be queried beforehand by calling the `pumapy.estimate_max_memory`
function), so a run can be sized before committing to it. As a reference, these are the
estimated peak requirements of the main solvers on cubic domains, on top of the memory already
used by the python process (1 GB = 1024<sup>3</sup> bytes here, as in the printed estimate):

| Material property (solver) | 150<sup>3</sup> | 300<sup>3</sup> |
|---|---:|---:|
| Thermal/electrical conductivity, isotropic materials (FV) | 0.3 GB | 2.3 GB |
| Thermal/electrical conductivity, anisotropic materials (FV-MPFA) | 3.3 GB | 26 GB |
| Thermal/electrical conductivity, any material (FE) | 1.1 GB | 8.9 GB |
| Elasticity, any material (FV-MPSA) | 29 GB | 233 GB |
| Elasticity, any material (FE) | 3.3 GB | 26 GB |
| Permeability (FE) | 3.8 GB | 30 GB |

A few practical notes:
- The isotropic conductivity, finite element and permeability rows use their default
  matrix-free mode. Assembling the sparse matrix instead (matrix_free=False, or a 'direct'
  solve, which requires it) raises the requirement by up to about 31 times (e.g. 946 GB for
  permeability at 300<sup>3</sup>).
- For large domains, the finite element solvers (method='fe', matrix-free by default) are the
  recommended low-memory choice for anisotropic or oriented conductivity and especially for
  elasticity. For isotropic conductivity, the default FV solver is already the leanest. Note
  that the finite element solvers only support periodic boundary conditions.
- Depending on the solver, materials with a local orientation may increase the figures above
  by up to about 16 percent.
- Estimates for solver_type='direct' cover the matrix assembly only: the memory to factorize
  the matrix comes on top (measured 12-240 times larger than the assembly), so direct solves
  are only recommended for small domains.
- The permeability requirement scales almost linearly with the open (fluid) volume fraction;
  the table assumes a very open structure (89 percent porosity), so it is an upper bound for
  most materials (e.g. at 50 percent porosity the 300<sup>3</sup> requirement falls to 18 GB).
- The figures are for one loaded direction. With direction='all', the fields of the solved
  directions stay in memory while the next ones are solved, which adds 1.6 GB at 300<sup>3</sup>
  for conductivity, 9.1 GB for elasticity and 1.2 GB for permeability. Set output_fields=False
  to omit the field arrays (each field entry is then None).
- The C++ library prints no estimate. Its measured peaks at 150<sup>3</sup> / 300<sup>3</sup>:
  FV conductivity and tortuosity 0.3 / 2.3 GB, explicit jump 0.3 / 2.1 GB and MPFA 3.9 / 31 GB.

## Installation

To install PuMA, a conda distribution must be installed on your machine. 
To test whether conda is installed, run `conda` from a terminal to see if the command is recognized. 
If not, we recommend [Miniforge](https://github.com/conda-forge/miniforge) on UNIX and Windows, a minimal conda
distribution that uses only the conda-forge channel (where PuMA is hosted); any other conda distribution (e.g.
Miniconda or Anaconda) works too.
It is also highly recommended to have the latest version
of conda (update by running `conda update -n base conda`) and to clean old tarballs to avoid using old cached
solutions of the environment (run `conda clean --all`).

### Binaries (UNIX and Windows)

This is the recommended installation for PuMA users or for developers of the pumapy Python package.
Once the conda command is working, all the PuMA components can be installed by executing 
the following commands in a terminal:

```bash
conda create -n puma conda-forge::puma
```

Note: with Miniconda or Anaconda, if your access to Anaconda's `defaults` channel is restricted (the case at NASA and
other government agencies), add `--override-channels` so that every package resolves from conda-forge:

```bash
conda create -n puma -c conda-forge --override-channels puma
```

Alternatively, make conda-forge the only configured channel (`conda config --add channels conda-forge`, then
`conda config --remove channels defaults` if `defaults` is still listed), which also covers creating the environment
from `install/environment.yml`.

On **UNIX** (i.e. Mac or Linux), the conda command installs the PuMA C++ library, pumapy python package and GUI. 
On **Windows**, the same conda command installs only the pumapy python package; the C++ library, the GUI and TexGen
require UNIX (or WSL on Windows).

Note: TexGen (C++ library to create artificial weaves) is only installed on UNIX, because it needs more 
advanced compilation. A friendly warning will appear when TexGen is not installed and pumapy is imported. 

For **developers** of the python modules in pumapy, it is recommended to create the puma environment with the above command
and then to run the following: 

```bash
conda activate puma
git clone https://github.com/nasa/puma.git
cd puma
python -m pip install -e .
```

These commands will link the local python files to the pumapy installation in the puma conda environment. 
Changes to the local python files will therefore take immediate effect.

Alternatively, the puma environment can be created from the cloned repository, on UNIX and Windows, with
`conda env create -f install/environment.yml`.

On **Windows**, building pumapy also requires the
[Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/).

### Build from source (UNIX-only)

This is the recommended installation for developers that need to make modifications to the C++ part of PuMA.
The installer supports x86_64 and arm64/aarch64 machines and requires `curl`.
`./installer.sh` creates a new conda environment named `puma`, with python 3.14. If that environment already exists,
the installer stops and prints its path. Remove it with conda or run `./install/uninstaller.sh`, then run
`./installer.sh` again. The uninstaller removes the entire environment; other conda environments, including other
PuMA installations, are not affected.
If conda is missing, the installer asks whether to install Miniforge. Answer `y` to choose a new installation
directory (an absolute path or a path starting with `~/`); press Enter at the directory prompt to use
`~/miniforge3`. Answer `n` or press Enter at the confirmation prompt to stop and install conda yourself.
The installation is broken into two sections:

1. Installation of basic dependencies that may be missing from your system
2. Download the repository, build the source code, and install the binaries

Step 1 of the installation varies slightly based on the system. 
Open a terminal, navigate to the directory you would like PuMA installed, and execute **one** of the following lines:

```bash
# run one of these
xcode-select --install  # MacOS
sudo apt-get install git build-essential mesa-common-dev  # Debian (Ubuntu)
sudo yum group install "Development Tools"; sudo yum install git gcc mesa-libGL-devel  # Fedora (CentOS, RHEL)
```

Note: If XCode command line tools are already installed, the command will result in an error, which is not a problem. 

Now that the necessary dependencies have been installed, you can go ahead with Step 2 of the installation:

```bash
git clone https://github.com/nasa/puma.git
cd puma; chmod +x installer.sh; ./installer.sh
```

After installation, open a new terminal and activate the environment with `conda activate puma`.

## Running PuMA

PuMA relies on a conda environment in order to manage its software dependencies and environment variables.
It is therefore important to always activate the environment before using any of PuMA's functionalities. 
Once the installation is complete, the PuMA GUI can be launched by running:

```bash
conda activate puma
pumaGUI
```

The pumapy python package can be used directly in a python session or script. As a minimal
example, the following builds a small layered material and computes its volume fraction and
its effective thermal conductivity across the layers (it runs in seconds):

```python
import pumapy as puma

# build a 30x30x30 domain made of two layers (materials 0 and 1)
ws = puma.Workspace.from_shape_value((30, 30, 30), 0)
ws[15:, :, :] = 1

# volume fraction of material 0
vf = puma.compute_volume_fraction(ws, cutoff=(0, 0))

# effective thermal conductivity along x (across the layers)
cond_map = puma.IsotropicConductivityMap()
cond_map.add_material((0, 0), 0.0257)  # material 0 (e.g. air)
cond_map.add_material((1, 1), 12)      # material 1 (e.g. solid)
k_eff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x')

# for this layered geometry, k_eff[0] recovers the analytic series average, about 0.051
```

You can follow the [jupyter notebook tutorials](https://github.com/nasa/puma/tree/main/tutorials), 
which show typical `pumapy` usage (the C++ examples are in `tutorials/cpp`). These can also be run directly in a browser through Binder.

## Citing PuMA
If you use PuMA in your research, please use the following BibTeX entries to cite it:

```BibTeX
For PuMA v3
@article{puma2021,
  title={Update 3.0 to “PuMA: The Porous Microstructure Analysis software”,(PII: S2352711018300281)},
  author={Ferguson, Joseph C and Semeraro, Federico and Thornton, John M and Panerai, Francesco and Borner, Arnaud and Mansour, Nagi N},
  journal={SoftwareX},
  volume={15},
  pages={100775},
  year={2021},
  publisher={Elsevier}
}

For PuMA v2
@article{puma2018,
  title={PuMA: The porous microstructure analysis software},
  author={Ferguson, Joseph C and Panerai, Francesco and Borner, Arnaud and Mansour, Nagi N},
  journal={SoftwareX},
  volume={7},
  pages={81--87},
  year={2018},
  publisher={Elsevier}
}
```

See the [publications](https://github.com/nasa/puma/blob/main/publications.md) file for a full list of papers on PuMA 
and its numerical methods.  

## Common errors and bug reporting
This is a list of the common errors encountered during the setup and how to solve them:

- If PuMA was partially installed but was interrupted, this can cause errors when trying to install the software. 
  To fix this, first uninstall it (`./install/uninstaller.sh` for a build from source, which also removes the puma
  environment; `conda remove -n puma --all` for the conda package), then repeat the installation procedure
- If an error "make: Warning: File ... has modification time ... s in the future" is displayed, 
  then run "sudo apt install ntp" (or equivalent for your distribution)

If any bugs are found, or if the software crashes for any reason, please open an issue at [this link](https://github.com/nasa/puma/issues)
and/or contact either of the authors mentioned below.

## Contributing to PuMA
Since PuMA is a free open-source code, any user is welcome to contribute or collaborate however they would like.
If you are interested in significant development for your research goals, please contact either of the authors mentioned 
below, either by email or on GitHub Discussions.

## Authors
Creator:  Joseph Ferguson
[joseph.c.ferguson@nasa.gov](mailto:joseph.c.ferguson@nasa.gov)

Maintainer:  Sergio Fraile Izquierdo
[sergio.fraile.izquierdo@nasa.gov](mailto:sergio.fraile.izquierdo@nasa.gov)

Contributors:
Federico Semeraro,
John M. Thornton,
Francesco Panerai,
Arnaud Borner,
Jeremie B. Meurisse,
Nagi N. Mansour

## Legal / License
Copyright @ 2017-2026 United States Government as represented by the Administrator of the National Aeronautics and Space Administration. All Rights Reserved.
This software may be used, reproduced, and provided to others only as permitted under the terms of the agreement under which it was acquired from the U.S. Government. Neither title to, nor ownership of, the software is hereby transferred. This notice shall remain on all copies of the software.
This file is available under the terms of the NASA Open Source Agreement (NOSA), and further subject to the additional disclaimer below:
Disclaimer:
THE SOFTWARE AND/OR TECHNICAL DATA ARE PROVIDED "AS IS" WITHOUT ANY WARRANTY OF ANY KIND, EITHER EXPRESSED, IMPLIED, OR STATUTORY, INCLUDING, BUT NOT LIMITED TO, ANY WARRANTY THAT THE SOFTWARE AND/OR TECHNICAL DATA WILL CONFORM TO SPECIFICATIONS, ANY IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, OR FREEDOM FROM INFRINGEMENT, ANY WARRANTY THAT THE SOFTWARE AND/OR TECHNICAL DATA WILL BE ERROR FREE, OR ANY WARRANTY THAT TECHNICAL DATA, IF PROVIDED, WILL CONFORM TO THE SOFTWARE. IN NO EVENT SHALL THE UNITED STATES GOVERNMENT, OR ITS CONTRACTORS OR SUBCONTRACTORS, BE LIABLE FOR ANY DAMAGES, INCLUDING, BUT NOT LIMITED TO, DIRECT, INDIRECT, SPECIAL OR CONSEQUENTIAL DAMAGES, ARISING OUT OF, RESULTING FROM, OR IN ANY WAY CONNECTED WITH THIS SOFTWARE AND/OR TECHNICAL DATA, WHETHER OR NOT BASED UPON WARRANTY, CONTRACT, TORT, OR OTHERWISE, WHETHER OR NOT INJURY WAS SUSTAINED BY PERSONS OR PROPERTY OR OTHERWISE, AND WHETHER OR NOT LOSS WAS SUSTAINED FROM, OR AROSE OUT OF THE RESULTS OF, OR USE OF, THE SOFTWARE AND/OR TECHNICAL DATA.
THE UNITED STATES GOVERNMENT DISCLAIMS ALL WARRANTIES AND LIABILITIES REGARDING THIRD PARTY COMPUTER SOFTWARE, DATA, OR DOCUMENTATION, IF SAID THIRD PARTY COMPUTER SOFTWARE, DATA, OR DOCUMENTATION IS PRESENT IN THE NASA SOFTWARE AND/OR TECHNICAL DATA, AND DISTRIBUTES IT "AS IS."
RECIPIENT AGREES TO WAIVE ANY AND ALL CLAIMS AGAINST THE UNITED STATES GOVERNMENT AND ITS CONTRACTORS AND SUBCONTRACTORS, AND SHALL INDEMNIFY AND HOLD HARMLESS THE UNITED STATES GOVERNMENT AND ITS CONTRACTORS AND SUBCONTRACTORS FOR ANY LIABILITIES, DEMANDS, DAMAGES, EXPENSES OR LOSSES THAT MAY ARISE FROM RECIPIENT'S USE OF THE SOFTWARE AND/OR TECHNICAL DATA, INCLUDING ANY DAMAGES FROM PRODUCTS BASED ON, OR RESULTING FROM, THE USE THEREOF.
IF RECIPIENT FURTHER RELEASES OR DISTRIBUTES THE NASA SOFTWARE AND/OR TECHNICAL DATA, RECIPIENT AGREES TO OBTAIN THIS IDENTICAL WAIVER OF CLAIMS, INDEMNIFICATION AND HOLD HARMLESS, AGREEMENT WITH ANY ENTITIES THAT ARE PROVIDED WITH THE SOFTWARE AND/OR TECHNICAL DATA.
