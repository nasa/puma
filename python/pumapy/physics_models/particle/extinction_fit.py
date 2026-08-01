"""Single-direction Beer-Lambert extinction fitter.

Internal primitive used to fit ``exp(-beta * x)`` against a 1-D
ray-distance distribution.
"""
import numpy as np
from scipy.optimize import curve_fit
from matplotlib import pyplot as plt

from pumapy.utilities.logger import print_warning


def _fit_single_direction_impl(ray_distances, voxel_length, *,
                               bin_density=10000, max_distance=None,
                               export_pathname=None, title=''):
    """Fit ``exp(-beta * x)`` to a 1-D ray-distance distribution.

    ``ray_distances`` is a 1-D array in voxel units with ``np.inf``
    marking a ray that never hit solid. An input consisting entirely of
    ``np.inf`` is a transparent direction: beta = 0 is returned with a
    warning and no plot is saved. Mixed finite/non-finite inputs drop
    the non-finite entries before histogramming (conditional-on-hit)
    with a warning carrying the dropped fraction; any other
    all-non-finite input raises ``ValueError``. The fitted beta is
    divided by ``voxel_length`` before being returned, so the result is
    in inverse physical units.
    """
    arr = np.asarray(ray_distances, dtype=float)
    if arr.ndim != 1:
        raise ValueError(
            "ray_distances must be a 1-D array, got shape {!r}."
            .format(arr.shape)
        )
    if arr.size == 0:
        raise ValueError(
            "ray_distances must contain at least one value."
        )

    if np.isposinf(arr).all():
        note = "; no attenuation plot is saved" if export_pathname is not None else ""
        print_warning(
            "None of the sampled rays hit a solid voxel along this "
            "direction: returning beta = 0 (no measured extinction). "
            "Increase sources_number if the medium is only partially "
            "transparent along it{}.".format(note)
        )
        return 0.0, 0.0

    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        raise ValueError(
            "ray_distances contains no finite values and is not the "
            "all-positive-infinity no-hit case; the input is invalid."
        )

    if (finite < 0.0).any():
        raise ValueError("ray_distances must be non-negative.")

    if finite.size < arr.size:
        inf_fraction = 1.0 - finite.size / arr.size
        print_warning(
            "{:.2%} of ray distances were non-finite (rays did not hit "
            "solid) and were excluded from the extinction fit. Beta is "
            "conditional-on-hit; larger inf-fractions bias the result."
            .format(inf_fraction)
        )

    if max_distance is None:
        max_distance = float(finite.max()) * 1.01
        if max_distance <= 0.0:
            max_distance = 1.0

    bins, bins_midpoints, exp_curve_rays, beta_voxels, beta_std_voxels = (
        _compute_curves_and_fit(finite, max_distance, bin_density)
    )

    beta = beta_voxels / voxel_length
    beta_std = beta_std_voxels / voxel_length

    if export_pathname is not None:
        exp_curve_fit = np.exp(-beta_voxels * bins)
        fig, ax = plt.subplots(figsize=(5, 4))
        ax.plot(bins_midpoints, exp_curve_rays, 'k-', label="Ray lengths")
        ax.plot(bins, exp_curve_fit, 'r-', label="Exp. fit")
        ax.set_xlim(0, 0.7 * max_distance)
        ax.set_ylim(0, 1)
        ax.set_aspect(1.0 / ax.get_data_ratio())
        ax.set_xlabel("Ray length (voxels)")
        ax.set_ylabel("I(s)/I_0")
        ax.grid()
        ax.legend(loc="upper right")
        prefix = "{}  ".format(title) if title else ""
        ax.set_title("{}beta: {:.1f} +/- {:.1f}".format(prefix, beta, beta_std))
        fig.tight_layout()
        fig.savefig(export_pathname)
        plt.close(fig)

    return beta, beta_std


def _compute_curves_and_fit(finite_distances, max_distance, bin_density):
    """Compute the empirical complementary CDF and Beer-Lambert fit.

    Inner math primitive shared by ``_fit_single_direction_impl`` and
    by solver classes that need the curves to render a multi-panel plot.
    Caller is responsible for passing finite, non-negative distances and
    a positive ``max_distance``.

    Returns ``(bins, bins_midpoints, exp_curve_rays, beta_voxels,
    beta_std_voxels)``. ``beta_voxels`` is in inverse voxel units;
    callers convert to physical units by dividing by voxel_length.
    """
    bins = np.linspace(0.0, max_distance, bin_density, dtype=float)
    bins_midpoints = (bins[:-1] + bins[1:]) / 2.0

    pdf, _ = np.histogram(finite_distances, bins=bins)
    pdf_sum = pdf.sum()
    if pdf_sum == 0:
        raise ValueError(
            "All finite ray distances exceed max_distance; increase "
            "max_distance or omit it to auto-derive from the data."
        )
    pdf = pdf.astype(float) / pdf_sum

    cdf = np.cumsum(pdf)
    exp_curve_rays = 1.0 - cdf

    beta_arr, cov = curve_fit(
        f=lambda x, b: np.exp(-b * x),
        xdata=bins_midpoints, ydata=exp_curve_rays,
        bounds=([0], [np.inf]),
    )
    beta_voxels = float(beta_arr[0])
    beta_std_voxels = float(np.sqrt(np.diag(cov))[0])

    return bins, bins_midpoints, exp_curve_rays, beta_voxels, beta_std_voxels
