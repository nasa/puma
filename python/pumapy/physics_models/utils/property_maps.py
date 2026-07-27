import numpy as np


class MaterialPropertyMap:
    def __init__(self):
        self._lowCutoffs = []
        self._highCutoffs = []
        self._properties = []

    def error_check(self, cutoff, conductivity):
        if not isinstance(cutoff, tuple) or len(cutoff) != 2:
            raise Exception("Cutoff has to be a tuple(int,int) specifying the low and high cutoffs")

        for i in range(len(self._lowCutoffs)):
            if self._lowCutoffs[i] <= cutoff[1] and cutoff[0] <= self._highCutoffs[i]:
                raise Exception("Invalid material range. The range overlaps an existing material range")

        if not np.all(np.isfinite(conductivity)):
            raise Exception("Invalid property. NaN or Inf values not allowed.")

        check = False
        if isinstance(conductivity, tuple):
            if any(i < 0 for i in conductivity):
                check = True
        else:
            if conductivity < 0:
                check = True
        if check:
            raise Exception("Invalid conductivity. Must be positive")
        return conductivity

    def _append_inputs(self, cutoff, conductivity):
        # solvers dispatch scalar vs tensor via isinstance(..., (int, float)):
        # store plain built-in floats
        if isinstance(conductivity, tuple):
            conductivity = tuple(float(v) for v in conductivity)
        elif np.asarray(conductivity).ndim == 0:
            conductivity = float(conductivity)
        self._lowCutoffs.append(cutoff[0])
        self._highCutoffs.append(cutoff[1])
        self._properties.append(conductivity)

    def get_size(self):
        return len(self._lowCutoffs)

    def get_material(self, i):
        if i >= len(self._lowCutoffs):
            raise Exception("Invalid index. Maximum size: " + str(self.get_size()))
        if i < 0:
            raise Exception("Invalid index. Must be >= 0")

        return self._lowCutoffs[i], self._highCutoffs[i], self._properties[i]

    def show(self):
        for i in range(len(self._lowCutoffs)):
            prop = self._properties[i]
            print('Range [{} - {}] = {}'.format(self._lowCutoffs[i], self._highCutoffs[i], prop))
            if isinstance(prop, (int, float)):
                continue
            if len(prop) == 2:
                print("  k_axial = {}, k_radial = {}".format(prop[0], prop[1]))
            elif len(prop) == 6:
                k = prop
                print("[[", k[0], k[3], k[4], "]")
                print(" [", k[3], k[1], k[5], "]")
                print(" [", k[4], k[5], k[2], "]]")

class IsotropicConductivityMap(MaterialPropertyMap):
    def __init__(self):
        super().__init__()

    def add_material(self, cutoff, conductivity):
        conductivity = self.error_check(cutoff, conductivity)
        if isinstance(conductivity, bool):
            return
        self._append_inputs(cutoff, conductivity)


class AnisotropicConductivityMap(MaterialPropertyMap):
    def __init__(self):
        super().__init__()

    def error_check(self, cutoff, conductivity):
        # Off-diagonal conductivities are legitimately negative (e.g. rotated
        # tensors), so validate the assembled 3x3 tensor as positive
        # semi-definite (semi: zero-conductivity phases stay accepted).
        if not isinstance(cutoff, tuple) or len(cutoff) != 2:
            raise Exception("Cutoff has to be a tuple(int,int) specifying the low and high cutoffs")

        for i in range(len(self._lowCutoffs)):
            if self._lowCutoffs[i] <= cutoff[1] and cutoff[0] <= self._highCutoffs[i]:
                raise Exception("Invalid material range. The range overlaps an existing material range")

        if not np.all(np.isfinite(conductivity)):
            raise Exception("Invalid property. NaN or Inf values not allowed.")

        k = np.asarray(conductivity, dtype=float)
        if k.size == 6:
            k3 = np.array([[k[0], k[3], k[4]],
                           [k[3], k[1], k[5]],
                           [k[4], k[5], k[2]]])
            # eigensolver roundoff tolerance; must stay relative to the tensor
            # scale so boundary-degenerate inputs pass at any unit system
            tol = 10.0 * np.finfo(float).eps * 3 * float(np.abs(k3).max())
            if float(np.linalg.eigvalsh(k3).min()) < -tol:
                raise Exception("Invalid conductivity. Must be positive semi-definite as a "
                                "3x3 tensor (off-diagonal components may be negative).")
        else:
            if np.any(k < 0):
                raise Exception("Invalid conductivity. Must be positive")
        return conductivity

    def add_material(self, cutoff, kxx, kyy, kzz, kxy, kxz, kyz):
        conductivity = (kxx, kyy, kzz, kxy, kxz, kyz)
        conductivity = self.error_check(cutoff, conductivity)
        if isinstance(conductivity, bool):
            return
        self._append_inputs(cutoff, conductivity)

    def add_isotropic_material(self, cutoff, k):
        conductivity = (k, k, k, 0., 0., 0.)
        conductivity = self.error_check(cutoff, conductivity)
        if isinstance(conductivity, bool):
            return
        self._append_inputs(cutoff, conductivity)

    def add_orthotropic_material(self, cutoff, kxx, kyy, kzz):
        conductivity = (kxx, kyy, kzz, 0., 0., 0.)
        conductivity = self.error_check(cutoff, conductivity)
        if isinstance(conductivity, bool):
            return
        self._append_inputs(cutoff, conductivity)

    def add_material_to_orient(self, cutoff, k_axial, k_radial):
        conductivity = (k_axial, k_radial)
        conductivity = self.error_check(cutoff, conductivity)
        if isinstance(conductivity, bool):
            return
        self._append_inputs(cutoff, conductivity)


class ElasticityMap(MaterialPropertyMap):
    def __init__(self):
        super().__init__()

    def error_check(self, cutoff, elasticity):
        # Stiffness couplings are legitimately negative (rotated tensors,
        # auxetic Poisson ratios), so validate 21-component entries as a
        # positive semi-definite engineering 6x6 (the stored shear diagonal
        # is 2G). 5-component oriented entries are validated by
        # add_material_to_orient (moduli/delta) and only checked finite here.
        if not isinstance(cutoff, tuple) or len(cutoff) != 2:
            raise Exception("Cutoff has to be a tuple(int,int) specifying the low and high cutoffs")

        for i in range(len(self._lowCutoffs)):
            if self._lowCutoffs[i] <= cutoff[1] and cutoff[0] <= self._highCutoffs[i]:
                raise Exception("Invalid material range. The range overlaps an existing material range")

        if not np.all(np.isfinite(elasticity)):
            raise Exception("Invalid property. NaN or Inf values not allowed.")

        c = np.asarray(elasticity, dtype=float)
        if c.size == 21:
            c6 = np.zeros((6, 6), dtype=float)
            upper = np.triu_indices(6)
            c6[upper] = c
            c6[(upper[1], upper[0])] = c6[upper]
            c6[3, 3] *= 0.5
            c6[4, 4] *= 0.5
            c6[5, 5] *= 0.5
            # same relative roundoff tolerance rule as the conductivity check
            tol = 10.0 * np.finfo(float).eps * 6 * float(np.abs(c6).max())
            if float(np.linalg.eigvalsh(c6).min()) < -tol:
                raise Exception("Invalid elasticity. Must be positive semi-definite as an "
                                "engineering 6x6 stiffness matrix (couplings may be negative; "
                                "the shear diagonal is interpreted in PuMA's 2G storage).")
        return elasticity

    def add_material(self, cutoff, C11, C12, C13, C14, C15, C16, C22, C23, C24, C25, C26,
                     C33, C34, C35, C36, C44, C45, C46, C55, C56, C66):

        elasticity = (C11, C12, C13, C14, C15, C16,
                      C22, C23, C24, C25, C26,
                      C33, C34, C35, C36,
                      C44, C45, C46,
                      C55, C56,
                      C66)
        elasticity = self.error_check(cutoff, elasticity)
        if isinstance(elasticity, bool):
            return
        self._append_inputs(cutoff, elasticity)

    def add_isotropic_material(self, cutoff, E_youngmod, nu_poissrat):
        if E_youngmod <= 0:
            raise Exception("Young's modulus must be positive (E > 0).")
        if nu_poissrat >= 0.5 or nu_poissrat <= -1:
            raise Exception("Poisson's ratio must satisfy -1 < nu < 0.5.")
        Lambda = (nu_poissrat * E_youngmod) / ((1 + nu_poissrat) * (1 - 2 * nu_poissrat))
        mu = E_youngmod / (2 * (1 + nu_poissrat))

        elasticity = (Lambda + 2 * mu, Lambda, Lambda, 0., 0., 0.,
                      Lambda + 2 * mu, Lambda,     0., 0., 0.,
                      Lambda + 2 * mu,     0.,     0., 0.,
                      2 * mu,              0.,     0.,
                      2 * mu,              0.,
                      2 * mu)

        elasticity = self.error_check(cutoff, elasticity)
        if isinstance(elasticity, bool):
            return
        self._append_inputs(cutoff, elasticity)

    def add_orthotropic_material(self, cutoff, E_x, E_y, E_z, nu_yz, nu_xz, nu_xy, G_yz, G_xz, G_xy):
        if E_x <= 0 or E_y <= 0 or E_z <= 0:
            raise Exception("All Young's moduli must be positive (E > 0).")
        if G_yz <= 0 or G_xz <= 0 or G_xy <= 0:
            raise Exception("All shear moduli must be positive (G > 0).")
        nu_yx = (nu_xy * E_y) / E_x
        nu_zx = (nu_xz * E_z) / E_x
        nu_zy = (nu_yz * E_z) / E_y
        delta = 1 - nu_xy * nu_yx - nu_yz * nu_zy - nu_xz * nu_zx - 2 * nu_xy * nu_yz * nu_zx
        if delta <= 0:
            raise Exception("Invalid Poisson's ratios: stiffness matrix is not positive-definite (delta <= 0).")

        den = delta / (E_x * E_y * E_z)

        elasticity = ((1 - nu_yz * nu_zy) / (E_y * E_z * den), (nu_yx + nu_zx * nu_yz) / (E_y * E_z * den), (nu_zx + nu_yx * nu_zy) / (E_y * E_z * den), 0, 0, 0,
                      (1 - nu_zx * nu_xz) / (E_z * E_x * den), (nu_zy + nu_zx * nu_xy) / (E_z * E_x * den), 0, 0, 0,
                      (1 - nu_xy * nu_yx) / (E_x * E_y * den), 0, 0, 0,
                      2 * G_yz, 0, 0,
                      2 * G_xz, 0,
                      2 * G_xy)

        elasticity = self.error_check(cutoff, elasticity)
        if isinstance(elasticity, bool):
            return
        self._append_inputs(cutoff, elasticity)

    def add_transverse_isotropic_material(self, cutoff, E_a, E_t, nu_a, nu_t, G_a):
        if E_a <= 0 or E_t <= 0:
            raise Exception("All Young's moduli must be positive (E > 0).")
        if G_a <= 0:
            raise Exception("Shear modulus must be positive (G > 0).")
        E_x = E_a
        E_y = E_t
        E_z = E_t
        nu_xy = nu_a
        nu_xz = nu_a
        nu_yz = nu_t

        nu_yx = (nu_xy * E_y) / E_x
        nu_zx = (nu_xz * E_z) / E_x
        nu_zy = (nu_yz * E_z) / E_y
        delta = 1 - nu_xy * nu_yx - nu_yz * nu_zy - nu_xz * nu_zx - 2 * nu_xy * nu_yz * nu_zx
        if delta <= 0:
            raise Exception("Invalid Poisson's ratios: stiffness matrix is not positive-definite (delta <= 0).")

        den = delta / (E_x * E_y * E_z)

        c11 = (1 - nu_yz * nu_zy) / (E_y * E_z * den)
        c12 = (nu_yx + nu_zx * nu_yz) / (E_y * E_z * den)
        c22 = (1 - nu_zx * nu_xz) / (E_z * E_x * den)
        c23 = (nu_zy + nu_zx * nu_xy) / (E_z * E_x * den)
        c66 = 2 * G_a

        elasticity = (c11, c12, c12, 0, 0, 0,
                      c22, c23, 0, 0, 0,
                      c22, 0, 0, 0,
                      c22 - c23, 0, 0,
                      c66, 0,
                      c66)

        elasticity = self.error_check(cutoff, elasticity)
        if isinstance(elasticity, bool):
            return
        self._append_inputs(cutoff, elasticity)

    def add_material_to_orient(self, cutoff, E_axial, E_radial, nu_poissrat_12, nu_poissrat_23, G12):
        if E_axial <= 0 or E_radial <= 0:
            raise Exception("All Young's moduli must be positive (E > 0).")
        if G12 <= 0:
            raise Exception("Shear modulus must be positive (G > 0).")
        nu_21 = nu_poissrat_12 * E_radial / E_axial
        delta = 1 - 2 * nu_poissrat_12 * nu_21 - nu_poissrat_23 ** 2 - 2 * nu_21 * nu_poissrat_12 * nu_poissrat_23
        if delta <= 0:
            raise Exception("Invalid Poisson's ratios: stiffness matrix is not positive-definite (delta <= 0).")
        elasticity = (E_axial, E_radial, nu_poissrat_12, nu_poissrat_23, G12)
        elasticity = self.error_check(cutoff, elasticity)
        if isinstance(elasticity, bool):
            return
        self._append_inputs(cutoff, elasticity)

    def show(self):
        print("Material elasticity as [low-high cutoffs] = elasticity:")
        for i in range(len(self._lowCutoffs)):
            print('[{} - {}] ='.format(self._lowCutoffs[i], self._highCutoffs[i]))
            if len(self._properties[i]) == 5:
                print('{}'.format(self._properties[i]))
            else:
                first_elast, last_elast = (0, 6)
                for i2 in range(6):
                    print('{}'.format(self._properties[i][first_elast:last_elast]))
                    first_elast = last_elast
                    last_elast += 5 - i2
