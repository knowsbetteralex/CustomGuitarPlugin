#include "engine.h"
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <vector>
void check(bool x, const char* message) {
    if(!x) { std::cerr << message << '\n'; std::exit(1); }
}
int main() {
    check(cg_abi_version()==1,"ABI");
    check(cg_create(0,1)==nullptr,"bad rate");
    check(cg_create(48000,3)==nullptr,"bad channels");
    auto* a=cg_create(48000,2);
    auto* b=cg_create(48000,2);
    check(a&&b,"create");
    const double hp[]={100,0.707}, d[]={20,0.1,1,-6}, f[]={0.5,0.25,-0.1};
    for(auto* e:{a,b}) {
        check(cg_add_node(e,CG_HIGHPASS,hp,2)==0,"HP");
        check(cg_add_node(e,CG_DRIVE,d,4)==0,"drive");
        check(cg_add_node(e,CG_FIR,f,3)==0,"FIR");
        check(cg_add_node(e,CG_GAIN,d,4)!=0,"bad params");
        check(cg_add_node(e,99,d,4)!=0,"unknown");
    }
    std::vector<float> x(1024);
    for(size_t i=0;i<x.size()/2;++i)x[2*i]=0.1f*std::sin(0.1*i);
    auto y=x, z=x;
    check(cg_process(a,y.data(),512)==0,"process");
    check(cg_process(b,z.data(),131)==0,"block 1");
    check(cg_process(b,z.data()+262,381)==0,"block 2");
    for(size_t i=0;i<y.size();++i) {
        check(std::isfinite(y[i]),"finite");
        check(y[i]==z[i],"block invariance");
        if(i%2)check(y[i]==0,"stereo isolation");
    }
    cg_reset(b); z=x; cg_process(b,z.data(),512); check(y==z,"reset");
    check(y!=x,"non-pass-through");
    cg_destroy(a); cg_destroy(b);
    auto* e=cg_create(48000,1);
    check(e!=nullptr,"mono create");
    const double g[]={6.020599913279624};
    check(cg_add_node(e,CG_GAIN,g,1)==0,"gain");
    float s=0.25f; cg_process(e,&s,1); check(std::abs(s-0.5f)<1e-6,"gain response");
    cg_destroy(e);
    std::cout<<"Core tests passed\n";
}
