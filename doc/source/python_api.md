# Python API

<!-- every public name of pumapy and pumapy.experimental needs exactly one entry below (python/test/test_api_docs.py) -->

The public pumapy API: every function and class below is imported with `import pumapy as puma` and called as
`puma.<name>` (the experimental ones as `puma.experimental.<name>`). The solver implementations behind them
are documented in the module reference at the end.

## Workspace

```{eval-rst}
.. autoclass:: pumapy.Workspace
   :members:
```

## Input and output

```{eval-rst}
.. autofunction:: pumapy.import_3Dtiff

.. autofunction:: pumapy.import_vti

.. autofunction:: pumapy.import_bin

.. autofunction:: pumapy.import_weave_vtu

.. autofunction:: pumapy.import_scalar_field_from_chfem

.. autofunction:: pumapy.import_vector_field_from_chfem

.. autofunction:: pumapy.import_stress_field_from_chfem

.. autofunction:: pumapy.export_3Dtiff

.. autofunction:: pumapy.export_vti

.. autofunction:: pumapy.export_bin

.. autofunction:: pumapy.export_stl

.. autofunction:: pumapy.export_for_chfem

.. autofunction:: pumapy.export_weave_vtu
```

## Material generation

```{eval-rst}
.. autofunction:: pumapy.generate_random_fibers_isotropic

.. autofunction:: pumapy.generate_random_fibers_transverseisotropic

.. autofunction:: pumapy.generate_random_fibers_1D

.. autofunction:: pumapy.generate_random_fibers

.. autofunction:: pumapy.generate_random_spheres

.. autofunction:: pumapy.generate_sphere

.. autofunction:: pumapy.generate_cylinder_square_array

.. autofunction:: pumapy.generate_tpms
```

## Filters

```{eval-rst}
.. autofunction:: pumapy.filter_median

.. autofunction:: pumapy.filter_gaussian

.. autofunction:: pumapy.filter_mean

.. autofunction:: pumapy.filter_edt

.. autofunction:: pumapy.filter_erode

.. autofunction:: pumapy.filter_dilate

.. autofunction:: pumapy.filter_opening

.. autofunction:: pumapy.filter_closing
```

## Microstructure analysis

```{eval-rst}
.. autofunction:: pumapy.compute_volume_fraction

.. autofunction:: pumapy.compute_surface_area

.. autofunction:: pumapy.compute_mean_intercept_length

.. autofunction:: pumapy.compute_orientation_st

.. autofunction:: pumapy.compute_angular_differences
```

## Conductivity, tortuosity and permeability

```{eval-rst}
.. autoclass:: pumapy.IsotropicConductivityMap
   :members:
   :inherited-members:
   :exclude-members: error_check

.. autoclass:: pumapy.AnisotropicConductivityMap
   :members:
   :inherited-members:
   :exclude-members: error_check

.. autoclass:: pumapy.IsotropicConductivityBC
   :members:

.. autoclass:: pumapy.AnisotropicConductivityBC
   :members:

.. autofunction:: pumapy.compute_thermal_conductivity

.. autofunction:: pumapy.compute_electrical_conductivity

.. autofunction:: pumapy.compute_thermal_analysis

.. autofunction:: pumapy.compute_electrical_analysis

.. autofunction:: pumapy.plot_conductivity_fields

.. autofunction:: pumapy.export_conductivity_fields_vti

.. autofunction:: pumapy.compute_continuum_tortuosity

.. autofunction:: pumapy.compute_permeability
```

## Segmentation

```{eval-rst}
.. autofunction:: pumapy.identify_porespace

.. autofunction:: pumapy.fill_closed_pores
```

## Visualization

```{eval-rst}
.. autofunction:: pumapy.render_volume

.. autofunction:: pumapy.render_contour

.. autofunction:: pumapy.render_contour_multiphase

.. autofunction:: pumapy.render_orientation

.. autofunction:: pumapy.render_warp

.. autofunction:: pumapy.plot_slices

.. autofunction:: pumapy.compare_slices
```

## Utilities

```{eval-rst}
.. autofunction:: pumapy.path_to_example_file

.. autofunction:: pumapy.list_example_files

.. autofunction:: pumapy.estimate_max_memory

.. autofunction:: pumapy.set_random_seed

.. autoclass:: pumapy.Timer
   :members:
```

## Experimental

Less mature functionality, imported as `pumapy.experimental.<name>`.

```{eval-rst}
.. autoclass:: pumapy.experimental.ElasticityMap
   :members:
   :inherited-members:
   :exclude-members: error_check

.. autoclass:: pumapy.experimental.ElasticityBC
   :members:

.. autofunction:: pumapy.experimental.compute_elasticity

.. autofunction:: pumapy.experimental.compute_stress_analysis

.. autofunction:: pumapy.experimental.get_E_nu_from_elasticity

.. autofunction:: pumapy.experimental.remove_floating_components

.. autofunction:: pumapy.experimental.plot_elasticity_fields

.. autofunction:: pumapy.experimental.warp_elasticity_fields

.. autofunction:: pumapy.experimental.export_elasticity_fields_vti

.. autofunction:: pumapy.experimental.compute_radiation

.. autofunction:: pumapy.experimental.compute_radiation_axial

.. autofunction:: pumapy.experimental.generate_pitting

.. autofunction:: pumapy.experimental.import_sparta_implicit_surfaces

.. autofunction:: pumapy.experimental.export_sparta_implicit_surfaces
```

## Module reference

```{toctree}
:maxdepth: 2

python_api/pumapy.physics_models
```
