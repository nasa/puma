#include "viewer.h"
#include <QSignalBlocker>
#include <algorithm>
#include <cmath>
#include <limits>

Viewer::Viewer(){

    msgBox = new QMessageBox(QMessageBox::NoIcon,"Test","Test",QMessageBox::Ok);
    msgBox->setModal(false);

}

Viewer::~Viewer() {
    delete msgBox;
}

void Viewer::error(std::string m){
    msgBox->setWindowTitle("Error");
    msgBox->setText(QString::fromStdString(m));
    msgBox->exec();
}

void Viewer::warning(std::string m){
    msgBox->setWindowTitle("Warning");
    msgBox->setText(QString::fromStdString(m));
    msgBox->exec();
}

void Viewer::wait(std::string m){
    msgBox->setWindowTitle("Please Wait");
    msgBox->setText(QString::fromStdString(m));
    msgBox->exec();
}


void Viewer::setParameters(puma::Workspace *workspace,QLabel *label, QLabel *sliceLabel, QSlider *slider,QPixmap *pixmap,QLabel *x_label, QLabel *y_label, QLabel *z_label, QLabel *gray_min, QLabel *gray_max) {
    this->workspace = workspace;
    this->label = label;
    this->slider = slider;
    this->pixmap = pixmap;
    this->sliceLabel = sliceLabel;
    this->x_label = x_label;
    this->y_label = y_label;
    this->z_label = z_label;
    this->gray_min = gray_min;
    this->gray_max = gray_max;
    min = 0;
    max = 255;
    this->currentSlice = 0;
    const QSignalBlocker blocker(slider);
    slider->setRange(0, 0);
    slider->setEnabled(false);
}

void Viewer::updatePixmap() {
    if(pixmap->isNull()) {
        label->clear();
        return;
    }
    QPixmap scaled_pixmap = pixmap->scaledToHeight(label->height()*0.98);
    if(scaled_pixmap.width() > std::max((int)(label->width() * 0.9), 1920)) {
        scaled_pixmap = pixmap->scaledToWidth(std::max((int)(label->width() * 0.9), 1920));
    }
    label->setPixmap(scaled_pixmap);
}

void Viewer::setTomographySlice(int slice) {

    const QSignalBlocker blocker(slider);
    if(workspace->size() == 0) {
        currentSlice = 0;
        slider->setRange(0, 0);
        slider->setValue(0);
        slider->setEnabled(false);
        *pixmap = QPixmap();
        label->clear();
        updateSize();
        sliceLabel->setText("0");
        return;
    }

    const int lastSlice = static_cast<int>(std::min(workspace->Z()-1,
        static_cast<long>(std::numeric_limits<int>::max())));
    currentSlice = std::max(0, std::min(slice, lastSlice));
    slider->setRange(0, lastSlice);
    slider->setValue(currentSlice);
    slider->setEnabled(true);

    const double lower = min;
    const double upper = max;
    const double span = upper - lower;
    const bool validRange = std::isfinite(lower) && std::isfinite(upper) &&
                            std::isfinite(span) && span > 0;
    QImage image(workspace->X(),workspace->Y(), QImage::Format_RGB16);

#pragma omp parallel for
    for(int i=0;i<workspace->X();i++) {
        for(int j=0;j<workspace->Y();j++) {
            double gray = 0;
            if(validRange) {
                const double value = workspace->operator ()(i,j,currentSlice);
                const double clipped = std::max(lower, std::min(upper, value));
                gray = 255.0 * ((clipped-lower) / span);
            }
            const int val = static_cast<int>(std::max(0.0, std::min(255.0, gray)));
            image.setPixel(i,j, qRgb(val,val,val));
        }
    }

    pixmap->convertFromImage(image);

    updatePixmap();

    updateSize();

    sliceLabel->setText(QString::number(currentSlice));
}

void Viewer::updateSize() {
    x_label->setText(QString::number(workspace->X()));
    y_label->setText(QString::number(workspace->Y()));
    z_label->setText(QString::number(workspace->Z()));
}

void Viewer::refresh(){
    setTomographySlice(currentSlice);
}
