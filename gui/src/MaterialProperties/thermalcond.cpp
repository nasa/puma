#include "thermalcond.h"
#include "ui_thermalcond.h"


#include "../Utilities/guiprinter.h"

#include <QObject>
#include <QTimer>
#include <QFileDialog>
#include <cmath>


ThermalCond::ThermalCond(QWidget *parent) :
    QDialog(parent),
    ui(new Ui::ThermalCond){
    ui->setupUi(this);

    //Explicit Jump is the default. These options are hidden in the beginning.
    ui->comboBox_2->setVisible(false);
    ui->bcSideDirectLabel->setVisible(false);
    ui->comboBox_3->setVisible(false);
    ui->solverTypeLabel->setVisible(false);

}

ThermalCond::~ThermalCond(){
    delete ui;
}

void ThermalCond::setViewer(Viewer *view) {
    this->view = view;
    this->workspace = view->workspace;

}


//Checks which solver method the user has chosen
void ThermalCond::on_comboBox_currentIndexChanged(int index)
{
    if(index == 0){
        ui->comboBox_2->setVisible(false);
        ui->bcSideDirectLabel->setVisible(false);
        ui->comboBox_3->setVisible(false);
        ui->solverTypeLabel->setVisible(false);

    }
    else if (index == 1){
        ui->comboBox_2->setVisible(true);
        ui->bcSideDirectLabel->setVisible(true);
        ui->comboBox_3->setVisible(true);
        ui->solverTypeLabel->setVisible(true);
    }
}

void ThermalCond::Calculate() {

    //Defining variables
    std::string solverType;
    std::string bcSideDirection;
    puma::Vec3<double> kx;
    puma::Vec3<double> ky;
    puma::Vec3<double> kz;

    std::map<int, double> matCond;
    QCheckBox *included[] = {ui->includeCheckBox1, ui->includeCheckBox2,
                            ui->includeCheckBox3, ui->includeCheckBox4,
                            ui->includeCheckBox5, ui->includeCheckBox6};
    QLineEdit *cutoffs[] = {ui->highCutoffEdit1, ui->highCutEdit2,
                           ui->highCutOffEdit3, ui->highCutOffEdit4,
                           ui->highCutOffEdit5, ui->highCutOffEdit6};
    QLineEdit *coefficients[] = {ui->sigmaEdit1, ui->sigmaEdit2, ui->sigmaEdit3,
                                ui->sigmaEdit4, ui->sigmaEdit5, ui->sigmaEdit6};
    for(int i=0; i<6; i++) {
        if(!included[i]->isChecked()) {
            continue;
        }
        bool cutoffValid, coefficientValid;
        int cutoff = cutoffs[i]->text().toInt(&cutoffValid);
        double coefficient = coefficients[i]->text().toDouble(&coefficientValid);
        if(!cutoffValid || cutoff < 0 || cutoff > 32767 || !coefficientValid ||
           !std::isfinite(coefficient) || coefficient < 0) {
            view->error("Included materials require integer cutoffs between 0 and 32767 and finite, nonnegative conductivities.");
            return;
        }
        matCond[cutoff] = coefficient;
    }
    bool accuracyValid, threadsValid, iterationsValid;
    double accuracy = ui->solverToleranceEdit->text().toDouble(&accuracyValid);
    int numThreads = ui->numThreadsEdit->text().toInt(&threadsValid);
    int iterations = ui->iterationsEdit->text().toInt(&iterationsValid);
    if(matCond.empty() || !accuracyValid || !std::isfinite(accuracy) || accuracy <= 0 ||
       !threadsValid || !iterationsValid || iterations <= 0) {
        view->error("Select a material, a finite positive tolerance, an integer thread count and a positive integer iteration limit.");
        return;
    }

    Tx.resize(0,0,0);
    Ty.resize(0,0,0);
    Tz.resize(0,0,0);

    //Explicit Jump calculation
    if (ui->comboBox->currentIndex() == 0){

        if(ui->xDirCheckBox->isChecked() == true){
            std::cout << "X-Direction:" <<  std::endl;
            kx = puma::compute_EJThermalConductivity(workspace, &Tx,matCond,'x',accuracy,iterations,true,numThreads);
        }

        this->repaint();

        if (ui->yDirCheckBox->isChecked() == true){
            std::cout << "\nY-Direction:" <<  std::endl;
            ky = puma::compute_EJThermalConductivity(workspace, &Ty,matCond,'y',accuracy,iterations,true,numThreads);
        }

        this->repaint();


        if (ui->zDirCheckBox->isChecked() == true){
            std::cout << "\nZ-Direction:" <<  std::endl;
            kz = puma::compute_EJThermalConductivity(workspace, &Tz,matCond,'z',accuracy,iterations,true,numThreads);
        }

        this->repaint();

    }
    //Finite Volume calculation
    if (ui->comboBox->currentIndex() == 1){
        //Determine solver Type
        if(ui->comboBox_2->currentIndex() == 0) {
            solverType = "Conjugate Gradient";
        }
        else if (ui->comboBox_2->currentIndex() == 1){
            solverType = "BiCGSTAB";
        }
        //Determine bc side directions
        if(ui->comboBox_3->currentIndex() == 0) {
            bcSideDirection = "Periodic";
        }
        else if (ui->comboBox_3->currentIndex() == 1){
            bcSideDirection = "Symmetric";
        }
        //calculate Electrical Conductivity for the directions that are selected
        if(ui->xDirCheckBox->isChecked() == true){
            std::cout << "X-Direction:" <<  std::endl;
            kx = puma::compute_FVThermalConductivity(workspace, &Tx,matCond,bcSideDirection,solverType,'x',accuracy,iterations,true, numThreads);
        }

        std::cout << solverType << " " << bcSideDirection << std::endl;
        
        this->repaint();


        if (ui->yDirCheckBox->isChecked() == true){
            std::cout << "\nY-Direction:" <<  std::endl;
            ky = puma::compute_FVThermalConductivity(workspace, &Ty,matCond,bcSideDirection,solverType,'y',accuracy,iterations,true,numThreads);
        }

        this->repaint();

        if (ui->zDirCheckBox->isChecked() == true){
            std::cout << "\nZ-Direction:" <<  std::endl;
            kz = puma::compute_FVThermalConductivity(workspace, &Tz,matCond,bcSideDirection,solverType,'z',accuracy,iterations,true,numThreads);
        }

        this->repaint();

    }

    std::cout << kx.x << " " << kx.y << " " << kx.z << std::endl;
    std::cout << ky.x << " " << ky.y << " " << ky.z << std::endl;
    std::cout << kz.x << " " << kz.y << " " << kz.z << std::endl;

//    //Print to tensor matrix
    QTableWidgetItem *item_kxx = new QTableWidgetItem();
    item_kxx->setData(Qt::EditRole, kx.x);
    ui->cond_table->setItem(0, 0, item_kxx);

    QTableWidgetItem *item_kxy = new QTableWidgetItem();
    item_kxy->setData(Qt::EditRole, kx.y);
    ui->cond_table->setItem(0, 1, item_kxy);

    QTableWidgetItem *item_kxz = new QTableWidgetItem();
    item_kxz->setData(Qt::EditRole, kx.z);
    ui->cond_table->setItem(0, 2, item_kxz);

    QTableWidgetItem *item_kyx = new QTableWidgetItem();
    item_kyx->setData(Qt::EditRole, ky.x);
    ui->cond_table->setItem(1, 0, item_kyx);

    QTableWidgetItem *item_kyy = new QTableWidgetItem();
    item_kyy->setData(Qt::EditRole, ky.y);
    ui->cond_table->setItem(1, 1, item_kyy);

    QTableWidgetItem *item_kyz = new QTableWidgetItem();
    item_kyz->setData(Qt::EditRole, ky.z);
    ui->cond_table->setItem(1, 2, item_kyz);

    QTableWidgetItem *item_kzx = new QTableWidgetItem();
    item_kzx->setData(Qt::EditRole, kz.x);
    ui->cond_table->setItem(2, 0, item_kzx);

    QTableWidgetItem *item_kzy = new QTableWidgetItem();
    item_kzy->setData(Qt::EditRole, kz.y);
    ui->cond_table->setItem(2, 1, item_kzy);

    QTableWidgetItem *item_kzz = new QTableWidgetItem();
    item_kzz->setData(Qt::EditRole, kz.z);
    ui->cond_table->setItem(2, 2, item_kzz);

    this->repaint();

}


//Actions that occur after calculate button is clicked
void ThermalCond::on_CalculateButton_clicked()
{
    ui->textBrowser_2->clear();
    GUIPrinter printer(ui->textBrowser_2, qApp);
    workspace->setPrinter(&printer);
    Calculate();
    workspace->newPrinter();
}


void ThermalCond::on_vtkButton_clicked()
{
    if(Tx.size() == 0 && Ty.size() == 0 && Tz.size() == 0) {
        return;
    }

    QString baseName = QFileDialog::getSaveFileName(this,"Export File Name", ".");

    if(baseName == "") {
        return;
    }

    if(baseName.endsWith(".vtk")) {
        baseName.replace(".vtk","");
    }

    if(Tx.size() !=0 ) {
        QString fileName = baseName + "_Tx.vtk";
        puma::export_vtk(&Tx, fileName.toStdString());
    }
    if(Ty.size() !=0 ) {
        QString fileName = baseName + "_Ty.vtk";
        puma::export_vtk(&Ty, fileName.toStdString());
    }
    if(Tz.size() !=0 ) {
        QString fileName = baseName + "_Tz.vtk";
        puma::export_vtk(&Tz, fileName.toStdString());
    }

}

void ThermalCond::on_binaryButton_clicked()
{
    if(Tx.size() == 0 && Ty.size() == 0 && Tz.size() == 0) {
        return;
    }

    QString baseName = QFileDialog::getSaveFileName(this,"Export File Name", ".");

    if(baseName == "") {
        return;
    }

    QString suffix = ".puma";
    if(baseName.endsWith(".bin")) {
        baseName.replace(".bin","");
        suffix = ".bin";
    }
    if(baseName.endsWith(".puma")) {
        baseName.replace(".puma","");
    }
    if(baseName.endsWith(".raw")) {
        baseName.replace(".raw","");
        suffix = ".raw";
    }

    if(Tx.size() !=0 ) {
        QString fileName = baseName + "_Tx" + suffix;
        puma::export_bin(&Tx, fileName.toStdString());
    }
    if(Ty.size() !=0 ) {
        QString fileName = baseName + "_Ty" + suffix;
        puma::export_bin(&Ty, fileName.toStdString());
    }
    if(Tz.size() !=0 ) {
        QString fileName = baseName + "_Tz" + suffix;
        puma::export_bin(&Tz, fileName.toStdString());
    }
}
