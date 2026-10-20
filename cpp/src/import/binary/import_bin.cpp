#include "import_bin.h"

#include <cmath>
#include <utility>


bool puma::import_bin(Workspace *work, const std::string& fileName, int numThreads) {
    Import_bin<short> importer(&(work->matrix),fileName,numThreads);
    return importer.import();
}

bool puma::import_bin(Matrix<double> *matrix, const std::string& fileName, int numThreads) {
    Import_bin<double> importer(matrix,fileName,numThreads);
    return importer.import();
}
bool puma::import_bin(Matrix<float> *matrix, const std::string& fileName, int numThreads) {
    Import_bin<float> importer(matrix,fileName,numThreads);
    return importer.import();
}
bool puma::import_bin(Matrix<short> *matrix, const std::string& fileName, int numThreads) {
    Import_bin<short> importer(matrix,fileName,numThreads);
    return importer.import();
}
bool puma::import_bin(Matrix<int> *matrix, const std::string& fileName, int numThreads) {
    Import_bin<int> importer(matrix,fileName,numThreads);
    return importer.import();
}

bool puma::import_bin(puma::MatVec3<double> *matrix, std::string fileName, int numThreads) {
    Import_bin_MatrixVec3 importer(matrix,std::move(fileName),numThreads);
    return importer.import();
}



// The dimensions stored after the values: positive whole numbers whose product is the number of values
static bool binaryDimensions(double x, double y, double z, unsigned long values, long *X, long *Y, long *Z) {
    double d[3] = {x, y, z};
    long n[3];
    for (int i = 0; i < 3; i++) {
        if (!(d[i] >= 1 && d[i] <= (double)values && d[i] == std::floor(d[i]))) {
            return false;
        }
        n[i] = (long)d[i];
    }
    if (values % n[0] != 0 || (values / n[0]) % n[1] != 0 || values / n[0] / n[1] != (unsigned long)n[2]) {
        return false;
    }
    *X = n[0];
    *Y = n[1];
    *Z = n[2];
    return true;
}


template<class T> Import_bin<T>::Import_bin(puma::Matrix<T> *matrix, const std::string& fileName, int numThreads) {
    this->matrix = matrix;
    this->fileName = fileName;
    this->numThreads = numThreads;
}


template<class T> bool Import_bin<T>::import() {

    if( !logInput() ) {
        std::cout << "Failed to log Inputs" << std::endl;
        return false;
    }

    std::string errorMessage;
    if( !errorCheck(&errorMessage) ) { //Error Check Failed

        std::cout << "Error in importbin: " << errorMessage << std::endl;
        return false;
    }

    std::cout << "Reading bin file: " << fileName << " ... " << std::flush;
    bool success = importHelper();

    if(!success) {
        return false;
    }

    if( !logOutput() ) {
        std::cout << "Failed to log Outputs" << std::endl;
        return false;
    }

    std::cout << "Done" << std::endl;

    return true;
}

template<class T> bool Import_bin<T>::importHelper() {

    FILE *pfile = fopen(fileName.c_str(),"rb");
    if (pfile == nullptr) {
        std::cerr << "Could not open file" << std::endl;
        return false;
    }

    // obtain number of elements: the file must hold whole elements
    long lSize = fseek (pfile , 0 , SEEK_END) == 0 ? ftell (pfile) : -1;
    rewind (pfile);
    unsigned long count = lSize > 0 && lSize % sizeof(T) == 0 ? (unsigned long)lSize / sizeof(T) : 0;

    // copy the file into the temporary vector:
    std::vector<T> tempVec(count);
    bool read = fread (tempVec.data(), sizeof(T), count, pfile) == count;
    fclose (pfile);

    long X, Y, Z;
    if (!read || count < 3 || !binaryDimensions((double)tempVec[count-3], (double)tempVec[count-2], (double)tempVec[count-1], count-3, &X, &Y, &Z)) {
        std::cerr << "Invalid binary file (byte count or dimensions): " << fileName << std::endl;
        return false;
    }
    matrix->resize(X,Y,Z);

    omp_set_num_threads(numThreads);
#pragma omp parallel for
    for(long k=0;k<Z;k++) {
        for(long j=0;j<Y;j++) {
            for(long i=0;i<X;i++) {
                matrix->at(i,j,k) = tempVec[X*Y*k+X*j+i];
            }
        }
    }

    return true;
}


template<class T> bool Import_bin<T>::errorCheck(std::string *errorMessage) {

    if(fileName.empty()) {
        *errorMessage = "Blank File Name";
        return false;
    }

    if(numThreads<=0 || numThreads>1000) {
        numThreads = omp_get_num_procs();
    }
    return true;
}

template<class T> bool Import_bin<T>::logInput() {

    return true;
}

template<class T> bool Import_bin<T>::logOutput() {

    return true;
}








Import_bin_MatrixVec3::Import_bin_MatrixVec3(puma::MatVec3<double> *matrix, std::string fileName, int numThreads) {
    this->matrix = matrix;
    this->fileName = std::move(fileName);
    this->numThreads = numThreads;
}


bool Import_bin_MatrixVec3::import() {

    if( !logInput() ) {
        std::cout << "Failed to log Inputs" << std::endl;
        return false;
    }

    std::string errorMessage;
    if( !errorCheck(&errorMessage) ) { //Error Check Failed

        std::cout << "Error in Exportbin: " << errorMessage << std::endl;
        return false;
    }

    std::cout << "Reading bin file: " << fileName << " ... " << std::flush;
    bool success = importHelper();

    if(!success) {
        return false;
    }

    if( !logOutput() ) {
        std::cout << "Failed to log Outputs" << std::endl;
        return false;
    }

    std::cout << "Done" << std::endl;

    return true;
}

bool Import_bin_MatrixVec3::importHelper() {

    FILE *pfile = fopen(fileName.c_str(),"rb");
    if (pfile == nullptr) {
        std::cerr << "Could not open file" << std::endl;
        return false;
    }

    // obtain number of elements: the file must hold whole elements
    long lSize = fseek (pfile , 0 , SEEK_END) == 0 ? ftell (pfile) : -1;
    rewind (pfile);
    unsigned long count = lSize > 0 && lSize % sizeof(double) == 0 ? (unsigned long)lSize / sizeof(double) : 0;

    // copy the file into the temporary vector:
    std::vector<double> tempVec(count);
    bool read = fread (tempVec.data(), sizeof(double), count, pfile) == count;
    fclose (pfile);

    long X, Y, Z;
    if (!read || count < 3 || (count-3) % 3 != 0 || !binaryDimensions(tempVec[count-3], tempVec[count-2], tempVec[count-1], (count-3)/3, &X, &Y, &Z)) {
        std::cerr << "Invalid binary file (byte count or dimensions): " << fileName << std::endl;
        return false;
    }
    long startIndex = X*Y*Z;
    matrix->resize(X,Y,Z);

    omp_set_num_threads(numThreads);
#pragma omp parallel for
    for(long k=0;k<Z;k++) {
        for(long j=0;j<Y;j++) {
            for(long i=0;i<X;i++) {
                matrix->at(i,j,k).x = tempVec[X*Y*k+X*j+i];
                matrix->at(i,j,k).y = tempVec[startIndex + X*Y*k+X*j+i];
                matrix->at(i,j,k).z = tempVec[2*startIndex + X*Y*k+X*j+i];
            }
        }
    }

    return true;
}


bool Import_bin_MatrixVec3::errorCheck(std::string *errorMessage) {

    if(fileName.empty()) {
        *errorMessage = "Blank File Name";
        return false;
    }
    if(numThreads<=0 || numThreads>1000) {
        numThreads = omp_get_num_procs();
    }
    return true;
}

bool Import_bin_MatrixVec3::logInput() {

    return true;
}

bool Import_bin_MatrixVec3::logOutput() {

    return true;
}

