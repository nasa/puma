#include "porespace.h"
#include <array>
#include <numeric>
#include <queue>


bool puma::identifyPoreSpace(Workspace *ws, puma::Matrix<long> *poreMatrix, puma::Cutoff voidRange, bool print, int numThreads){
    PoreSpace myPoreSpace(ws, poreMatrix, voidRange, print, numThreads);
    return myPoreSpace.identify();
}

bool puma::fillClosedPores(Workspace *ws, puma::Cutoff voidRange, short filledValue, bool print, int numThreads){

    if(filledValue < -0.5) {
        std::cout << "Invalid filledValue. Must be >= 0" << std::endl;
        return false;
    }
    if(filledValue > 32767.5) {
        std::cout << "Invalid filledValue. Must be <= 32767" << std::endl;
        return false;
    }

    puma::Matrix<long> poreMatrix;
    PoreSpace myPoreSpace(ws, &poreMatrix, voidRange, print, numThreads);

    if( ! myPoreSpace.identify() ) {
        return false;
    }

    long X = ws->X(), Y = ws->Y(), Z = ws->Z();
    std::vector<bool> open(poreMatrix.max() + 1, false);
    for(long i = 0; i < X; i++) {
        for(long j = 0; j < Y; j++) {
            for(long k = 0; k < Z; k++) {
                if((X > 1 && (i == 0 || i == X - 1)) || (Y > 1 && (j == 0 || j == Y - 1)) ||
                   (Z > 1 && (k == 0 || k == Z - 1))) {
                    open[poreMatrix(i,j,k)] = true;
                }
            }
        }
    }

    for(long i = 0; i < poreMatrix.size(); i++ ) {
        if(poreMatrix.at(i) > 0 && !open[poreMatrix.at(i)]) {
            ws->at(i) = filledValue;
        }
    }

    return true;
}


PoreSpace::PoreSpace(puma::Workspace *ws, puma::Matrix<long> *poreMatrix, puma::Cutoff voidRange, bool print, int numThreads) {
    this->poreMatrix = poreMatrix;
    this->ws = ws;
    this->voidRange = voidRange;
    this->print = print;
    this->numThreads = numThreads;
}


bool PoreSpace::identify() {

    if( !logInput() ) {
        std::cout << "Failed to log Inputs" << std::endl;
        return false;
    }

    std::string errorMessage;
    if( !errorCheck(&errorMessage) ) { //Error Check Failed
        std::cout << "Error in Pore Identification: " << errorMessage << std::endl;
        return false;
    }

    bool success = PoreSpaceHelper();
    if(!success){
        return false;
    }

    if( !logOutput() ) {
        std::cout << "Failed to log Outputs" << std::endl;
        return false;
    }

    return true;
}

bool PoreSpace::PoreSpaceHelper() {

    // Giving each 6-connected region of void voxels its own identifier
    long X = ws->X(), Y = ws->Y(), Z = ws->Z();
    auto isVoid = [&](long i, long j, long k) {
        return (float)ws->matrix(i,j,k) > voidRange.first && (float)ws->matrix(i,j,k) < voidRange.second;
    };
    poreMatrix->resize(X, Y, Z, 0);
    long label = 0;
    std::queue<std::array<long, 3>> frontier;
    for(long i = 0; i < X; i++) {
        for(long j = 0; j < Y; j++) {
            for(long k = 0; k < Z; k++) {
                if(poreMatrix->at(i,j,k) != 0 || !isVoid(i,j,k)) { continue; }
                poreMatrix->at(i,j,k) = ++label;
                frontier.push({i, j, k});
                while(!frontier.empty()) {
                    std::array<long, 3> p = frontier.front();
                    frontier.pop();
                    for(int n = 0; n < 6; n++) {
                        std::array<long, 3> q = p;
                        q[n / 2] += n % 2 ? 1 : -1;
                        if(q[0] < 0 || q[1] < 0 || q[2] < 0 || q[0] >= X || q[1] >= Y || q[2] >= Z) { continue; }
                        if(poreMatrix->at(q[0],q[1],q[2]) == 0 && isVoid(q[0],q[1],q[2])) {
                            poreMatrix->at(q[0],q[1],q[2]) = label;
                            frontier.push(q);
                        }
                    }
                }
            }
        }
    }

    if(print) { std::cout << "Pore Space Identified, setting the pore IDs" << std::endl; }

    std::vector<long> uniqueValues;
    std::vector<long> uniqueCounter;
    for(long i=0;i<poreMatrix->size(); i++) {
        if(poreMatrix->at(i) == 0) {
            continue;
        }

        bool found = false;
        for(int j = 0; j < uniqueValues.size(); j++) {
            if(uniqueValues[j] == poreMatrix->at(i)) {
                found = true;
                uniqueCounter[j] ++;
                break;
            }
        }

        if(!found) {
            uniqueValues.push_back(poreMatrix->at(i));
            uniqueCounter.push_back(1);
        }
    }

    std::vector<int> indices(uniqueCounter.size());
    std::iota(indices.begin(), indices.end(), 0);
    std::sort(indices.begin(), indices.end(), [&](int A, int B)->bool{return uniqueCounter[A]>uniqueCounter[B];});

    std::map<long, long> values_counter;
    for(int j = 0; j < uniqueValues.size(); j++) {
        values_counter[uniqueValues[indices[j]]] = j + 1;
    }

    omp_set_num_threads(numThreads);
#pragma omp parallel for
    for(long i=0;i<poreMatrix->size(); i++) {
        if(poreMatrix->at(i) != 0) {
            poreMatrix->at(i) = values_counter.at(poreMatrix->at(i));
        }
    }

    if(print) {
        std::cout << "Number of pores: " << uniqueValues.size() << std::endl;
        double maxValue = MP_VolumeFractionHelper::volumeFraction(poreMatrix,puma::Cutoff((float)1,(float)1), numThreads);
        std::cout << "Maximum void volume fraction: " << maxValue << std::endl;
    }

    return true;
}


bool PoreSpace::errorCheck(std::string *errorMessage) {

    if(voidRange.first < -0.5) {
        (*errorMessage) = "Invalid cutoff range";
        return false;
    }
    if(voidRange.first > voidRange.second) {
        (*errorMessage) = "Invalid cutoff range";
        return false;
    }
    if( ws->size() == 0) {
        (*errorMessage) = "empty workspace";
        return false;
    }

    if(numThreads<=0 || numThreads>1000) {
        numThreads = omp_get_num_procs();
    }

    return true;
}


bool PoreSpace::logInput() {
    puma::Logger *log;
    log = ws->log;

    (*log).appendLogSection("Identify Pore Space:");
    (*log).appendLogItem("Time: ");
    (*log).appendLogItem(puma::Logger::getTime());
    (*log).newLine();
    (*log).appendLogLine(" -- Inputs:");
    (*log).appendLogItem("Workspace size: ");
    (*log).appendLogItem(ws->X());
    (*log).appendLogItem(", ");
    (*log).appendLogItem(ws->Y());
    (*log).appendLogItem(", ");
    (*log).appendLogItem(ws->Z());
    (*log).newLine();

    (*log).writeLog();

    return true;

}


bool PoreSpace::logOutput() {
    puma::Logger *log;
    log = ws->log;

    (*log).appendLogItem("Successful Identify Pore Space");
    (*log).newLine();
    (*log).appendLogItem("Time: ");
    (*log).appendLogItem(puma::Logger::getTime());
    (*log).newLine();

    (*log).writeLog();

    return true;
}
