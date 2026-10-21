from pumapy.utilities.workspace import Workspace
import numpy as np


class IsotropicConductivityBC:
    """ Store prescribed voxel-center temperatures or potentials for the isotropic FV solver

        :param workspace: domain
        :type workspace: pumapy.Workspace

        :var dirichlet: values to hold fixed, shape (X, Y, Z); initialized to np.inf for unset voxels
        :vartype dirichlet: numpy.ndarray

        Pass as prescribed_bc with direction='' to compute_thermal_conductivity or compute_electrical_conductivity,
        using method='fv' and IsotropicConductivityMap.
        Values can be set on any voxel, including interior voxels. Set at least one finite value; unset values
        remain unknowns. The domain faces are insulated under side_bc='s' or periodic under side_bc='p', including
        across the seam between prescribed boundary voxels.

        MPFA uses AnisotropicConductivityBC instead. FE has no prescribed mode.

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        >>> bc = puma.IsotropicConductivityBC(ws)
        >>> bc.dirichlet[0] = 0  # cold x -ve face
        >>> bc.dirichlet[-1] = 1  # hot x +ve face
    """
    def __init__(self, workspace):
        self.dirichlet = np.full((workspace.len_x(), workspace.len_y(), workspace.len_z()), np.inf, dtype=float)

    def show_dirichlet(self):
        """ Print the prescribed temperatures """
        Workspace.show_matrix(self.dirichlet)


class AnisotropicConductivityBC:
    """ Store prescribed boundary-face temperatures or potentials for the MPFA solver

        :param workspace: domain
        :type workspace: pumapy.Workspace

        :var xfaces: values on the -x and +x faces, shape (2, Y+1, Z+1); initialized to np.nan for unset vertices
        :vartype xfaces: numpy.ndarray
        :var yfaces: values on the -y and +y faces, shape (2, X+1, Z+1); initialized to np.nan
        :vartype yfaces: numpy.ndarray
        :var zfaces: values on the -z and +z faces, shape (2, X+1, Y+1); initialized to np.nan
        :vartype zfaces: numpy.ndarray

        Pass as prescribed_bc with direction='' to compute_thermal_conductivity or compute_electrical_conductivity,
        selecting MPFA through method and cond_map.
        Values are sampled on face-vertex grids and interpolated to the solver's sub-face continuity points.
        Set at least one finite value. Unset vertices retain zero normal flux under side_bc='s' or periodic wrap
        under side_bc='p'. FE has no prescribed mode.

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        >>> bc = puma.AnisotropicConductivityBC(ws)
        >>> bc.xfaces[0] = 0  # cold x -ve face
        >>> bc.xfaces[1] = 1  # hot x +ve face
    """
    def __init__(self, workspace):
        self.xfaces = np.full((2, workspace.matrix.shape[1] + 1, workspace.matrix.shape[2] + 1), np.nan, dtype=float)
        self.yfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[2] + 1), np.nan, dtype=float)
        self.zfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[1] + 1), np.nan, dtype=float)


class ElasticityBC:
    """ Prescribed (Dirichlet) displacements for compute_stress_analysis (MPSA solver). Values are sampled on
        the boundary-face vertex grids per displacement component; unset components (np.nan) keep the side_bc
        closure (mirrored across the face under 's', leaving the normal displacement free unlike a roller;
        wrapped to the opposite face under 'p'; neither is a traction-free surface), and at least one component
        must be set. Prescribing too few components leaves rigid-body modes unconstrained (a singular system);
        one fully prescribed face removes them.

        :param workspace: domain
        :type workspace: Workspace

        :var xfaces: of size (2, Y+1, Z+1, 3), the (ux, uy, uz) displacements on the -x and +x faces,
            initialized as np.nan
        :vartype xfaces: np.ndarray
        :var yfaces: of size (2, X+1, Z+1, 3), the displacements on the -y and +y faces, initialized as np.nan
        :vartype yfaces: np.ndarray
        :var zfaces: of size (2, X+1, Y+1, 3), the displacements on the -z and +z faces, initialized as np.nan
        :vartype zfaces: np.ndarray

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((10, 10, 10), 1)
        >>> bc = puma.experimental.ElasticityBC(ws)
        >>> bc.xfaces[0] = 0  # clamp the x -ve face
        >>> bc.xfaces[1, :, :, 0] = 0.1  # pull the x +ve face along x
    """
    def __init__(self, workspace):
        self.xfaces = np.full((2, workspace.matrix.shape[1] + 1, workspace.matrix.shape[2] + 1, 3), np.nan, dtype=float)
        self.yfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[2] + 1, 3), np.nan, dtype=float)
        self.zfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[1] + 1, 3), np.nan, dtype=float)
