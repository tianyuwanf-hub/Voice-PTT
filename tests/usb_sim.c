/* Exercise the SAME descriptors, TinyUSB class drivers and receiver as the firmware.
   Only the USB peripheral and ESP transport are replaced. Run with -DPTT_SIM. */
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#include "tusb.h"
#include "device/dcd.h"
#include "main.c"
typedef struct {unsigned len, calls; uint8_t bytes[128]; bool pending;} Transfer;
static Transfer ep[256];
static uint8_t control[1024], cdc[4096];
static size_t got, serial_len;
static unsigned stalls;
static bool idle_ctl;
static FILE *capture;
uint32_t tusb_time_millis_api(void) {static unsigned t;return t++;}
bool dcd_init(uint8_t p,const tusb_rhport_init_t *i){return p==0 && i->role==TUSB_ROLE_DEVICE;}
void dcd_int_enable(uint8_t p){(void)p;}
void dcd_int_handler(uint8_t p){(void)p;}
void dcd_int_disable(uint8_t p){(void)p;}
void dcd_set_address(uint8_t p,uint8_t a){(void)p;(void)a;}
void dcd_remote_wakeup(uint8_t p){(void)p;}
void dcd_sof_enable(uint8_t p,bool en){(void)p;(void)en;}
bool dcd_edpt_open(uint8_t p,tusb_desc_endpoint_t const *d){(void)d;return p==0;}
void dcd_edpt_close_all(uint8_t p){(void)p;memset(ep,0,sizeof ep);}
void dcd_edpt_stall(uint8_t p,uint8_t e){(void)p;stalls++;fprintf(stderr,"stall %02x\n",e);}
void dcd_edpt_clear_stall(uint8_t p,uint8_t e){(void)p;(void)e;}
bool dcd_edpt_iso_alloc(uint8_t p,uint8_t e,uint16_t sz){(void)e;return p==0 && sz==34;}
bool dcd_edpt_iso_activate(uint8_t p,tusb_desc_endpoint_t const*d){
    ep[d->bEndpointAddress].pending=false;
    return p==0;
}
void dcd_edpt_close(uint8_t p,uint8_t e){(void)p;ep[e].pending=false;}
bool dcd_edpt_xfer(uint8_t p,uint8_t e,uint8_t *b,uint16_t n){
    assert(!p && n<=sizeof ep[e].bytes);
    ep[e].len=n;ep[e].pending=true;ep[e].calls++;
    if(n && e&128){assert(b);memcpy(ep[e].bytes,b,n);}
    return true;
}
bool dcd_edpt_xfer_fifo(uint8_t p,uint8_t e,tu_fifo_t *f,uint16_t n){
    uint8_t b[128]={0}; assert(n<=sizeof b && (e&128));
    assert(tu_fifo_read_n(f,b,n)==n);
    return dcd_edpt_xfer(p,e,b,n);
}
static void done(unsigned addr) {
    Transfer *x=&ep[addr];
    assert(x->pending);
    x->pending=false;
    dcd_event_xfer_complete(0,addr,x->len,XFER_RESULT_SUCCESS,false);
    tud_task_ext(0,false);
}
static void request(uint8_t bm,uint8_t req,uint16_t val,uint16_t idx,uint16_t len){
    tusb_control_request_t r={.bmRequestType=bm,.bRequest=req,.wValue=val,.wIndex=idx,.wLength=len};
    got=0;idle_ctl=false;ep[0].pending=ep[128].pending=false;
    dcd_event_setup_received(0,(uint8_t const*)&r,false);
    tud_task_ext(0,false);
    for(unsigned k=0;k<36 && (ep[0].pending||ep[128].pending);k++){
        unsigned e=ep[128].pending?128:0;
        unsigned size=ep[e].len;
        if(e==128 && size) {
            assert(got+size<sizeof control);
            memcpy(control+got,ep[e].bytes,size);got+=size;
        }
        if(!size) idle_ctl=true;
        done(e);
    }
    if(stalls || !idle_ctl) fprintf(stderr,"Request failed bm=%02x req=%x val=%x idx=%x len=%u got=%zu\n",bm,req,val,idx,len,got);
    assert(!stalls && idle_ctl);
}
static void alt(uint8_t iface,int on){request(1,11,on,iface,0);}
static void read_cdc(void){
    while(ep[132].pending){
        if(capture){
            assert(fwrite(ep[132].bytes,1,ep[132].len,capture)==ep[132].len);
        } else {
            assert(serial_len+ep[132].len<=sizeof cdc);
            memcpy(cdc+serial_len,ep[132].bytes,ep[132].len);serial_len+=ep[132].len;
        }
        done(132);
    }
}
static void check_frame(unsigned e,int value) {
    assert(ep[e].pending && ep[e].len==32);
    for(unsigned i=0;i<32;i+=2){
        int16_t v=(int16_t)(ep[e].bytes[i]+(ep[e].bytes[i+1]<<8));
        if(v!=value) fprintf(stderr,"ep %x sample %u = %d expected %d\n",e,i/2,v,value);
        assert(v==value);
    }
}
static void feed(uint8_t key,uint32_t id,uint8_t op,unsigned seq,int16_t sample){
    Frame p={.tag=PTT_TAG,.id=id,.kind=op,.route=key,.seq=seq};
    for(unsigned i=0;i<SAMPLES;i++) p.data[i]=sample;
    assert(valid_wire(&p,wire_len(&p)));
    accept_packet(&p,1000+seq*5);
    read_cdc();
}
int main(int argc,char **argv) {
    assert(tud_init(0));
    dcd_event_bus_reset(0,TUSB_SPEED_FULL,false);tud_task_ext(0,false);
    request(0x80,6,0x100,0,18);assert(got==18 && control[8]==0xfe && control[9]==0xca);
    request(0x80,6,0x200,0,9);assert(got==9 && control[4]==6);
    unsigned len=control[2]|(control[3]<<8);
    request(0x80,6,0x200,0,len);assert(got==len);
    unsigned iads=0,eps=0;
    for(size_t i=0;i<len;i+=control[i]){
        assert(control[i]>=2 && i+control[i]<=len);
        if(control[i+1]==11) iads++;
        if(control[i+1]==5) eps++;
    }
    assert(iads==3 && eps==5);
    request(0,9,1,0,0);assert(tud_mounted() && !mic_bits());
    for(unsigned ctrl=0;ctrl<=2;ctrl+=2){
        request(0xa1,1,0x0100,0x0400|ctrl,4);
        assert(got==4 && !memcmp(control,"\x80\x3e\0\0",4));
        request(0xa1,2,0x0100,0x0400|ctrl,14);
        assert(got==14 && control[0]==1 && !memcmp(control+2,"\x80\x3e\0\0\x80\x3e\0\0",8));
    }
    request(0x21,0x22,3,4,0);
    assert(tud_cdc_connected());
    if(argc==4 && !strcmp(argv[1],"--stream")){
        FILE *in=fopen(argv[2],"rb");assert(in);
        capture=fopen(argv[3],"wb");assert(capture);
        assert(emit(READY,4,0,0,NULL));read_cdc();
        feed(KEY_A,100,START,0,0);
        Frame f={.tag=PTT_TAG,.id=100,.kind=PCM,.route=KEY_A};
        while(fread(f.data,sizeof f.data,1,in)==1){
            f.seq++;
            assert(f.seq<=24000 && valid_wire(&f,sizeof f));
            accept_packet(&f,1000+f.seq*5);read_cdc();
            if(f.seq%100==0){assert(emit(READY,4,0,0,NULL));read_cdc();}
        }
        feed(KEY_A,100,END,f.seq+1,0);
        assert(!ferror(in) && !ferror(capture));fclose(in);fclose(capture);
        printf("PASS: %d receiver frames over TinyUSB CDC\n",f.seq);
        return 0;
    }
    assert(emit(READY,4,0,0,NULL));read_cdc();
    feed(KEY_A,1,START,0,0);
    for(unsigned n=1;n<=4;n++) feed(KEY_A,1,PCM,n,77);
    feed(KEY_A,1,END,5,0);
    assert(serial_len==16+16+4*176+16);
    unsigned prefix=serial_len;
    alt(1,1);assert(mic_bits()==1);
    alt(3,1);assert(mic_bits()==3);
    check_frame(0x81,0);check_frame(0x82,0);
    feed(KEY_A,2,START,0,0);assert(s.route==CHAT);
    feed(KEY_A,2,PCM,1,1234);feed(KEY_A,2,PCM,2,1234);
    for(int n=0;n<5;n++) {
        done(0x81);done(0x82);
        check_frame(0x81,1234);check_frame(0x82,0);
    }
    /* B supersedes an active A even if A's abort never arrived. */
    feed(KEY_B,3,START,0,0);assert(s.route==SKY);
    feed(KEY_A,2,PCM,3,4444);
    feed(KEY_A,5,START,0,0);assert(s.route==SKY);
    feed(KEY_B,3,PCM,1,-2345);feed(KEY_B,3,PCM,2,-2345);
    for(int n=0;n<5;n++) {
        done(0x81);done(0x82);
        check_frame(0x81,0);check_frame(0x82,-2345);
    }
    feed(KEY_B,3,END,3,0);
    /* A normal release plays the remaining five milliseconds already captured. */
    for(int i=0;i<5;i++){
        done(0x81);done(0x82);check_frame(0x81,0);check_frame(0x82,-2345);
    }
    done(0x81);done(0x82);check_frame(0x81,0);check_frame(0x82,0);
    assert(serial_len==prefix+4*16);
    alt(3,0);assert(mic_bits()==1);
    feed(KEY_B,6,START,0,0);assert(s.route==SKY_WAIT);
    feed(KEY_B,6,PCM,1,88);done(0x81);check_frame(0x81,0);
    alt(3,1);feed(KEY_B,6,PCM,2,99);assert(s.route==SKY);
    feed(KEY_B,6,PCM,3,99);done(0x82);check_frame(0x82,99);
    alt(3,0);feed(KEY_B,6,PCM,4,33);assert(!s.id);
    alt(1,0);assert(!mic_bits());
    feed(KEY_A,7,START,0,0);assert(s.route==DICTATE);
    alt(1,1);feed(KEY_A,7,PCM,1,99);assert(!s.id);
    alt(1,0);
    assert(!emit(PCM,CHAT,55,1,(int16_t[SAMPLES]){0}));
    /* Radio control frames repeat three times. USB sees one edge and one commit. */
    size_t before=serial_len;
    feed(KEY_A,19,A_TAP,0,0);
    assert(serial_len==before);
    for(int i=0;i<3;i++)feed(KEY_A,20,A_TOUCH,0,0);
    for(int i=0;i<3;i++)feed(KEY_A,20,A_TAP,0,0);
    assert(serial_len==before+32);
    alt(1,1);feed(KEY_A,21,A_TOUCH,0,0);feed(KEY_A,21,A_TAP,0,0);
    assert(serial_len==before+32);
    alt(1,0);
    for(int i=0;i<3;i++)feed(KEY_B,22,B_TOUCH,0,0);
    for(int i=0;i<3;i++)feed(KEY_B,22,B_TRIPLE,0,0);
    assert(sky_gate==GATE_ON && serial_len==before+64);
    alt(3,1);feed(KEY_B,23,START,0,0);assert(s.route==SKY);
    s.last_seq=65534;
    feed(KEY_B,23,PCM,65535,1300);
    feed(KEY_B,23,PCM,0,1300);
    done(0x82);check_frame(0x82,1300);
    for(int i=0;i<3;i++)feed(KEY_B,24,B_TRIPLE,0,0);
    assert(!s.id && sky_gate==GATE_OFF);
    done(0x82);check_frame(0x82,0);
    /* The OS may still be listening. Closing in hardware must independently mute B. */
    feed(KEY_B,25,START,0,0);assert(s.route==SKY_WAIT);
    feed(KEY_B,25,PCM,1,901);feed(KEY_B,25,PCM,2,901);
    done(0x82);check_frame(0x82,0);
    feed(KEY_B,25,END,3,0);alt(3,0);
    assert(emit(READY,20,0,0,NULL));read_cdc();
    for(int i=0;i<100;i++){alt(3,1);alt(1,1);assert(mic_bits()==3);alt(1,0);alt(3,0);assert(!mic_bits());}
    if(argc>1){
        FILE *f=fopen(argv[1],"wb");assert(f);assert(fwrite(cdc,1,serial_len,f)==serial_len);fclose(f);
    }
    printf("PASS USB simulation: %u bytes config, 3 IAD, 2x16k mono, %zu CDC bytes, triple-click gating, duplicates, B priority, wrap, tail & 100 reopen cycles\n",len,serial_len);
    return 0;
}
