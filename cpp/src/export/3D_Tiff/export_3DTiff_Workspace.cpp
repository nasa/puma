#include "export_3DTiff_Workspace.h"
#include "export_3DTiff.h"


Export_3DTiff_Workspace::Export_3DTiff_Workspace(puma::Workspace *work, std::string fileName, bool normalized) {
    this->work = work;
    this->fileName = fileName;
    this->normalized = normalized;

    if(this->work->size()==0) {
        empty = true;
    }
    else {
        empty = false;
    }
}


bool Export_3DTiff_Workspace::execute() {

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
    if( !puma::write3DTiff(&work->matrix, fileName, normalized, &errorMessage) ) {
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

bool Export_3DTiff_Workspace::errorCheck(std::string *errorMessage) {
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

bool Export_3DTiff_Workspace::logInput() {

    work->log->appendLogSection("Export 3D Tiff");
    work->log->appendLogLine(" -- Inputs:");
    work->log->appendLogItem("File Name: ");
    work->log->appendLogItem(fileName);
    work->log->newLine();
    work->log->appendLogItem("Domain Size: ");
    work->log->appendLogItem(work->matrix.X());
    work->log->appendLogItem(", ");
    work->log->appendLogItem(work->matrix.Y());
    work->log->appendLogItem(", ");
    work->log->appendLogItem(work->matrix.Z());
    work->log->newLine();
    work->log->writeLog();

    return true;
}

bool Export_3DTiff_Workspace::logOutput() {

    work->log->appendLogItem("Successful Export");
    work->log->newLine();
    work->log->writeLog();

    return true;
}
