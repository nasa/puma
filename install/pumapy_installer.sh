#!/bin/bash
# Installs pumapy into the "puma" conda environment, creating it if needed.
# Supported: macOS and Linux, x86_64 and arm64/aarch64.
cd "${0%/*}" || exit 1    # run from this directory
set -e  # exit when any command fails
set -o pipefail  # a failed download in a pipeline also stops the script
eval "$(conda shell.bash hook)"

# platform name of the micromamba download
case "$(uname -s)/$(uname -m)" in
    Darwin/arm64)  MICROMAMBA_PLATFORM="osx-arm64";;
    Darwin/x86_64) MICROMAMBA_PLATFORM="osx-64";;
    Linux/aarch64) MICROMAMBA_PLATFORM="linux-aarch64";;
    Linux/x86_64)  MICROMAMBA_PLATFORM="linux-64";;
    *) echo "Unsupported system $(uname -s)/$(uname -m): PuMA can be installed on macOS and Linux, x86_64 or arm64/aarch64."; exit 1;;
esac

# create the puma env in the conda base's envs directory, where "conda activate puma" finds it
PUMA_PREFIX="$(conda info --base)/envs/puma"
if [ ! -d "$PUMA_PREFIX" ]; then
    echo "Creating puma conda environment."
    if ! [ -x "$(command -v curl)" ]; then
        echo "curl is required to download micromamba, please install it first."
        exit 1
    fi
    curl -fsSL "https://micro.mamba.pm/api/micromamba/$MICROMAMBA_PLATFORM/latest" | tar -xvj bin/micromamba
    mv bin/micromamba . && rmdir bin
    # python 3.12: newest version with a Qt 5 stack (needed by the GUI) on all supported platforms
    # macOS: libcxx from 23.1.5 can lack symbols that VTK's jsoncpp 1.9.5 needs
    PLATFORM_SPECS=()
    if [ "$(uname)" == "Darwin" ]; then
        PLATFORM_SPECS=("libcxx<23.1.5")
    fi
    # flat repodata: micromamba's sharded repodata downloads can stall for minutes
    MAMBA_USE_SHARDED_REPODATA=false ./micromamba create -p "$PUMA_PREFIX" python=3.12 "numpy>=1.23" scikit-image "scipy>=1.14" matplotlib "pyvista>=0.40,<0.47" fftw eigen llvm-openmp cmake "qt>=5.15.4" swig pip cython scikit-umfpack jupyterlab ipympl trame trame-vtk trame-vuetify jupyter-server-proxy nest-asyncio "${PLATFORM_SPECS[@]}" -c conda-forge -y
fi

# this env activation only lasts inside bash script
conda activate "$PUMA_PREFIX"

# this is to fix a bug with OpenGL on MacOS Big Sur
PY_VERSION="$(python -c 'import sys; print(sys.version_info[1])')"
if [ "$(uname)" == "Darwin" ]; then
    if [ -f "$CONDA_PREFIX"/lib/python3.$PY_VERSION/site-packages/OpenGL/platform/ctypesloader.py ]; then
        sed -i '' 's/util.find_library( name )/"\/System\/Library\/Frameworks\/{}.framework\/{}".format(name,name)/g' "$CONDA_PREFIX"/lib/python3.$PY_VERSION/site-packages/OpenGL/platform/ctypesloader.py
    fi
fi


# install pumapy
cd ..
python -m pip install .
python -c "import pumapy"  # this line is to fully install pumapy (cython)
