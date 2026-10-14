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
    """ Compute the thermal conductivity

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param cond_map: local constituents thermal conductivities
        :type cond_map: IsotropicConductivityMap or AnisotropicConductivityMap
        :param direction: direction for solve ('x','y','z', or '' for prescribed_bc). If provided, prescribed_bc is ignored
        :type direction: string
        :param side_bc: side boundary conditions can be symmetric ('s') or periodic ('p'). Only periodic available when
            method='fe'. For the finite volume solvers' direction mode the two values select different loading ensembles: 'p' computes
            the affine-periodic effective conductivity (the fully periodic cell driven by the average gradient of the
            requested direction, comparable to method='fe'), while 's' computes the plate sandwich response
            (temperature-loaded faces with symmetric side faces). Heterogeneous results legitimately differ between
            the two ensembles.
        :type side_bc: string
        :param prescribed_bc: object holding dirichlet BC, only available for isotropic or MPFA implementations.
            Need to set direction='' in order to provide it. When prescribed_bc is provided, keff is not printed but it is
            computed as if direction=='x' for testing purposes. AnisotropicConductivityBC values are supplied on the
            boundary-face vertex grids (xfaces has shape (2, Y+1, Z+1), analogously for y/z); MPFA interpolates the
            samples to its sub-face continuity points, and unset (np.nan) vertices keep the side_bc closure
            (zero-normal-flux symmetry under 's', periodic wrap under 'p'), so with every face fully prescribed
            the result is independent of side_bc. IsotropicConductivityBC values are voxel-centered and unset
            (np.inf) voxels remain ordinary unknowns solved by the PDE. At least one value must be set.
        :type prescribed_bc: pumapy.IsotropicConductivityBC or pumapy.AnisotropicConductivityBC or None
        :param tolerance: tolerance for iterative solver
        :type tolerance: float
        :param maxiter: maximum Iterations for solver
        :type maxiter: int
        :param solver_type: solver type (default: 'cg' for method='fe', 'bicgstab' for method='fv').
            Options: 'cg', 'bicgstab', 'gmres', 'minres', 'direct'. Not every method supports every
            solver: MPFA (anisotropic maps or method='fv-mpfa') supports only 'bicgstab', 'gmres' and
            'direct', and 'minres' is method='fe' only; an unsupported request raises a ValueError.
            Avoid 'minres' for high-contrast materials (>100:1): its backward-error convergence criterion
            can give inaccurate results for ill-conditioned systems. Avoid 'bicgstab' for method='fe':
            it can fail or converge very slowly, especially with matrix_free=True. For the finite volume
            solvers at high material contrast prefer 'bicgstab': restarted 'gmres' can converge very
            slowly on the periodic systems
        :type solver_type: string
        :param display_iter: display iterations and residual
        :type display_iter: bool
        :param method: whether to use finite volume solver ('fv', either isotropic solver if IsotropicConductivityMap
            is passed, or mpfa if AnisotropicConductivityMap), mpfa for either map ('fv-mpfa') or finite element
            Q1-Q1 EBE solver ('fe'). For large domains with anisotropic or oriented materials 'fe' (matrix-free by
            default) is the low-memory choice: the estimated additional peak memory at 300^3 is 8.9 GB, against
            25 GB for mpfa
        :type method: string
        :param matrix_free: if True, then use matrix-free method if possible (only available for fv isotropic solver or
            for fe solver when the solver type is not 'direct')
        :type matrix_free: bool
        :return: thermal conductivity, temperature field, flux
        :rtype: ((float, float, float), numpy.ndarray, numpy.ndarray)

        In direction mode, all methods return the total temperature (affine
        ramp plus periodic fluctuation) and the flux for a unit temperature
        drop across the loaded axis. The returned flux is q = +K grad(T),
        the negative of the Fourier heat flux. Gauges and sample points differ
        between methods (FE zero-mean nodal, finite volume pinned-cell
        cell-centered), so compare fields up to an additive constant;
        fluxes are gauge invariant. Values in zero-conductivity cells are
        nonphysical. With side_bc='s', the isotropic finite volume solver
        returns zeros in the flux field on the two loaded boundary planes:
        this limits the returned field only (keff is unaffected), so leave
        those planes out of field averages. The FE 'direct' solve rejects
        singular or numerically near-singular conductivity tensors; use 'cg'
        for those.

        :Example:

        >>> import pumapy as puma
        >>> ws_fiberform = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
        Importing .../200_fiberform.tif ... Done
        >>> ws_fiberform.rescale(0.5, segmented=False)
        Rescaled workspace size: (100, 100, 100)
        >>> # Conductivity with Isotropic local phases
        >>> cond_map = puma.IsotropicConductivityMap()
        >>> cond_map.add_material((0, 89), 0.0257)
        >>> cond_map.add_material((90, 255), 12)
        >>> k_eff_x, T_x, q_x = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'x', 's', matrix_free=True)
        Approximate memory requirement for simulation...
        >>> # Conductivity with Anisotropic local phases
        >>> puma.compute_orientation_st(ws_fiberform, cutoff=(90, 255))
        First gradient computation...
        >>> cond_map = puma.AnisotropicConductivityMap()
        >>> # conductivity of the void phase to be 0.0257 (air at STP)
        >>> cond_map.add_isotropic_material((0, 89), 0.0257)
        >>> # axial fiber conductivity of 12, radial fiber conductivity of 0.7
        >>> cond_map.add_material_to_orient((90, 255), 12., 0.7)
        >>> k_eff_z, T_z, q_z = puma.compute_thermal_conductivity(ws_fiberform, cond_map, 'z', 's')  # method='fe' for finite element
        Approximate memory requirement for simulation...
        >>> # puma.plot_conductivity_fields(ws_fiberform, T_z, q_z)  # to visualize fields
        >>> # puma.export_conductivity_fields_vti("path/to/folder/fields", ws_fiberform, T_z, q_z)  # to export fields
    """

    if not isinstance(direction, str):
        raise Exception("direction must be a string ('x', 'y', 'z', or '' for prescribed_bc).")
    direction = direction.lower()

    if solver_type is None:
        solver_type = 'cg' if method == 'fe' else 'bicgstab'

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
                        "'fv-mpfa' (force MPFA), or 'fe' (Q1-Q1 EBE finite element).")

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
    """ Compute the electrical conductivity

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param cond_map: local constituents electrical conductivities
        :type cond_map: IsotropicConductivityMap or AnisotropicConductivityMap
        :param direction: direction for solve ('x','y','z', or '' for prescribed_bc). If provided, prescribed_bc is ignored
        :type direction: string
        :param side_bc: side boundary conditions can be symmetric ('s') or periodic ('p'). Only periodic available when
            method='fe'. For the finite volume solvers' direction mode the two values select different loading ensembles: 'p' computes
            the affine-periodic effective conductivity (the fully periodic cell driven by the average gradient of the
            requested direction, comparable to method='fe'), while 's' computes the plate sandwich response
            (potential-loaded electrode faces with symmetric side faces). Heterogeneous results legitimately differ
            between the two ensembles.
        :type side_bc: string
        :param prescribed_bc: object holding dirichlet BC, only available for isotropic or MPFA implementations.
            Need to set direction='' in order to provide it. When prescribed_bc is provided, keff is not printed but it is
            computed as if direction=='x' for testing purposes. AnisotropicConductivityBC values are supplied on the
            boundary-face vertex grids (xfaces has shape (2, Y+1, Z+1), analogously for y/z); MPFA interpolates the
            samples to its sub-face continuity points, and unset (np.nan) vertices keep the side_bc closure
            (zero-normal-flux symmetry under 's', periodic wrap under 'p'), so with every face fully prescribed
            the result is independent of side_bc. IsotropicConductivityBC values are voxel-centered and unset
            (np.inf) voxels remain ordinary unknowns solved by the PDE. At least one value must be set.
        :type prescribed_bc: pumapy.IsotropicConductivityBC or pumapy.AnisotropicConductivityBC or None
        :param tolerance: tolerance for iterative solver
        :type tolerance: float
        :param maxiter: maximum Iterations for solver
        :type maxiter: int
        :param solver_type: solver type (default: 'cg' for method='fe', 'bicgstab' for method='fv').
            Options: 'cg', 'bicgstab', 'gmres', 'minres', 'direct'. Not every method supports every
            solver: MPFA (anisotropic maps or method='fv-mpfa') supports only 'bicgstab', 'gmres' and
            'direct', and 'minres' is method='fe' only; an unsupported request raises a ValueError.
            Avoid 'minres' for high-contrast materials (>100:1): its backward-error convergence criterion
            can give inaccurate results for ill-conditioned systems. Avoid 'bicgstab' for method='fe':
            it can fail or converge very slowly, especially with matrix_free=True. For the finite volume
            solvers at high material contrast prefer 'bicgstab': restarted 'gmres' can converge very
            slowly on the periodic systems
        :type solver_type: string
        :param display_iter: display iterations and residual
        :type display_iter: bool
        :param method: whether to use finite volume solver ('fv', either isotropic solver if IsotropicConductivityMap
            is passed, or mpfa if AnisotropicConductivityMap), mpfa for either map ('fv-mpfa') or finite element
            Q1-Q1 EBE solver ('fe'). For large domains with anisotropic or oriented materials 'fe' (matrix-free by
            default) is the low-memory choice: the estimated additional peak memory at 300^3 is 8.9 GB, against
            25 GB for mpfa
        :type method: string
        :param matrix_free: if True, then use matrix-free method if possible (only available for fv isotropic solver or
            for fe solver when the solver type is not 'direct')
        :type matrix_free: bool
        :return: electrical conductivity, potential field, flux
        :rtype: ((float, float, float), numpy.ndarray, numpy.ndarray)

        In direction mode, all methods return the total potential (affine
        ramp plus periodic fluctuation) and the flux for a unit potential
        drop across the loaded axis. The returned flux is +sigma grad(V),
        the negative of the conventional current density J = -sigma grad(V).
        Gauges and sample points differ between methods (FE zero-mean nodal,
        finite volume pinned-cell cell-centered), so compare fields up to an
        additive constant; fluxes are gauge invariant. Values in
        zero-conductivity cells are nonphysical. With side_bc='s', the
        isotropic finite volume solver returns zeros in the flux field on the
        two loaded boundary planes: this limits the returned field only (keff
        is unaffected), so leave those planes out of field averages. The FE
        'direct' solve rejects singular or numerically near-singular
        conductivity tensors; use 'cg' for those.
    """
    return compute_thermal_conductivity(workspace, cond_map, direction, side_bc, prescribed_bc, tolerance, maxiter,
                                        solver_type, display_iter, method, matrix_free)


def export_conductivity_fields_vti(filepath, workspace, T, q):
    """ Export conductivity fields, as output by the conductivity function

        :param filepath: path of the .vti file to write (the extension is added if missing)
        :type filepath: string
        :param workspace: domain
        :type workspace: puma.Workspace or numpy.ndarray
        :param T: temperature field
        :type T: numpy.ndarray
        :param q: flux field
        :type q: numpy.ndarray
    """
    export_vti(filepath, {"ws": workspace, "T": T, "q": q})


def plot_conductivity_fields(workspace, T, q, show_cbar=True, show_edges=False, xy_view=False, rm_id=None, notebook=False):
    """ Plot the workspace colored by the temperature and flux fields, as output by the conductivity function

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param T: temperature field
        :type T: numpy.ndarray
        :param q: flux field
        :type q: numpy.ndarray
        :param show_cbar: show colorbar in each plot
        :type show_cbar: bool
        :param show_edges: show edges in mesh
        :type show_edges: bool
        :param xy_view: show plot aligned with xy plane
        :type xy_view: bool
        :param rm_id: remove a phase of the material from thresholded mesh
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
