from pumapy.utilities.workspace import Workspace
from pumapy.utilities.isosurface import generate_isosurface
from pumapy.utilities.logger import print_warning
import numbers
import numpy as np
import string
import random


def render_volume(workspace, cutoff=None, solid_color=None, style='surface', origin=(0., 0., 0.),
                  window_size=(1920, 1200), opacity=1., background=(0.3, 0.3, 0.3), show_grid=True, plot_directly=True,
                  show_axes=True, show_outline=True, cmap='gray', add_to_plot=None, notebook=False):
    """ Volume render using Pyvista Threshold filter

        :param workspace: domain (an ndarray can hold any real values)
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param cutoff: specifying the values to render
        :type cutoff: (int, int) or (float, float) or None
        :param solid_color: if set to None (default), the material is colored by the matrix's values.
                            Otherwise, a solid color can be specified (e.g. for white (255, 255, 255))
        :type solid_color: (int, int, int) or None
        :param style: specifying the representation style ('surface', 'edges', 'wireframe', 'points')
        :type style: str
        :param origin: origin of the data (x, y, z): voxel i is drawn as the cell from origin + i * voxel_length
            to origin + (i + 1) * voxel_length
        :type origin: (float, float, float)
        :param window_size: size of the pop-up window
        :type window_size: (int, int)
        :param opacity: opacity of volume
        :type opacity: float
        :param background: color of the background from (0., 0., 0.) (black) to (1., 1., 1.) (white)
        :type background: (float, float, float)
        :param show_grid: show the grid with the size of the sides
        :type show_grid: bool
        :param plot_directly: whether to return a Plotter object (to make further changes to it) or show the plot directly
        :type plot_directly: bool
        :param show_axes: show orientation axis in the bottom left corner
        :type show_axes: bool
        :param show_outline: show the bounding box outline of the domain
        :type show_outline: bool
        :param cmap: matplotlib colormap to use (overwritten by solid_color if specified)
        :type cmap: str
        :param add_to_plot: pass an already existing plotter object to add on top of this plot
        :type add_to_plot: pyvista.Plotter or None
        :param notebook: plotting interactively in a jupyter notebook (overwrites show_grid to False)
        :type notebook: bool
        :return: None if plot_directly is True, otherwise a plotter object
        :rtype: pyvista.Plotter or None

        :Example:

        >>> import pumapy as puma
        >>> ws_volume = puma.import_3Dtiff(puma.path_to_example_file("200_fiberform.tif"), 1.3e-6)
        Importing ...
        >>> # puma.render_volume(ws_volume)  # to visualize it
    """
    r = Renderer(existing_plot=add_to_plot, filter_type="threshold", workspace=workspace, cutoff=cutoff,
                 solid_color=solid_color, style=style, origin=origin, window_size=window_size, opacity=opacity,
                 background=background, show_grid=show_grid, plot_directly=plot_directly, show_axes=show_axes,
                 show_outline=show_outline, cmap=cmap, notebook=notebook)

    return r.render()


def render_contour(workspace, cutoff, solid_color=(255, 255, 255), style='surface', origin=(0., 0., 0.),
                   window_size=(1920, 1200), opacity=1., background=(0.3, 0.3, 0.3), show_grid=True, plot_directly=True,
                   show_axes=True, show_outline=True, add_to_plot=None, notebook=False):
    """ Contour render using Pyvista Contour filter

        :param workspace: domain (an ndarray must hold whole numbers in 0-65535)
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param cutoff: specifying the values at which the isosurface is created
        :type cutoff: (int, int)
        :param solid_color: a solid color to color the surface (e.g. for white (255, 255, 255))
        :type solid_color: (int, int, int)
        :param style: specifying the representation style ('surface', 'edges', 'wireframe', 'points')
        :type style: str
        :param origin: origin of the data (x, y, z): voxel centers are drawn at origin + index * voxel_length,
            half a voxel below the cell centers of render_volume
        :type origin: (float, float, float)
        :param window_size: size of the pop-up window
        :type window_size: (int, int)
        :param opacity: opacity of contour
        :type opacity: float
        :param background: color of the background from (0., 0., 0.) (black) to (1., 1., 1.) (white)
        :type background: (float, float, float)
        :param show_grid: show the grid with the size of the sides
        :type show_grid: bool
        :param plot_directly: whether to return a Plotter object (to make further changes to it) or show the plot directly
        :type plot_directly: bool
        :param show_axes: show orientation axis in the bottom left corner
        :type show_axes: bool
        :param show_outline: show the bounding box outline of the domain
        :type show_outline: bool
        :param add_to_plot: pass an already existing plotter object to add on top of this plot
        :type add_to_plot: pyvista.Plotter or None
        :param notebook: plotting interactively in a jupyter notebook (overwrites show_grid to False)
        :type notebook: bool
        :return: None if plot_directly is True, otherwise a plotter object
        :rtype: pyvista.Plotter or None

        :Example:

        >>> import pumapy as puma
        >>> ws_contour = puma.import_3Dtiff(puma.path_to_example_file("50_artfibers.tif"))
        Importing ...
        >>> # puma.render_contour(ws_contour, (128,255))  # to visualize it
    """
    r = Renderer(existing_plot=add_to_plot, filter_type="contour", workspace=workspace, cutoff=cutoff,
                 solid_color=solid_color, style=style, origin=origin, window_size=window_size, opacity=opacity,
                 background=background, show_grid=show_grid, plot_directly=plot_directly, show_axes=show_axes,
                 show_outline=show_outline, notebook=notebook)

    return r.render()


def render_orientation(workspace, scale_factor=1., solid_color=None, style='surface', origin=(0., 0., 0.),
                       window_size=(1920, 1200), opacity=1., background=(0.3, 0.3, 0.3), show_grid=True, cmap=None,
                       plot_directly=True, show_axes=True, show_outline=True, add_to_plot=None, notebook=False,
                       sampling=None):
    """ Orientation render using Pyvista Glyph filter

        :param workspace: domain with an orientation, or an orientation ndarray (X, Y, Z, 3)
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param scale_factor: scale the arrows by a factor
        :type scale_factor: float
        :param solid_color: a solid color for the arrows. Default is None, which colors the vectors by their magnitude.
                            To color white, set solid_color=(255, 255, 255)
        :type solid_color: None or (int, int, int) or str
        :param style: specifying the representation style ('surface', 'edges', 'wireframe', 'points')
        :type style: str
        :param origin: origin of the data (x, y, z): the arrows are drawn at the centers of the cells of
            render_volume, origin + (index + 0.5) * voxel_length
        :type origin: (float, float, float)
        :param window_size: size of the pop-up window
        :type window_size: (int, int)
        :param opacity: opacity of arrows
        :type opacity: float
        :param background: color of the background from (0., 0., 0.) (black) to (1., 1., 1.) (white)
        :type background: (float, float, float)
        :param show_grid: show the grid with the size of the sides
        :type show_grid: bool
        :param cmap: matplotlib colormap to use (overwritten by solid_color if specified)
        :type cmap: str or None
        :param plot_directly: whether to return a Plotter object (to make further changes to it) or show the plot directly
        :type plot_directly: bool
        :param show_axes: show orientation axis in the bottom left corner
        :type show_axes: bool
        :param show_outline: show the bounding box outline of the domain
        :type show_outline: bool
        :param add_to_plot: pass an already existing plotter object to add on top of this plot
        :type add_to_plot: pyvista.Plotter or None
        :param notebook: plotting interactively in a jupyter notebook (overwrites show_grid to False)
        :type notebook: bool
        :param sampling: number of arrows drawn, at voxels with a nonzero vector chosen at random (None draws an
            arrow at each voxel)
        :type sampling: int or None
        :return: None if plot_directly is True, otherwise a plotter object
        :rtype: pyvista.Plotter or None

        :Example:

        >>> import pumapy as puma
        >>> ws_orientation = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"), 1.3e-6)
        Importing ...
        >>> puma.compute_orientation_st(ws_orientation, (90, 255))
        First gradient computation ...
        >>> # puma.render_orientation(ws_orientation)  # to visualize it
    """
    if sampling is not None and (not isinstance(sampling, numbers.Integral) or isinstance(sampling, bool)
                                 or sampling < 1):
        raise Exception("sampling must be a positive integer or None, got {!r}".format(sampling))
    r = Renderer(existing_plot=add_to_plot, filter_type="glyph", workspace=workspace, solid_color=solid_color, style=style,
                 origin=origin, window_size=window_size, opacity=opacity, background=background, show_grid=show_grid,
                 plot_directly=plot_directly, show_axes=show_axes, show_outline=show_outline, cmap=cmap,
                 scale_factor=scale_factor, notebook=notebook, sampling=sampling)

    return r.render()


def render_warp(workspace, scale_factor=1., color_by='magnitude', style='surface', origin=(0., 0., 0.),
                window_size=(1920, 1200), opacity=1., background=(0.3, 0.3, 0.3), show_grid=True, cmap='jet',
                plot_directly=True, show_axes=True, show_outline=True, add_to_plot=None, notebook=False):
    """ Warp a domain by an orientation field: each voxel center is displaced by its orientation vector
        (e.g. a displacement field returned by compute_elasticity, assigned to ws.orientation)

        :param workspace: domain with both matrix and orientation defined
        :type workspace: pumapy.Workspace
        :param scale_factor: scale the orientation by a factor: a vector of length 1 moves its voxel by scale_factor
            voxels (a displacement in the length unit of voxel_length is drawn to scale with 1 / voxel_length)
        :type scale_factor: float
        :param color_by: it can be 'magnitude', which colors warped domain by magnitude of vectors, or 'x', 'y' or 'z',
                         which colors it by the orientation component, or 'matrix', which colors it by the matrix phases
        :type color_by: str
        :param style: specifying the representation style ('surface', 'edges', 'wireframe', 'points')
        :type style: str
        :param origin: origin of the data (x, y, z): voxel centers are drawn at origin + index * voxel_length, as
            in render_contour
        :type origin: (float, float, float)
        :param window_size: size of the pop-up window
        :type window_size: (int, int)
        :param opacity: opacity of the warped domain
        :type opacity: float
        :param background: color of the background from (0., 0., 0.) (black) to (1., 1., 1.) (white)
        :type background: (float, float, float)
        :param show_grid: show the grid with the size of the sides
        :type show_grid: bool
        :param cmap: matplotlib colormap to use
        :type cmap: str
        :param plot_directly: whether to return a Plotter object (to make further changes to it) or show the plot directly
        :type plot_directly: bool
        :param show_axes: show orientation axis in the bottom left corner
        :type show_axes: bool
        :param show_outline: show the bounding box outline of the domain
        :type show_outline: bool
        :param add_to_plot: pass an already existing plotter object to add on top of this plot
        :type add_to_plot: pyvista.Plotter or None
        :param notebook: plotting interactively in a jupyter notebook (overwrites show_grid to False)
        :type notebook: bool
        :return: None if plot_directly is True, otherwise a plotter object
        :rtype: pyvista.Plotter or None

        :Example:

        >>> import pumapy as puma
        >>> import numpy as np
        >>> ws = puma.generate_cylinder_square_array(10, 0.44)
        Generated in: ...
        >>> ws.matrix = np.repeat(ws.matrix, 3, axis=2)
        >>> mat_elast = puma.experimental.ElasticityMap()
        >>> mat_elast.add_isotropic_material((0, 0), 68.3, 0.3)
        >>> mat_elast.add_isotropic_material((1, 1), 379.3, 0.1)
        >>> C_x, u, s, t = puma.experimental.compute_elasticity(ws, mat_elast, direction='x', solver_type='direct')
        Approximate memory requirement for simulation: ...
        >>> ws.orientation = u  # displacement field used as the warp
        >>> # puma.render_warp(ws, scale_factor=10, color_by='matrix')  # to visualize it
    """
    if not isinstance(workspace, Workspace):
        raise Exception('Input is not a pumapy.Workspace.')
    if color_by == "matrix":
        if (workspace.matrix.shape[0] != workspace.orientation.shape[0] or
                workspace.matrix.shape[1] != workspace.orientation.shape[1] or
                workspace.matrix.shape[2] != workspace.orientation.shape[2]):
            raise Exception('Workspace has to have matrix and orientation variables of the same shape.')

    r = Renderer(existing_plot=add_to_plot, filter_type="warp", workspace=workspace, solid_color=color_by, style=style,
                 origin=origin, window_size=window_size, opacity=opacity, background=background, show_grid=show_grid,
                 plot_directly=plot_directly, show_axes=show_axes, show_outline=show_outline, cmap=cmap,
                 scale_factor=scale_factor, notebook=notebook)

    return r.render()


def render_contour_multiphase(workspace, cutoffs, solid_colors=None, style='surface', origin=(0., 0., 0.),
                              window_size=(1920, 1200), opacity=1., background=(0.3, 0.3, 0.3), show_grid=True,
                              plot_directly=True, show_axes=True, show_outline=True, add_to_plot=None, notebook=False):
    """ Contour render for multi-phase materials using Pyvista

        :param workspace: domain (an ndarray must hold whole numbers in 0-65535)
        :type workspace: pumapy.Workspace or numpy.ndarray
        :param cutoffs: n cutoffs is the number of materials. specifies the low and high cutoff ranges
        :type cutoffs: tuple
        :param solid_colors: one solid color per cutoff, e.g. ((255, 255, 255), (0, 0, 0), ...), or None for random
            colors
        :type solid_colors: tuple or None
        :param style: specifying the representation style ('surface', 'edges', 'wireframe', 'points')
        :type style: str
        :param origin: origin of the data (x, y, z): voxel centers are drawn at origin + index * voxel_length,
            half a voxel below the cell centers of render_volume
        :type origin: (float, float, float)
        :param window_size: size of the pop-up window
        :type window_size: (int, int)
        :param opacity: opacity of contour
        :type opacity: float
        :param background: color of the background from (0., 0., 0.) (black) to (1., 1., 1.) (white)
        :type background: (float, float, float)
        :param show_grid: show the grid with the size of the sides
        :type show_grid: bool
        :param plot_directly: whether to return a Plotter object (to make further changes to it) or show the plot directly
        :type plot_directly: bool
        :param show_axes: show orientation axis in the bottom left corner
        :type show_axes: bool
        :param show_outline: show the bounding box outline of the domain
        :type show_outline: bool
        :param add_to_plot: pass an already existing plotter object to add on top of this plot
        :type add_to_plot: pyvista.Plotter or None
        :param notebook: plotting interactively in a jupyter notebook (overwrites show_grid to False)
        :type notebook: bool
        :return: None if plot_directly is True, otherwise a plotter object
        :rtype: pyvista.Plotter or None

        :Example:

        >>> import pumapy as puma
        >>> ws_multiphase = puma.import_3Dtiff(puma.path_to_example_file("100_fiberform.tif"), 1.3e-6)
        Importing ...
        >>> # puma.render_contour_multiphase(ws_multiphase, ((100, 150), (150, 255)))  # to visualize it
    """

    if solid_colors is not None and len(solid_colors) != len(cutoffs):
        raise Exception("solid_colors needs one color per cutoff, got {} colors for {} cutoffs.".format(
            len(solid_colors), len(cutoffs)))
    if add_to_plot is None:
        import pyvista as pv
        p = pv.Plotter(notebook=notebook)
    else:
        p = add_to_plot
    if notebook:  # observed problems in rendering with grid in jupyter
        show_grid = False
    for i, cutoff in enumerate(cutoffs):
        if solid_colors is None:
            solid_color = tuple(np.random.rand(3))
        else:
            solid_color = solid_colors[i]
        r = Renderer(existing_plot=p, filter_type="contour", workspace=workspace, cutoff=cutoff, solid_color=solid_color,
                     style=style, origin=origin, window_size=window_size, opacity=opacity, background=background,
                     show_grid=show_grid, plot_directly=False, show_axes=show_axes, show_outline=show_outline)

        p = r.render()
    if plot_directly:
        p.show()
    else:
        return p


class Renderer:
    def __init__(self, existing_plot=None, filter_type=None, workspace=None, cutoff=None, solid_color=None, style=None,
                 origin=None, window_size=None, opacity=None, background=None, show_grid=None, plot_directly=None,
                 show_axes=None, show_outline=None, cmap=None, scale_factor=None, notebook=None, sampling=None):
        self.filter_type = filter_type
        self.cutoff = cutoff
        self.solid_color = solid_color
        self.style = style
        self.origin = origin
        self.window_size = window_size
        self.opacity = opacity
        self.background = background
        self.show_grid = show_grid
        self.plot_directly = plot_directly
        self.show_axes = show_axes
        self.show_outline = show_outline
        self.cmap = cmap
        self.voxel_length = 1
        self.scale_factor = scale_factor
        self.sampling = sampling

        import pyvista as pv

        if isinstance(workspace, Workspace):
            self.voxel_length = workspace.voxel_length

            if self.filter_type == "glyph":
                self.scale_factor *= self.voxel_length
                self.array = workspace.orientation

            elif self.filter_type == "warp":
                self.scale_factor *= self.voxel_length
                self.array = workspace.matrix
                self.orientation = workspace.orientation
            else:
                self.array = workspace.matrix

        elif isinstance(workspace, np.ndarray):
            if self.filter_type == "glyph":
                if not (workspace.ndim == 4 and workspace.shape[3] == 3):
                    raise Exception("For rendering orientation, need a numpy.ndarray of shape (X, Y, Z, 3)")
            self.array = workspace
        else:
            raise Exception("Need to input either pumapy.Workspace or a numpy.ndarray")

        if self.filter_type != "contour" and self.filter_type != "warp":
            self.grid = pv.ImageData()
            self.grid.origin = self.origin
        elif self.filter_type == "warp":
            # a point per voxel center, at origin + index * voxel_length (the frame of render_contour)
            x = self.origin[0] + self.voxel_length * np.arange(self.orientation.shape[0])
            y = self.origin[1] + self.voxel_length * np.arange(self.orientation.shape[1])
            z = self.origin[2] + self.voxel_length * np.arange(self.orientation.shape[2])
            x, y, z = np.meshgrid(x, y, z, indexing='ij')
            self.grid = pv.StructuredGrid(x, y, z)

        self.filter = None
        if existing_plot is None:
            self.p = pv.Plotter(notebook=notebook)
        else:
            self.p = existing_plot

        if notebook:  # observed problems in rendering with grid in jupyter
            self.show_grid = False

    def render(self):
        self.build_plotter()

        if self.plot_directly:
            self.p.show()
        else:
            return self.p

    def build_plotter(self):
        if self.style == 'edges':
            show_edges = True
            self.style = 'surface'
        else:
            show_edges = False

        if self.filter_type == "threshold":
            self.grid.dimensions = np.array(self.array.shape) + 1
            self.grid.spacing = (self.voxel_length, self.voxel_length, self.voxel_length)
            self.grid["values"] = self.array.flatten(order="F")
            self.filter = self.grid.threshold(self.cutoff)

        elif self.filter_type == "contour":
            tri_mesh = generate_isosurface(self.array, self.cutoff, flag_gaussian=True)
            tri_mesh.verts = tri_mesh.verts * self.voxel_length + self.origin
            tri_mesh.create_mesh()
            self.filter = tri_mesh.mesh

        elif self.filter_type == "glyph":
            self.grid.dimensions = np.array(self.array.shape[:3]) + 1
            self.grid.spacing = (self.voxel_length, self.voxel_length, self.voxel_length)
            self.grid["scalars"] = np.linalg.norm(self.array, axis=3).ravel(order='F')
            self.grid["vectors"] = self.array.reshape(-1, 3, order='F')
            grid = self.grid
            if self.sampling is not None:  # arrows only at a random sample of the voxels with a nonzero vector
                cells = np.flatnonzero(self.grid["scalars"])
                if cells.size == 0:
                    raise Exception("sampling found no voxel with a nonzero vector to draw")
                if cells.size > self.sampling:
                    cells = np.random.choice(cells, self.sampling, replace=False)
                grid = self.grid.extract_cells(cells)
            import pyvista as pv
            self.filter = grid.glyph(orient="vectors", scale="scalars", factor=self.scale_factor, geom=pv.Arrow())

        elif self.filter_type == "warp":
            tmp = np.zeros((self.orientation[:, :, :, 0].size, 3), dtype=float)
            for i in [0, 1, 2]:
                tmp[:, i] = self.orientation[:, :, :, i].ravel(order='F')
            self.grid['vectors'] = tmp
            if self.solid_color == 'magnitude':
                self.grid['scalars'] = np.linalg.norm(self.orientation, axis=3).ravel(order='F')
            elif self.solid_color == 'x':
                self.grid['scalars'] = self.orientation[:, :, :, 0].flatten(order="F")
            elif self.solid_color == 'y':
                self.grid['scalars'] = self.orientation[:, :, :, 1].flatten(order="F")
            elif self.solid_color == 'z':
                self.grid['scalars'] = self.orientation[:, :, :, 2].flatten(order="F")
            else:  # defaulting to matrix, even if not correct
                if self.solid_color != 'matrix':
                    print_warning("Options for color_by input are: 'magnitude', 'x', 'y', 'z', 'matrix'")
                self.grid['scalars'] = self.array.flatten(order="F")
            self.filter = self.grid.warp_by_vector('vectors', factor=self.scale_factor)

        if self.filter_type != "warp":
            self.p.add_mesh(self.filter, color=self.solid_color, show_edges=show_edges, style=self.style,
                            cmap=self.cmap, show_scalar_bar=False, opacity=self.opacity)
        else:
            self.p.add_mesh(self.filter, scalars='scalars', interpolate_before_map=False, show_edges=show_edges,
                            style=self.style, cmap=self.cmap, show_scalar_bar=False, opacity=self.opacity)

        # this is because warp uses solid_color to select what to color the domain by
        if self.solid_color is None or isinstance(self.solid_color, str):
            # the title has to be a unique string for each subplot
            self.p.add_scalar_bar(title="".join([random.choice(string.ascii_letters) for _ in range(10)]),
                                  title_font_size=1, height=0.5, vertical=True, position_x=0.05, position_y=0.3)

        self.p.background_color = self.background
        self.p.window_size = self.window_size
        if self.show_outline:
            self.p.add_bounding_box(color="k")
        if self.show_axes:
            self.p.show_axes()
        if self.show_grid:
            self.p.show_grid()
