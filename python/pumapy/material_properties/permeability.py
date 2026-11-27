"""
The following FE numerical method and implementation are based on the following research paper:

Lopes, P.C., Vianna, R.S., Sapucaia, V.W., Semeraro, F., Leiderman, R. and Pereira, A.M., 2023.
Simulation toolkit for digital material characterization of large image-based microstructures.
Computational Materials Science, 219, p.112021.
(https://www.sciencedirect.com/science/article/pii/S0927025623000150)
"""
from pumapy.physics_models.finite_element.fe_permeability import Permeability


def compute_permeability(workspace, solid_cutoff, direction, tol=1e-6, maxiter=50000, solver_type='minres',
                         display_iter=True, matrix_free=True, precondition=True, output_fields=True):
    """ Compute the permeability tensor of a periodic cell with a Q1-Q1 FE Stokes solver

        :param workspace: domain containing both solid and fluid voxels
        :type workspace: pumapy.Workspace
        :param solid_cutoff: inclusive range (low, high) of the solid phase; all other voxels are fluid
        :type solid_cutoff: (int, int)
        :param direction: loaded direction, 'x', 'y' or 'z', or 'all' to solve the three in turn;
            solver_type='direct' always solves all three
        :type direction: str
        :param tol: relative tolerance of the solver, on the true residual ||b - Ax|| / ||b||
        :type tol: float
        :param maxiter: iteration limit of the iterative solver for each loaded direction, restarts included
        :type maxiter: int
        :param solver_type: 'minres' (default) or 'direct'
        :type solver_type: str
        :param display_iter: display iteration progress
        :type display_iter: bool
        :param matrix_free: use the matrix-free operator (iterative solvers only)
        :type matrix_free: bool
        :param precondition: scale MINRES by a positive diagonal, which usually reduces the iterations; direct
            solves ignore it
        :type precondition: bool
        :param output_fields: return the velocity fields; otherwise each field is None. With direction='all', False
            also saves the memory of keeping each direction's field
        :type output_fields: bool
        :return: ``(keff, (ux, uy, uz))``:

            * keff: permeability tensor, shape (3, 3), in the square of the length unit of workspace.voxel_length.
              Columns for directions not solved are zero.
            * ux, uy, uz: velocity fields for loading along x, y and z, respectively. Each is a vector field of
              shape (X, Y, Z, 3), not a velocity component. A field is None if its direction was not solved or
              output_fields=False.
        :rtype: (numpy.ndarray, tuple)
        :raises ValueError: if solver_type is unsupported
        :raises Exception: if inputs are invalid, the solver does not reach tol within maxiter iterations, or its
            solution is non-finite

        Each solve uses unit viscosity and a unit mean pressure gradient along the loaded direction. The domain
        mean of its velocity field equals the corresponding column of keff. The pressure field is not returned.

        Every solve must meet tol on the true relative residual. MINRES stops on its own estimate of the residual, so
        it is restarted from the current solution until the true residual meets tol; an Exception is raised if
        maxiter iterations are not enough. A direct solve that does not meet tol falls back to MINRES with a warning.
        Direct solves are practical only for small domains.

        Channels and throats must span several voxels; curved walls converge more slowly than flat ones. Closed
        pores and blocked directions carry no flow, to solver tolerance. Throats one or two voxels wide are not
        resolved and can carry spurious flow. The pressure stabilization also relaxes mass conservation locally, so
        in a narrow throat the flux through one cross-section can differ from the mean flow.

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.Workspace.from_shape_value((8, 8, 8), 1)
        >>> ws[2:6, 2:6, :] = 0  # a straight fluid channel along z
        >>> keff, (ux, uy, uz) = puma.compute_permeability(ws, (1, 1), direction='z', display_iter=False)
        Approximate memory requirement for simulation: ...
        >>> keff.shape, ux is None, uy is None, uz.shape
        ((3, 3), True, True, (8, 8, 8, 3))

        For a seeded fiber sample, the solid cutoff includes all generated fiber labels. Setting voxel_length
        in meters gives permeability in square meters. This small domain illustrates the workflow; use a
        representative volume and check resolution for material estimates.

        >>> import numpy as np
        >>> np.random.seed(1)
        >>> fibers = puma.generate_random_fibers_transverseisotropic(
        ...     (32, 32, 32), radius=3, porosity=0.7, direction='x', variation=15)
        Fibers created...
        >>> fibers.voxel_length = 1e-6
        >>> keff, (ux, uy, uz) = puma.compute_permeability(
        ...     fibers, (1, fibers.max()), direction='x', display_iter=False)
        Approximate memory requirement for simulation: ...
        >>> print("k_xx = {:.2e} m^2".format(keff[0, 0]))
        k_xx = 9.49e-13 m^2
        >>> ux.shape  # the full velocity field for loading along x
        (32, 32, 32, 3)
    """
    solver = Permeability(workspace, solid_cutoff, direction, tol, maxiter, solver_type, display_iter,
                          matrix_free, precondition, output_fields)

    solver.error_check()

    solver.log_input()
    solver.compute()
    solver.log_output()
    return solver.keff, (solver.ux, solver.uy, solver.uz)
