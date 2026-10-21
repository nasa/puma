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
from pumapy.physics_models.finite_element.fe_conductivity import ConductivityFE
from pumapy.io.output import export_vti
from pumapy.utilities.workspace import Workspace
from pumapy.utilities.logger import print_warning
import numpy as np
import pyvista as pv


def compute_thermal_conductivity(workspace, cond_map, direction, side_bc='p', prescribed_bc=None, tolerance=1e-5,
                                 maxiter=10000, solver_type=None, display_iter=True, method="fv", matrix_free=True):
    """ Compute one column of the effective thermal conductivity tensor

        :param workspace: domain (at least 3x3x3 voxels with the FV solvers)
        :type workspace: pumapy.Workspace
        :param cond_map: thermal conductivity of each material phase (zero is allowed except with MPFA).
            The map must cover every voxel. Axial/radial material definitions require workspace.orientation.
        :type cond_map: pumapy.IsotropicConductivityMap or pumapy.AnisotropicConductivityMap
        :param direction: loaded direction, 'x', 'y' or 'z'; '' solves with prescribed_bc instead
        :type direction: string
        :param side_bc: 'p' for a periodic cell, or 's' for two isothermal plates with insulated side faces.
            FE supports only 'p'; prescribed-mode conditions are described below
        :type side_bc: string
        :param prescribed_bc: fixed temperatures for direction='' (FV only): IsotropicConductivityBC for the
            isotropic FV solver, or AnisotropicConductivityBC for MPFA. Ignored when a direction is specified
        :type prescribed_bc: pumapy.IsotropicConductivityBC or pumapy.AnisotropicConductivityBC or None
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver
        :type maxiter: int
        :param solver_type: 'bicgstab', 'gmres' or 'direct' for any method; isotropic FV and FE also support 'cg',
            and FE supports 'minres'. None selects 'cg' for isotropic FV and FE, or 'bicgstab' for MPFA
        :type solver_type: string or None
        :param display_iter: display iterations and residual
        :type display_iter: bool
        :param method: 'fv' selects isotropic FV for IsotropicConductivityMap or MPFA for
            AnisotropicConductivityMap; 'fv-mpfa' selects MPFA for either map; 'fe' selects FE
        :type method: string
        :param matrix_free: use the matrix-free operator (isotropic FV and FE solvers, iterative solvers only)
        :type matrix_free: bool
        :return: ``(keff, T, q)``:

            * keff: three entries of the loaded tensor column, e.g. (kxx, kyx, kzx) for 'x', in the units of the
              phase conductivities. In prescribed mode, use only T and q; keff is not, in general, an effective
              property.
            * T: temperature field, shape (X, Y, Z).
            * q: flux field, shape (X, Y, Z, 3), with components (qx, qy, qz). q = +K grad(T), the opposite sign
              of the physical heat flux.
        :rtype: (list, numpy.ndarray, numpy.ndarray)
        :raises ValueError: if the chosen method does not support solver_type
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        For direction 'x', 'y' or 'z', T and q correspond to a unit temperature drop along that axis. With
        side_bc='p', T is a linear ramp plus a periodic fluctuation, defined up to a constant. With side_bc='s',
        the two loaded faces are held at 0 and 1. These two problems generally differ on heterogeneous materials.

        With direction='', T and q follow prescribed_bc. Isotropic FV fixes voxel-center values, including
        interior voxels. Its domain faces are insulated under 's' or periodic under 'p'; the periodic seam also
        connects prescribed boundary voxels. MPFA fixes boundary-face values and uses side_bc only where values
        are unset. Neither route normalizes keff by the prescribed temperature difference, so use only the fields.

        Use consistent units: with conductivity in W/(m K), temperature in K and workspace.voxel_length in m,
        q is in W/m^2. Values in zero-conductivity cells are not physical. With side_bc='s', the isotropic FV flux
        normal to each boundary is zero in its boundary voxel layer: leave that layer out when averaging that
        component.

        Non-convergence reported by the iterative solver raises an Exception. At high contrast, MINRES can stop
        far from the solution and GMRES can converge slowly on periodic FV systems. In FE, BiCGSTAB can stall;
        prefer CG. FE 'direct' rejects nonzero singular or near-singular tensors; use 'cg' for those.

        See also plot_conductivity_fields and export_conductivity_fields_vti for plotting and exporting the fields.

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

        For prescribed temperatures, discard keff and use the fields:

        >>> ws = puma.Workspace.from_shape_value((8, 6, 4), 1)
        >>> cond_map = puma.IsotropicConductivityMap()
        >>> cond_map.add_material((1, 1), 2)
        >>> bc = puma.IsotropicConductivityBC(ws)
        >>> bc.dirichlet[0] = 300
        >>> bc.dirichlet[-1] = 310
        >>> _, T, q = puma.compute_thermal_conductivity(
        ...     ws, cond_map, '', side_bc='s', prescribed_bc=bc, display_iter=False)
        Approximate memory requirement for simulation...
        >>> bool(np.allclose(T[0], 300) and np.allclose(T[-1], 310))
        True
    """

    if not isinstance(direction, str):
        raise Exception("direction must be a string ('x', 'y', 'z', or '' for prescribed_bc).")
    direction = direction.lower()

    if solver_type is None:
        # the isotropic FV and the FE systems are symmetric; MPFA's are not
        symmetric = method == 'fe' or (method == 'fv' and isinstance(cond_map, IsotropicConductivityMap))
        solver_type = 'cg' if symmetric else 'bicgstab'

    if method == "fv":
        if isinstance(cond_map, IsotropicConductivityMap):
            solver = IsotropicConductivity(workspace, cond_map, direction, side_bc, prescribed_bc, tolerance, maxiter,
                                           solver_type, display_iter, matrix_free)
        elif isinstance(cond_map, AnisotropicConductivityMap):
            solver = AnisotropicConductivity(workspace, cond_map, direction, side_bc, prescribed_bc, tolerance, maxiter,
                                             solver_type, display_iter)
        else:
            raise Exception("cond_map has to be an IsotropicConductivityMap or AnisotropicConductivityMap")
    elif method == "fv-mpfa":
        if isinstance(cond_map, IsotropicConductivityMap):
            print_warning("For isotropic materials, method='fv' is recommended for better performance.")
        solver = AnisotropicConductivity(workspace, cond_map, direction, side_bc, prescribed_bc, tolerance, maxiter,
                                         solver_type, display_iter)
    elif method == "fe":
        if side_bc.lower() not in ['p', 'periodic']:
            raise Exception("FE conductivity solver only supports periodic boundary conditions "
                            "(side_bc='p'). Use method='fv' for symmetric BCs.")
        if isinstance(cond_map, IsotropicConductivityMap):
            print_warning("For isotropic materials, method='fv' is recommended for better performance.")
        solver = ConductivityFE(workspace, cond_map, direction, tolerance, maxiter, solver_type, display_iter, matrix_free)
    else:
        raise Exception("The method can only be set as 'fv' (finite volume, isotropic or MPFA based on map type), "
                        "'fv-mpfa' (force MPFA), or 'fe' (Q1 EBE finite element).")

    solver.error_check()

    solver.log_input()
    solver.compute()
    solver.log_output()

    if direction != '':
        d = {'x': 'first', 'y': 'second', 'z': 'third'}
        print(f'\nEffective conductivity tensor ({d[solver.direction]} column): \n{solver.keff}\n')
    return solver.keff, solver.T, solver.q


def compute_electrical_conductivity(workspace, cond_map, direction, side_bc='p', prescribed_bc=None, tolerance=1e-5,
                                    maxiter=10000, solver_type=None, display_iter=True, method="fv", matrix_free=True):
    """ Compute one column of the effective electrical conductivity tensor

        :param workspace: domain (at least 3x3x3 voxels with the FV solvers)
        :type workspace: pumapy.Workspace
        :param cond_map: electrical conductivity of each material phase (zero is allowed except with MPFA).
            The map must cover every voxel. Axial/radial material definitions require workspace.orientation.
        :type cond_map: pumapy.IsotropicConductivityMap or pumapy.AnisotropicConductivityMap
        :param direction: loaded direction, 'x', 'y' or 'z'; '' solves with prescribed_bc instead
        :type direction: string
        :param side_bc: 'p' for a periodic cell, or 's' for two equipotential electrodes with insulated side faces.
            FE supports only 'p'; prescribed-mode conditions are described below
        :type side_bc: string
        :param prescribed_bc: fixed potentials for direction='' (FV only): IsotropicConductivityBC for the
            isotropic FV solver, or AnisotropicConductivityBC for MPFA. Ignored when a direction is specified
        :type prescribed_bc: pumapy.IsotropicConductivityBC or pumapy.AnisotropicConductivityBC or None
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver
        :type maxiter: int
        :param solver_type: 'bicgstab', 'gmres' or 'direct' for any method; isotropic FV and FE also support 'cg',
            and FE supports 'minres'. None selects 'cg' for isotropic FV and FE, or 'bicgstab' for MPFA
        :type solver_type: string or None
        :param display_iter: display iterations and residual
        :type display_iter: bool
        :param method: 'fv' selects isotropic FV for IsotropicConductivityMap or MPFA for
            AnisotropicConductivityMap; 'fv-mpfa' selects MPFA for either map; 'fe' selects FE
        :type method: string
        :param matrix_free: use the matrix-free operator (isotropic FV and FE solvers, iterative solvers only)
        :type matrix_free: bool
        :return: ``(keff, V, q)``:

            * keff: three entries of the loaded tensor column, e.g. (sigma_xx, sigma_yx, sigma_zx) for 'x', in the
              units of the phase conductivities. In prescribed mode, use only V and q; keff is not, in general,
              an effective property.
            * V: electric potential field, shape (X, Y, Z).
            * q: flux field, shape (X, Y, Z, 3), with components (qx, qy, qz). q = +sigma grad(V), the opposite
              sign of the physical current density.
        :rtype: (list, numpy.ndarray, numpy.ndarray)
        :raises ValueError: if the chosen method does not support solver_type
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        For direction 'x', 'y' or 'z', V and q correspond to a unit potential drop along that axis. With
        side_bc='p', V is a linear ramp plus a periodic fluctuation, defined up to a constant. With side_bc='s',
        the two loaded faces are held at 0 and 1. These two problems generally differ on heterogeneous materials.

        With direction='', V and q follow prescribed_bc. Isotropic FV fixes voxel-center values, including
        interior voxels. Its domain faces are insulated under 's' or periodic under 'p'; the periodic seam also
        connects prescribed boundary voxels. MPFA fixes boundary-face values and uses side_bc only where values
        are unset. Neither route normalizes keff by the prescribed potential difference, so use only the fields.

        Use consistent units: with conductivity in S/m, potential in V and workspace.voxel_length in m, q is in
        A/m^2. Values in zero-conductivity cells are not physical. With side_bc='s', the isotropic FV flux normal
        to each boundary is zero in its boundary voxel layer: leave that layer out when averaging that component.

        Non-convergence reported by the iterative solver raises an Exception. At high contrast, MINRES can stop
        far from the solution and GMRES can converge slowly on periodic FV systems. In FE, BiCGSTAB can stall;
        prefer CG. FE 'direct' rejects nonzero singular or near-singular tensors; use 'cg' for those.

        See also plot_conductivity_fields and export_conductivity_fields_vti for plotting and exporting the fields.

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
    return compute_thermal_conductivity(workspace, cond_map, direction, side_bc, prescribed_bc, tolerance, maxiter,
                                        solver_type, display_iter, method, matrix_free)


def export_conductivity_fields_vti(filepath, workspace, T, q):
    """ Export the workspace and the fields returned by the conductivity functions to a .vti file

        :param filepath: path of the .vti file to write (the extension is added if missing)
        :type filepath: string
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
