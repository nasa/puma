#include "import_3DTiff.h"

#include <cerrno>
#include <climits>
#include <cstdlib>
#include <cstring>


bool puma::import_3DTiff(Workspace *work, std::string fileName, int numThreads) {
    Import_3DTiff_Workspace importer(work,std::move(fileName),numThreads);
    return importer.import();
}

bool puma::import_3DTiff(Workspace *work, std::string fileName, int xMin, int xMax, int yMin, int yMax, int zMin, int zMax, int numThreads) {
    Import_3DTiff_Workspace importer(work,std::move(fileName),xMin,xMax,yMin,yMax,zMin,zMax, numThreads);
    return importer.import();
}

// A positive int at text, or -1; end is set past its digits
static long positiveNumber(const char *text, char **end) {
    errno = 0;
    long n = std::strtol(text, end, 10);
    return *end == text || errno == ERANGE || n < 1 || n > INT_MAX ? -1 : n;
}

// key=N on its own line of the description: fallback when absent, -1 when malformed
static long descriptionValue(const std::string& description, const std::string& key, long fallback) {
    size_t at = description.find("\n" + key + "=");
    if(at == std::string::npos) { return fallback; }
    char *end;
    long n = positiveNumber(description.c_str() + at + key.size() + 2, &end);
    while(*end == ' ' || *end == '\t' || *end == '\r') { end++; }
    return *end == '\n' || *end == '\0' ? n : -1;
}

// The image metadata tifffile reads first must describe one 2-D image or 3-D stack of the file's pages, and OME-TIFF
// is not supported; returns why not, or an empty string (also without metadata)
static std::string describedLayoutError(const std::string& description, long width, long height, long pages) {
    std::vector<long> shape;
    size_t last = description.find_last_not_of(" \t\r\n");
    if(last != std::string::npos && last >= 3 && description.compare(last - 3, 4, "OME>") == 0) {
        return "OME-TIFF files are not supported";
    }
    if((description[0] == '{' && description.find("\"shape\":") != std::string::npos) || description.compare(0, 6, "shape=") == 0) {
        size_t open = description[0] == '{' ? description.find('[', description.find("\"shape\":")) : 6;
        if(open == std::string::npos) { return "unreadable shape metadata"; }
        for(const char *p = description.c_str() + open + 1; ; ) {
            char *end;
            long n = positiveNumber(p, &end);
            while(*end == ' ') { end++; }
            if(n < 0 || (*end != ',' && *end != ']' && *end != ')')) { return "unreadable shape metadata"; }
            shape.push_back(n);
            if(*end != ',') { break; }
            p = end + 1;
        }
    } else if(description.compare(0, 7, "ImageJ=") == 0 || description.compare(0, 7, "SCIFIO=") == 0) {
        long images = descriptionValue(description, "images", 1), c = descriptionValue(description, "channels", 1);
        long z = descriptionValue(description, "slices", 1), t = descriptionValue(description, "frames", 1);
        if(images < 0 || c < 0 || z < 0 || t < 0) { return "unreadable image metadata"; }
        if((z > 1) + (c > 1) + (t > 1) > 1) { return "the described image has more than three dimensions"; }
        shape = {images, height, width};
    } else {
        return "";
    }
    if(shape.size() == 2) { shape.insert(shape.begin(), 1); }
    if(shape.size() != 3 || shape[0] != pages || shape[1] != height || shape[2] != width) {
        return "the described image is not one stack of the file's " + std::to_string(pages) + " pages of " +
               std::to_string(height) + " x " + std::to_string(width);
    }
    return "";
}

bool puma::readTiffLayout(const std::string& fileName, TiffLayout *layout, std::string *errorMessage) {

    TIFF* input_Image;
    TIFFSetWarningHandler(nullptr);
    if((input_Image = TIFFOpen(fileName.c_str(), "r")) == nullptr){
        *errorMessage = "Unable to read tif file: " + fileName;
        return false;
    }

    TiffLayout first;
    uint16_t firstPhotometric = 0;
    std::string firstDescription;
    int page = 0;
    bool valid = true;
    while(true) {
        uint32_t width = 0, height = 0;
        uint16_t bitsPerSample = 0, samplesPerPixel = 0, sampleFormat = 0;
        uint16_t photometric = PHOTOMETRIC_MINISWHITE; // a missing tag reads as MINISWHITE, as in pumapy
        TIFFGetField(input_Image, TIFFTAG_IMAGEWIDTH, &width);
        TIFFGetField(input_Image, TIFFTAG_IMAGELENGTH, &height);
        TIFFGetFieldDefaulted(input_Image, TIFFTAG_BITSPERSAMPLE, &bitsPerSample);
        TIFFGetFieldDefaulted(input_Image, TIFFTAG_SAMPLESPERPIXEL, &samplesPerPixel);
        TIFFGetFieldDefaulted(input_Image, TIFFTAG_SAMPLEFORMAT, &sampleFormat);
        TIFFGetField(input_Image, TIFFTAG_PHOTOMETRIC, &photometric);

        std::string pageName = "page " + std::to_string(page) + " ";
        if(samplesPerPixel != 1 || (photometric != PHOTOMETRIC_MINISWHITE && photometric != PHOTOMETRIC_MINISBLACK && photometric != PHOTOMETRIC_PALETTE)) {
            *errorMessage = "Image must be grayscale or palette: " + pageName + "has " + std::to_string(samplesPerPixel) + " samples per pixel, photometric " + std::to_string(photometric);
            valid = false;
        } else if((bitsPerSample != 8 && bitsPerSample != 16) || sampleFormat != SAMPLEFORMAT_UINT) {
            *errorMessage = "Image must be 8- or 16-bit unsigned: " + pageName + "has " + std::to_string(bitsPerSample) + "-bit samples of sample format " + std::to_string(sampleFormat);
            valid = false;
        } else if(TIFFIsTiled(input_Image)) {
            *errorMessage = "Tiled images are not supported: " + pageName + "is tiled";
            valid = false;
        } else if(width == 0 || height == 0) {
            *errorMessage = "Empty image: " + pageName + "has no pixels";
            valid = false;
        } else if(page > 0 && ((int)width != first.width || (int)height != first.height || bitsPerSample != first.bitsPerSample || photometric != firstPhotometric)) {
            *errorMessage = "Every page must have the size, bit depth and photometric of the first: " + pageName + "differs";
            valid = false;
        }
        if(page == 0) {
            first.width = (int)width;
            first.height = (int)height;
            first.bitsPerSample = bitsPerSample;
            firstPhotometric = photometric;
            char *description = nullptr;
            if(TIFFGetField(input_Image, TIFFTAG_IMAGEDESCRIPTION, &description) && description != nullptr) {
                firstDescription = description;
            }
        }
        page++;
        if(!valid || TIFFLastDirectory(input_Image)) {
            break;
        }
        if(!TIFFReadDirectory(input_Image)) {
            *errorMessage = "Unable to read page " + std::to_string(page);
            valid = false;
            break;
        }
    }

    TIFFClose(input_Image);
    std::string described = valid && !firstDescription.empty() ? describedLayoutError(firstDescription, first.width, first.height, page) : "";
    if(!described.empty()) {
        *errorMessage = "Image metadata: " + described;
        valid = false;
    }
    if(!valid) {
        return false;
    }

    first.pages = page;
    *layout = first;
    return true;
}


std::string exec(const char* cmd) {
    char buffer[128];
    std::string result = "";
    FILE* pipe = popen(cmd, "r");
    if (!pipe) throw std::runtime_error("popen() failed!");
    try {
        while (fgets(buffer, sizeof buffer, pipe) != NULL) {
            result += buffer;
        }
    } catch (...) {
        pclose(pipe);
        throw;
    }
    pclose(pipe);
    return result;
}

std::string puma::path_to_example_file(std::string example_filename){

    std::string command = "python -c 'import pumapy; print(pumapy.path_to_example_file(\"";
    command += example_filename;
    command += "\"))'";

    std::string out = exec(command.c_str());

    out = puma::PString::trim(out);
    return out;
}
