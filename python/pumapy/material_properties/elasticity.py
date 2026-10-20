from pumapy.physics_models.finite_volume.mpsa_elasticity import Elasticity
from pumapy.physics_models.finite_element.fe_elasticity import ElasticityFE
from pumapy.physics_models.utils.property_maps import ElasticityMap
from pumapy.utilities.workspace import Workspace
from pumapy.segmentation.ccl import identify_porespace
from pumapy.io.output import export_vti
import numpy as np
import pyvista as pv


def compute_elasticity(workspace, elast_map, direction, side_bc='p', tolerance=1e-5, maxiter=100000,
                       solver_type=None, display_iter=True, method="fv", matrix_free=True):
    """ Compute one column of the effective elasticity tensor

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param elast_map: local elasticity of the constituents
        :type elast_map: pumapy.ElasticityMap
        :param direction: direction for solve ('x','y', 'z', 'yz', 'xz', 'xy')
        :type direction: string
        :param side_bc: side boundary conditions can be symmetric ('s') or periodic ('p'). Only periodic available when
            method='fe'. For method='fv' the two values select different loading ensembles: 'p' computes the
            affine-periodic effective response (the fully periodic cell driven by the average strain of the requested
            direction, comparable to method='fe'), while 's' computes the mirror sandwich response (displacement-loaded
            faces with symmetric side faces). Heterogeneous results legitimately differ between the two ensembles.
            Compare solvers only within one ensemble: 'p' is comparable to FE/FFT periodic homogenization, 's' is
            not, and on non-periodically-cropped images the periodic ensemble additionally includes the wrap-seam
            response.
        :type side_bc: string
        :param tolerance: tolerance for iterative solver
        :type tolerance: float
        :param maxiter: maximum Iterations for solver
        :type maxiter: int
        :param solver_type: solver type (default: 'cg' for method='fe', 'bicgstab' for method='fv').
            Options: 'cg', 'bicgstab', 'gmres', 'minres', 'direct'. MPSA (method='fv') supports only
            'bicgstab', 'gmres' and 'direct'; an unsupported request raises a ValueError.
            Avoid 'minres' for high-contrast materials (>100:1): its backward-error convergence criterion
            can give inaccurate results for ill-conditioned systems. Avoid 'bicgstab' for method='fe':
            it can fail or converge very slowly, especially with matrix_free=True
        :type solver_type: string
        :param display_iter: display iterations and residual
        :type display_iter: bool
        :param method: whether to use finite volume solver ('fv', i.e. mpsa) or finite element Q1 EBE solver ('fe').
            Prefer 'fe' for through-layer shear on high-contrast layered media and for per-voxel
            varying orientations. For large domains 'fe' (matrix-free by default) is the low-memory choice:
            the estimated additional peak memory at 300^3 is 26 GB, against 221 GB for 'fv'
        :type method: string
        :param matrix_free: if True, then use matrix-free method if possible (only available for fe solver when
            the solver type is not 'direct')
        :type matrix_free: bool
        :return: elasticity column, displacement field, direct stresses (sigma xx, yy, zz), shear stresses
            (tau yz, xz, xy)
        :rtype: ((float, float, float, float, float, float), numpy.ndarray, numpy.ndarray, numpy.ndarray)

        The returned column is column (x, y, z, yz, xz, xy) of the 6x6 tensor in Voigt order. Assembled from
        the six directions, the tensor follows ElasticityMap's convention: engineering Voigt entries except the
        shear diagonal C44, C55 and C66, which holds 2G (halve those three entries to compare with codes that
        store G); get_E_nu_from_elasticity takes it as is.

        Both methods return the total displacement (affine ramp plus
        periodic fluctuation) and engineering stresses for a unit
        displacement drop across the domain; under 'p' the shear modes
        split the engineering shear evenly between the two coupled
        components. Gauges and sample points differ between methods (FE
        zero-mean nodal, finite volume pinned-cell cell-centered), so
        compare fields up to a rigid translation; stresses are gauge
        invariant. Values in zero-stiffness cells are nonphysical, and
        the FE 'direct' solve can hit a singular factorization; prefer
        the default 'cg'. The method='fv' tensor can be mildly
        asymmetric on heterogeneous media and must not be symmetrized;
        on media with shear-shear couplings (oriented fibers, fully
        anisotropic phases) it also changes slightly, of order 1e-3 of
        the largest entry, when the image axes are relabeled. method='fe'
        shows neither effect. Void-like phases need a small nonzero stiffness (about 1e-5 of
        the solid).

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        >>> ws[int(ws.matrix.shape[0] / 2):] = 2
        >>> elast_map = puma.experimental.ElasticityMap()
        >>> elast_map.add_isotropic_material((1, 1), 200, 0.3)
        >>> elast_map.add_isotropic_material((2, 2), 400, 0.1)
        >>> C = np.zeros((6, 6))
        >>> C[:, 0], u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='x', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> C[:, 1], u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='y', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> C[:, 2], u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='z', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> C[:, 3], u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='yz', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> C[:, 4], u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='xz', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> C[:, 5], u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='xy', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> coeffs = puma.experimental.get_E_nu_from_elasticity(C)
        E1 ...
        >>> # puma.experimental.plot_elasticity_fields(ws, u, s, t)  # to visualize fields
        >>> # puma.experimental.warp_elasticity_fields(ws, u, s, t, 5)  # to visualize fields
        >>> # puma.experimental.export_elasticity_fields_vti("path/to/folder/fields", ws, u, s, t)  # to export fields
        >>> C1, u, s, t = puma.experimental.compute_elasticity(ws, elast_map, direction='x', solver_type='direct', method='fe')  # finite element solver
        Approximate memory requirement for simulation: ...
    """
    if not isinstance(workspace, Workspace):
        raise Exception("Workspace must be a puma.Workspace.")
    if not isinstance(elast_map, ElasticityMap):
        raise Exception("elast_map has to be an ElasticityMap")
    if not isinstance(direction, str):
        raise Exception("direction must be a string ('x', 'y', 'z', 'yz', 'xz', 'xy').")
    direction = direction.lower()

    if solver_type is None:
        solver_type = 'cg' if method == 'fe' else 'bicgstab'

    if method == "fv":
        solver = Elasticity(workspace, elast_map, direction, side_bc, tolerance, maxiter, solver_type, display_iter, dirichlet_bc=None)
    elif method == "fe":
        if side_bc.lower() not in ['p', 'periodic']:
            raise Exception("FE elasticity solver only supports periodic boundary conditions "
                            "(side_bc='p'). Use method='fv' for symmetric BCs.")
        solver = ElasticityFE(workspace, elast_map, direction, tolerance, maxiter, solver_type, display_iter, matrix_free)
    else:
        raise Exception("The method can only be set as 'fv' (i.e. MPSA finite volume) or 'fe' (i.e. Q1 EBE finite element)")

    solver.error_check()

    solver.log_input()
    solver.compute()
    solver.log_output()

    d = {'x': 'first', 'y': 'second', 'z': 'third', 'yz': 'fourth', 'xz': 'fifth', 'xy': 'sixth'}
    print(f'\nEffective elasticity tensor ({d[solver.direction]} column): \n{solver.Ceff}\n')
    return solver.Ceff, solver.u, solver.s, solver.t


def compute_stress_analysis(workspace, elast_map, prescribed_bc, side_bc='p', tolerance=1e-5, maxiter=100000,
                            solver_type='bicgstab', display_iter=True):
    """ Compute stress analysis based on specific user-input dirichlet boundary conditions

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param elast_map: local elasticity of the constituents
        :type elast_map: pumapy.ElasticityMap
        :param prescribed_bc: object holding the elasticity dirichlet boundary conditions. Values are given on the
            face vertex grid per displacement component; the solver interpolates them to the sub-face continuity
            points and continues the field across prescribed boundaries by data reflection. Ghost cells carrying a
            valid prescribed continuation take the adjacent cell's material and orientation unchanged in the global
            frame. Unset (NaN) components keep the side_bc closure below (symmetry/roller under 's', periodic wrap
            under 'p'; an unset face is not a traction-free surface), so with every face fully prescribed the
            result is independent of side_bc. At least one component must be set; well-posedness additionally
            requires enough prescribed constraints to remove the rigid-body modes (e.g. one fully prescribed
            face), which is not verified.
        :type prescribed_bc: pumapy.ElasticityBC
        :param side_bc: side boundary conditions can be symmetric ('s') or periodic ('p'). Governs only faces
            (and components) left unset in prescribed_bc.
        :type side_bc: string
        :param tolerance: tolerance for iterative solver
        :type tolerance: float
        :param maxiter: maximum Iterations for solver
        :type maxiter: int
        :param solver_type: solver type, options: 'bicgstab' (default), 'gmres', 'direct'
        :type solver_type: string
        :param display_iter: display iterations and residual
        :type display_iter: bool
        :return: displacement field, direct stresses (sigma xx, yy, zz), shear stresses (tau yz, xz, xy)
        :rtype: (numpy.ndarray, numpy.ndarray, numpy.ndarray)

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((20, 22, 22), 1)
        >>> ws[ws.matrix.shape[0]//2:] = 2
        >>> ws[:, [0, -1]] = 0
        >>> ws[:, :, [0, -1]] = 0
        >>> elast_map = puma.experimental.ElasticityMap()
        >>> elast_map.add_isotropic_material((0, 0), 1e-5, 0.3)
        >>> elast_map.add_isotropic_material((1, 1), 200, 0.3)
        >>> elast_map.add_isotropic_material((2, 2), 400, 0.1)
        >>> bc = puma.experimental.ElasticityBC(ws)
        >>> bc.xfaces[0, :, :, 0] = 0
        >>> bc.xfaces[0, :, :, 1] = 0
        >>> bc.xfaces[0, :, :, 2] = 0
        >>> bc.xfaces[1, :, :, 0] = 0
        >>> bc.xfaces[1, :, :, 1] = 1
        >>> bc.xfaces[1, :, :, 2] = 0
        >>> u, s, t = puma.experimental.compute_stress_analysis(ws, elast_map, bc)
        Approximate memory requirement for simulation: ...
        >>> # puma.experimental.warp_elasticity_fields(ws[:, 1:-1, 1:-1], u[:, 1:-1, 1:-1], s[:, 1:-1, 1:-1], t[:, 1:-1, 1:-1], 20, show_original=0., show_edges=True)  # to visualize
    """
    if not isinstance(workspace, Workspace):
        raise Exception("Workspace must be a puma.Workspace.")
    if not isinstance(elast_map, ElasticityMap):
        raise Exception("elast_map has to be an ElasticityMap")

    solver = Elasticity(workspace, elast_map, '', side_bc, tolerance, maxiter, solver_type, display_iter, prescribed_bc)
    solver.error_check()

    solver.log_input()
    solver.compute()
    solver.log_output()
    return solver.u, solver.s, solver.t


def export_elasticity_fields_vti(filepath, workspace, u, s, t):
    """ Export elasticity fields, as output by the elasticity functions

        :param filepath: path of the .vti file to write (the extension is added if missing)
        :type filepath: string
        :param workspace: domain
        :type workspace: puma.Workspace or numpy.ndarray
        :param u: displacement field
        :type u: numpy.ndarray
        :param s: direct stress field
        :type s: numpy.ndarray
        :param t: shear stress field
        :type t: numpy.ndarray
    """
    export_vti(filepath, {"ws": workspace, "u": u, "s": s, "t": t})


def get_E_nu_from_elasticity(C):
    """ Compute Young's moduli E1, E2, E3, Shear moduli G23, G13, G12, and Poisson's ratios nu23, nu13, nu12
        for an orthotropic material from its symmetric elastic stiffness tensor

        :param C: 6x6 elasticity tensor in PuMA's convention (shear diagonal storing 2G, as assembled from
            compute_elasticity; see ElasticityMap)
        :type C: np.ndarray
        :return: Young's moduli E1, E2, E3, Shear moduli G23, G13, G12, and Poisson's ratios nu23, nu13, nu12
        :rtype: (float, float, float, float, float, float, float, float, float)
    """
    compliance = np.linalg.inv(C)
    E1 = 1. / compliance[0, 0]
    E2 = 1. / compliance[1, 1]
    E3 = 1. / compliance[2, 2]
    G23 = 1. / (2 * compliance[3, 3])
    G13 = 1. / (2 * compliance[4, 4])
    G12 = 1. / (2 * compliance[5, 5])
    nu23 = - E2 * compliance[2, 1]
    nu13 = - E1 * compliance[2, 0]
    nu12 = - E1 * compliance[1, 0]
    coeffs = [E1, E2, E3, G23, G13, G12, nu23, nu13, nu12]
    for name, value in zip(["E1", "E2", "E3", "G23", "G13", "G12", "nu23", "nu13", "nu12"], coeffs):
        print(name, value)
    return coeffs


def warp_elasticity_fields(workspace, u, s, t, scale_factor=1, show_original=0., show_cbar=True, show_edges=False,
                           xy_view=False, rm_id=None, show_axes=True, notebook=False):
    """ Warp the workspace according to the displacement field output by the elasticity functions,
        and colored by displacement and stress components

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param u: displacement field
        :type u: numpy.ndarray
        :param s: direct stress field
        :type s: numpy.ndarray
        :param t: shear stress field
        :type t: numpy.ndarray
        :param scale_factor: scaling factor for warp
        :type scale_factor: float
        :param show_original: opacity of the original workspace before warp
        :type show_original: float
        :param show_cbar: show colorbar in each plot
        :type show_cbar: bool
        :param show_edges: show edges in mesh
        :type show_edges: bool
        :param xy_view: show plot aligned with xy plane
        :type xy_view: bool
        :param rm_id: remove a phase of the material from warped mesh (only works for 2D slice)
        :type rm_id: float or None
        :param show_axes: show the axes and side dimensions
        :type show_axes: bool
        :param notebook: plotting interactively in a jupyter notebook
        :type notebook: bool
    """

    if isinstance(workspace, Workspace):
        ws = workspace.matrix.copy().astype(float)
    else:
        ws = workspace.copy().astype(float)

    orientation = u.copy()

    if rm_id is not None:
        gas_mask = ws == rm_id
        orientation[gas_mask] = np.nan

    x = np.linspace(0, orientation.shape[0] - 1, orientation.shape[0])
    y = np.linspace(0, orientation.shape[1] - 1, orientation.shape[1])
    z = np.linspace(0, orientation.shape[2] - 1, orientation.shape[2])
    x, y, z = np.meshgrid(x, y, z, indexing='ij')
    grid = pv.StructuredGrid(x, y, z)

    tmp = np.zeros((orientation[:, :, :, 0].size, 3), dtype=float)
    for i in [0, 1, 2]:
        tmp[:, i] = orientation[:, :, :, i].ravel(order='F')

    grid['vectors'] = tmp
    grid['ux'] = u[:, :, :, 0].ravel(order='F')
    grid['uy'] = u[:, :, :, 1].ravel(order='F')
    grid['uz'] = u[:, :, :, 2].ravel(order='F')
    grid['sx'] = s[:, :, :, 0].ravel(order='F')
    grid['sy'] = s[:, :, :, 1].ravel(order='F')
    grid['sz'] = s[:, :, :, 2].ravel(order='F')
    grid['tyz'] = t[:, :, :, 0].ravel(order='F')
    grid['txz'] = t[:, :, :, 1].ravel(order='F')
    grid['txy'] = t[:, :, :, 2].ravel(order='F')

    f = grid.warp_by_vector('vectors', factor=scale_factor)

    p = pv.Plotter(shape=(3, 3), notebook=notebook)

    plots = [['ux', 'uy', 'uz'], ['sx', 'sy', 'sz'], ['tyz', 'txz', 'txy']]
    for i in range(3):
        for j in range(3):
            p.subplot(i, j)
            p.add_mesh(f.copy(), scalars=plots[i][j], interpolate_before_map=False, show_edges=show_edges,
                       cmap='jet', show_scalar_bar=False, opacity=1)

            if show_cbar:
                p.add_scalar_bar(plots[i][j], interactive=False, vertical=True, color=(0, 0, 0), height=0.8, title_font_size=40)

            if show_original > 0:
                grid2 = pv.ImageData()
                grid2.origin = (0.5, 0.5, 0.5)
                grid2.dimensions = np.array(ws.shape) + 1
                grid2["values"] = ws.flatten(order="F")
                f2 = grid2.threshold((0, ws.max()))
                p.add_mesh(f2, opacity=show_original, cmap='jet')

            if show_axes:
                p.show_bounds(grid='front', location='outer', all_edges=True, color=(0, 0, 0))
            p.background_color = (255, 255, 255)
            p.add_axes(line_width=5, color=(0, 0, 0))

            if xy_view:
                p.view_xy()
    p.show()


def plot_elasticity_fields(workspace, u, s, t, show_cbar=True, show_edges=False, xy_view=False, rm_id=None, notebook=False):
    """ Plot the workspace according to the displacement and stress fields output by the elasticity functions

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param u: displacement field
        :type u: numpy.ndarray
        :param s: direct stress field
        :type s: numpy.ndarray
        :param t: shear stress field
        :type t: numpy.ndarray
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

    u_cp = u.copy()
    s_cp = s.copy()
    t_cp = t.copy()
    if rm_id is not None:
        gas_mask = ws == rm_id
        u_cp[gas_mask] = np.nan
        s_cp[gas_mask] = np.nan
        t_cp[gas_mask] = np.nan

    grid = pv.ImageData()
    grid.dimensions = np.array(ws.shape) + 1
    grid['ux'] = u_cp[:, :, :, 0].ravel(order='F')
    grid['uy'] = u_cp[:, :, :, 1].ravel(order='F')
    grid['uz'] = u_cp[:, :, :, 2].ravel(order='F')
    grid['sx'] = s_cp[:, :, :, 0].ravel(order='F')
    grid['sy'] = s_cp[:, :, :, 1].ravel(order='F')
    grid['sz'] = s_cp[:, :, :, 2].ravel(order='F')
    grid['tyz'] = t_cp[:, :, :, 0].ravel(order='F')
    grid['txz'] = t_cp[:, :, :, 1].ravel(order='F')
    grid['txy'] = t_cp[:, :, :, 2].ravel(order='F')

    p = pv.Plotter(shape=(3, 3), notebook=notebook)

    plots = [['ux', 'uy', 'uz'], ['sx', 'sy', 'sz'], ['tyz', 'txz', 'txy']]
    for i in range(3):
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


def remove_floating_components(workspace, void_id, direction):
    """ Remove "floating" solid components from a segmented workspace by
        connected-component filtering along a chosen direction. Components
        that span the requested face pair(s) are retained with their original
        material IDs and orientation; components that don't are replaced with
        void_id (and their orientation cleared). The workspace must already
        be segmented and void_id must identify the void/background phase
        exactly; for grayscale workflows, segment first via Workspace.binarize().

        :param workspace: domain (must be segmented)
        :type workspace: pumapy.Workspace
        :param void_id: voxel value identifying the void/background phase
        :type void_id: int
        :param direction: face pair(s) a component must span to be retained.
            'x' / 'y' / 'z' check the corresponding opposite faces; 'any'
            retains components spanning at least one opposite face pair along
            x, y, or z (recommended default).
        :type direction: str
        :return: workspace with floating components replaced by void_id; original
            material IDs and orientation preserved on retained voxels
        :rtype: pumapy.Workspace
        :raises ValueError: if no solid component spans the requested direction

        :Example:

        >>> import pumapy as puma
        >>> workspace = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"))
        Importing ...
        >>> workspace.binarize(103)
        >>> new_ws = puma.experimental.remove_floating_components(workspace, void_id=0, direction='any')
        >>> # puma.render_volume(workspace, (1, 1), solid_color=(255, 255, 255))  # to visualize before and after
        >>> # puma.render_volume(new_ws, (1, new_ws.max()), solid_color=(255, 255, 255))
    """

    direction = str(direction).lower()
    if direction not in ['x', 'y', 'z', 'any']:
        raise Exception("direction input can only be 'x', 'y', 'z', or 'any'")

    solid_labels = identify_porespace(workspace, (void_id, void_id), connectivity=1)
    component_ids = np.unique(solid_labels)
    component_ids = component_ids[component_ids != 0]

    supported_mask = np.zeros_like(workspace.matrix, dtype=bool)
    for cid in component_ids:
        comp_mask = solid_labels == cid
        if _component_spans(comp_mask, direction):
            supported_mask |= comp_mask

    if not supported_mask.any():
        raise ValueError(
            "remove_floating_components: no connected solid component spans the "
            "domain along direction '" + str(direction) + "'. After removing "
            "floating components the workspace would contain only void, which "
            "is not a meaningful elasticity / conductivity input. Possible "
            "causes: porosity is too high to bridge the domain at this "
            "resolution, the chosen direction does not match the load-bearing "
            "axis of the microstructure, or the void_id argument doesn't match "
            "the workspace's void phase. Try increasing the domain size, "
            "choosing a different direction, or verifying void_id.")

    output = workspace.copy()
    removed_solid = (workspace.matrix != void_id) & ~supported_mask
    output.matrix[removed_solid] = void_id
    if output.orientation.shape[:-1] == output.matrix.shape:
        output.orientation[removed_solid] = 0.0
    return output


def _component_spans(mask, direction):
    if direction == 'any':
        return ((np.any(mask[0]) and np.any(mask[-1])) or
                (np.any(mask[:, 0]) and np.any(mask[:, -1])) or
                (np.any(mask[:, :, 0]) and np.any(mask[:, :, -1])))
    if direction == 'x':
        return np.any(mask[0]) and np.any(mask[-1])
    if direction == 'y':
        return np.any(mask[:, 0]) and np.any(mask[:, -1])
    return np.any(mask[:, :, 0]) and np.any(mask[:, :, -1])
