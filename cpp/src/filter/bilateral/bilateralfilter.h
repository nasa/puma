#ifndef BilateralFilter_H
#define BilateralFilter_H

#include "filter.h"
#include "workspace.h"

#include <cmath>


namespace puma {
/** @brief Executes a Bilateral Filter on a puma::Workspace
 *
 *  @param work Pointer to the puma::Workspace to be filtered, modified in place.
 *  @param window_radius Integer value, the voxel radius of the filter window.
 *  @param sigma_d Standard deviation of the spatial weight, in voxels.
 *  @param sigma_r Standard deviation of the grayscale weight.
 *  @param numThreads Integer value, number of threads to be used in calculation. If 0 is put, it defaults to the max number of processors
 *  @return bool True if the filter was successful, False if an error occurred.
 */
    bool filter_Bilateral(puma::Workspace *work, int window_radius, double sigma_d, double sigma_r, int numThreads = 0);
}

class BilateralFilter : Filter
{
public:

    BilateralFilter(puma::Workspace *work, int window_radius, double sigma_d, double sigma_r, int numThreads = 0);

    bool execute() override;

private:

    puma::Workspace *work;
    int window_radius;
    double sigma_d;
    double sigma_r;
    int numThreads;

    bool filterHelper();

    short bilateralValue(long x, long y, long z);
    bool logInput() override;
    bool logOutput() override;
    bool errorCheck(std::string *errorMessage) override;

};


#endif // BilateralFilter_H
