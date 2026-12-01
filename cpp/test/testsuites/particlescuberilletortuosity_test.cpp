#include "../testframework/subtest.h"
#include "puma.h"


class ParticlesCuberilleTortuosity_Test : public SubTest {
public:

    ParticlesCuberilleTortuosity_Test() {
        testSuiteName = "ParticlesCuberilleTortuosity_Test";

        tests.push_back(test_isosurfaceSlab);
        tests.push_back(test_noStartVoxel);
        tests.push_back(test_isosurfaceOpenDomain);
    }

    static TestResult test_isosurfaceSlab() {

        std::string suiteName = "ParticlesCuberilleTortuosity_Test";
        std::string testDescription = "isosurface mean intercept length of a 4-voxel slab is 8 voxels for 0/1 and 0/255 data";
        TestResult result(suiteName, __FUNCTION__, testDescription);

        for(short solid : {1, 255}) {
            puma::Workspace ws(24,24,10,solid,1e-6,false);
            ws.matrix.set(0,23,0,23,3,6,0);
            puma::Cutoff cutoff = solid == 1 ? puma::Cutoff(0,0) : puma::Cutoff(0,127);
            puma::TortuosityReturn r = puma::compute_particle_isosurface_Tortuosity(&ws,cutoff,1000,1.0,500.,1,100.,1);
            if(!assertEquals(1., r.meanInterceptLength / 8e-6, 1e-2, &result)) {
                return result;
            }
        }

        return result;
    }

    static TestResult test_noStartVoxel() {

        std::string suiteName = "ParticlesCuberilleTortuosity_Test";
        std::string testDescription = "a fully solid domain returns -1 instead of placing walkers forever";
        TestResult result(suiteName, __FUNCTION__, testDescription);

        puma::Workspace ws(8,8,8,1,1e-6,false);
        puma::TortuosityReturn r = puma::compute_particle_cuberille_Tortuosity(&ws,puma::Cutoff(0,0),100,1.0,500.,1,50.,1);
        if(!assertEquals(-1., r.meanInterceptLength, &result)) {
            return result;
        }
        r = puma::compute_particle_isosurface_Tortuosity(&ws,puma::Cutoff(0,0),100,1.0,500.,1,50.,1);
        if(!assertEquals(-1., r.meanInterceptLength, &result)) {
            return result;
        }

        return result;
    }

    static TestResult test_isosurfaceOpenDomain() {

        std::string suiteName = "ParticlesCuberilleTortuosity_Test";
        std::string testDescription = "an all-void domain has isosurface tortuosity 1 within 5% for a short walk";
        TestResult result(suiteName, __FUNCTION__, testDescription);

        puma::Workspace ws(16,16,16,0,1e-6,false);
        puma::TortuosityReturn r = puma::compute_particle_isosurface_Tortuosity(&ws,puma::Cutoff(0,0),2000,1.0,500.,1,100.,1);
        if(!assertEquals(1., (r.tortuosity.x + r.tortuosity.y + r.tortuosity.z) / 3, 5e-2, &result)) {
            return result;
        }

        return result;
    }

};
