#ifndef EXPORT_3DTIFF_H
#define EXPORT_3DTIFF_H

#include "export.h"
#include "workspace.h"
#include "pstring.h"
#include "export_3DTiff_Workspace.h"
#include "tiffio.h"

#include <algorithm>
#include <cmath>
#include <limits>


// Declare Global Export 3D Tiff Functions
namespace puma {


/** @brief Exports a puma::Workspace to a tif file
 *
 *  @param work Pointer to a puma::Workspace to be exported,
 *  @param fileName std::string containing the location and filename for export, Ex: /home/jsmith/Desktop/myWorkspace.tif
 *  @param normalized Bool value which allows user to normalize the workspace to between 0 and 255 (max range of 8bit tif) - True to normalize, false to leave as is: the values must then be in 0-65535 and are written as 8-bit if they fit, 16-bit otherwise.
 *  @return bool True if output was successful, False if an error occured.
 */
    bool export_3DTiff(Workspace *work, std::string fileName, bool normalized);

/** @brief Exports a puma::Matrix to a tif file
 *
 *  @param matrix Pointer to a puma::Matrix to be exported,
 *  @param fileName std::string containing the location and filename for export, Ex: /home/jsmith/Desktop/myMatrix.tif
 *  @param normalized Bool value which allows user to normalize the workspace to between 0 and 255 (max range of 8bit tif) - True to normalize, false to leave as is: the values must then be in 0-65535 and are written as 8-bit if they fit, 16-bit otherwise.
 *  @return bool True if output was successful, False if an error occured.
 */
    template<class T>
    bool export_3DTiff(Matrix<T> *matrix, const std::string& fileName, bool normalized);

// Writes one page per z slice, every page a single unsigned sample per pixel tagged MINISBLACK
    template<class T>
    bool write3DTiff(Matrix<T> *matrix, const std::string& fileName, bool normalized, std::string *errorMessage);

}

// Export 3D Tiff Matrix Class
template<class T>
class Export_3DTiff_Matrix :public Export
{

public:

    Export_3DTiff_Matrix(puma::Matrix<T> *matrix, const std::string& fileName, bool normalized);

    bool execute() override;

private:

    puma::Matrix<T> *matrix;

    std::string fileName;
    bool normalized{};

    bool empty;

    bool logInput() override;
    bool logOutput() override;
    bool errorCheck(std::string *errorMessage) override;

};

// Define Global Export 3D Tiff Matrix Function
template<class T>
bool puma::export_3DTiff(Matrix<T> *matrix, const std::string& fileName, bool normalized) {
    Export_3DTiff_Matrix<T> exporter(matrix,fileName,normalized);
    return exporter.execute();
}

template<class T>
bool puma::write3DTiff(Matrix<T> *matrix, const std::string& fileName, bool normalized, std::string *errorMessage) {

    const int width = (int)matrix->X(), height = (int)matrix->Y(), numberOfPages = (int)matrix->Z();

    double low = INFINITY, high = -INFINITY;
    for (long n = 0; n < matrix->size(); n++) {
        double value = (double)matrix->at(n);
        if (!std::isfinite(value)) {
            *errorMessage = "Values must be finite";
            return false;
        }
        low = std::min(low, value);
        high = std::max(high, value);
    }
    if (!normalized && (low < 0 || high > 65535)) {
        *errorMessage = "Values must be in 0-65535 unless normalized";
        return false;
    }
    if (normalized && !(high - low <= std::numeric_limits<double>::max() / 255)) {
        *errorMessage = "Value range too wide to normalize";
        return false;
    }
    const int bitsPerSample = !normalized && high > 255 ? 16 : 8;

    TIFF *output_image;
    if((output_image = TIFFOpen(fileName.c_str(), "w")) == NULL){
        *errorMessage = "Unable to write tif file: " + fileName;
        return false;
    }

    std::vector<uint8_t> row8(width);
    std::vector<uint16_t> row16(width);
    void *row = bitsPerSample == 8 ? (void*)row8.data() : (void*)row16.data();

    bool success = true;
    for (int page = 0; page < numberOfPages && success; page++) {

        TIFFSetField(output_image,TIFFTAG_IMAGEWIDTH, width);
        TIFFSetField(output_image,TIFFTAG_IMAGELENGTH, height);
        TIFFSetField(output_image,TIFFTAG_SAMPLESPERPIXEL, 1);
        TIFFSetField(output_image,TIFFTAG_BITSPERSAMPLE, bitsPerSample);
        TIFFSetField(output_image,TIFFTAG_SAMPLEFORMAT, SAMPLEFORMAT_UINT);
        TIFFSetField(output_image,TIFFTAG_PHOTOMETRIC, PHOTOMETRIC_MINISBLACK);
        TIFFSetField(output_image,TIFFTAG_ORIENTATION, (int)ORIENTATION_TOPLEFT);
        TIFFSetField(output_image,TIFFTAG_PLANARCONFIG, PLANARCONFIG_CONTIG);
        TIFFSetField(output_image,TIFFTAG_ROWSPERSTRIP, height);
        TIFFSetField(output_image,TIFFTAG_XRESOLUTION, 100.0);
        TIFFSetField(output_image,TIFFTAG_YRESOLUTION, 100.0);
        TIFFSetField(output_image,TIFFTAG_RESOLUTIONUNIT, RESUNIT_INCH);

        // specify that it's a page within the multipage file
        TIFFSetField(output_image,TIFFTAG_SUBFILETYPE, FILETYPE_PAGE);
        // specify the page number
        TIFFSetField(output_image,TIFFTAG_PAGENUMBER, page, numberOfPages);

        for (int y = 0; y < height && success; y++) {
            for(int i=0;i<width;i++) {
                if(normalized) {
                    double scaled = high > low ? 255 * ((double)matrix->operator ()(i,y,page) - low) / (high - low) : 0;
                    row8[i] = (uint8_t)std::nearbyint(scaled); // nearest level, ties to even
                } else if(bitsPerSample == 8) {
                    row8[i] = (uint8_t)matrix->operator ()(i,y,page);
                } else {
                    row16[i] = (uint16_t)matrix->operator ()(i,y,page);
                }
            }
            success = TIFFWriteScanline(output_image, row, y, 0) == 1;
        }

        success = success && TIFFWriteDirectory(output_image);
    }

    TIFFClose(output_image);
    if(!success) {
        *errorMessage = "Failed to write tif file: " + fileName;
    }
    return success;
}

// Define Export 3D Tiff Matrix Member Functions
template<class T> Export_3DTiff_Matrix<T>::Export_3DTiff_Matrix(puma::Matrix<T> *matrix, const std::string& fileName, bool normalized) {
    this->matrix = matrix;
    this->fileName = fileName;
    this->normalized = normalized;

    empty = this->matrix->size() == 0;
}


template<class T> bool Export_3DTiff_Matrix<T>::execute() {

    if( !logInput() ) {
        std::cout << "Failed to log Inputs" << std::endl;
        return false;
    }


    std::string errorMessage;
    if( !errorCheck(&errorMessage) ) { //Error Check Failed
        std::cout << "Error in Export3D_Tiff: " << errorMessage << std::endl;
        return false;
    }

    std::cout << "Outputting tiff file: " << fileName << " ... " << std::flush;
    if( !puma::write3DTiff(matrix, fileName, normalized, &errorMessage) ) {
        std::cout << std::endl << "Error in Export3D_Tiff: " << errorMessage << std::endl;
        return false;
    }

    if( !logOutput() ) {
        std::cout << "Failed to log Outputs" << std::endl;
        return false;
    }

    std::cout << "Done" << std::endl;

    return true;
}


template<class T> bool Export_3DTiff_Matrix<T>::errorCheck(std::string *errorMessage) {

    if(empty) {
        *errorMessage = "Empty Matrix";
        return false;
    }

    if(fileName == "") {
        *errorMessage = "Blank File Name";
        return false;
    }

    if( !puma::PString::ends_with(fileName,".tif") ) {
        if( !puma::PString::ends_with(fileName,".tiff") ) {
            fileName.append(".tif");
        }
    }

    return true;
}


template<class T> bool Export_3DTiff_Matrix<T>::logInput() {

    return true;
}


template<class T> bool Export_3DTiff_Matrix<T>::logOutput() {

    return true;
}

#endif // EXPORT_3DTIFF_H
