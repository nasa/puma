#!/bin/bash
# Installs PuMA (C++ library, TexGen, pumapy, GUI) into a new "puma" conda environment,
# offering Miniforge if no conda is found. Supported: macOS and Linux, x86_64 and arm64/aarch64.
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

# install Miniforge (conda-forge only) if the user agrees when conda is missing
if ! [ -x "$(command -v conda)" ]; then
    echo "Conda was not found on PATH."
    echo "Install Miniforge to continue, or stop and install conda yourself."
    if ! read -r -p "Install Miniforge now? [y/N] " MINIFORGE_CONFIRM; then
        MINIFORGE_CONFIRM=n
    fi
    case "$MINIFORGE_CONFIRM" in
        [yY]|[yY][eE][sS]) ;;
        *) echo "PuMA installation stopped. Install conda, open a new terminal, and rerun ./installer.sh."
           exit 0;;
    esac

    while true; do
        if ! read -r -p "Miniforge installation directory [$HOME/miniforge3]: " MINIFORGE_PREFIX; then
            echo
            echo "PuMA installation stopped."
            exit 0
        fi
        MINIFORGE_PREFIX="${MINIFORGE_PREFIX:-$HOME/miniforge3}"
        case "$MINIFORGE_PREFIX" in
            "~") MINIFORGE_PREFIX="$HOME";;
            "~/"*) MINIFORGE_PREFIX="$HOME/${MINIFORGE_PREFIX#\~/}";;
        esac
        case "$MINIFORGE_PREFIX" in
            /*) ;;
            *) echo "Enter an absolute path or a path starting with ~/."
               continue;;
        esac
        if [ -e "$MINIFORGE_PREFIX" ] || [ -L "$MINIFORGE_PREFIX" ]; then
            echo "That path already exists. Choose a new directory, or press Ctrl-D to stop."
            continue
        fi
        break
    done

    require_curl Miniforge
    curl -fL "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$MINIFORGE_PLATFORM.sh" -o ./install/miniforge.sh
    chmod +x ./install/miniforge.sh
    ./install/miniforge.sh -b -p "$MINIFORGE_PREFIX"
    rm ./install/miniforge.sh
    eval "$("$MINIFORGE_PREFIX/bin/conda" shell.bash hook)"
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
if [ -L "$PUMA_PREFIX" ]; then
    echo "$PUMA_PREFIX is a symbolic link, not an environment to install into."
    echo "Remove the link (not the folder it points to), then rerun ./installer.sh."
    exit 1
fi
if [ -e "$PUMA_PREFIX" ]; then
    echo "A conda environment already exists at $PUMA_PREFIX."
    echo "Remove it with ./install/uninstaller.sh or 'conda remove -p \"$PUMA_PREFIX\" --all', then rerun ./installer.sh."
    exit 1
fi

echo "Creating puma conda environment at $PUMA_PREFIX."
require_curl micromamba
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
