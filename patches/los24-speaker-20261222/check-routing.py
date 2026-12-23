"""Exercise the actual method body with a HAL model that latches output at capture time."""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1]).read_text()
fn=src[src.index("status_t AudioPolicyManager::setDevicesRoleForStrategy("):src.index("void AudioPolicyManager::updateCallAndOutputRouting(")]
code=r"""
#include <cassert>
#include <cstdint>
#include <algorithm>
#include <cstring>
#include <string>
#include <vector>
#define ALOGV(...)
#define ALOGW(...)
#define ALOGE(...)
#define PROPERTY_VALUE_MAX 92
using status_t=int; using product_strategy_t=int; using device_role_t=int;
struct Dev {int mType;};
using AudioDeviceTypeAddrVector=std::vector<Dev>;
constexpr int NO_ERROR=0,BAD_VALUE=-1,DEVICE_ROLE_PREFERRED=1,AUDIO_DEVICE_OUT_EARPIECE=1,
 AUDIO_DEVICE_OUT_SPEAKER=2,AUDIO_MODE_IN_COMMUNICATION=3,TOUCH_SOUND_FIXED_DELAY_MS=100;
const char* model="beyond2qlte";
int property_get(const char* key,char* val,const char*) {
    assert(!strcmp(key,"ro.product.system.device")); strcpy(val,model); return strlen(val);
}
bool audio_is_bluetooth_out_sco_device(int dev){return dev==16;}
bool audio_is_output_device(int dev){return dev>0;}
bool areAllDevicesSupported(const AudioDeviceTypeAddrVector& d,bool (*pred)(int),const char*,bool){
    return std::all_of(d.begin(),d.end(),[&](Dev x){return pred(x.mType);});
}
struct Engine {
    int state=3,err=0,target=1;
    int getPhoneState(){return state;}
    int setDevicesRoleForStrategy(int,int,const AudioDeviceTypeAddrVector& d){
        if(!d.empty())target=d.front().mType;
        return err;
    }
};
struct AudioPolicyManager {
    Engine e; Engine* mEngine=&e;
    int mCommunnicationStrategy=4, output=1, latched=1, delay=-1;
    bool force=false;
    std::string log;
    void checkForDeviceAndOutputChanges(){log+='C';}
    void updateCallAndOutputRouting(bool f,int d){log+='O';output=e.target;force=f;delay=d;}
    void updateInputRouting(){log+='I';latched=output;}
    int setDevicesRoleForStrategy(int,int,const AudioDeviceTypeAddrVector&);
};
""" + fn + r"""
int main(){
    AudioPolicyManager a;
    for(int d:{2,1,2,1,2}){
        a.log.clear();
        assert(a.setDevicesRoleForStrategy(4,1,{{d}})==0);
        if (ORIGINAL) { assert(a.log=="CIO" && a.latched!=d); }
        else { assert(a.log=="COI" && a.latched==d); }
        assert(a.delay==100 && a.force);
    }
    auto check=[&](int state,int strategy,int role,AudioDeviceTypeAddrVector devices,
                   const char* log,int delay,bool force,int status=0){
        a.e.state=state;a.log.clear();a.delay=-1;a.force=false;
        assert(a.setDevicesRoleForStrategy(strategy,role,devices)==status);
        assert(a.log==log && a.delay==delay && a.force==force);
    };
    for(int dev:{4,8,32,128})check(3,4,1,{{dev}},"CIO",100,true);
    check(3,4,1,{{16}},"COI",0,true);
    check(3,4,1,{{2},{1}},"CIO",100,true);
    check(3,4,1,{},"CIO",100,true);
    check(3,4,2,{{2}},"CIO",100,true);
    check(3,6,1,{{2}},"CO",0,false);
    check(2,4,1,{{2}},"CIO",100,true);
    check(0,4,1,{{1}},"CIO",100,true);
    model="other";check(3,4,1,{{2}},"CIO",100,true);
    model="";check(3,4,1,{{1}},"CIO",100,true);
    model="beyond2qlte";check(3,4,1,{{-1}},"",-1,false,-1);
    a.e.err=-22;check(3,4,1,{{2}},"",-1,false,-22);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp)/'routing'
    original=int('--original' in sys.argv)
    subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-DORIGINAL='+str(original),'-x','c++','-','-o',out],input=code,text=True,check=True)
    subprocess.run([out],check=True)
print(('Original lag reproduced' if original else 'Requested output latched'), 'for 5 alternating requests. 15 control cases passed.')
