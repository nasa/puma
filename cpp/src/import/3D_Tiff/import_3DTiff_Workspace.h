#ifndef Import_3DTiffGRAYSCALE_H
#define Import_3DTiffGRAYSCALE_H

#include "importdata.h"
#include "workspace.h"

#include "tiffio.h"
#include <utility>


namespace puma {
// The pages both importers read: one 8- or 16-bit unsigned sample per pixel, grayscale or palette (values as
// stored), in strips, every page with the size, bit depth and photometric of the first
    struct TiffLayout {
        int width = 0, height = 0, pages = 0, bitsPerSample = 0;
    };
    bool readTiffLayout(const std::string& fileName, TiffLayout *layout, std::string *errorMessage);
}


class Import_3DTiff_Workspace : public Import
{
public:


    Import_3DTiff_Workspace(puma::Workspace *work, std::string fileName, int numThreads);
    Import_3DTiff_Workspace(puma::Workspace *work, std::string fileName, int xMin, int xMax, int yMin, int yMax, int zMin, int zMax, int numThreads);

    bool import() override;

private:

    puma::Workspace *work;
    int xMin{};
    int xMax{};
    int yMin{};
    int yMax{};
    int zMin{};
    int zMax{};
    int X{};
    int Y{};
    int Z{};
    std::string fileName;
    uint32 numThreads;
    puma::TiffLayout layout;
    std::string layoutError;
    bool sizeOfDomain();

    bool logInput() override;
    bool logOutput() override;
    bool errorCheck(std::string *errorMessage) override;

};



#endif // Import_3DTiff_H

