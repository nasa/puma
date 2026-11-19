import numpy as np
cimport numpy as np
import sys

np.import_array()
DTYPE = np.int32
ctypedef np.int32_t DTYPE_t

ctypedef long long (*index_fn)(int, int, int, int, int, int) noexcept nogil


cdef inline long long index_at_p(int i, int j, int k, int len_x, int len_y, int len_z) noexcept nogil:
    if i == -1:
        i = len_x - 1
    elif i == len_x:
        i = 0
    if j == -1:
        j = len_y - 1
    elif j == len_y:
        j = 0
    if k == -1:
        k = len_z - 1
    elif k == len_z:
        k = 0
    return (<long long> len_x * len_y) * k + <long long> len_x * j + i


cdef inline long long index_at_s(int i, int j, int k, int len_x, int len_y, int len_z) noexcept nogil:
    if i == -1:
        i = 0
    elif i == len_x:
        i = len_x - 1
    if j == -1:
        j = 0
    elif j == len_y:
        j = len_y - 1
    if k == -1:
        k = 0
    elif k == len_z:
        k = len_z - 1
    return (<long long> len_x * len_y) * k + <long long> len_x * j + i


def setup_matrices_cy(double [:] _kf, int l_x, int l_y, int l_z, short domain_bc_check, short bc_check, double [:, :, :] prescribed_bc, str side_bc):

    cdef index_fn index_at
    if side_bc == 'p':
        index_at = index_at_p
    else:
        index_at = index_at_s

    cdef int i, j, k
    cdef long long index, ixm, ixp, iym, iyp, izm, izp

    cdef long long l_xy = <long long> l_x * l_y
    cdef long long l_xyz = l_xy * l_z

    # number of Array entries = (lengthX-2)*lengthY*lengthZ * 7 + 2*lengthY*lengthZ
    # have to split computation for large domains

    cdef unsigned long long nEntries = <unsigned long long> l_x * l_y * l_z * 7 # Maximum number of entries

    _row = np.zeros(nEntries, dtype=np.uint32)
    _col = np.zeros(nEntries, dtype=np.uint32)
    _data = np.zeros(nEntries)
    cdef unsigned int[:] row = _row
    cdef unsigned int[:] col = _col
    cdef double[:] data = _data

    cdef unsigned long long count = 0
    for i in [0, l_x - 1]:
        for j in range(l_y):
            for k in range(l_z):
                index = l_xy * k + l_x * j + i
                row[count] = index
                col[count] = index

                if domain_bc_check == 1:
                    data[count] = 1
                    count += 1
                else:
                    if bc_check == 1 and prescribed_bc[i, j, k] != np.inf:
                        data[count] = 1
                        count += 1
                    else:
                        ixm = index_at(i - 1, j, k, l_x, l_y, l_z)
                        ixp = index_at(i + 1, j, k, l_x, l_y, l_z)
                        iym = index_at(i, j - 1, k, l_x, l_y, l_z)
                        iyp = index_at(i, j + 1, k, l_x, l_y, l_z)
                        izm = index_at(i, j, k - 1, l_x, l_y, l_z)
                        izp = index_at(i, j, k + 1, l_x, l_y, l_z)

                        data[count] = - _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index]) - _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index]) \
                                      - _kf[iym] * _kf[index] / (_kf[iym] + _kf[index]) - _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index]) \
                                      - _kf[izm] * _kf[index] / (_kf[izm] + _kf[index]) - _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

                        row[count + 1] = index
                        col[count + 1] = ixm
                        data[count + 1] = _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index])

                        row[count + 2] = index
                        col[count + 2] = ixp
                        data[count + 2] = _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index])

                        row[count + 3] = index
                        col[count + 3] = iym
                        data[count + 3] = _kf[iym] * _kf[index] / (_kf[iym] + _kf[index])

                        row[count + 4] = index
                        col[count + 4] = iyp
                        data[count + 4] = _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index])

                        row[count + 5] = index
                        col[count + 5] = izm
                        data[count + 5] = _kf[izm] * _kf[index] / (_kf[izm] + _kf[index])

                        row[count + 6] = index
                        col[count + 6] = izp
                        data[count + 6] = _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

                        count += 7


    for i in range(1, l_x - 1):
        for j in [0, l_y - 1]:
            for k in range(l_z):
                index = l_xy * k + l_x * j + i
                row[count] = index
                col[count] = index

                if bc_check == 1 and prescribed_bc[i, j, k] != np.inf:
                        data[count] = 1
                        count += 1
                else:
                    ixm = index_at(i - 1, j, k, l_x, l_y, l_z)
                    ixp = index_at(i + 1, j, k, l_x, l_y, l_z)
                    iym = index_at(i, j - 1, k, l_x, l_y, l_z)
                    iyp = index_at(i, j + 1, k, l_x, l_y, l_z)
                    izm = index_at(i, j, k - 1, l_x, l_y, l_z)
                    izp = index_at(i, j, k + 1, l_x, l_y, l_z)

                    data[count] = - _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index]) - _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index]) \
                                  - _kf[iym] * _kf[index] / (_kf[iym] + _kf[index]) - _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index]) \
                                  - _kf[izm] * _kf[index] / (_kf[izm] + _kf[index]) - _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

                    row[count + 1] = index
                    col[count + 1] = ixm
                    data[count + 1] = _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index])

                    row[count + 2] = index
                    col[count + 2] = ixp
                    data[count + 2] = _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index])

                    row[count + 3] = index
                    col[count + 3] = iym
                    data[count + 3] = _kf[iym] * _kf[index] / (_kf[iym] + _kf[index])

                    row[count + 4] = index
                    col[count + 4] = iyp
                    data[count + 4] = _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index])

                    row[count + 5] = index
                    col[count + 5] = izm
                    data[count + 5] = _kf[izm] * _kf[index] / (_kf[izm] + _kf[index])

                    row[count + 6] = index
                    col[count + 6] = izp
                    data[count + 6] = _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

                    count += 7

    for i in range(1, l_x - 1):
        for j in range(1, l_y - 1):
            for k in [0, l_z - 1]:
                index = l_xy * k + l_x * j + i
                row[count] = index
                col[count] = index

                if bc_check == 1 and prescribed_bc[i, j, k] != np.inf:
                        data[count] = 1
                        count += 1
                else:
                    ixm = index_at(i - 1, j, k, l_x, l_y, l_z)
                    ixp = index_at(i + 1, j, k, l_x, l_y, l_z)
                    iym = index_at(i, j - 1, k, l_x, l_y, l_z)
                    iyp = index_at(i, j + 1, k, l_x, l_y, l_z)
                    izm = index_at(i, j, k - 1, l_x, l_y, l_z)
                    izp = index_at(i, j, k + 1, l_x, l_y, l_z)

                    data[count] = - _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index]) - _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index]) \
                                  - _kf[iym] * _kf[index] / (_kf[iym] + _kf[index]) - _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index]) \
                                  - _kf[izm] * _kf[index] / (_kf[izm] + _kf[index]) - _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

                    row[count + 1] = index
                    col[count + 1] = ixm
                    data[count + 1] = _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index])

                    row[count + 2] = index
                    col[count + 2] = ixp
                    data[count + 2] = _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index])

                    row[count + 3] = index
                    col[count + 3] = iym
                    data[count + 3] = _kf[iym] * _kf[index] / (_kf[iym] + _kf[index])

                    row[count + 4] = index
                    col[count + 4] = iyp
                    data[count + 4] = _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index])

                    row[count + 5] = index
                    col[count + 5] = izm
                    data[count + 5] = _kf[izm] * _kf[index] / (_kf[izm] + _kf[index])

                    row[count + 6] = index
                    col[count + 6] = izp
                    data[count + 6] = _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

                    count += 7

    cdef unsigned long long startCount = count
    cdef int nX = l_x - 2
    cdef int nY = l_y - 2
    cdef int nZ = l_z - 2
    cdef unsigned long long myCount

# to maybe be parallelized in the future
    for i in range(1, l_x - 1):
        #sys.stdout.write("\rAssembling A matrix ... {:.1f}% ".format(float(i) / (l_x-2) * 100))
        for j in range(1, l_y - 1):
            for k in range(1, l_z - 1):

                # startCount + ((nZ * nY) * (i-1) + nZ * (j-1) + (k-1)) * 7, in 64 bits
                myCount = (<unsigned long long> nZ * nY) * (i-1)
                myCount += nZ * (j-1)
                myCount += k-1
                myCount *= 7
                myCount += startCount

                index = l_xy * k + l_x * j + i
                row[myCount] = index
                col[myCount] = index

                if bc_check == 1 and prescribed_bc[i, j, k] != np.inf:
                        data[myCount] = 1
                else:
                    ixm = l_xy * k + l_x * j + (i - 1)
                    ixp = l_xy * k + l_x * j + (i + 1)
                    iym = l_xy * k + l_x * (j - 1) + i
                    iyp = l_xy * k + l_x * (j + 1) + i
                    izm = l_xy * (k - 1) + l_x * j + i
                    izp = l_xy * (k + 1) + l_x * j + i

                    data[myCount] = - _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index]) - _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index]) \
                                    - _kf[iym] * _kf[index] / (_kf[iym] + _kf[index]) - _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index]) \
                                    - _kf[izm] * _kf[index] / (_kf[izm] + _kf[index]) - _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

                    row[myCount + 1] = index
                    col[myCount + 1] = ixm
                    data[myCount + 1] = _kf[ixm] * _kf[index] / (_kf[ixm] + _kf[index])

                    row[myCount + 2] = index
                    col[myCount + 2] = ixp
                    data[myCount + 2] = _kf[ixp] * _kf[index] / (_kf[ixp] + _kf[index])

                    row[myCount + 3] = index
                    col[myCount + 3] = iym
                    data[myCount + 3] = _kf[iym] * _kf[index] / (_kf[iym] + _kf[index])

                    row[myCount + 4] = index
                    col[myCount + 4] = iyp
                    data[myCount + 4] = _kf[iyp] * _kf[index] / (_kf[iyp] + _kf[index])

                    row[myCount + 5] = index
                    col[myCount + 5] = izm
                    data[myCount + 5] = _kf[izm] * _kf[index] / (_kf[izm] + _kf[index])

                    row[myCount + 6] = index
                    col[myCount + 6] = izp
                    data[myCount + 6] = _kf[izp] * _kf[index] / (_kf[izp] + _kf[index])

    return _row, _col, _data


cdef inline double boundary_flux(double k_b, double k_n, double dT, unsigned char held) noexcept nogil:
    # inner face flux of a boundary voxel: in full when held at a value, half when free (its insulated face has none)
    if k_b + k_n == 0:
        return 0.
    return (2 if held else 1) * k_b * k_n / (k_b + k_n) * dT


def compute_flux(double[:,:,:] T, double[:,:,:] cond, unsigned char[:,:,:] held_x, unsigned char[:,:,:] held_y,
                 unsigned char[:,:,:] held_z, l_x, l_y, l_z, str side_bc, short domain_bc_check):

    cdef long long len_x = l_x
    cdef long long len_y = l_y
    cdef long long len_z = l_z
    cdef int i,j,k,im,ip,jm,jp,km,kp

    cdef double flux_x = 0
    cdef double flux_y = 0
    cdef double flux_z = 0

    _q = np.zeros([len_x, len_y, len_z, 3])
    cdef double[:,:,:,:] q = _q

    # x-flux: periodic wraps boundary neighbors; otherwise the boundary layers take boundary_flux and the mean
    # that defines keff covers the interior layers
    if domain_bc_check == 1 or side_bc != 'p':
        for i in range(1, len_x - 1):
            for j in range(len_y):
                for k in range(len_z):
                    if cond[i - 1, j, k] + cond[i, j, k] != 0:
                        q[i, j, k, 0] = cond[i - 1, j, k] * cond[i, j, k] / (cond[i - 1, j, k] + cond[i, j, k]) * (T[i, j, k] - T[i - 1, j, k])
                    if cond[i + 1, j, k] + cond[i, j, k] != 0:
                        q[i, j, k, 0] += cond[i + 1, j, k] * cond[i, j, k] / (cond[i + 1, j, k] + cond[i, j, k]) * (T[i + 1, j, k] - T[i, j, k])
                    flux_x += q[i, j, k, 0]
        flux_x /= ((len_x - 2) * len_y * len_z)
        for j in range(len_y):
            for k in range(len_z):
                q[0, j, k, 0] = boundary_flux(cond[0, j, k], cond[1, j, k], T[1, j, k] - T[0, j, k], held_x[0, j, k])
                q[len_x - 1, j, k, 0] = boundary_flux(cond[len_x - 1, j, k], cond[len_x - 2, j, k],
                                                      T[len_x - 1, j, k] - T[len_x - 2, j, k], held_x[1, j, k])
    else:
        for i in range(len_x):
            im = (i - 1) % len_x
            ip = (i + 1) % len_x
            for j in range(len_y):
                for k in range(len_z):
                    if cond[im, j, k] + cond[i, j, k] != 0:
                        q[i, j, k, 0] = cond[im, j, k] * cond[i, j, k] / (cond[im, j, k] + cond[i, j, k]) * (T[i, j, k] - T[im, j, k])
                    if cond[ip, j, k] + cond[i, j, k] != 0:
                        q[i, j, k, 0] += cond[ip, j, k] * cond[i, j, k] / (cond[ip, j, k] + cond[i, j, k]) * (T[ip, j, k] - T[i, j, k])
                    flux_x += q[i, j, k, 0]
        flux_x /= (len_x * len_y * len_z)

    # y-flux: periodic wraps boundary neighbors; symmetric boundary layers take boundary_flux
    if side_bc == 'p':
        for i in range(len_x):
            for j in range(len_y):
                jm = (j - 1) % len_y
                jp = (j + 1) % len_y
                for k in range(len_z):
                    if cond[i, jm, k] + cond[i, j, k] != 0:
                        q[i, j, k, 1] = cond[i, jm, k] * cond[i, j, k] / (cond[i, jm, k] + cond[i, j, k]) * (T[i, j, k] - T[i, jm, k])
                    if cond[i, jp, k] + cond[i, j, k] != 0:
                        q[i, j, k, 1] += cond[i, jp, k] * cond[i, j, k] / (cond[i, jp, k] + cond[i, j, k]) * (T[i, jp, k] - T[i, j, k])
                    flux_y += q[i, j, k, 1]
        flux_y /= (len_x * len_y * len_z)
    else:
        for i in range(len_x):
            for j in range(1, len_y - 1):
                for k in range(len_z):
                    if cond[i, j - 1, k] + cond[i, j, k] != 0:
                        q[i, j, k, 1] = cond[i, j - 1, k] * cond[i, j, k] / (cond[i, j - 1, k] + cond[i, j, k]) * (T[i, j, k] - T[i, j - 1, k])
                    if cond[i, j + 1, k] + cond[i, j, k] != 0:
                        q[i, j, k, 1] += cond[i, j + 1, k] * cond[i, j, k] / (cond[i, j + 1, k] + cond[i, j, k]) * (T[i, j + 1, k] - T[i, j, k])
                    flux_y += q[i, j, k, 1]
        flux_y /= (len_x * (len_y - 2) * len_z)
        for i in range(len_x):
            for k in range(len_z):
                q[i, 0, k, 1] = boundary_flux(cond[i, 0, k], cond[i, 1, k], T[i, 1, k] - T[i, 0, k], held_y[i, 0, k])
                q[i, len_y - 1, k, 1] = boundary_flux(cond[i, len_y - 1, k], cond[i, len_y - 2, k],
                                                      T[i, len_y - 1, k] - T[i, len_y - 2, k], held_y[i, 1, k])

    # z-flux: periodic wraps boundary neighbors; symmetric boundary layers take boundary_flux
    if side_bc == 'p':
        for i in range(len_x):
            for j in range(len_y):
                for k in range(len_z):
                    km = (k - 1) % len_z
                    kp = (k + 1) % len_z
                    if cond[i, j, km] + cond[i, j, k] != 0:
                        q[i, j, k, 2] = cond[i, j, km] * cond[i, j, k] / (cond[i, j, km] + cond[i, j, k]) * (T[i, j, k] - T[i, j, km])
                    if cond[i, j, kp] + cond[i, j, k] != 0:
                        q[i, j, k, 2] += cond[i, j, kp] * cond[i, j, k] / (cond[i, j, kp] + cond[i, j, k]) * (T[i, j, kp] - T[i, j, k])
                    flux_z += q[i, j, k, 2]
        flux_z /= (len_x * len_y * len_z)
    else:
        for i in range(len_x):
            for j in range(len_y):
                for k in range(1, len_z - 1):
                    if cond[i, j, k - 1] + cond[i, j, k] != 0:
                        q[i, j, k, 2] = cond[i, j, k - 1] * cond[i, j, k] / (cond[i, j, k - 1] + cond[i, j, k]) * (T[i, j, k] - T[i, j, k - 1])
                    if cond[i, j, k + 1] + cond[i, j, k] != 0:
                        q[i, j, k, 2] += cond[i, j, k + 1] * cond[i, j, k] / (cond[i, j, k + 1] + cond[i, j, k]) * (T[i, j, k + 1] - T[i, j, k])
                    flux_z += q[i, j, k, 2]
        flux_z /= (len_x * len_y * (len_z - 2))
        for i in range(len_x):
            for j in range(len_y):
                q[i, j, 0, 2] = boundary_flux(cond[i, j, 0], cond[i, j, 1], T[i, j, 1] - T[i, j, 0], held_z[i, j, 0])
                q[i, j, len_z - 1, 2] = boundary_flux(cond[i, j, len_z - 1], cond[i, j, len_z - 2],
                                                      T[i, j, len_z - 1] - T[i, j, len_z - 2], held_z[i, j, 1])

    return flux_x, flux_y, flux_z, _q
