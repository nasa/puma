#ifndef Import_3DTiff_H
#define Import_3DTiff_H

#include "importdata.h"
#include "import_3DTiff_Workspace.h"
#include "workspace.h"
#include "tiffio.h"
#include <limits>
#include <string>
#include <utility>


// Declare Global Import 3D Tiff Functions
namespace puma {

/*! Imports a 3D Tiff into the passed workspace. Reads 8- or 16-bit unsigned grayscale or palette pages of one size
(values as stored, at most 32767); other files fail with a message.
\param work is a pointer to a workspace
\param fileName is a string that has the path to the tiff: ex: "/home/jsmith/Desktop/myTiff.tif"
\param numThreads: the number of threads used in the operation. 0 for maximum number of threads
*/
    bool import_3DTiff(Workspace *work, std::string fileName, int numThreads = 0);

/*! Imports a subsection 3D Tiff into the passed workspace. Reads the files the full import reads.
\param work is a pointer to a workspace
\param fileName is a string that has the path to the tiff: ex: "/home/jsmith/Desktop/myTiff.tif"
\param xMin is the startIndex in the x direction. uses c++ convention is min value is 0 and max value is size-1
\param xMax is the EndIndex in the x direction. uses c++ convention is min value is 0 and max value is size-1
\param yMin is the startIndex in the y direction. uses c++ convention is min value is 0 and max value is size-1
\param yMax is the EndIndex in the y direction. uses c++ convention is min value is 0 and max value is size-1
\param zMin is the startIndex in the z direction. uses c++ convention is min value is 0 and max value is size-1
\param zMax is the EndIndex in the z direction. uses c++ convention is min value is 0 and max value is size-1
\param numThreads: the number of threads used in the operation. 0 for maximum number of threads
*/
    bool import_3DTiff(Workspace *work, std::string fileName, int xMin, int xMax, int yMin, int yMax, int zMin, int zMax, int numThreads = 0);

/*! Imports a 3D Tiff into the passed matrix. Reads 8- or 16-bit unsigned grayscale or palette pages of one size
 * (values as stored, within the range of T); other files fail with a message.
 * \param matrix is a pointer to a matrix
 * \param fileName is a string that has the path to the tiff: ex: "/home/jsmith/Desktop/myTiff.tif"
 * \param numThreads is the number of threads used in the input. 0 defaults to max number of threads
 */
    template <class T>
    bool import_3DTiff(puma::Matrix<T> *matrix, std::string fileName, int numThreads = 0);

    std::string path_to_example_file(std::string example_filename);

    template <class T>
    bool readTiffPages(const std::string& fileName, const TiffLayout& layout, int xMin, int xMax, int yMin, int yMax,
                       int zMin, int zMax, Matrix<T> *matrix, int numThreads, std::string *errorMessage);
}

// Import 3D Tiff Matrix Class
template<class T>
class Import_3DTiff_Matrix : public Import
{
public:

    Import_3DTiff_Matrix(puma::Matrix<T> *matrix, std::string fileName, int numThreads);

    bool import();

private:

    puma::Matrix<T> *matrix;
    int xMin;
    int xMax;
    int yMin;
    int yMax;
    int zMin;
    int zMax;
    int X;
    int Y;
    int Z;
    std::string fileName;
    int numThreads;
    puma::TiffLayout layout;
    std::string layoutError;

    bool sizeOfDomain();

    bool logInput() override;
    bool logOutput() override;
    bool errorCheck(std::string *errorMessage) override;

};

// Define Global Import 3D Tiff Matrix Function
template <class T>
bool puma::import_3DTiff(puma::Matrix<T> *matrix, std::string fileName, int numThreads) {
    Import_3DTiff_Matrix<T> importer(matrix,fileName,numThreads);
    return importer.import();
}

template <class T>
bool puma::readTiffPages(const std::string& fileName, const TiffLayout& layout, int xMin, int xMax, int yMin, int yMax,
                         int zMin, int zMax, Matrix<T> *matrix, int numThreads, std::string *errorMessage) {

    matrix->resize(xMax - xMin + 1, yMax - yMin + 1, zMax - zMin + 1);

    bool readFailed = false, tooLarge = false;
    omp_set_num_threads(numThreads);
#pragma omp parallel for reduction(||:readFailed,tooLarge)
    for (int page = zMin; page <= zMax; page++){
        TIFF* temp_Image = TIFFOpen(fileName.c_str(), "r");
        if(temp_Image == NULL || !TIFFSetDirectory(temp_Image, page)) {
            readFailed = true;
            if(temp_Image != NULL) { TIFFClose(temp_Image); }
            continue;
        }

        std::vector<uint8_t> row8(layout.width);
        std::vector<uint16_t> row16(layout.width);
        void *row = layout.bitsPerSample == 8 ? (void*)row8.data() : (void*)row16.data();
        for(int y = yMin; y <= yMax && !readFailed; y++){
            if(TIFFReadScanline(temp_Image, row, y, 0) != 1) {
                readFailed = true;
                break;
            }
            for(int i = xMin; i <= xMax; i++){
                uint16_t value = layout.bitsPerSample == 8 ? row8[i] : row16[i];
                if(value > std::numeric_limits<T>::max()) { tooLarge = true; }
                matrix->operator ()(i-xMin,y-yMin,page-zMin) = (T)value;
            }
        }

        TIFFClose(temp_Image);
    }

    if(readFailed) {
        *errorMessage = "Unable to read tif file: " + fileName;
    } else if(tooLarge) {
        *errorMessage = "Values exceed the maximum of the matrix type";
    }
    return !readFailed && !tooLarge;
}

// Define Import 3D Tiff Matrix Member Functions
template<class T> Import_3DTiff_Matrix<T>::Import_3DTiff_Matrix(puma::Matrix<T> *matrix, std::string fileName, int numThreads) {
    this->matrix = matrix;
    this->fileName = fileName;
    this->numThreads = numThreads;

    sizeOfDomain();

}

template<class T> bool Import_3DTiff_Matrix<T>::import() {

    if( !logInput() ) {
        std::cout << "Failed to log Inputs" << std::endl;
        return false;
    }


    if(X==-1) { // SizeOfDomain failed;
        std::cout << "Error in Import3D_Tiff: " << layoutError << std::endl;
        return false;
    }

    std::string errorMessage;
    if( !errorCheck(&errorMessage) ) { //Error Check Failed
        std::cout << "Error in Import3D_Tiff: " << errorMessage << std::endl;
        return false;
    }

    std::cout << "Reading Tiff file: " << fileName << " ... " << std::flush;
    if( !puma::readTiffPages(fileName, layout, xMin, xMax, yMin, yMax, zMin, zMax, matrix, numThreads, &errorMessage) ) {
        std::cout << std::endl << "Error in Import3D_Tiff: " << errorMessage << std::endl;
        return false;
    }

    if( !logOutput() ) {
        std::cout << "Failed to log Outputs" << std::endl;
        return false;
    }

    std::cout << "Done" << std::endl;

    return true;

}

template<class T> bool Import_3DTiff_Matrix<T>::sizeOfDomain() {

    if( !puma::readTiffLayout(fileName, &layout, &layoutError) ) {
        X=-1;
        return false;
    }

    X = layout.width;
    Y = layout.height;
    Z = layout.pages;

    xMin = 0;
    yMin = 0;
    zMin = 0;
    xMax = X-1;
    yMax = Y-1;
    zMax = Z-1;

    return true;
}

template<class T> bool Import_3DTiff_Matrix<T>::logInput() {

    return true;
}

template<class T> bool Import_3DTiff_Matrix<T>::logOutput() {

    return true;
}

template<class T> bool Import_3DTiff_Matrix<T>::errorCheck(std::string *errorMessage) {
    if(xMin<0) { *errorMessage = "Invalid xMin. Must be >= 0"; return false; }
    if(xMin>xMax) { *errorMessage = "Invalid xMin&xMax. xMin must be <= xMax"; return false; }
    if(xMax>=X) { *errorMessage = "Invalid xMax. Must be < total domain size in X. (Because of c++ indexing, an xMax of X-1 is the full domain)"; return false; }
    if(yMin<0) { *errorMessage = "Invalid yMin. Must be >= 0"; return false; }
    if(yMin>yMax) { *errorMessage = "Invalid yMin&yMax. yMin must be <= yMax"; return false; }
    if(yMax>=Y) { *errorMessage = "Invalid yMax. Must be < total domain size in Y. (Because of c++ indexing, an yMax of Y-1 is the full domain)"; return false; }
    if(zMin<0) { *errorMessage = "Invalid zMin. Must be >= 0"; return false; }
    if(zMin>zMax) { *errorMessage = "Invalid zMin&zMax. zMin must be <= zMax"; return false; }
    if(zMax>=Z) { *errorMessage = "Invalid zMax. Must be < total domain size in Z. (Because of c++ indexing, an zMax of Z-1 is the full domain)"; return false; }
    if(numThreads<=0 || numThreads>1000) {
        numThreads = omp_get_num_procs();
    }

    return true;
}

#endif // Import_3DTiff_H
