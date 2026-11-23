#!/bin/bash
cd "${0%/*}" || exit 1    # run from this directory
eval "$(conda shell.bash hook)"

conda activate puma || exit 1  # never clean another environment

# clean inside install folder
rm -rf ./cmake-build-release
rm -rf ./cmake-build-debug
rm $CONDA_PREFIX/bin/puma*
rm $CONDA_PREFIX/lib/libPuMA*
rm $CONDA_PREFIX/lib/libTexGenCore*
rm -rf ./TexGen/bin
rm -f ./miniforge.sh
cd ..

# clean pumapy
python setup.py clean
python -m pip uninstall -y pumapy

# clean GUI
cd ./gui/build
make clean
rm -f ./*.o
rm -f ./pumaGUI
rm -f ./Makefile
