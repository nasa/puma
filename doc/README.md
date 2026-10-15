# Build the documentation locally (UNIX only)

The PuMA documentation is generated with Sphinx (MyST markdown pages, autodoc for the python docstrings and
nbsphinx for the tutorial notebooks) and built online by ReadTheDocs at every new commit to the puma main branch.
The build is configured by doc/source/conf.py, which is called by the Makefile: it copies the tutorial notebooks
next to the sources and generates the module reference of the solver internals. The layout of the website is
controlled by the doc/source/index.md file, and the public python API page by doc/source/python_api.md, where
every new public function or class needs an entry.

In order to compile the documentation locally, you need to install a new conda environment as:

    conda env create --file sphinx_env.yml
    conda activate sphinx_rtd
    make html

This creates the documentation inside the doc/build/html folder (just double click the index.html file to open it in a browser).
ReadTheDocs treats warnings as errors, so check a change with the same setting before committing it:

    make html SPHINXOPTS="-W --keep-going"

Finally, you can use "make clean" to clear previous builds and the generated sources.
