from pumapy.physics_models.finite_volume.mpsa_elasticity import Elasticity
from pumapy.physics_models.finite_element.fe_elasticity import ElasticityFE
from pumapy.physics_models.utils.property_maps import ElasticityMap
from pumapy.utilities.generic_checks import normalize_side_bc, check_ws_cutoff
from pumapy.utilities.workspace import Workspace
from pumapy.io.output import export_vti
from scipy import ndimage
import gc
import numpy as np
import pyvista as pv


def compute_elasticity(workspace, elast_map, direction, side_bc='p', tolerance=1e-5, maxiter=100000,
                       solver_type=None, display_iter=True, method="fv", matrix_free=True, output_fields=True):
    """ Compute one column of the effective elasticity tensor, or the whole tensor with direction='all'

        :param workspace: domain (at least 3x3x3 voxels with method='fv')
        :type workspace: pumapy.Workspace
        :param elast_map: elasticity of each material phase
        :type elast_map: pumapy.experimental.ElasticityMap
        :param direction: loaded direction, 'x', 'y' or 'z' (normal) or 'yz', 'xz' or 'xy' (shear), or 'all' to
            solve the six in turn
        :type direction: str
        :param side_bc: 'p' for a periodic cell, or 's' for loading through the faces with roller side faces;
            method='fe' supports only 'p'
        :type side_bc: str
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver ('gmres' counts restart cycles of 20 iterations)
        :type maxiter: int
        :param solver_type: 'bicgstab', 'gmres' or 'direct' for MPSA; FE also supports 'cg'. None selects
            'bicgstab' for MPSA or 'cg' for FE
        :type solver_type: str or None
        :param display_iter: display iteration progress
        :type display_iter: bool
        :param method: 'fv' for MPSA, or 'fe' for FE
        :type method: str
        :param matrix_free: use the matrix-free operator (FE, iterative solvers only)
        :type matrix_free: bool
        :param output_fields: return u, s and t, or None in their place. With direction='all', False also saves
            the memory of keeping each direction's fields
        :type output_fields: bool
        :return: ``(Ceff, u, s, t)``:

            * Ceff: six entries of the loaded tensor column, in the units of the phase stiffnesses.
            * u: displacement field, shape (X, Y, Z, 3), in the length unit of workspace.voxel_length, at the
              voxel centers with MPSA and at each voxel's lower corner node with FE (half a voxel lower on each
              axis).
            * s: normal stresses (sigma_xx, sigma_yy, sigma_zz), shape (X, Y, Z, 3).
            * t: shear stresses (tau_yz, tau_xz, tau_xy), shape (X, Y, Z, 3).

            With direction='all', Ceff is the whole tensor, shape (6, 6), and u, s and t are tuples of the fields
            for the six loadings, in Voigt order.
        :rtype: (list, numpy.ndarray, numpy.ndarray, numpy.ndarray), or (numpy.ndarray, tuple, tuple, tuple) with
            direction='all'
        :raises ValueError: if the chosen method does not support solver_type
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        Rows and columns follow the Voigt order (x, y, z, yz, xz, xy). As in ElasticityMap, the shear diagonal
        C44, C55, C66 holds 2G, not G. For an orthotropic tensor, halve those entries to compare with a convention
        storing G. get_E_nu_from_elasticity takes PuMA's convention as is.

        The fields correspond to a unit displacement across the loaded direction. For shear, the loading strain
        is that of unit displacements across both axes of the shear plane. With side_bc='p', u is a
        linear ramp plus a periodic fluctuation, defined up to a translation. The 'p' and 's' problems generally
        give different results on heterogeneous materials. They can also differ in a homogeneous material, for
        example when normal loading produces shear.

        Prefer FE for shear across high-contrast layers or orientations that vary voxel by voxel. MPSA requires
        nonzero phase stiffness; a small stiffness can approximate void. If a soft phase represents void, mask its
        voxels when interpreting MPSA displacement and stress. FE accepts a zero phase only through
        ElasticityMap.add_material with 21 zeros (the other routes need positive moduli); FE direct does not
        support zero or singular phases, use solver_type='cg'. In FE, 'bicgstab' can stall at high contrast. The
        MPSA tensor can be asymmetric on heterogeneous media; do not symmetrize it.

        See also plot_elasticity_fields, warp_elasticity_fields and export_elasticity_fields_vti in
        pumapy.experimental for plotting and exporting the fields of one direction (e.g. u[0], s[0] and t[0] with
        direction='all').

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((8, 8, 8), 1)
        >>> ws[4:, :, :] = 2
        >>> elast_map = puma.experimental.ElasticityMap()
        >>> elast_map.add_isotropic_material((1, 1), 200, 0.3)
        >>> elast_map.add_isotropic_material((2, 2), 400, 0.1)
        >>> C_x, u, s, t = puma.experimental.compute_elasticity(ws, elast_map, 'x', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> len(C_x), u.shape, s.shape, t.shape
        (6, (8, 8, 8, 3), (8, 8, 8, 3), (8, 8, 8, 3))
        >>> C_x_fe, u_fe, s_fe, t_fe = puma.experimental.compute_elasticity(
        ...     ws, elast_map, 'x', method='fe', display_iter=False)
        Approximate memory requirement for simulation: ...

        Assemble the six columns in Voigt order. For this orthotropic laminate, extract the elastic constants
        from the full tensor:

        >>> import numpy as np
        >>> C = np.zeros((6, 6))
        >>> for j, direction in enumerate(('x', 'y', 'z', 'yz', 'xz', 'xy')):
        ...     C[:, j], _, _, _ = puma.experimental.compute_elasticity(
        ...         ws, elast_map, direction, method='fe', display_iter=False)
        Approximate memory requirement for simulation: ...
        >>> moduli = puma.experimental.get_E_nu_from_elasticity(C)
        E1 ...
        >>> C.shape, len(moduli)
        ((6, 6), 9)

        The same tensor from one call, the six loadings solved in turn:

        >>> C_all, u, s, t = puma.experimental.compute_elasticity(
        ...     ws, elast_map, 'all', method='fe', display_iter=False, output_fields=False)
        Running x direction
        Approximate memory requirement for simulation: ...
        >>> bool(np.allclose(C_all, C)), u
        (True, (None, None, None, None, None, None))
    """
    if not isinstance(workspace, Workspace):
        raise Exception("Workspace must be a puma.Workspace.")
    if not isinstance(elast_map, ElasticityMap):
        raise Exception("elast_map has to be a puma.experimental.ElasticityMap.")
    voigt = ('x', 'y', 'z', 'yz', 'xz', 'xy')
    if not isinstance(direction, str) or direction.lower() not in voigt + ('all',):
        raise Exception("Invalid simulation direction, it can only be 'x', 'y', 'z', 'yz', 'xz', 'xy' or 'all' "
                        "(for prescribed displacements, use compute_stress_analysis).")
    direction = direction.lower()

    if solver_type is None:
        solver_type = 'cg' if method == 'fe' else 'bicgstab'

    if method == "fe":
        if normalize_side_bc(side_bc) != 'p':
            raise Exception("FE elasticity solver only supports periodic boundary conditions "
                            "(side_bc='p'). Use method='fv' for symmetric BCs.")
    elif method != "fv":
        raise Exception("The method can only be 'fv' (MPSA finite volume) or 'fe' (finite element).")

    def solve_direction(loaded, estimate_directions):
        if method == "fv":
            solver = Elasticity(workspace, elast_map, loaded, side_bc, tolerance, maxiter, solver_type, display_iter,
                                dirichlet_bc=None)
        else:
            solver = ElasticityFE(workspace, elast_map, loaded, tolerance, maxiter, solver_type, display_iter,
                                  matrix_free)
        solver.estimate_directions, solver.estimate_fields = estimate_directions, output_fields
        solver.error_check()

        solver.log_input()
        solver.compute()
        solver.log_output()
        if not output_fields:
            return solver.Ceff, None, None, None
        return solver.Ceff, solver.u, solver.s, solver.t

    d = {'x': 'first', 'y': 'second', 'z': 'third', 'yz': 'fourth', 'xz': 'fifth', 'xy': 'sixth'}
    if direction != 'all':
        Ceff, u, s, t = solve_direction(direction, 1)
        print('\nEffective elasticity tensor ({} column): \n{}\n'.format(d[direction], Ceff))
        return Ceff, u, s, t

    Ceff, u, s, t = np.zeros((6, 6)), [None] * 6, [None] * 6, [None] * 6
    for i, loaded in enumerate(voigt):
        print('Running {} direction'.format(loaded))
        column, u[i], s[i], t[i] = solve_direction(loaded, 6 if i == 0 else 0)
        print('\nEffective elasticity tensor ({} column): \n{}\n'.format(d[loaded], column))
        Ceff[:, i] = column
        gc.collect()  # solvers hold reference cycles: free this one before the next direction
    print('Effective elasticity tensor: \n{}\n'.format(Ceff))
    return Ceff, tuple(u), tuple(s), tuple(t)


def compute_stress_analysis(workspace, elast_map, prescribed_bc, side_bc='p', tolerance=1e-5, maxiter=100000,
                            solver_type='bicgstab', display_iter=True):
    """ Compute displacement and stress fields under prescribed boundary displacements with MPSA

        :param workspace: domain (at least 3x3x3 voxels)
        :type workspace: pumapy.Workspace
        :param elast_map: elasticity of each material phase
        :type elast_map: pumapy.experimental.ElasticityMap
        :param prescribed_bc: boundary displacements, in the length unit of workspace.voxel_length;
            np.nan leaves a component unset
        :type prescribed_bc: pumapy.experimental.ElasticityBC
        :param side_bc: closure for unset displacement components: mirrored across the face ('s') or periodic ('p')
        :type side_bc: str
        :param tolerance: relative tolerance of the iterative solver
        :type tolerance: float
        :param maxiter: iteration limit passed to the iterative solver ('gmres' counts restart cycles of 20 iterations)
        :type maxiter: int
        :param solver_type: 'bicgstab' (default), 'gmres' or 'direct'
        :type solver_type: str
        :param display_iter: display iteration progress
        :type display_iter: bool
        :return: ``(u, s, t)``:

            * u: displacement field, shape (X, Y, Z, 3), in the length unit of workspace.voxel_length.
            * s: normal stresses (sigma_xx, sigma_yy, sigma_zz), shape (X, Y, Z, 3).
            * t: shear stresses (tau_yz, tau_xz, tau_xy), shape (X, Y, Z, 3).
        :rtype: (numpy.ndarray, numpy.ndarray, numpy.ndarray)
        :raises ValueError: if solver_type is unsupported
        :raises Exception: if inputs are invalid, the solver reports failure or its solution is non-finite

        No effective elasticity tensor is computed. Unlike the roller sides in compute_elasticity, mirrored faces
        here do not fix unset normal displacements to zero. Neither 's' nor 'p' imposes a traction-free surface.
        MPSA requires nonzero phase stiffness; a small stiffness can approximate void. If a soft phase represents
        void, mask its voxels when interpreting MPSA displacement and stress.

        See also plot_elasticity_fields, warp_elasticity_fields and export_elasticity_fields_vti
        in pumapy.experimental.

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((8, 8, 8), 1)
        >>> ws.voxel_length = 1e-3
        >>> elast_map = puma.experimental.ElasticityMap()
        >>> elast_map.add_isotropic_material((1, 1), 200, 0.3)
        >>> bc = puma.experimental.ElasticityBC(ws)
        >>> bc.xfaces[0, :, :, :] = 0
        >>> bc.xfaces[1, :, :, :] = [1e-4, 0, 0]
        >>> u, s, t = puma.experimental.compute_stress_analysis(ws, elast_map, bc, side_bc='s', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> u.shape, s.shape, t.shape
        ((8, 8, 8, 3), (8, 8, 8, 3), (8, 8, 8, 3))
    """
    if not isinstance(workspace, Workspace):
        raise Exception("Workspace must be a puma.Workspace.")
    if not isinstance(elast_map, ElasticityMap):
        raise Exception("elast_map has to be a puma.experimental.ElasticityMap.")

    solver = Elasticity(workspace, elast_map, '', side_bc, tolerance, maxiter, solver_type, display_iter, prescribed_bc)
    solver.error_check()

    solver.log_input()
    solver.compute()
    solver.log_output()
    return solver.u, solver.s, solver.t


def export_elasticity_fields_vti(filepath, workspace, u, s, t):
    """ Export the workspace and the fields returned by the elasticity functions to a .vti file

        The file holds the cell arrays "ws" (the matrix, with "ws_orient" if the workspace has an orientation),
        "u_orient", "s_orient" and "t_orient".

        :param filepath: path of the .vti file to write (the extension is added if missing)
        :type filepath: str
        :param workspace: domain
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param u: displacement field (X, Y, Z, 3)
        :type u: numpy.ndarray
        :param s: normal stress field (X, Y, Z, 3)
        :type s: numpy.ndarray
        :param t: shear stress field (X, Y, Z, 3)
        :type t: numpy.ndarray
    """
    export_vti(filepath, {"ws": workspace, "u": u, "s": s, "t": t})


def get_E_nu_from_elasticity(C):
    """ Compute the Young's moduli E1, E2, E3, shear moduli G23, G13, G12 and Poisson's ratios nu23, nu13, nu12
        along the x, y and z axes from a 6x6 stiffness tensor, and print them

        :param C: 6x6 stiffness tensor in PuMA's convention (shear diagonal storing 2G, as assembled from
            compute_elasticity; see ElasticityMap)
        :type C: numpy.ndarray
        :return: E1, E2, E3, G23, G13, G12, nu23, nu13, nu12 (nu_ij: contraction along j under a stress along i)
        :rtype: list
    """
    # only the shear diagonal stores 2G: halving it gives the engineering tensor
    C_eng = np.array(C, dtype=float)
    C_eng[[3, 4, 5], [3, 4, 5]] *= 0.5
    compliance = np.linalg.inv(C_eng)
    E1 = 1. / compliance[0, 0]
    E2 = 1. / compliance[1, 1]
    E3 = 1. / compliance[2, 2]
    G23 = 1. / compliance[3, 3]
    G13 = 1. / compliance[4, 4]
    G12 = 1. / compliance[5, 5]
    nu23 = - E2 * compliance[2, 1]
    nu13 = - E1 * compliance[2, 0]
    nu12 = - E1 * compliance[1, 0]
    coeffs = [E1, E2, E3, G23, G13, G12, nu23, nu13, nu12]
    for name, value in zip(["E1", "E2", "E3", "G23", "G13", "G12", "nu23", "nu13", "nu12"], coeffs):
        print(name, value)
    return coeffs


def warp_elasticity_fields(workspace, u, s, t, scale_factor=1, show_original=0., show_cbar=True, show_edges=False,
                           xy_view=False, rm_id=None, show_axes=True, notebook=False):
    """ Warp the workspace by the displacement field returned by the elasticity functions, colored by the
        displacement and stress components

        The mesh is in voxel units: before the warp, the values of voxel (i, j, k) sit at the point (i, j, k). The
        show_original overlay draws voxel i as the cell from i + 0.5 to i + 1.5 along each axis, whose center sits
        one voxel above the point i.

        :param workspace: domain
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param u: displacement field (X, Y, Z, 3)
        :type u: numpy.ndarray
        :param s: normal stress field (X, Y, Z, 3)
        :type s: numpy.ndarray
        :param t: shear stress field (X, Y, Z, 3)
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
        :param rm_id: grayscale value left out of the warped mesh (e.g. the void phase; only works for 2D slices)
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
    """ Plot the workspace and the fields returned by the elasticity functions

        :param workspace: domain
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param u: displacement field (X, Y, Z, 3)
        :type u: numpy.ndarray
        :param s: normal stress field (X, Y, Z, 3)
        :type s: numpy.ndarray
        :param t: shear stress field (X, Y, Z, 3)
        :type t: numpy.ndarray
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


def remove_floating_components(workspace, void_id, direction, side_bc='p', method='fv'):
    """ Remove the solid components that do not span the domain along a direction ("floating" components).
        Solid is every voxel whose value is not void_id (segment grayscale images first, e.g. with
        Workspace.binarize). Retained components keep their material IDs and orientation; removed ones become
        void_id, with their orientation (if any) zeroed.

        :param workspace: domain
        :type workspace: pumapy.Workspace
        :param void_id: voxel value of the void (background) phase
        :type void_id: int
        :param direction: 'x', 'y' or 'z' keeps the components spanning that axis, which must be longer than one
            voxel; 'any' (recommended) keeps those spanning at least one such axis (a slice is read in its plane)
        :type direction: str
        :param side_bc: 'p' (periodic) keeps a component when it joins one of its own periodic images displaced
            along the axis, through the domain boundaries; 's' (symmetric) when it touches both faces of the axis
        :type side_bc: str
        :param method: connectivity of the solver: 'fv' through the voxel faces, 'fe' also through edges and corners
        :type method: str
        :return: a copy of the workspace without the floating components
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
    side_bc = normalize_side_bc(side_bc)
    if method not in ['fv', 'fe']:
        raise Exception("method can only be 'fv' (finite volume) or 'fe' (finite element).")
    check_ws_cutoff(workspace, (void_id, void_id))
    shape = workspace.matrix.shape
    if direction == 'any':
        axes = [d for d in range(3) if shape[d] > 1]
    elif shape['xyz'.index(direction)] > 1:
        axes = ['xyz'.index(direction)]
    else:
        raise Exception("direction '{}' is along an axis one voxel long.".format(direction))

    solid = workspace.matrix != void_id
    structure = ndimage.generate_binary_structure(3, 1 if method == 'fv' else 3)
    if side_bc == 'p':
        labels, spans = _periodic_spans(solid, structure)
    else:
        labels, count = ndimage.label(solid, structure)
        spans = np.zeros((count + 1, 3), dtype=bool)
        for d in axes:
            spans[np.intersect1d(np.take(labels, 0, d), np.take(labels, -1, d)), d] = True
        spans[0] = False
    supported_mask = spans[:, axes].any(axis=1)[labels]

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
    removed_solid = solid & ~supported_mask
    output.matrix[removed_solid] = void_id
    if output.orientation.shape[:-1] == output.matrix.shape:
        output.orientation[removed_solid] = 0.0
    return output


def _periodic_spans(solid, structure):
    """ Labels of the solid pieces inside the domain and, for each label, whether its piece on the periodic domain
        joins one of its own periodic images displaced along each axis
    """
    shape = np.array(solid.shape)[:, None]
    padded = np.pad(solid, 1, mode='wrap')
    labels, count = ndimage.label(padded, structure)
    # each voxel of the padded layer is an interior voxel shifted by whole periods: link their two labels
    padded[1:-1, 1:-1, 1:-1] = False
    p = np.array(np.nonzero(padded))
    q = (p - 1) % shape + 1
    links = np.unique(np.column_stack([labels[tuple(p)], labels[tuple(q)], ((p - q) // shape).T]), axis=0)
    graph = {}
    for a, b, *shift in links.tolist():
        graph.setdefault(a, []).append((b, shift))
        graph.setdefault(b, []).append((a, [-s for s in shift]))
    # a label reached again in another period closes a loop through the boundaries along the axes where they differ
    spans = np.zeros((count + 1, 3), dtype=bool)
    period = {}
    for start in graph:
        if start in period:
            continue
        period[start] = (0, 0, 0)
        group, stack, joined = [start], [start], np.zeros(3, dtype=bool)
        while stack:
            a = stack.pop()
            for b, shift in graph[a]:
                reached = tuple(x + s for x, s in zip(period[a], shift))
                if b not in period:
                    period[b] = reached
                    group.append(b)
                    stack.append(b)
                else:
                    joined |= np.array(reached) != period[b]
        spans[group] = joined
    return labels[1:-1, 1:-1, 1:-1], spans
