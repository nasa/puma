from pumapy.utilities.workspace import Workspace
import numpy as np


class IsotropicConductivityBC:
    def __init__(self, workspace):
        """ Conductivity prescribed dirichlet boundary conditions class.

            N.B. IsotropicConductivityBC and AnisotropicConductivityBC classes have a different way of providing
            dirichlet BC due to the underlying numerical method:
            IsotropicConductivityBC are enforced in the voxel centers, whereas AnisotropicConductivityBC and ElasticityBC
            (based on the MPFA and MPSA methods), apply the dirichlet bc on the voxel sides.

            :param workspace: domain
            :type workspace: Workspace

            :var dirichlet: of size (X, Y, Z), the temperatures to hold fixed at voxel centers, initialized as
                np.inf (unset np.inf voxels remain ordinary unknowns; at least one voxel must be set)
            :vartype dirichlet: np.ndarray
        """
        self.dirichlet = np.full((workspace.len_x(), workspace.len_y(), workspace.len_z()), np.inf, dtype=float)

    def show_dirichlet(self):
        Workspace.show_matrix(self.dirichlet)


class AnisotropicConductivityBC:
    def __init__(self, workspace):
        """ Conductivity prescribed dirichlet boundary conditions class.

            :param workspace: domain
            :type workspace: Workspace

            :var xfaces: of size (2, Y+1, Z+1), the temperature to impose on the X faces (-ve and +ve) sampled on the
                boundary-face vertex grid, initialized as np.nan (unset vertices keep the side_bc closure:
                zero-normal-flux symmetry under 's', periodic wrap under 'p'; at least one vertex must be set)
            :vartype xfaces: np.ndarray
            :var yfaces: of size (2, X+1, Z+1), the temperature to impose on the Y faces (-ve and +ve) sampled on the
                boundary-face vertex grid, initialized as np.nan
            :vartype yfaces: np.ndarray
            :var zfaces: of size (2, X+1, Y+1), the temperature to impose on the Z faces (-ve and +ve) sampled on the
                boundary-face vertex grid, initialized as np.nan
            :vartype zfaces: np.ndarray
        """
        self.xfaces = np.full((2, workspace.matrix.shape[1] + 1, workspace.matrix.shape[2] + 1), np.nan, dtype=float)
        self.yfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[2] + 1), np.nan, dtype=float)
        self.zfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[1] + 1), np.nan, dtype=float)


class ElasticityBC:
    def __init__(self, workspace):
        """ Elasticity prescribed dirichlet boundary conditions class.

            Note: prescribing too few components leaves rigid-body modes unconstrained (a singular
            system); one fully prescribed face removes them.

            :param workspace: domain
            :type workspace: Workspace

            :var xfaces: of size (2, Y+1, Z+1, 3), the displacements to impose on the X faces (-ve and +ve) sampled on
                the boundary-face vertex grid per component, initialized as np.nan (unset components keep the side_bc
                closure: symmetry/roller under 's', periodic wrap under 'p', not a traction-free surface; at least
                one component must be set)
            :vartype xfaces: np.ndarray
            :var yfaces: of size (2, X+1, Z+1, 3), the displacements to impose on the Y faces (-ve and +ve) sampled on
                the boundary-face vertex grid per component, initialized as np.nan
            :vartype yfaces: np.ndarray
            :var zfaces: of size (2, X+1, Y+1, 3), the displacements to impose on the Z faces (-ve and +ve) sampled on
                the boundary-face vertex grid per component, initialized as np.nan
            :vartype zfaces: np.ndarray
        """
        self.xfaces = np.full((2, workspace.matrix.shape[1] + 1, workspace.matrix.shape[2] + 1, 3), np.nan, dtype=float)
        self.yfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[2] + 1, 3), np.nan, dtype=float)
        self.zfaces = np.full((2, workspace.matrix.shape[0] + 1, workspace.matrix.shape[1] + 1, 3), np.nan, dtype=float)
