// Replay a single D4-A material plane and polar node on both orientations of each SAL track.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>

namespace {
constexpr int nr = 132, nf = 12, n = nr + nf;
using Row = std::array<double, n>;
struct Scores {
    std::array<Row,n> response{};
    std::array<Row,nr> inner_in{}, inner_out{}, wall_in{}, wall_out{};
    std::array<double,nr> area{}, native_own_balance{};
    std::array<double,nf> surface{};
};
int i32(const char *p) { int32_t x; std::memcpy(&x,p,4); return x; }
double f64(const char *p) { double x; std::memcpy(&x,p,8); return x; }
std::vector<char> record(FILE *f) {
    int32_t m,t;
    if(std::fread(&m,4,1,f)!=1 || m<0 || m>10000000) throw std::runtime_error("bad SAL record");
    std::vector<char> r(m);
    if(std::fread(r.data(),1,m,f)!=static_cast<size_t>(m) || std::fread(&t,4,1,f)!=1 || t!=m)
        throw std::runtime_error("short SAL record");
    return r;
}
// Float32 nodes of the original XDREXP/MCGSCA step-characteristic table.
struct Table {
    std::array<float,7936> a{},b{};
    Table() {
        double previous=1.0;
        for (size_t i=0;i<a.size();++i) {
            double x0=static_cast<double>(i)/512, x1=x0+1.0/512;
            double next=x1<=0.02 ? 1-.5*x1*(1-x1/3*(1-.25*x1)) : (1-std::exp(-x1))/x1;
            double slope=(next-previous)*512;
            a[i]=static_cast<float>(previous-x0*slope);
            b[i]=static_cast<float>(slope);
            previous=next;
        }
    }
    double B(double h, double xs) const {
        double tau=h*xs;
        if(static_cast<float>(tau)>=15.5f) return 1.0/xs;
        int k=static_cast<int>(tau*512);
        return h*(a[k]+b[k]*tau);
    }
};
void add_scaled(Row& row, const Row& state, double factor) {
    for(int c=0;c<n;++c) row[c]+=factor*state[c];
}
}

int main(int argc,char**argv) {
    if(argc!=6) return 1;
    FILE *ray=std::fopen(argv[1],"rb"), *par=std::fopen(argv[2],"rb");
    if(!ray || !par) return 2;
    const int skip=std::stoi(argv[4]), count=std::stoi(argv[5]);
    std::array<double,nr> xs{};
    double secant;
    if(std::fread(&secant,8,1,par)!=1 ||std::fread(xs.data(),8,nr,par)!=nr) return 3;
    std::fclose(par);
    Scores result;
    Table table;
    for(int i=0;i<skip;++i) record(ray);
    for(int t=0;t<count;++t) {
        auto line=record(ray);
        int ns=i32(line.data()+4);
        if(i32(line.data())!=1 || ns<3 || ns>144 || line.size()!=52+12U*ns) return 4;
        const double w=f64(line.data()+8);
        const char *reg=line.data()+20, *length=reg+4*ns;
        int face[2]={-1-i32(reg),-1-i32(reg+4*(ns-1))};
        if(face[0]<0||face[1]<0||face[0]>=nf||face[1]>=nf|| !(w>0)) return 5;
        result.surface[face[0]]+=w;
        result.surface[face[1]]+=w;
        std::array<double,144> b{}, attenuation{}, own{};
        std::array<int,144> region{};
        for(int j=1;j<ns-1;++j) {
            int r=i32(reg+4*j)-1;
            if(r<0||r>=nr) return 6;
            region[j]=r;
            const double projected=f64(length+8*j), h=secant*projected;
            if(!(h>0)) return 7;
            b[j]=table.B(h,xs[r]);
            attenuation[j]=1-xs[r]*b[j];
            // MCGDSCA uses a thin-segment Taylor integral in the source-isolation Pjj.
            const double tau=h*xs[r], tau32=static_cast<float>(tau);
            if(tau<=0.02) {
                own[j]=h*h*(0.5-tau/3*(0.5-0.125*tau*(1-0.2*tau)));
            } else if(tau32>=15.5) {
                own[j]=h*(1-1/tau)/xs[r];
            } else {
                int k=static_cast<int>(tau32*512);
                own[j]=h*(1-(table.a[k]+table.b[k]*tau32))/xs[r];
            }
            result.native_own_balance[r]+=2*w*(xs[r]*own[j]+b[j]-h);
            result.area[r]+=2*w*projected;
        }
        for(int side=0;side<2;++side) {
            int step=side ? -1 : 1, first=side ? ns-2 : 1, last=side ? 1 : ns-2;
            Row state{};
            state[nr+face[side]]=1;
            result.wall_in[region[first]][nr+face[side]]+=w;
            for(int j=first;;j+=step) {
                int r=region[j];
                // Length integral includes the local source contribution excluded from the native isolated sweep.
                add_scaled(result.response[r],state,w*b[j]);
                result.response[r][r]+=w*own[j];
                for(int c=0;c<n;++c) state[c]*=attenuation[j];
                state[r]+=b[j];
                if(j==last) {
                    add_scaled(result.wall_out[r],state,w);
                    add_scaled(result.response[nr+face[1-side]],state,w);
                    break;
                }
                int next=region[j+step];
                if(next!=r) {
                    add_scaled(result.inner_out[r],state,w);
                    add_scaled(result.inner_in[next],state,w);
                }
            }
        }
    }
    if(std::fgetc(ray)!=EOF) return 8;
    std::fclose(ray);
    FILE *out=std::fopen(argv[3],"wb");
    if(!out) return 9;
    if(std::fwrite(&result,sizeof(result),1,out)!=1) return 10;
    return std::fclose(out)!=0;
}
