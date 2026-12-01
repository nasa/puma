"""
Further explained in publication:
Semeraro, F., Ferguson, J.C., Acin, M., Panerai, F. and Mansour, N.N., 2021.
Anisotropic analysis of fibrous and woven materials part 2: Computation of effective conductivity.
Computational Materials Science, 186, p.109956.
https://www.sciencedirect.com/science/article/abs/pii/S092702562030447X
"""
from pumapy.physics_models.finite_volume.isotropic_conductivity import IsotropicConductivity
from pumapy.physics_models.finite_volume.mpfa_conductivity import AnisotropicConductivity
from pumapy.physics_models.utils.property_maps import IsotropicConductivityMap, AnisotropicConductivityMap
from pumapy.physics_models.utils.boundary_conditions import IsotropicConductivityBC, AnisotropicConductivityBC
from pumapy.physics_models.finite_element.fe_conductivity import ConductivityFE
from pumapy.io.output import export_vti
from pumapy.utilities.generic_checks import normalize_side_bc
from pumapy.utilities.workspace import Workspace
from pumapy.utilities.logger import print_warning
import gc
import numpy as np
import pyvista as pv


def compute_thermal_conductivity(workspace, cond_map, direction, side_bc='p', tolerance=1e-5, maxiter=10000,
                                 solver_type=None, display_iter=True, method="fv", matrix_free=True,
                                 output_fields=True):
    """ Compute one column of the effective thermal conductivity tensor, or the whole tensor with direction='all'

        :param workspace: domain (at least 3x3x3 voxels with the FV solvers)
        :type workspace: pumapy.Workspace
        :param cond_map: thermal conductivity of each material phase.
            The map must cover every voxel. Axial/radial material definitions require workspace.orientation.
        :type cond_map: pumapy.IsotropicConductivityMap or pumapy.AnisotropicConductivityMap
        :param direction: loaded direction, 'x', 'y' or 'z', or 'all' to solve the three in turn (prescribed
            temperatures: see compute_thermal_analysis)
        :type direction: str
        :param side_bc: 'p' for a periodic cell, or 's' for two isothermal plates with insulated side faces.
            FE supports only 'p'
        :type side_bc: str
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver ('gmres' counts restart cycles of 20 iterations)
        :type maxiter: int
        :param solver_type: 'bicgstab', 'gmres' or 'direct' for any method; isotropic FV and FE also support 'cg'.
            None selects 'cg' for isotropic FV and FE, or 'bicgstab' for MPFA
        :type solver_type: str or None
        :param display_iter: display iteration progress
        :type display_iter: bool
        :param method: 'fv' selects isotropic FV for IsotropicConductivityMap or MPFA for
            AnisotropicConductivityMap; 'fv-mpfa' selects MPFA for either map; 'fe' selects FE
        :type method: str
        :param matrix_free: use the matrix-free operator (isotropic FV and FE solvers, iterative solvers only)
        :type matrix_free: bool
        :param output_fields: return T and q, or None in their place. With direction='all', False also saves the
            memory of keeping each direction's fields
        :type output_fields: bool
        :return: ``(keff, T, q)``:

            * keff: three entries of the loaded tensor column, e.g. (kxx, kyx, kzx) for 'x', in the units of the
              phase conductivities.
            * T: temperature field, shape (X, Y, Z), at the voxel centers with the FV solvers and at each voxel's
              lower corner node with FE.
            * q: flux field, shape (X, Y, Z, 3), with components (qx, qy, qz). q = +K grad(T), the opposite sign
              of the physical heat flux.

            With direction='all', keff is the whole tensor, shape (3, 3), and T and q are tuples of the fields for
            loading along x, y and z.
        :rtype: (list, numpy.ndarray, numpy.ndarray), or (numpy.ndarray, tuple, tuple) with direction='all'
        :raises ValueError: if the chosen method does not support solver_type
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        T and q correspond to a unit temperature drop along the loaded axis. With side_bc='p', T is a linear ramp
        plus a periodic fluctuation, defined up to a constant. With side_bc='s', the two loaded faces are held at 0
        and 1. These two problems generally differ on heterogeneous materials. The two boundary conditions can also
        give different results in a homogeneous material if the applied gradient drives flux across a side face.

        Use consistent units: with conductivity in W/(m K), temperature in K and workspace.voxel_length in m,
        q is in W/m^2. Values in zero-conductivity cells are not physical. With side_bc='s', the normal component
        of the isotropic FV q in a boundary voxel is the full flux through its inner face on the two loaded layers
        and half of it on the insulated faces (voxel values, not the flux through the exterior face).

        Non-convergence reported by the iterative solver raises an Exception. At high contrast, GMRES can converge
        slowly on periodic FV systems. In FE, BiCGSTAB can stall; prefer CG. FE 'direct' rejects nonzero singular or
        near-singular tensors; use 'cg' for those.

        See also plot_conductivity_fields and export_conductivity_fields_vti for plotting and exporting the fields
        of one direction (e.g. T[0] and q[0] with direction='all').

        :Example:

        A two-phase laminate loaded across its layers:

        >>> import numpy as np
        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((8, 6, 4), 1)
        >>> ws[4:, :, :] = 2
        >>> cond_map = puma.IsotropicConductivityMap()
        >>> cond_map.add_material((1, 1), 1)
        >>> cond_map.add_material((2, 2), 4)
        >>> keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(keff, [1.6, 0, 0]))  # harmonic mean of the two conductivities
        True
        >>> T.shape, q.shape
        ((8, 6, 4), (8, 6, 4, 3))

        The whole tensor of the same laminate, the layers conducting in parallel along y and z:

        >>> keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'all', display_iter=False)
        Running x direction
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(keff, np.diag([1.6, 2.5, 2.5])))
        True
        >>> len(T), T[1].shape
        (3, (8, 6, 4))

        A uniform anisotropic material with its conducting axis halfway between x and z:

        >>> ws = puma.Workspace.from_shape_value((6, 6, 6), 1, orientation=True)
        >>> ws.orientation[:] = [1 / np.sqrt(2), 0, 1 / np.sqrt(2)]
        >>> cond_map = puma.AnisotropicConductivityMap()
        >>> cond_map.add_material_to_orient((1, 1), 10, 1)
        >>> keff, T, q = puma.compute_thermal_conductivity(ws, cond_map, 'x', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(keff, [5.5, 0, 4.5]))
        True
        >>> keff_fe, T_fe, q_fe = puma.compute_thermal_conductivity(
        ...     ws, cond_map, 'x', method='fe', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(keff_fe, [5.5, 0, 4.5]))
        True
    """

    if not isinstance(direction, str) or direction.lower() not in ('x', 'y', 'z', 'all'):
        raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z' or 'all' "
                        "(for prescribed temperatures, use compute_thermal_analysis).")
    direction = direction.lower()

    if solver_type is None:
        # the isotropic FV and the FE systems are symmetric; MPFA's are not
        symmetric = method == 'fe' or (method == 'fv' and isinstance(cond_map, IsotropicConductivityMap))
        solver_type = 'cg' if symmetric else 'bicgstab'

    if method == "fv":
        if not isinstance(cond_map, (IsotropicConductivityMap, AnisotropicConductivityMap)):
            raise Exception("cond_map has to be an IsotropicConductivityMap or AnisotropicConductivityMap")
    elif method == "fv-mpfa":
        if isinstance(cond_map, IsotropicConductivityMap):
            print_warning("For isotropic materials, method='fv' is recommended for better performance.")
    elif method == "fe":
        if normalize_side_bc(side_bc) != 'p':
            raise Exception("FE conductivity solver only supports periodic boundary conditions "
                            "(side_bc='p'). Use method='fv' for symmetric BCs.")
        if isinstance(cond_map, IsotropicConductivityMap):
            print_warning("For isotropic materials, method='fv' is recommended for better performance.")
    else:
        raise Exception("The method can only be set as 'fv' (finite volume, isotropic or MPFA based on map type), "
                        "'fv-mpfa' (force MPFA), or 'fe' (finite element).")

    def solve_direction(loaded, estimate_directions):
        if method == "fe":
            solver = ConductivityFE(workspace, cond_map, loaded, tolerance, maxiter, solver_type, display_iter,
                                    matrix_free)
        elif method == "fv" and isinstance(cond_map, IsotropicConductivityMap):
            solver = IsotropicConductivity(workspace, cond_map, loaded, side_bc, None, tolerance, maxiter,
                                           solver_type, display_iter, matrix_free)
        else:
            solver = AnisotropicConductivity(workspace, cond_map, loaded, side_bc, None, tolerance, maxiter,
                                             solver_type, display_iter)
        solver.estimate_directions, solver.estimate_fields = estimate_directions, output_fields
        solver.error_check()

        solver.log_input()
        solver.compute()
        solver.log_output()
        if not output_fields:
            return solver.keff, None, None
        return solver.keff, solver.T, solver.q

    d = {'x': 'first', 'y': 'second', 'z': 'third'}
    if direction != 'all':
        keff, T, q = solve_direction(direction, 1)
        print('\nEffective conductivity tensor ({} column): \n{}\n'.format(d[direction], keff))
        return keff, T, q

    keff, T, q = np.zeros((3, 3)), [None] * 3, [None] * 3
    for i, loaded in enumerate('xyz'):
        print('Running {} direction'.format(loaded))
        column, T[i], q[i] = solve_direction(loaded, 3 if i == 0 else 0)
        print('\nEffective conductivity tensor ({} column): \n{}\n'.format(d[loaded], column))
        keff[:, i] = column
        gc.collect()  # solvers hold reference cycles: free this one before the next direction
    print('Effective conductivity tensor: \n{}\n'.format(keff))
    return keff, tuple(T), tuple(q)


def compute_electrical_conductivity(workspace, cond_map, direction, side_bc='p', tolerance=1e-5, maxiter=10000,
                                    solver_type=None, display_iter=True, method="fv", matrix_free=True,
                                    output_fields=True):
    """ Compute one column of the effective electrical conductivity tensor, or the whole tensor with direction='all'

        :param workspace: domain (at least 3x3x3 voxels with the FV solvers)
        :type workspace: pumapy.Workspace
        :param cond_map: electrical conductivity of each material phase.
            The map must cover every voxel. Axial/radial material definitions require workspace.orientation.
        :type cond_map: pumapy.IsotropicConductivityMap or pumapy.AnisotropicConductivityMap
        :param direction: loaded direction, 'x', 'y' or 'z', or 'all' to solve the three in turn (prescribed
            potentials: see compute_electrical_analysis)
        :type direction: str
        :param side_bc: 'p' for a periodic cell, or 's' for two equipotential electrodes with insulated side faces.
            FE supports only 'p'
        :type side_bc: str
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver ('gmres' counts restart cycles of 20 iterations)
        :type maxiter: int
        :param solver_type: 'bicgstab', 'gmres' or 'direct' for any method; isotropic FV and FE also support 'cg'.
            None selects 'cg' for isotropic FV and FE, or 'bicgstab' for MPFA
        :type solver_type: str or None
        :param display_iter: display iteration progress
        :type display_iter: bool
        :param method: 'fv' selects isotropic FV for IsotropicConductivityMap or MPFA for
            AnisotropicConductivityMap; 'fv-mpfa' selects MPFA for either map; 'fe' selects FE
        :type method: str
        :param matrix_free: use the matrix-free operator (isotropic FV and FE solvers, iterative solvers only)
        :type matrix_free: bool
        :param output_fields: return V and q, or None in their place. With direction='all', False also saves the
            memory of keeping each direction's fields
        :type output_fields: bool
        :return: ``(keff, V, q)``:

            * keff: three entries of the loaded tensor column, e.g. (sigma_xx, sigma_yx, sigma_zx) for 'x', in the
              units of the phase conductivities.
            * V: electric potential field, shape (X, Y, Z), at the voxel centers with the FV solvers and at each
              voxel's lower corner node with FE.
            * q: flux field, shape (X, Y, Z, 3), with components (qx, qy, qz). q = +sigma grad(V), the opposite
              sign of the physical current density.

            With direction='all', keff is the whole tensor, shape (3, 3), and V and q are tuples of the fields for
            loading along x, y and z.
        :rtype: (list, numpy.ndarray, numpy.ndarray), or (numpy.ndarray, tuple, tuple) with direction='all'
        :raises ValueError: if the chosen method does not support solver_type
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        V and q correspond to a unit potential drop along the loaded axis. With side_bc='p', V is a linear ramp
        plus a periodic fluctuation, defined up to a constant. With side_bc='s', the two loaded faces are held at 0
        and 1. These two problems generally differ on heterogeneous materials. The two boundary conditions can also
        give different results in a homogeneous material if the applied gradient drives flux across a side face.

        Use consistent units: with conductivity in S/m, potential in V and workspace.voxel_length in m, q is in
        A/m^2. Values in zero-conductivity cells are not physical. With side_bc='s', the normal component of the
        isotropic FV q in a boundary voxel is the full flux through its inner face on the two loaded layers and half
        of it on the insulated faces (voxel values, not the flux through the exterior face).

        Non-convergence reported by the iterative solver raises an Exception. At high contrast, GMRES can converge
        slowly on periodic FV systems. In FE, BiCGSTAB can stall; prefer CG. FE 'direct' rejects nonzero singular or
        near-singular tensors; use 'cg' for those.

        See also plot_conductivity_fields and export_conductivity_fields_vti for plotting and exporting the fields
        of one direction (e.g. V[0] and q[0] with direction='all').

        :Example:

        >>> import numpy as np
        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((8, 6, 4), 1)
        >>> cond_map = puma.IsotropicConductivityMap()
        >>> cond_map.add_material((1, 1), 5)
        >>> keff, V, q = puma.compute_electrical_conductivity(ws, cond_map, 'y', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(keff, [0, 5, 0]))
        True
        >>> V.shape, q.shape
        ((8, 6, 4), (8, 6, 4, 3))
    """
    if not isinstance(direction, str) or direction.lower() not in ('x', 'y', 'z', 'all'):
        raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z' or 'all' "
                        "(for prescribed potentials, use compute_electrical_analysis).")
    return compute_thermal_conductivity(workspace, cond_map, direction, side_bc, tolerance, maxiter, solver_type,
                                        display_iter, method, matrix_free, output_fields)


def compute_thermal_analysis(workspace, cond_map, prescribed_bc, side_bc='p', tolerance=1e-5, maxiter=10000,
                             solver_type=None, display_iter=True, matrix_free=True):
    """ Compute the temperature and flux fields under prescribed temperatures (FV)

        :param workspace: domain (at least 3x3x3 voxels)
        :type workspace: pumapy.Workspace
        :param cond_map: thermal conductivity of each material phase.
            The map must cover every voxel. Axial/radial material definitions require workspace.orientation.
        :type cond_map: pumapy.IsotropicConductivityMap or pumapy.AnisotropicConductivityMap
        :param prescribed_bc: fixed temperatures. An IsotropicConductivityBC holds voxel values and selects the
            isotropic FV solver, which requires an IsotropicConductivityMap. An AnisotropicConductivityBC holds
            boundary-face vertex values and selects MPFA
        :type prescribed_bc: pumapy.IsotropicConductivityBC or pumapy.AnisotropicConductivityBC
        :param side_bc: periodic ('p') or symmetric ('s', no heat flowing across them) domain faces. With an
            IsotropicConductivityBC, side_bc applies to all domain faces, prescribed voxels included; with an
            AnisotropicConductivityBC, only to the unset face vertices
        :type side_bc: str
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver ('gmres' counts restart cycles of 20 iterations)
        :type maxiter: int
        :param solver_type: 'bicgstab', 'gmres' or 'direct' for either solver; the isotropic FV solver also
            supports 'cg'. None selects 'cg' for the isotropic FV solver or 'bicgstab' for MPFA
        :type solver_type: str or None
        :param display_iter: display iteration progress
        :type display_iter: bool
        :param matrix_free: use the matrix-free operator (isotropic FV solver, iterative solvers only)
        :type matrix_free: bool
        :return: ``(T, q)``:

            * T: temperature field, shape (X, Y, Z).
            * q: flux field, shape (X, Y, Z, 3), with components (qx, qy, qz). q = +K grad(T), the opposite sign
              of the physical heat flux.
        :rtype: (numpy.ndarray, numpy.ndarray)
        :raises ValueError: if the chosen solver does not support solver_type
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        Returns the temperature and flux fields only: arbitrary prescribed temperatures do not, in general, define an
        effective conductivity. For the plate problem (the two faces of one axis held at 0 and 1, nothing else
        prescribed, side_bc='s'), use compute_thermal_conductivity along that axis with side_bc='s', which also
        returns the effective conductivity.

        Isotropic FV: values can be prescribed on any voxel, interior voxels included. With side_bc='s' the normal
        component of q in a boundary voxel is the full flux through its inner face for a prescribed voxel and half
        of it for a free one (voxel values, not the flux through the exterior face); with side_bc='p' the periodic
        seam also connects prescribed boundary voxels, so the q of prescribed voxel layers on two opposite faces
        includes the flux between them across the seam.

        Use consistent units: with conductivity in W/(m K), temperature in K and workspace.voxel_length in m,
        q is in W/m^2. Values in zero-conductivity cells are not physical. Non-convergence reported by the
        iterative solver raises an Exception.

        See also plot_conductivity_fields and export_conductivity_fields_vti for plotting and exporting the fields.

        :Example:

        The same two plates, 300 and 310, in both representations. The isotropic FV solver holds the first and last
        x voxel layers (voxel centers); MPFA holds the two x faces, half a voxel further out, so the profiles differ:

        >>> import numpy as np
        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((8, 6, 4), 1)
        >>> cond_map = puma.IsotropicConductivityMap()
        >>> cond_map.add_material((1, 1), 2)
        >>> bc = puma.IsotropicConductivityBC(ws)
        >>> bc.dirichlet[0] = 300  # first x voxel layer
        >>> bc.dirichlet[-1] = 310  # last x voxel layer
        >>> T, q = puma.compute_thermal_analysis(ws, cond_map, bc, side_bc='s', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(T[:, 0, 0], 300 + 10 * np.arange(8) / 7))  # linear between the two layers
        True
        >>> bc = puma.AnisotropicConductivityBC(ws)
        >>> bc.xfaces[0] = 300  # -x face
        >>> bc.xfaces[1] = 310  # +x face
        >>> T, q = puma.compute_thermal_analysis(ws, cond_map, bc, side_bc='s', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(T[:, 0, 0], 300 + 10 * (np.arange(8) + 0.5) / 8))  # linear between the two faces
        True

        A heater patch in place of the hot plate; the unset rest of that face follows side_bc ('s': insulated):

        >>> bc.xfaces[1] = np.nan
        >>> bc.xfaces[1, 2:5, 1:4] = 310  # 3 x 3 vertices: the corners of 2 x 2 boundary voxels
        >>> T, q = puma.compute_thermal_analysis(ws, cond_map, bc, side_bc='s', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(T.mean() < 305)  # less heat enters than through the full plate
        True
    """
    if isinstance(prescribed_bc, IsotropicConductivityBC):
        if not isinstance(cond_map, IsotropicConductivityMap):
            raise Exception("An IsotropicConductivityBC requires an IsotropicConductivityMap; use an "
                            "AnisotropicConductivityBC to solve with MPFA.")
        # the isotropic FV system is symmetric; MPFA's is not
        solver = IsotropicConductivity(workspace, cond_map, '', side_bc, prescribed_bc, tolerance, maxiter,
                                       'cg' if solver_type is None else solver_type, display_iter, matrix_free)
    elif isinstance(prescribed_bc, AnisotropicConductivityBC):
        if not isinstance(cond_map, (IsotropicConductivityMap, AnisotropicConductivityMap)):
            raise Exception("cond_map has to be an IsotropicConductivityMap or AnisotropicConductivityMap")
        solver = AnisotropicConductivity(workspace, cond_map, '', side_bc, prescribed_bc, tolerance, maxiter,
                                         'bicgstab' if solver_type is None else solver_type, display_iter)
    else:
        raise Exception("prescribed_bc has to be an IsotropicConductivityBC (isotropic FV solver) or an "
                        "AnisotropicConductivityBC (MPFA).")

    solver.error_check()

    solver.log_input()
    solver.compute()
    solver.log_output()
    return solver.T, solver.q


def compute_electrical_analysis(workspace, cond_map, prescribed_bc, side_bc='p', tolerance=1e-5, maxiter=10000,
                                solver_type=None, display_iter=True, matrix_free=True):
    """ Compute the potential and flux fields under prescribed electric potentials (FV)

        :param workspace: domain (at least 3x3x3 voxels)
        :type workspace: pumapy.Workspace
        :param cond_map: electrical conductivity of each material phase.
            The map must cover every voxel. Axial/radial material definitions require workspace.orientation.
        :type cond_map: pumapy.IsotropicConductivityMap or pumapy.AnisotropicConductivityMap
        :param prescribed_bc: fixed potentials. An IsotropicConductivityBC holds voxel values and selects the
            isotropic FV solver, which requires an IsotropicConductivityMap. An AnisotropicConductivityBC holds
            boundary-face vertex values and selects MPFA
        :type prescribed_bc: pumapy.IsotropicConductivityBC or pumapy.AnisotropicConductivityBC
        :param side_bc: periodic ('p') or symmetric ('s', no current flowing across them) domain faces. With an
            IsotropicConductivityBC, side_bc applies to all domain faces, prescribed voxels included; with an
            AnisotropicConductivityBC, only to the unset face vertices
        :type side_bc: str
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver ('gmres' counts restart cycles of 20 iterations)
        :type maxiter: int
        :param solver_type: 'bicgstab', 'gmres' or 'direct' for either solver; the isotropic FV solver also
            supports 'cg'. None selects 'cg' for the isotropic FV solver or 'bicgstab' for MPFA
        :type solver_type: str or None
        :param display_iter: display iteration progress
        :type display_iter: bool
        :param matrix_free: use the matrix-free operator (isotropic FV solver, iterative solvers only)
        :type matrix_free: bool
        :return: ``(V, q)``:

            * V: electric potential field, shape (X, Y, Z).
            * q: flux field, shape (X, Y, Z, 3), with components (qx, qy, qz). q = +sigma grad(V), the opposite
              sign of the physical current density.
        :rtype: (numpy.ndarray, numpy.ndarray)
        :raises ValueError: if the chosen solver does not support solver_type
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        Returns the potential and flux fields only: arbitrary prescribed potentials do not, in general, define an
        effective conductivity. For the electrode problem (the two faces of one axis held at 0 and 1, nothing else
        prescribed, side_bc='s'), use compute_electrical_conductivity along that axis with side_bc='s', which also
        returns the effective conductivity.

        Isotropic FV: values can be prescribed on any voxel, interior voxels included. With side_bc='s' the normal
        component of q in a boundary voxel is the full flux through its inner face for a prescribed voxel and half
        of it for a free one (voxel values, not the flux through the exterior face); with side_bc='p' the periodic
        seam also connects prescribed boundary voxels, so the q of prescribed voxel layers on two opposite faces
        includes the flux between them across the seam.

        Use consistent units: with conductivity in S/m, potential in V and workspace.voxel_length in m, q is in
        A/m^2. Values in zero-conductivity cells are not physical. Non-convergence reported by the iterative
        solver raises an Exception.

        See also plot_conductivity_fields and export_conductivity_fields_vti for plotting and exporting the fields.

        :Example:

        Electrodes on the two y faces of a uniform block:

        >>> import numpy as np
        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((8, 6, 4), 1)
        >>> cond_map = puma.IsotropicConductivityMap()
        >>> cond_map.add_material((1, 1), 5)
        >>> bc = puma.IsotropicConductivityBC(ws)
        >>> bc.dirichlet[:, 0] = 0
        >>> bc.dirichlet[:, -1] = 1
        >>> V, q = puma.compute_electrical_analysis(ws, cond_map, bc, side_bc='s', display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(V[0, :, 0], np.arange(6) / 5))  # linear between the electrodes
        True
    """
    return compute_thermal_analysis(workspace, cond_map, prescribed_bc, side_bc, tolerance, maxiter, solver_type,
                                    display_iter, matrix_free)


def export_conductivity_fields_vti(filepath, workspace, T, q):
    """ Export the workspace and the fields returned by the conductivity functions to a .vti file

        The file holds the cell arrays "ws" (the matrix, with "ws_orient" if the workspace has an orientation), "T"
        and "q_orient".

        :param filepath: path of the .vti file to write (the extension is added if missing)
        :type filepath: str
        :param workspace: domain
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param T: temperature (or potential) field (X, Y, Z)
        :type T: numpy.ndarray
        :param q: flux field (X, Y, Z, 3)
        :type q: numpy.ndarray
    """
    export_vti(filepath, {"ws": workspace, "T": T, "q": q})


def plot_conductivity_fields(workspace, T, q, show_cbar=True, show_edges=False, xy_view=False, rm_id=None, notebook=False):
    """ Plot the workspace and the fields returned by the conductivity functions

        :param workspace: domain
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param T: temperature (or potential) field (X, Y, Z)
        :type T: numpy.ndarray
        :param q: flux field (X, Y, Z, 3)
        :type q: numpy.ndarray
        :param show_cbar: show colorbar in each plot
        :type show_cbar: bool
        :param show_edges: show edges in mesh
        :type show_edges: bool
        :param xy_view: show plot aligned with xy plane
        :type xy_view: bool
        :param rm_id: grayscale value hidden from the field plots (e.g. the void phase)
        :type rm_id: float or None
        :param notebook: plotting interactively in a jupyter notebook
        :type notebook: bool
    """

    if isinstance(workspace, Workspace):
        ws = workspace.matrix.copy().astype(float)
    else:
        ws = workspace.copy().astype(float)

    T_cp = T.copy()
    q_cp = q.copy()
    if rm_id is not None:
        gas_mask = ws == rm_id
        T_cp[gas_mask] = np.nan
        q_cp[gas_mask] = np.nan

    grid = pv.ImageData()
    grid.dimensions = np.array(ws.shape) + 1
    grid['ws'] = ws.ravel(order='F')
    grid['T'] = T_cp.ravel(order='F')
    grid['|q|'] = np.linalg.norm(q_cp, axis=3).ravel(order='F')
    grid['qx'] = q_cp[:, :, :, 0].ravel(order='F')
    grid['qy'] = q_cp[:, :, :, 1].ravel(order='F')
    grid['qz'] = q_cp[:, :, :, 2].ravel(order='F')

    p = pv.Plotter(shape=(2, 3), notebook=notebook)

    plots = [['ws', 'T', '|q|'], ['qx', 'qy', 'qz']]
    for i in range(2):
        for j in range(3):
            p.subplot(i, j)

            f = grid.threshold(scalars=plots[i][j])

            p.add_mesh(f.copy(), scalars=plots[i][j], interpolate_before_map=False, show_edges=show_edges,
                       cmap='jet', show_scalar_bar=False, opacity=1)

            if show_cbar:
                p.add_scalar_bar(plots[i][j], interactive=False, vertical=True, color=(0, 0, 0), height=0.8, title_font_size=40)

            p.show_bounds(grid='front', location='outer', all_edges=True, color=(0, 0, 0))
            p.background_color = (255, 255, 255)
            p.add_axes(line_width=5, color=(0, 0, 0))

            if xy_view:
                p.view_xy()
    p.show()
