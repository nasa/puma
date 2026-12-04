#!/bin/bash
# Removes the puma environment created by installer.sh and the build files of this checkout.
cd "${0%/*}" || exit 1    # run from this directory
set -e  # exit when any command fails
eval "$(conda shell.bash hook)"

# same environment path as installer.sh
PUMA_PREFIX="$(conda info --base)/envs/puma"
if [ -L "$PUMA_PREFIX" ]; then
    echo "$PUMA_PREFIX is a symbolic link: nothing was removed."
    exit 1
fi

./cleanAll.sh

if [ ! -e "$PUMA_PREFIX" ]; then
    echo "No environment found at $PUMA_PREFIX."
    exit 0
fi
conda deactivate
# --yes also confirms the removal of files not installed by conda
conda remove -p "$PUMA_PREFIX" --all --yes
if [ -e "$PUMA_PREFIX" ]; then
    echo "Could not remove $PUMA_PREFIX: delete it manually before rerunning ./installer.sh."
    exit 1
fi
echo "Removed $PUMA_PREFIX."
