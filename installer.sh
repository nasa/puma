#!/bin/bash
# Installs PuMA (C++ library, TexGen, pumapy, GUI) into a "puma" conda environment, creating it if needed
# and installing Miniforge first if no conda is found. Supported: macOS and Linux, x86_64 and arm64/aarch64.
cd "${0%/*}" || exit 1    # run from this directory
set -e  # exit when any command fails
set -o pipefail  # a failed download in a pipeline also stops the script

# platform names of the Miniforge and micromamba downloads
case "$(uname -s)/$(uname -m)" in
    Darwin/arm64)  MINIFORGE_PLATFORM="MacOSX-arm64";  MICROMAMBA_PLATFORM="osx-arm64";;
    Darwin/x86_64) MINIFORGE_PLATFORM="MacOSX-x86_64"; MICROMAMBA_PLATFORM="osx-64";;
    Linux/aarch64) MINIFORGE_PLATFORM="Linux-aarch64"; MICROMAMBA_PLATFORM="linux-aarch64";;
    Linux/x86_64)  MINIFORGE_PLATFORM="Linux-x86_64";  MICROMAMBA_PLATFORM="linux-64";;
    *) echo "Unsupported system $(uname -s)/$(uname -m): PuMA can be installed on macOS and Linux, x86_64 or arm64/aarch64."; exit 1;;
esac

require_curl() {
    if ! [ -x "$(command -v curl)" ]; then
        echo "curl is required to download $1, please install it first."
        exit 1
    fi
}

# install Miniforge (conda-forge only) if no conda is found
if ! [ -x "$(command -v conda)" ]; then
    require_curl Miniforge
    curl -fL "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$MINIFORGE_PLATFORM.sh" -o ./install/miniforge.sh
    chmod +x ./install/miniforge.sh
    ./install/miniforge.sh -b -p "$HOME/miniforge3"
    rm ./install/miniforge.sh
    eval "$("$HOME/miniforge3/bin/conda" shell.bash hook)"
    # initialize the user's login shell (a bare "conda init" only does bash)
    case "${SHELL##*/}" in
        bash|zsh|fish|tcsh|xonsh) conda init "${SHELL##*/}";;
        *) conda init bash;;
    esac
fi

cd install
eval "$(conda shell.bash hook)"

echo "  _______  _______  _______  _______"
echo " ____                   ______       "
echo "/\  _\`\         /'\_/\`\/\  _  \      "
echo "\ \ \L\ \__  __/\      \ \ \L\ \     "
echo " \ \ ,__/\ \/\ \ \ \__\ \ \  __ \    "
echo "  \ \ \/\ \ \_\ \ \ \_/\ \ \ \/\ \   "
echo "   \ \_\ \ \____/\ \_\\ \_\ \_\ \_\  "
echo "    \/_/  \/___/  \/_/ \/_/\/_/\/_/  "
echo " _______  _______  _______  _______  "                          
                    

# create the puma env in the conda base's envs directory, where "conda activate puma" finds it
PUMA_PREFIX="$(conda info --base)/envs/puma"
if [ ! -d "$PUMA_PREFIX" ]; then
    echo "Creating puma conda environment."
    require_curl micromamba
    curl -fsSL "https://micro.mamba.pm/api/micromamba/$MICROMAMBA_PLATFORM/latest" | tar -xvj bin/micromamba
    mv bin/micromamba . && rmdir bin

    # python 3.12: newest version with a Qt 5 stack (needed by the GUI) on all supported platforms
    if [ "$(uname)" == "Darwin" ]; then
            ./micromamba create -p "$PUMA_PREFIX" python=3.12 "numpy>=1.23" scikit-image "scipy>=1.14" matplotlib pyvista fftw eigen llvm-openmp cmake qt swig pip cython scikit-umfpack jupyterlab ipympl trame trame-vtk trame-vuetify jupyter-server-proxy -c conda-forge -y
    else
            ./micromamba create -p "$PUMA_PREFIX" python=3.12 "numpy>=1.23" scikit-image "scipy>=1.14" matplotlib pyvista fftw eigen llvm-openmp cmake "qt>=5.15.4" swig pip cython scikit-umfpack jupyterlab ipympl trame trame-vtk trame-vuetify jupyter-server-proxy -c conda-forge -y
    fi
fi

####### PUMA C++ INSTALLATION ######
echo -e "\nStarting PuMA installation.\n"
chmod +x ./puma_installer.sh
./puma_installer.sh

###### TEXGEN INSTALLATION ######
echo -e "\nStarting texgen installation.\n"
chmod +x ./texgen_installer.sh
./texgen_installer.sh

###### PUMAPY INSTALLATION ######
echo -e "\nStarting pumapy installation.\n"
chmod +x ./pumapy_installer.sh
./pumapy_installer.sh

###### PUMA GUI INSTALLATION ######
echo -e "\nStarting GUI installation."
chmod +x ./gui_installer.sh
./gui_installer.sh

echo -e "\nThe PuMA C++ library, pumapy package and pumaGUI successfully installed."
echo -e "To use any of them, remember to first run 'conda activate puma'"
echo -e "It is recommended to open a new shell session in order for the changes to have effect."
