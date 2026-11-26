import numpy as np
cimport numpy as np
cimport cython

np.import_array()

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
    cdef int nY = l_y - 2
    cdef int nZ = l_z - 2
    cdef unsigned long long myCount

    for i in range(1, l_x - 1):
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


# Matrix-free operator: vectors, masks and fields are flattened in Fortran order, cell (i, j, k) at
# i + nx * (j + ny * k), like the solve vectors


@cython.cdivision(True)
cdef inline double harmonic_mean(double k1, double k2) noexcept nogil:
    # face conductance of the FV stencil, half the harmonic mean of k1 and k2: zero between two zero-conductivity
    # cells, and bitwise symmetric in k1 and k2
    cdef double s = k1 + k2
    if s == 0:
        return 0.
    return k1 * k2 / s


cdef inline Py_ssize_t lower_index(Py_ssize_t t, Py_ssize_t n, bint periodic) noexcept nogil:
    # neighbor below t on an axis of n cells: wrapped under 'p', t itself (its mirror ghost) under 's'
    if t > 0:
        return t - 1
    return n - 1 if periodic else 0


cdef inline Py_ssize_t upper_index(Py_ssize_t t, Py_ssize_t n, bint periodic) noexcept nogil:
    if t < n - 1:
        return t + 1
    return 0 if periodic else n - 1


cdef inline bint identity_row(const unsigned char* fixed, Py_ssize_t idx, Py_ssize_t i, Py_ssize_t nx,
                              bint plates) noexcept nogil:
    # held cells, and with loaded plates the first and last x layers, have identity rows
    return (fixed != NULL and fixed[idx] != 0) or (plates and (i == 0 or i == nx - 1))


cdef inline double stencil_row(const double* x, Py_ssize_t idx, Py_ssize_t ixm, Py_ssize_t ixp, Py_ssize_t iym,
                               Py_ssize_t iyp, Py_ssize_t izm, Py_ssize_t izp, double hxm, double hxp, double hym,
                               double hyp, double hzm, double hzp) noexcept nogil:
    # row of a free cell: the diagonal is minus the sum of its six face conductances
    cdef double d = -hxm - hxp - hym - hyp - hzm - hzp
    return d * x[idx] + hxm * x[ixm] + hxp * x[ixp] + hym * x[iym] + hyp * x[iyp] + hzm * x[izm] + hzp * x[izp]


cdef void apply_operator(const double* x, double* y, const double* c, const unsigned char* fixed, double* hy,
                         double* hz, Py_ssize_t nx, Py_ssize_t ny, Py_ssize_t nz, bint periodic,
                         bint plates) noexcept nogil:
    # the upper face conductances of each cell are reused as the lower ones of the next cell (hxp), row (hy) and
    # plane (hz); held cells evaluate theirs too, for their neighbors
    cdef Py_ssize_t nxy = nx * ny
    cdef Py_ssize_t i, j, k, idx, line, lym, lyp, lzm, lzp, ip
    cdef double c0, hxm, hxp, hym, hyp, hzm, hzp
    for k in range(nz):
        for j in range(ny):
            line = nx * j + nxy * k
            lym = nx * lower_index(j, ny, periodic) + nxy * k
            lyp = nx * upper_index(j, ny, periodic) + nxy * k
            lzm = nx * j + nxy * lower_index(k, nz, periodic)
            lzp = nx * j + nxy * upper_index(k, nz, periodic)
            hxp = harmonic_mean(c[line], c[line + lower_index(0, nx, periodic)])  # the first cell's lower x face
            for i in range(nx):
                idx = line + i
                c0 = c[idx]
                ip = upper_index(i, nx, periodic)
                hxm = hxp
                if j > 0:
                    hym = hy[i]
                else:
                    hym = harmonic_mean(c0, c[lym + i])
                if k > 0:
                    hzm = hz[nx * j + i]
                else:
                    hzm = harmonic_mean(c0, c[lzm + i])
                if c0 == 0:  # every face of a zero-conductivity cell is zero
                    hxp = 0.
                    hyp = 0.
                    hzp = 0.
                else:
                    hxp = harmonic_mean(c0, c[line + ip])
                    hyp = harmonic_mean(c0, c[lyp + i])
                    hzp = harmonic_mean(c0, c[lzp + i])
                hy[i] = hyp
                hz[nx * j + i] = hzp
                if identity_row(fixed, idx, i, nx, plates):
                    y[idx] = x[idx]
                else:
                    y[idx] = stencil_row(x, idx, line + lower_index(i, nx, periodic), line + ip, lym + i, lyp + i,
                                         lzm + i, lzp + i, hxm, hxp, hym, hyp, hzm, hzp)


def matvec_cy(const double[::1] x, double[::1] y, const double[::1, :, :] cond, const unsigned char[::1] fixed,
              double[::1] hy, double[::1] hz, str side_bc, short domain_bc_check):
    # y = A x from the Fortran-ordered conductivity: fixed marks the held cells (None: none) and domain_bc_check 1
    # the loaded x plates; hy and hz are scratch of at least nx and nx * ny values, and y must not alias x
    cdef Py_ssize_t nx = cond.shape[0], ny = cond.shape[1], nz = cond.shape[2]
    cdef Py_ssize_t n = nx * ny * nz
    cdef const unsigned char* held = NULL
    cdef bint periodic = side_bc == 'p'
    cdef bint plates = domain_bc_check == 1
    if x.shape[0] != n or y.shape[0] != n or (fixed is not None and fixed.shape[0] != n):
        raise ValueError("x, y and fixed must have one value per cell")
    if hy.shape[0] < nx or hz.shape[0] < nx * ny:
        raise ValueError("hy and hz must hold at least {0} and {1} values".format(nx, nx * ny))
    if fixed is not None:
        held = &fixed[0]
    with nogil:
        apply_operator(&x[0], &y[0], &cond[0, 0, 0], held, &hy[0], &hz[0], nx, ny, nz, periodic, plates)


@cython.cdivision(True)
def jacobi_inverse_cy(const double[::1, :, :] cond, const unsigned char[::1] fixed, str side_bc,
                      short domain_bc_check):
    # inverse diagonal of A in Fortran order (arguments as in matvec_cy): 1 on identity rows and for a zero diagonal;
    # under 's' the mirror-ghost terms of a boundary row fall on its diagonal
    cdef Py_ssize_t nx = cond.shape[0], ny = cond.shape[1], nz = cond.shape[2]
    cdef Py_ssize_t nxy = nx * ny
    cdef Py_ssize_t i, j, k, idx, line, lym, lyp, lzm, lzp
    cdef double c0, hxm, hxp, hym, hyp, hzm, hzp, diag
    cdef const unsigned char* held = NULL
    cdef bint periodic = side_bc == 'p'
    cdef bint plates = domain_bc_check == 1
    if fixed is not None and fixed.shape[0] != nx * ny * nz:
        raise ValueError("fixed must have one value per cell")
    if fixed is not None:
        held = &fixed[0]
    _dinv = np.empty(nx * ny * nz)
    cdef double[::1] dinv_v = _dinv
    cdef double* dinv = &dinv_v[0]
    cdef const double* c = &cond[0, 0, 0]
    with nogil:
        for k in range(nz):
            for j in range(ny):
                line = nx * j + nxy * k
                lym = nx * lower_index(j, ny, periodic) + nxy * k
                lyp = nx * upper_index(j, ny, periodic) + nxy * k
                lzm = nx * j + nxy * lower_index(k, nz, periodic)
                lzp = nx * j + nxy * upper_index(k, nz, periodic)
                for i in range(nx):
                    idx = line + i
                    if identity_row(held, idx, i, nx, plates):
                        dinv[idx] = 1.
                        continue
                    c0 = c[idx]
                    hxm = harmonic_mean(c0, c[line + lower_index(i, nx, periodic)])
                    hxp = harmonic_mean(c0, c[line + upper_index(i, nx, periodic)])
                    hym = harmonic_mean(c0, c[lym + i])
                    hyp = harmonic_mean(c0, c[lyp + i])
                    hzm = harmonic_mean(c0, c[lzm + i])
                    hzp = harmonic_mean(c0, c[lzp + i])
                    diag = -hxm - hxp - hym - hyp - hzm - hzp
                    if not periodic:
                        if i == 0:
                            diag = diag + hxm
                        if i == nx - 1:
                            diag = diag + hxp
                        if j == 0:
                            diag = diag + hym
                        if j == ny - 1:
                            diag = diag + hyp
                        if k == 0:
                            diag = diag + hzm
                        if k == nz - 1:
                            diag = diag + hzp
                    if diag == 0:
                        diag = 1.
                    dinv[idx] = 1. / diag
    return _dinv


def affine_rhs_cy(const double[:, :, :] cond):
    # b = -A g of the affine-periodic drive along x, g the cell-center ramp (i + 0.5) / nx, in Fortran order
    cdef Py_ssize_t nx = cond.shape[0], ny = cond.shape[1], nz = cond.shape[2]
    cdef Py_ssize_t i, j, k, im, ip
    cdef double c0
    cdef double len_x = <double> nx
    _b = np.empty(nx * ny * nz)
    cdef double[::1] b = _b
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                im = lower_index(i, nx, True)
                ip = upper_index(i, nx, True)
                c0 = cond[i, j, k]
                b[i + nx * (j + ny * k)] = (harmonic_mean(c0, cond[im, j, k]) -
                                            harmonic_mean(c0, cond[ip, j, k])) / len_x
    return _b


def add_affine_flux_cy(double[:, :, :, :] q, const double[:, :, :] cond):
    # adds the ramp's x flux to q[..., 0]: every x face carries its conductance times 1 / nx
    cdef Py_ssize_t nx = cond.shape[0], ny = cond.shape[1], nz = cond.shape[2]
    cdef Py_ssize_t i, j, k, im, ip
    cdef double c0
    cdef double len_x = <double> nx
    if (q.shape[0], q.shape[1], q.shape[2]) != (nx, ny, nz) or q.shape[3] < 1:
        raise ValueError("q must have the shape of cond and a flux axis")
    for i in range(nx):
        im = lower_index(i, nx, True)
        ip = upper_index(i, nx, True)
        for j in range(ny):
            for k in range(nz):
                c0 = cond[i, j, k]
                q[i, j, k, 0] = q[i, j, k, 0] + (harmonic_mean(c0, cond[im, j, k]) +
                                                 harmonic_mean(c0, cond[ip, j, k])) / len_x
