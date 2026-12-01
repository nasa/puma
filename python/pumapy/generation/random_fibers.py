"""
The following function was copied and modified from the porespy project (distributed under the MIT License).
See https://github.com/PMEAL/porespy/blob/dev/porespy/generators/_imgen.py for more information.
See https://github.com/PMEAL/porespy/blob/dev/LICENSE for the license.
"""

from scipy.ndimage import distance_transform_edt as edt
from skimage.segmentation import watershed
import numpy as np
from pumapy.utilities.workspace import Workspace
from pumapy.utilities.logger import print_warning
from pumapy.filters.filters import filter_gaussian
import numbers
import sys


def generate_random_fibers_isotropic(shape, radius, nfibers=None, porosity=None, length=None, max_iter=5,
                                     allow_intersect=True, segmented=True):
    """ Generates random isotropic fibers from number of fibers or porosity

        :param shape: the shape of the workspace to generate (X, Y, Z), in voxels
        :type shape: (int, int, int)
        :param radius: the radius of the fibers in voxels
        :type radius: int
        :param nfibers: the number of fibers to add to the domain. Adjust this value to control the final porosity,
            which is not easily specified since cylinders overlap and intersect different fractions of the domain
        :type nfibers: int or None
        :param porosity: the target porosity; fibers are whole, so the achieved porosity can differ from it by about
            one fiber's volume (the grayscale smoothing of segmented=False can shift it further)
        :type porosity: float
        :param length: the length of the cylinders to add.  If ``None`` (default) then the cylinders will extend beyond the
            domain in both directions so no ends will exist. If a scalar value is given it will be interpreted as the
            Euclidean distance between the two ends of the cylinder.  Note that one or both of the ends *may* still lie
            outside the domain, depending on the randomly chosen center point of the cylinder
        :type length: float
        :param max_iter: the number of batches the first estimate of the fibers is spread over (default 5, at least
            3); smaller batches follow until the target is reached, up to 4 * max_iter batches in total
        :type max_iter: int
        :param allow_intersect: allow intersection between the fibers
        :type allow_intersect: bool
        :param segmented: return a domain that is already segmented (i.e. each fiber with unique ID) or
            with grayscales 0-255 with threshold=128 for the input diameter (radii below 4 are not
            blurred and give only 0 and 255)
        :type segmented: bool
        :return: random fibers domain
        :rtype: pumapy.Workspace

        :Example:

        >>> import pumapy as puma
        >>> # specify porosity
        >>> ws_fibers = puma.generate_random_fibers_isotropic(shape=(100, 100, 100), radius=4, porosity=0.8, length=200, allow_intersect=True, segmented=True)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
        >>>
        >>> # specify number of fibers
        >>> ws_fibers = puma.generate_random_fibers_isotropic(shape=(100, 100, 100), radius=4, nfibers=100, length=200, allow_intersect=True, segmented=False)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
    """
    angle_type = 0 # isotropic
    variation = 0 # arbitrary
    direction = 'x' # arbitrary

    return generate_random_fibers_helper(shape, radius, nfibers, porosity, angle_type, variation, direction, length, max_iter,
                                         allow_intersect, segmented)

def generate_random_fibers_transverseisotropic(shape, radius, nfibers=None, porosity=None, direction='z', variation=0, length=None, max_iter=5,
                                               allow_intersect=True, segmented=True):
    """ Generates random transverse isotropic fibers from number of fibers or porosity

        :param shape: the shape of the workspace to generate (X, Y, Z), in voxels
        :type shape: (int, int, int)
        :param radius: the radius of the fibers in voxels
        :type radius: int
        :param nfibers: the number of fibers to add to the domain. Adjust this value to control the final porosity,
            which is not easily specified since cylinders overlap and intersect different fractions of the domain
        :type nfibers: int or None
        :param porosity: the target porosity; fibers are whole, so the achieved porosity can differ from it by about
            one fiber's volume (the grayscale smoothing of segmented=False can shift it further)
        :type porosity: float
        :param direction: Either 'x', 'y', or 'z'. The direction orthogonal to the plane of the fibers. Example: for fibers
            oriented in XY, put 'z'
        :type direction: str
        :param variation: The angle variation in the orthogonal direction. 0 for no variation, 90 for full variation.
        :type variation: float
        :param length: the length of the cylinders to add.  If ``None`` (default) then the cylinders will extend beyond the
            domain in both directions so no ends will exist. If a scalar value is given it will be interpreted as the
            Euclidean distance between the two ends of the cylinder.  Note that one or both of the ends *may* still lie
            outside the domain, depending on the randomly chosen center point of the cylinder
        :type length: float
        :param max_iter: the number of batches the first estimate of the fibers is spread over (default 5, at least
            3); smaller batches follow until the target is reached, up to 4 * max_iter batches in total
        :type max_iter: int
        :param allow_intersect: allow intersection between the fibers
        :type allow_intersect: bool
        :param segmented: return a domain that is already segmented (i.e. each fiber with unique ID) or
            with grayscales 0-255 with threshold=128 for the input diameter (radii below 4 are not
            blurred and give only 0 and 255)
        :type segmented: bool
        :return: random fibers domain
        :rtype: pumapy.Workspace

        :Example:

        >>> import pumapy as puma
        >>> # specify porosity
        >>> ws_fibers = puma.generate_random_fibers_transverseisotropic(shape=(100, 100, 100), radius=4, porosity=0.8, direction='x', variation=15, length=200, allow_intersect=True, segmented=True)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
        >>>
        >>> # specify number of fibers
        >>> ws_fibers = puma.generate_random_fibers_transverseisotropic(shape=(100, 100, 100), radius=4, nfibers=100, direction='y', variation=0, length=200, allow_intersect=True, segmented=False)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
        >>>
        >>> # don't allow intersection between fibers
        >>> ws_fibers = puma.generate_random_fibers_transverseisotropic(shape=(100, 100, 100), radius=4, porosity=0.9, direction='z', variation=30, length=200, allow_intersect=False, segmented=True)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
    """
    angle_type = 1 # transverse isotropic
    return generate_random_fibers_helper(shape, radius, nfibers, porosity, angle_type, variation, direction, length, max_iter,
                                         allow_intersect, segmented)

def generate_random_fibers_1D(shape, radius, nfibers=None, porosity=None, direction='z', length=None, max_iter=5,
                              allow_intersect=True, segmented=True):
    """ Generates random 1D fibers from number of fibers or porosity

        :param shape: the shape of the workspace to generate (X, Y, Z), in voxels
        :type shape: (int, int, int)
        :param radius: the radius of the fibers in voxels
        :type radius: int
        :param nfibers: the number of fibers to add to the domain. Adjust this value to control the final porosity,
            which is not easily specified since cylinders overlap and intersect different fractions of the domain
        :type nfibers: int or None
        :param porosity: the target porosity; fibers are whole, so the achieved porosity can differ from it by about
            one fiber's volume (the grayscale smoothing of segmented=False can shift it further)
        :type porosity: float
        :param direction: Either 'x', 'y', or 'z'. The direction of the 1D fibers
        :type direction: str
        :param length: the length of the cylinders to add.  If ``None`` (default) then the cylinders will extend beyond the
            domain in both directions so no ends will exist. If a scalar value is given it will be interpreted as the
            Euclidean distance between the two ends of the cylinder.  Note that one or both of the ends *may* still lie
            outside the domain, depending on the randomly chosen center point of the cylinder
        :type length: float
        :param max_iter: the number of batches the first estimate of the fibers is spread over (default 5, at least
            3); smaller batches follow until the target is reached, up to 4 * max_iter batches in total
        :type max_iter: int
        :param allow_intersect: allow intersection between the fibers
        :type allow_intersect: bool
        :param segmented: return a domain that is already segmented (i.e. each fiber with unique ID) or
            with grayscales 0-255 with threshold=128 for the input diameter (radii below 4 are not
            blurred and give only 0 and 255)
        :type segmented: bool
        :return: random fibers domain
        :rtype: pumapy.Workspace

        :Example:

        >>> import pumapy as puma
        >>> # specify porosity
        >>> ws_fibers = puma.generate_random_fibers_1D(shape=(100, 100, 100), radius=4, porosity=0.8, direction='x', length=200, allow_intersect=True, segmented=True)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
        >>>
        >>> # specify number of fibers
        >>> ws_fibers = puma.generate_random_fibers_1D(shape=(100, 100, 100), radius=4, nfibers=100, direction='y', length=200, allow_intersect=True, segmented=False)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
        >>>
        >>> # don't allow intersection between fibers
        >>> ws_fibers = puma.generate_random_fibers_1D(shape=(100, 100, 100), radius=4, porosity=0.9, direction='z', length=200, allow_intersect=False, segmented=True)
        Fibers created...
        >>> # puma.render_volume(ws_fibers, cutoff=(1, ws_fibers.max()), cmap='jet')  # to visualize it
        >>> # puma.render_orientation(ws_fibers)
    """
    angle_type = 2 # 1D
    variation = 0 # arbitrary
    return generate_random_fibers_helper(shape, radius, nfibers, porosity, angle_type, variation, direction, length, max_iter,
                                         allow_intersect, segmented)


def generate_random_fibers(shape, radius, nfibers=None, porosity=None, phi=90., theta=90., length=None, max_iter=5,
                           allow_intersect=True, segmented=True):
    """ Generates random fibers from number of fibers or porosity (deprecated: use generate_random_fibers_isotropic,
        generate_random_fibers_transverseisotropic or generate_random_fibers_1D)

        Only three (phi, theta) pairs are recognized: (90, 90) gives isotropic fibers, (90, t) with 0 < t < 90 gives
        fibers in the XY plane with an angle variation of t (transverse isotropic, direction='z'), and (90, 0)
        gives 1D fibers along z. With phi = 90, a theta outside [0, 90] raises; any other phi falls back to
        isotropic fibers, with a warning.

        :param shape: the shape of the workspace to generate (X, Y, Z), in voxels
        :type shape: (int, int, int)
        :param radius: the radius of the fibers in voxels
        :type radius: int
        :param nfibers: the number of fibers to add to the domain. Adjust this value to control the final porosity,
            which is not easily specified since cylinders overlap and intersect different fractions of the domain
        :type nfibers: int or None
        :param porosity: the target porosity; fibers are whole, so the achieved porosity can differ from it by about
            one fiber's volume (the grayscale smoothing of segmented=False can shift it further)
        :type porosity: float
        :param phi: out-of-plane angle selector (see above)
        :type phi: float
        :param theta: in-plane angle selector (see above)
        :type theta: float
        :param length: the length of the cylinders to add.  If ``None`` (default) then the cylinders will extend beyond the
            domain in both directions so no ends will exist. If a scalar value is given it will be interpreted as the
            Euclidean distance between the two ends of the cylinder.  Note that one or both of the ends *may* still lie
            outside the domain, depending on the randomly chosen center point of the cylinder
        :type length: float
        :param max_iter: the number of batches the first estimate of the fibers is spread over (default 5, at least
            3); smaller batches follow until the target is reached, up to 4 * max_iter batches in total
        :type max_iter: int
        :param allow_intersect: allow intersection between the fibers
        :type allow_intersect: bool
        :param segmented: return a domain that is already segmented (i.e. each fiber with unique ID) or
            with grayscales 0-255 with threshold=128 for the input diameter (radii below 4 are not
            blurred and give only 0 and 255)
        :type segmented: bool
        :return: random fibers domain
        :rtype: pumapy.Workspace
    """

    print_warning("Deprecated API for fiber generation. New API has function calls for isotropic, transverse isotropic, and 1D fibers rather than specifying phi and theta. This function call will be removed in a future version")

    if phi == 90 and theta == 90:
        print_warning("based on phi and theta input, generating isotropic fibers")
        angle_type = 0
        variation = 0
        direction = 'x'
    elif phi == 90 and theta != 0:
        print_warning("based on phi and theta input, generating transverse isotropic fibers in XY plane, with variation of " + str(theta) + " degrees")
        angle_type = 1
        variation = theta
        direction = 'z'
    elif phi == 90 and theta == 0:
        print_warning("based on phi and theta input, generating 1d fibers in the z direction")
        angle_type = 2
        variation = 0
        direction = 'z'
    else:
        print_warning("non-standard values of phi and theta. Defaulting to isotropic fibers. Use new fiber generation API")
        angle_type = 0
        variation = 0
        direction = 'x'

    return generate_random_fibers_helper(shape, radius, nfibers, porosity, angle_type, variation, direction, length, max_iter,
                                         allow_intersect, segmented)


def generate_random_fibers_helper(shape, radius, nfibers, porosity, angle_type, variation, direction, length, max_iter,
                                  allow_intersect=True, segmented=True):
    # error checks and warnings
    direction = str(direction).lower()
    if max_iter < 3:
        raise Exception("max_iter must be >= 3")
    if not (np.isfinite(radius) and radius > 0):
        raise Exception("radius must be finite and > 0")
    if length is not None and not (np.isfinite(length) and length > 0):
        raise Exception("length must be finite and > 0, or None")
    if nfibers is None and porosity is None:
        raise Exception("'nfibers' and 'porosity' can't be both None")
    if nfibers is not None and (not isinstance(nfibers, numbers.Integral) or isinstance(nfibers, bool) or nfibers < 1):
        raise Exception("nfibers must be an integer >= 1")
    if nfibers is None and not 0 < porosity < 1:
        raise Exception("porosity must be > 0 and < 1")
    if nfibers is not None and porosity is not None:
        print_warning("'nfibers' and 'porosity' have both been provided: only nfibers used.")

    # logging
    ws = Workspace()
    ws.log.log_section("Generating Random Fiber Domain")
    ws.log.log_value("Domain Shape", shape)
    ws.log.log_value("Fiber radius", radius)
    ws.log.log_line("Porosity: {}".format(porosity) if nfibers is None else "Number of fibers: {}".format(nfibers))
    ws.log.log_line("Angle Type: ({})".format(angle_type))
    ws.log.log_line("Angle Variation: ({})".format(variation))
    ws.log.log_line("Direction: ({})".format(direction))
    ws.log.log_line("Fiber length: {}".format(length))
    ws.log.log_line("Allow intersections: {}".format(allow_intersect))
    ws.log.write_log()

    ids_orient_dict = {}
    fiber_count = 0

    img = np.zeros(shape, dtype=int)

    # run solver for provided number of fibers
    if nfibers is not None:
        if allow_intersect:
            img, _ = _generate_fibers(shape=shape, radius=radius, nfibers=nfibers, n_fibers_total=nfibers,
                                      fiber_count=fiber_count, ids_orient_dict=ids_orient_dict,
                                      allow_intersect=allow_intersect, angle_type=angle_type, variation=variation, direction=direction, length=length)
        else:
            _generate_fibers(shape=shape, radius=radius, nfibers=nfibers, n_fibers_total=nfibers,
                             fiber_count=fiber_count, ids_orient_dict=ids_orient_dict,
                             allow_intersect=allow_intersect, angle_type=angle_type, variation=variation, direction=direction, length=length, existing_img=img)

    else:  # porosity provided
        vol_total = float(np.prod(shape))

        def added_volume(phi):
            # inserted fiber volume, overlaps counted (random fibers leave porosity exp(-added / total))
            return -np.log(phi) * vol_total if allow_intersect else (1. - phi) * vol_total

        length_estimate = vol_total ** (1 / 3) if length is None else length
        vol_fiber = length_estimate * np.pi * radius * radius
        target_added = added_volume(porosity)

        # fibers cannot be removed, so batches stay small: an early mean volume, measured on few fibers clipped by the
        # domain, can be far off
        img = np.zeros(shape, dtype=int)
        achieved = 1.
        batch = 0
        while achieved > porosity:
            added = added_volume(achieved)
            if fiber_count > 0 and added > 0:
                vol_fiber = added / fiber_count
            missing = (target_added - added) / vol_fiber
            if fiber_count > 0 and missing < 0.5:  # the half-fiber stop needs a measured fiber volume
                break
            if batch == 4 * max_iter:
                print_warning("Porosity {} not reached in {} batches: {} achieved".format(porosity, batch, achieved))
                break
            n_fibers = int(np.ceil(missing / max(max_iter - batch, 2)))
            if fiber_count > 0:
                n_fibers = min(n_fibers, 2 * fiber_count)
            n_fibers_total = int(round(fiber_count + missing))

            if allow_intersect:
                new_fibers, mask = _generate_fibers(shape, radius, nfibers=n_fibers, n_fibers_total=n_fibers_total,
                                                    fiber_count=fiber_count, ids_orient_dict=ids_orient_dict, allow_intersect=allow_intersect,
                                                    angle_type=angle_type, variation=variation, direction=direction, length=length)
                new_fibers = new_fibers[mask]
                img[mask] = new_fibers
            else:
                _generate_fibers(shape, radius, nfibers=n_fibers,
                                 n_fibers_total=n_fibers_total,
                                 fiber_count=fiber_count, ids_orient_dict=ids_orient_dict,
                                 allow_intersect=allow_intersect,
                                 angle_type=angle_type, variation=variation, direction=direction, length=length, existing_img=img)

            # resume above the highest label so IDs of fully overwritten fibers stay retired
            fiber_count = int(img.max())
            achieved = np.count_nonzero(img == 0) / img.size
            batch += 1

    ws.matrix = img.astype(np.uint16)

    print("\nAssigning orientations ... ", end='')
    k = np.array(list(ids_orient_dict.keys()))
    v = np.array(list(ids_orient_dict.values()))
    mapping_ar = np.zeros((k.max() + 1, 3), dtype=v.dtype)
    mapping_ar[k] = v
    ws.orientation = mapping_ar[ws.matrix]
    print("Done")

    if not segmented:  # add grayscale gradients with Gaussian
        ws.binarize(1)
        ws.matrix *= 255
        sigma = int(round(radius // 2 - 1))
        if sigma > 0:
            filter_gaussian(ws, sigma=sigma)
        porosity = ws.porosity(cutoff=(0, 127))
    else:
        porosity = ws.porosity()
    print("Generated random fibers domain with porosity: {}".format(porosity))
    ws.log.log_section("Finished Random Fiber Generation")
    ws.log.write_log()
    return ws


def _next_fiber_id(fiber_count):
    if fiber_count >= np.iinfo(np.uint16).max:
        raise Exception("Fibers are labeled as uint16 (at most 65535 fibers) and this domain needs more: "
                        "use fewer, longer or thicker fibers, or a higher porosity.")
    return fiber_count + 1


def _generate_fibers(shape, radius, nfibers, n_fibers_total, fiber_count, ids_orient_dict, allow_intersect,
                     angle_type, variation, direction, length=None, existing_img=None):
    """ Generates random fibers given nfibers"""

    # error checks
    shape = np.array(shape)
    if np.size(shape) == 1:
        shape = np.full((3, ), int(shape))
    elif np.size(shape) == 2:
        raise Exception("Shape can only be 3D")

    H = np.sqrt(np.sum(np.square(shape))).astype(int)
    if length is None:
        length = 2 * H
    R = min(int(length / 2), 2 * H)

    if (angle_type < 0) or (angle_type > 2):
        raise Exception('angle type must be 0 (isotropic) , 1 (transverse isotropic), or 2 (1D fibers)')
    if (variation > 90) or (variation < 0):
        raise Exception('angle variation for transverse isotropic fibers must be between 0 and 90')
    if not ( direction == 'x' or direction == 'y' or direction == 'z'):
        raise Exception('direction must be either x, y, or z')

    n = 0  # current iteration number of fibers
    L = min(H, R)  # sampling-frame padding, shared by the acceptance window and write offsets

    if not allow_intersect:
        mask = np.ones(shape, dtype=bool)
    else:
        im = np.zeros(shape, dtype=int)

    # maximum consecutive failed attempts to insert a fiber
    max_attempts = 100000
    attempt_num = 0

    while n < nfibers:

        if attempt_num > max_attempts:
            raise Exception("No further fiber could be inserted in {} consecutive attempts: use fewer or thinner "
                            "fibers, a higher porosity, or allow_intersect=True.".format(max_attempts))
        else:
            attempt_num += 1

        x = np.random.rand(3) * (shape + 2 * L)

        if angle_type == 0: # isotropic
            theta_rand = np.random.rand() * 2 * np.pi
            phi_rand = np.arccos(1. - 2. * np.random.rand())
            unit_vector = np.array([np.sin(phi_rand) * np.cos(theta_rand),
                                    np.sin(phi_rand) * np.sin(theta_rand),
                                    np.cos(phi_rand)])
        elif angle_type == 1: # transverse isotropic
            theta_rand = np.random.rand() * 2 * np.pi

            if variation <= 0.5:
                phi_rand = np.pi / 2.
            else:
                phi_rand = np.arccos(1. - 2. * np.random.rand())
                while np.abs( np.pi / 2. - phi_rand ) > variation * np.pi / 180. :
                    phi_rand = np.arccos(1. - 2. * np.random.rand())

            temp_vector = np.array([np.sin(phi_rand) * np.cos(theta_rand),
                                    np.sin(phi_rand) * np.sin(theta_rand),
                                    np.cos(phi_rand)])

            if direction == 'x':
                unit_vector = np.array([temp_vector[2], temp_vector[1], temp_vector[0]])
            elif direction == 'y':
                unit_vector = np.array([temp_vector[0], temp_vector[2], temp_vector[1]])
            else:
                unit_vector = np.array([temp_vector[0], temp_vector[1], temp_vector[2]])

        elif angle_type == 2: # 1D
            if direction == 'x':
                unit_vector = np.array([1., 0., 0.])
            elif direction == 'y':
                unit_vector = np.array([0., 1., 0.])
            else:
                unit_vector = np.array([0., 0., 1.])

        x0 = R * unit_vector
        [x0, x1] = [x + x0, x - x0]

        x0 = np.around(x0).astype(int)
        x1 = np.around(x1).astype(int)
        n_pts = np.amax(np.absolute([[x1[0] - x0[0]], [x1[1] - x0[1]], [x1[2] - x0[2]]])) + 1
        crds = [np.rint(np.linspace(x0[0], x1[0], n_pts)).astype(int),
                np.rint(np.linspace(x0[1], x1[1], n_pts)).astype(int),
                np.rint(np.linspace(x0[2], x1[2], n_pts)).astype(int)]

        lower = ~np.any(np.vstack(crds).T < [L, L, L], axis=1)
        upper = ~np.any(np.vstack(crds).T >= shape + L, axis=1)
        valid = upper * lower
        if np.any(valid):
            if not allow_intersect:
                mask[crds[0][valid] - L, crds[1][valid] - L, crds[2][valid] - L] = 0
                mask = edt(mask) < radius
                if existing_img[mask].max() == 0:
                    fiber_count = _next_fiber_id(fiber_count)
                    existing_img[mask] = fiber_count
                    ids_orient_dict[fiber_count] = unit_vector
                    n += 1
                    attempt_num = 0
                mask.fill(1)
            else:
                fiber_count = _next_fiber_id(fiber_count)
                ids_orient_dict[fiber_count] = unit_vector
                im[crds[0][valid] - L, crds[1][valid] - L, crds[2][valid] - L] = fiber_count
                n += 1
                attempt_num = 0  # restart counter if change happens
            sys.stdout.write("\rFibers created: {} --> approximate target: {} ".format(fiber_count, n_fibers_total))

    if allow_intersect:
        distance_map = edt(im == 0)
        mask = distance_map < radius
        return watershed(distance_map, im, mask=mask), mask
