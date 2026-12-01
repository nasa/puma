"""I/O importers for PuMA workspaces.

All importers return arrays in PuMA's canonical (x, y, z) layout (see
`pumapy.Workspace` docstring). Source-format transposes happen here:

- TIFF: tifffile reads pages as (z, y, x); we transpose to (x, y, z).
- VTI/VTK: native (x, y, z); reshaped with ``order='F'``.
- CHFEM binary: stored as (z, x, y) and rotated back to (x, y, z) by
  ``rotate_domain=True`` in the field importers.
"""
import tifffile
import numpy as np
import pickle
import struct
from pumapy.utilities.workspace import Workspace, _to_uint16, _value_range
from pumapy.utilities.logger import Logger
from os import path
from vtkmodules.util.numpy_support import vtk_to_numpy
from vtkmodules.vtkIOXML import vtkXMLImageDataReader, vtkXMLUnstructuredGridReader
from vtkmodules.vtkIOLegacy import vtkDataSetReader


def io_logs(ws, filename, input=True):
    if input:
        s = ["Importing", "from "]
    else:
        s = ["Exporting", "to "]
    ws.log.log_section(s[0] + " Domain " + s[1] + filename)
    ws.log.write_log()


def _require_file(filename):
    if not path.exists(filename):
        raise Exception("File " + filename + " not found.")


# single-sample interpretations read as scalar data (palette images hold label indices)
_SCALAR_PHOTOMETRIC = (tifffile.PHOTOMETRIC.MINISWHITE, tifffile.PHOTOMETRIC.MINISBLACK, tifffile.PHOTOMETRIC.PALETTE)


def import_3Dtiff(filename, voxel_length=1e-6, import_ws=True):
    """ Import a 2D or 3D tiff image

        Reads one grayscale or palette (label index) image with its stored values: a 2-D page, or a page stack
        whose page axis maps to PuMA's z whatever the file's metadata calls it (slices, channels or frames; no
        channel or time point is selected). Raises for color or alpha samples, several images in one file, more
        than three dimensions, and values that are not whole numbers in 0-65535 (e.g. the fractional
        floating-point values of a stack normalized to [0, 1]: rescale it first).

        :param filename: filepath and name
        :type filename: str
        :param voxel_length: size of a voxel side
        :type voxel_length: float
        :param import_ws: if True returns a pumapy.Workspace, otherwise a numpy.ndarray
        :type import_ws: bool
        :return: domain
        :rtype: pumapy.Workspace or numpy.ndarray

        :Example:

        >>> import pumapy as puma
        >>> ws_tiff = puma.import_3Dtiff(puma.path_to_example_file("50_artfibers.tif"), 1.3e-6, import_ws=True)
        Importing ...
        >>> ws_tiff.get_shape()
        (50, 50, 50)
    """
    print("Importing " + filename + " ... ", end='')

    _require_file(filename)

    with tifffile.TiffFile(filename) as tif:
        if len(tif.series) > 1:
            raise Exception("{0} holds {1} images (TIFF series): import_3Dtiff reads files with one image or "
                            "page stack.".format(filename, len(tif.series)))
        page = tif.series[0].keyframe
        if page.samplesperpixel > 1 or page.photometric not in _SCALAR_PHOTOMETRIC:
            raise Exception("{0} has {1} samples per pixel (photometric {2}): import_3Dtiff reads single-channel "
                            "grayscale or palette images only.".format(
                                filename, page.samplesperpixel, getattr(page.photometric, 'name', page.photometric)))
        nparray = tif.series[0].asarray()
    if nparray.ndim > 3:
        raise Exception("{0} holds a {1}-D image: import_3Dtiff reads 2-D images and 3-D stacks only.".format(
            filename, nparray.ndim))

    with np.errstate(invalid='ignore'):
        converted = nparray.astype(np.uint16, copy=False)  # uint16 data is not copied
    # compared slice by slice to avoid a full-size temporary
    if not np.can_cast(nparray.dtype, np.uint16) and \
            not all(np.array_equal(c, a) for c, a in zip(converted, nparray)):
        raise Exception("{0} stores {1} values in {2} that are not all whole numbers in 0-65535 (a workspace holds "
                        "unsigned 16-bit integers): rescale or convert the data first.".format(
                            filename, nparray.dtype, _value_range(nparray)))
    nparray = converted

    if nparray.ndim == 2:
        nparray = nparray[:, :, np.newaxis]
        nparray = nparray.transpose(1, 0, 2)
    else:
        nparray = nparray.transpose(2, 1, 0)
    print("Done")

    if import_ws:
        ws = Workspace()
        ws.matrix = nparray  # converted above: no second copy
        ws.set_voxel_length(voxel_length)
        io_logs(ws, filename)
        return ws
    return nparray


def import_bin(filename, trusted=False):
    """ Import a pumapy.Workspace from binary (.pumapy extension)

        .. warning::
            This function uses ``pickle.load``, which executes code embedded
            in the file while decoding it. Only open ``.pumapy`` files from
            trusted sources; a malicious file can run arbitrary Python on
            the caller's machine. Pass ``trusted=True`` to confirm the source.

        :param filename: filepath and name
        :type filename: str
        :param trusted: must be True to load the file; callers must
            acknowledge the pickle-based code-execution risk
        :type trusted: bool
        :return: domain
        :rtype: pumapy.Workspace

        :Example:

        >>> import pumapy as puma
        >>> ws_binary = puma.import_bin(puma.path_to_example_file("fibers_with_orientation.pumapy"), trusted=True)
        Importing ...
    """
    if not trusted:
        raise Exception(
            "import_bin loads the file with pickle, which can run arbitrary code. Pass trusted=True "
            "to confirm the .pumapy file is from a trusted source.")

    print("Importing " + filename + " ... ", end='')

    _require_file(filename)

    pumapy_file = open(filename, 'rb')
    ws = pickle.load(pumapy_file)
    pumapy_file.close()
    # files from 3.2.x and earlier store voxel_length as a plain attribute
    if 'voxel_length' in ws.__dict__:
        ws.voxel_length = ws.__dict__.pop('voxel_length')
    # the pickled logger points at the exporting session's log file: continue its text in this session
    log = Logger()
    log.log = getattr(ws.log, 'log', "")
    ws.log = log
    print("Done")
    io_logs(ws, filename)
    return ws


def import_vti(filename, voxel_length=None, import_ws=True):
    """ Import either a legacy VTK file (.vtk) or a vtkImageData file (.vti)

        With import_ws=True the file must hold at most one scalar array (the matrix, zero if absent) and at most
        one 3-component array (the orientation), at least one of them, either as cell data or as point data but
        not both; other layouts raise, import them with import_ws=False.

        :param filename: filepath and name
        :type filename: str
        :param voxel_length: voxel_length. If None, the file's voxel spacing is used, which must be isotropic
        :type voxel_length: float
        :param import_ws: True returns a pumapy.Workspace (data of whole numbers in 0-65535), otherwise a dict of
            ndarrays
        :type import_ws: bool
        :return: if import_ws is True, then it returns a pumapy.Workspace.
            if import_ws is False, it returns a dictionary of ndarrays as {"name1": data1, "name2": data2 ...}
        :rtype: pumapy.Workspace or {str: numpy.ndarray}

        :Example:

        >>> import pumapy as puma
        >>> ws_vtk = puma.import_vti(puma.path_to_example_file("fibers_with_orientation.vti"))
        Importing ...
    """
    print("Importing " + filename + " ... ", end='')

    _require_file(filename)

    if filename.lower().endswith(".vti"):
        reader = vtkXMLImageDataReader()
        reader.SetFileName(filename)
        reader.Update()
        vtkobject = reader.GetOutput()

    elif filename.lower().endswith(".vtk"):
        reader = vtkDataSetReader()
        reader.SetFileName(filename)
        reader.ReadAllScalarsOn()
        reader.ReadAllColorScalarsOn()
        reader.ReadAllNormalsOn()
        reader.ReadAllTCoordsOn()
        reader.ReadAllVectorsOn()
        reader.Update()  # reading
        vtkobject = reader.GetOutputDataObject(0)

    else:
        raise Exception("File of an unrecognized extension, only .vti and .vtk supported.")

    shape = vtkobject.GetDimensions()
    orientation = None

    if vtkobject.GetPointData().GetNumberOfArrays() == 0 and vtkobject.GetCellData().GetNumberOfArrays() == 0:
        raise Exception("No CELL_DATA or POINT_DATA arrays detected in file.")

    if import_ws:

        if voxel_length is None:
            if not hasattr(vtkobject, "GetSpacing"):  # e.g. rectilinear grids
                raise Exception("{0} has no uniform voxel spacing: pass voxel_length to set it.".format(filename))
            spacing = vtkobject.GetSpacing()
            if not np.allclose(spacing, spacing[0], rtol=1e-6, atol=0):
                raise Exception("{0} has anisotropic voxel spacing {1}: a workspace holds one voxel length, pass "
                                "voxel_length to set it explicitly.".format(filename, spacing))
            voxel_length = spacing[0]

        cells, points = vtkobject.GetCellData(), vtkobject.GetPointData()
        if cells.GetNumberOfArrays() > 0 and points.GetNumberOfArrays() > 0:
            raise Exception("{0} holds both cell and point arrays: set import_ws=False to import them.".format(
                filename))
        data = cells if cells.GetNumberOfArrays() > 0 else points
        # CellData has one fewer entry per axis than GetDimensions() (one on an axis of one point);
        # PointData has the same count as GetDimensions()
        dshape = tuple(max(s - 1, 1) for s in shape) if data is cells else tuple(shape)

        # at most one scalar field and one 3-component orientation field, in either order
        arrays = [vtk_to_numpy(data.GetArray(i)) for i in range(data.GetNumberOfArrays())]
        scalars = [a for a in arrays if a.ndim == 1]
        vectors = [a for a in arrays if a.ndim == 2 and a.shape[1] == 3]
        if len(scalars) > 1 or len(vectors) > 1 or len(scalars) + len(vectors) < len(arrays):
            raise Exception("{0} holds arrays other than one scalar field and one 3-component orientation field: set "
                            "import_ws=False to import them.".format(filename))
        nparray = None
        if scalars:
            nparray = _to_uint16(scalars[0].reshape(*dshape, order="F"), "The scalar field of " + filename,
                                 hint="set import_ws=False to import its values unchanged")
        if vectors:
            orientation = vectors[0].reshape(*dshape, 3, order="F")
        print("Done")

        if nparray is None:
            ws = Workspace.from_shape(dshape)
        else:
            ws = Workspace()
            ws.matrix = nparray  # converted above: no second copy
        if orientation is not None:
            ws.set_orientation(orientation)
        ws.set_voxel_length(voxel_length)
        io_logs(ws, filename)
        return ws

    else:
        nparray_list = dict()
        cell_shape = tuple(max(s - 1, 1) for s in shape)
        point_shape = (shape[0], shape[1], shape[2])
        for i in range(vtkobject.GetCellData().GetNumberOfArrays()):
            tmp = vtk_to_numpy(vtkobject.GetCellData().GetArray(i))
            if tmp.ndim == 1:
                tmp = tmp.reshape(*cell_shape, order="F")
            else:
                tmp = tmp.reshape(*cell_shape, tmp.shape[1], order="F")
            nparray_list[vtkobject.GetCellData().GetArrayName(i)] = tmp
        for i in range(vtkobject.GetPointData().GetNumberOfArrays()):
            tmp = vtk_to_numpy(vtkobject.GetPointData().GetArray(i))
            if tmp.ndim == 1:
                tmp = tmp.reshape(*point_shape, order="F")
            else:
                tmp = tmp.reshape(*point_shape, tmp.shape[1], order="F")
            nparray_list[vtkobject.GetPointData().GetArrayName(i)] = tmp
        print("Done")
        return nparray_list


def import_weave_vtu(filename):
    """ Import TexGen vtu weave in a pumapy.Workspace

        Reads the YarnIndex and the optional Orientation cell arrays of a voxel grid written by export_weave_vtu or
        by the TexGen GUI (Windows), and the grid shape from the grid itself. The workspace keeps the default
        voxel_length (the TexGen voxel size is not read): set it after importing.

        :param filename: file path and name (the .vtu extension can be omitted)
        :type filename: str
        :return: voxelized weave from TexGen
        :rtype: pumapy.Workspace
    """

    if not path.exists(filename) and path.exists(filename + '.vtu'):
        filename += '.vtu'
    _require_file(filename)
    print("Importing " + filename + " ... ", end='')

    reader = vtkXMLUnstructuredGridReader()
    reader.SetFileName(filename)
    reader.Update()  # reading
    vtkobject = reader.GetOutputDataObject(0)
    cells = vtkobject.GetCellData()

    count = vtkobject.GetNumberOfCells()
    if count == 0:
        raise Exception("{0} holds no cells: import_weave_vtu reads TexGen voxel grids.".format(filename))
    # shape from the distinct point coordinates per axis (TexGen rounds them, so voxel widths vary); x runs fastest
    points = vtk_to_numpy(vtkobject.GetPoints().GetData())
    shape = tuple(len(np.unique(points[:, i])) - 1 for i in range(3))
    if int(np.prod(shape)) != count:
        raise Exception("{0} holds {1} cells, not the {2} voxels of its points: import_weave_vtu reads TexGen voxel "
                        "grids.".format(filename, count, " x ".join(str(n) for n in shape)))

    # by name: TexGen GUI exports hold four more arrays
    if cells.GetArray("YarnIndex") is None:
        raise Exception("{0} has no YarnIndex cell array (it holds {1}): import_weave_vtu reads TexGen voxel "
                        "grids.".format(filename, [cells.GetArrayName(i) for i in range(cells.GetNumberOfArrays())]))
    yarn_index = vtk_to_numpy(cells.GetArray("YarnIndex"))
    orientation = None if cells.GetArray("Orientation") is None else vtk_to_numpy(cells.GetArray("Orientation"))
    for name, array, expected in (("YarnIndex", yarn_index, (count,)), ("Orientation", orientation, (count, 3))):
        if array is not None and array.shape != expected:
            raise Exception("{0}: {1} has the shape {2}, not {3}.".format(filename, name, array.shape, expected))

    ws = Workspace.from_array((yarn_index + 1).reshape(*shape, order="F"))
    if orientation is not None:
        ws.set_orientation(orientation.reshape(*shape, 3, order="F"))

    print("Done")
    io_logs(ws, filename)
    return ws


def import_scalar_field_from_chfem(filename, domain_shape, rotate_domain=True):
    """ Import scalar field (e.g. temperature, pressure) output from
        CHFEM_GPU CUDA kernels (https://gitlab.com/cortezpedro/chfem_gpu)

        :param filename: file path and name of .bin file
        :type filename: str
        :param domain_shape: shape of domain for which the scalar field was generated
        :type domain_shape: (int, int, int)
        :param rotate_domain: rotate the domain to be in the same format as export
        :type rotate_domain: bool
        :return: scalar field (X, Y, Z)
        :rtype: numpy.ndarray
    """
    converted_shape = (domain_shape[2], domain_shape[0], domain_shape[1])
    chpack_domain = np.fromfile(filename).reshape(converted_shape)
    if rotate_domain:
        chpack_domain = np.rot90(chpack_domain, axes=(0, 1))
        chpack_domain = np.rot90(chpack_domain, axes=(1, 2))
        chpack_domain = np.rot90(chpack_domain, axes=(0, 1))
        chpack_domain = np.rot90(chpack_domain, axes=(0, 1))

    return chpack_domain


def import_vector_field_from_chfem(filename, domain_shape, rotate_domain=True, correct_direction=None):
    """ Import vector field (e.g. heat flux, displacement, velocity) output from
        CHFEM_GPU CUDA kernels (https://gitlab.com/cortezpedro/chfem_gpu)

        :param filename: file path and name of .bin file
        :type filename: str
        :param domain_shape: shape of domain for which the scalar field was generated
        :type domain_shape: (int, int, int)
        :param rotate_domain: rotate the domain to be in the same format as export
        :type rotate_domain: bool
        :param correct_direction: simulation direction ('x', 'y', or 'z') whose solve to convert into
            PuMA's frame (the chfem frame is x-reflected relative to PuMA's); None returns
            chfem-frame components
        :type correct_direction: str
        :return: vector field (X, Y, Z, 3)
        :rtype: numpy.ndarray
    """
    chpack_domain = np.fromfile(filename, dtype=float)
    converted_shape = (domain_shape[2], domain_shape[0], domain_shape[1])

    orientation = np.zeros(converted_shape + (3,))
    orientation[:, :, :, 0] = chpack_domain[0::3].reshape(converted_shape)
    orientation[:, :, :, 1] = chpack_domain[1::3].reshape(converted_shape)
    orientation[:, :, :, 2] = chpack_domain[2::3].reshape(converted_shape)

    if correct_direction is not None:
        correct_direction = str(correct_direction).lower()
        if correct_direction not in ('x', 'y', 'z'):
            raise ValueError("correct_direction must be None, 'x', 'y' or 'z'.")
        if correct_direction == 'x':
            orientation[:, :, :, 1] = - orientation[:, :, :, 1]
            orientation[:, :, :, 2] = - orientation[:, :, :, 2]
        else:
            orientation[:, :, :, 0] = - orientation[:, :, :, 0]

    if rotate_domain:
        orientation = np.rot90(orientation, axes=(0, 1))
        orientation = np.rot90(orientation, axes=(1, 2))
        orientation = np.rot90(orientation, axes=(0, 1))
        orientation = np.rot90(orientation, axes=(0, 1))

    return orientation


def import_stress_field_from_chfem(filename, domain_shape, rotate_domain=True):
    """ Import stress fields output from
        CHFEM_GPU CUDA kernels (https://gitlab.com/cortezpedro/chfem_gpu)

        The components are returned as chfem writes them, in its frame and component order: the first three of
        each voxel's six values as the normal stresses, the last three as the shear stresses (no frame conversion,
        unlike the correct_direction option of import_vector_field_from_chfem).

        :param filename: file path and name of .bin file
        :type filename: str
        :param domain_shape: shape of domain for which the scalar field was generated
        :type domain_shape: (int, int, int)
        :param rotate_domain: rotate the domain to be in the same format as export
        :type rotate_domain: bool
        :return: normal stresses (X, Y, Z, 3) and shear stresses (X, Y, Z, 3)
        :rtype: (numpy.ndarray, numpy.ndarray)
    """
    chpack_domain = np.fromfile(filename, dtype=float)
    converted_shape = (domain_shape[2], domain_shape[0], domain_shape[1])

    sigma = np.zeros(converted_shape + (3,))
    tau = np.zeros(converted_shape + (3,))
    sigma[:, :, :, 0] = chpack_domain[0::6].reshape(converted_shape)
    sigma[:, :, :, 1] = chpack_domain[1::6].reshape(converted_shape)
    sigma[:, :, :, 2] = chpack_domain[2::6].reshape(converted_shape)
    tau[:, :, :, 0] = chpack_domain[3::6].reshape(converted_shape)
    tau[:, :, :, 1] = chpack_domain[4::6].reshape(converted_shape)
    tau[:, :, :, 2] = chpack_domain[5::6].reshape(converted_shape)

    if rotate_domain:
        sigma = np.rot90(sigma, axes=(0, 1))
        sigma = np.rot90(sigma, axes=(1, 2))
        sigma = np.rot90(sigma, axes=(0, 1))
        sigma = np.rot90(sigma, axes=(0, 1))
        tau = np.rot90(tau, axes=(0, 1))
        tau = np.rot90(tau, axes=(1, 2))
        tau = np.rot90(tau, axes=(0, 1))
        tau = np.rot90(tau, axes=(0, 1))

    return sigma, tau


def import_sparta_implicit_surfaces(filename, dimension=3, voxel_length=1e-6, import_ws=True, extend_to_boundary=True):
    """ Import SPARTA implicit surfaces (.isurf, one byte per voxel)

        :param filename: filepath and name
        :type filename: str
        :param dimension: dimensionality of imported sparta structure
        :type dimension: int
        :param voxel_length: size of a voxel side
        :type voxel_length: float
        :param import_ws: if True returns a pumapy.Workspace, otherwise a numpy.ndarray
        :type import_ws: bool
        :param extend_to_boundary: if True recreates nonzero boundary values as extension of inner structure, otherwise all boundary values equal zero
        :type extend_to_boundary: bool
        :return: domain
        :rtype: pumapy.Workspace or numpy.ndarray

        :Example:

        >>> import pumapy as puma
        >>> ws = puma.import_bin(puma.path_to_example_file("fibers_with_orientation.pumapy"), trusted=True)
        Importing ...
        >>> puma.experimental.export_sparta_implicit_surfaces("surfaces", ws)
        Exporting ...
        >>> surf = puma.experimental.import_sparta_implicit_surfaces("surfaces.pumapy.isurf", dimension=3, voxel_length=1.0e-6, import_ws=False)
        Importing ...
    """
    print("Importing " + filename + " ... ", end='')

    _require_file(filename)

    if dimension not in [2, 3]:
        raise Exception("Dimension must be 2 or 3.")

    # read sparta binary file
    f = open(filename, 'rb')
    b = bytearray(f.read())
    f.close()
    # 2D
    if dimension == 2:
        # extract domain size
        nx, ny = struct.unpack_from("2i", b, 0)
        nz = 1
        nparray = np.zeros((nx,ny,nz))
        # extract matrix
        for i in range(nx):
            for j in range(ny):
                nparray[i,j] = b[8+i+nx*j]
        if extend_to_boundary:
            # extend border lines
            nparray[0,:] = nparray[1,:]
            nparray[nx-1,:] = nparray[nx-2,:]
            nparray[1:-1,0] = nparray[1:-1,1]
            nparray[1:-1,ny-1] = nparray[1:-1,ny-2]
            # extend corner points
            nparray[0,0] = 1/2*(nparray[1,0]+nparray[0,1])
            nparray[nx-1,0] = 1/2*(nparray[nx-2,0]+nparray[nx-1,1])
            nparray[0,ny-1] = 1/2*(nparray[1,ny-1]+nparray[0,ny-2])
            nparray[nx-1,ny-1] = 1/2*(nparray[nx-2,ny-1]+nparray[nx-1,ny-2])
    # 3D
    if dimension == 3:
        # extract domain size
        nx, ny, nz = struct.unpack_from("3i", b, 0)
        nparray = np.zeros((nx,ny,nz))
        # extract matrix
        for i in range(nx):
            for j in range(ny):
                for k in range(nz):
                    nparray[i,j,k] = b[12+i+nx*j+nx*ny*k]
        if extend_to_boundary:
            # extend boundary faces
            nparray[0,:,:] = nparray[1,:,:]
            nparray[nx-1,:,:] = nparray[nx-2,:,:]
            nparray[:,0,1:-1] = nparray[:,1,1:-1]
            nparray[:,ny-1,1:-1] = nparray[:,ny-2,1:-1]
            nparray[:,1:-1,0] = nparray[:,1:-1,1]
            nparray[:,1:-1,nz-1] = nparray[:,1:-1,nz-2]
            # extend border lines
            nparray[1:-1,0,:] = nparray[1:-1,1,:]
            nparray[1:-1,ny-1,:] = nparray[1:-1,ny-2,:]
            nparray[1:-1,:,0] = nparray[1:-1,:,1]
            nparray[1:-1,:,nz-1] = nparray[1:-1,:,nz-2]
            # extend corner points
            nparray[0,0,0] = 1/3*(nparray[1,0,0]+nparray[0,1,0]+nparray[0,0,1])
            nparray[nx-1,0,0] = 1/3*(nparray[nx-2,0,0]+nparray[nx-1,1,0]+nparray[nx-1,0,1])
            nparray[0,ny-1,0] = 1/3*(nparray[1,ny-1,0]+nparray[0,ny-2,0]+nparray[0,ny-1,1])
            nparray[nx-1,ny-1,0] = 1/3*(nparray[nx-2,ny-1,0]+nparray[nx-1,ny-2,0]+nparray[nx-1,ny-1,1])
            nparray[0,0,nz-1] = 1/3*(nparray[1,0,nz-1]+nparray[0,1,nz-1]+nparray[0,0,nz-2])
            nparray[nx-1,0,nz-1] = 1/3*(nparray[nx-2,0,nz-1]+nparray[nx-1,1,nz-1]+nparray[nx-1,0,nz-2])
            nparray[0,ny-1,nz-1] = 1/3*(nparray[1,ny-1,nz-1]+nparray[0,ny-2,nz-1]+nparray[0,ny-1,nz-2])
            nparray[nx-1,ny-1,nz-1] = 1/3*(nparray[nx-2,ny-1,nz-1]+nparray[nx-1,ny-2,nz-1]+nparray[nx-1,ny-1,nz-2])
    print("Done")

    if import_ws:
        ws = Workspace.from_array(nparray)
        ws.set_voxel_length(voxel_length)
        io_logs(ws, filename)
        return ws
    return nparray
