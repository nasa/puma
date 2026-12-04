#!/bin/bash
# Removes the build files of this checkout; conda environments are not touched.
cd "${0%/*}" || exit 1    # run from this directory
set -e  # exit when any command fails

# clean inside install folder
rm -rf ./cmake-build-release
rm -rf ./cmake-build-debug
rm -rf ./TexGen/bin
rm -f ./miniforge.sh
cd ..

# clean pumapy
rm -rf ./build ./dist ./python/*.egg-info

# clean GUI (not with make clean: the Makefile depends on the environment's qmake)
cd ./gui/build
rm -f ./*.o ./moc_*.cpp ./moc_predefs.h ./qrc_*.cpp ./ui_*.h
rm -f ./pumaGUI
rm -f ./Makefile
