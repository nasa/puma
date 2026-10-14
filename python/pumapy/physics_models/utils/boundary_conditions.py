from pumapy.utilities.workspace import Workspace
import numpy as np


class IsotropicConductivityBC:
    """ Prescribed (Dirichlet) temperatures for the isotropic finite volume conductivity solver, passed as
        prescribed_bc with direction=''. Values are held fixed at voxel centers, on any voxel; unset voxels
        (np.inf) remain ordinary unknowns solved by the PDE, and at least one voxel must be set. The MPFA and
        MPSA solvers take their values on the boundary-face vertices instead (AnisotropicConductivityBC,
        ElasticityBC); method='fe' has no prescribed mode.

        :param workspace: domain
        :type workspace: Workspace

        :var dirichlet: of size (X, Y, Z), the temperatures to hold fixed at voxel centers, initialized as np.inf
        :vartype dirichlet: np.ndarray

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
    """ Prescribed (Dirichlet) temperatures for the MPFA conductivity solver, passed as prescribed_bc with
        direction=''. Values are sampled on the boundary-face vertex grids and interpolated by the solver to its
        sub-face continuity points; unset vertices (np.nan) keep the side_bc closure (zero-normal-flux symmetry
        under 's', periodic wrap under 'p'), and at least one vertex must be set.

        :param workspace: domain
        :type workspace: Workspace

        :var xfaces: of size (2, Y+1, Z+1), the temperatures on the -x and +x faces, initialized as np.nan
        :vartype xfaces: np.ndarray
        :var yfaces: of size (2, X+1, Z+1), the temperatures on the -y and +y faces, initialized as np.nan
        :vartype yfaces: np.ndarray
        :var zfaces: of size (2, X+1, Y+1), the temperatures on the -z and +z faces, initialized as np.nan
        :vartype zfaces: np.ndarray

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
        closure (symmetry/roller under 's', periodic wrap under 'p', not a traction-free surface), and at least
        one component must be set. Prescribing too few components leaves rigid-body modes unconstrained (a
        singular system); one fully prescribed face removes them.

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
