#include <string.h>
#include <stdio.h>
#include "device.h"
#include "descriptors.h"
#ifdef PTT_SIM
#define portMUX_TYPE int
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(x) ((void)(x))
#define portEXIT_CRITICAL(x) ((void)(x))
static uint32_t esp_crc32_le(uint32_t crc,const uint8_t *p,size_t n){
    crc=~crc;
    for(size_t i=0;i<n;i++){
        crc^=p[i];
        for(unsigned b=0;b<8;b++) crc=(crc>>1)^((crc&1u)?0xedb88320u:0);
    }
    return ~crc;
}
#else
#include "esp_private/usb_phy.h"
#include "esp_crc.h"
#include "esp_mac.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
static usb_phy_handle_t phy;
#endif

static char serial_no[22];
static const char *const names[]={NULL,"PTT60 DIY","PTT60 Receiver",serial_no,
                                  "PTT60 A Voice","PTT60 B Skydive","PTT60 Dictation"};
static portMUX_TYPE guard=portMUX_INITIALIZER_UNLOCKED;
static unsigned open_streams;
enum { CAP=SAMPLES*36 };
static int16_t buf[CAP];
static unsigned head,used;
static uint8_t live;
static bool primed;

const uint8_t *tud_descriptor_device_cb(void) {return (const uint8_t*)&device_descriptor;}
const uint8_t *tud_descriptor_configuration_cb(uint8_t i) {return i?NULL:config_descriptor;}
const uint16_t *tud_descriptor_string_cb(uint8_t i,uint16_t lang) {
    (void)lang;
    static uint16_t s[40];
    if(i>=sizeof(names)/sizeof(*names)) return NULL;
    size_t n=i?strlen(names[i]):1;
    if(n>39) n=39;
    s[0]=(TUSB_DESC_STRING<<8)|(2*n+2);
    if(!i) s[1]=0x0409;
    else for(size_t j=0;j<n;j++) s[j+1]=(uint8_t)names[i][j];
    return s;
}

bool tud_audio_get_req_entity_cb(uint8_t port,const tusb_control_request_t *r) {
    unsigned itf=(r->wIndex&255),entity=(r->wIndex>>8),ctrl=r->wValue>>8;
    if((itf!=A_CTRL && itf!=B_CTRL) || entity!=4 || (r->wValue&255)) return false;
    if(ctrl==AUDIO_CS_CTRL_SAM_FREQ) {
        if(r->bRequest==AUDIO_CS_REQ_CUR) {
            uint32_t hz=16000;
            return tud_audio_buffer_and_schedule_control_xfer(port,r,&hz,sizeof hz);
        }
        if(r->bRequest==AUDIO_CS_REQ_RANGE) {
            audio_control_range_4_n_t(1) range={.wNumSubRanges=1,
                .subrange={{.bMin=16000,.bMax=16000,.bRes=0}}};
            return tud_audio_buffer_and_schedule_control_xfer(port,r,&range,sizeof range);
        }
    }
    if(ctrl==AUDIO_CS_CTRL_CLK_VALID && r->bRequest==AUDIO_CS_REQ_CUR) {
        uint8_t yes=1;
        return tud_audio_buffer_and_schedule_control_xfer(port,r,&yes,1);
    }
    return false;
}

static void clear_locked(void) {
    head=used=0; live=OFF; primed=false;
}
static void streams_reset(void) {
    portENTER_CRITICAL(&guard); open_streams=0; clear_locked(); portEXIT_CRITICAL(&guard);
}
void tud_mount_cb(void){ streams_reset(); }
void tud_umount_cb(void){ streams_reset(); }
void tud_suspend_cb(bool remote){(void)remote;streams_reset();}
static void set_stream(uint8_t itf,bool on) {
    if(itf!=A_STREAM && itf!=B_STREAM) return;
    unsigned bit=itf==A_STREAM?1:2;
    portENTER_CRITICAL(&guard);
    if(on) open_streams|=bit;
    else {
        open_streams&=~bit;
        if(live==(bit==1?CHAT:SKY)) clear_locked();
    }
    portEXIT_CRITICAL(&guard);
}
bool tud_audio_set_itf_cb(uint8_t port,const tusb_control_request_t *r) {
    (void)port; set_stream((uint8_t)r->wIndex,r->wValue==1); return true;
}
bool tud_audio_set_itf_close_EP_cb(uint8_t port,const tusb_control_request_t *r){
    (void)port;set_stream((uint8_t)r->wIndex,false);return true;
}
unsigned mic_bits(void){
    portENTER_CRITICAL(&guard); unsigned v=open_streams; portEXIT_CRITICAL(&guard); return v;
}
void audio_reset(void) {
    portENTER_CRITICAL(&guard); clear_locked(); portEXIT_CRITICAL(&guard);
}
void audio_finish(void) {
    /* On a normal release play the already captured tail, never sample more.
       An abort, device change or preemption clears it immediately instead. */
    portENTER_CRITICAL(&guard);
    if(used>=16)primed=true;
    portEXIT_CRITICAL(&guard);
}
void audio_put(uint8_t which,const int16_t *data){
    if(which!=CHAT && which!=SKY) return;
    portENTER_CRITICAL(&guard);
    if(live!=which){ clear_locked(); live=which; }
    if(used+SAMPLES>CAP){ head=(head+SAMPLES)%CAP; used-=SAMPLES; }
    for(unsigned i=0;i<SAMPLES;i++) buf[(head+used+i)%CAP]=data?data[i]:0;
    used+=SAMPLES;
    if(used>=2*SAMPLES) primed=true;
    portEXIT_CRITICAL(&guard);
}

bool tud_audio_tx_done_pre_load_cb(uint8_t port,uint8_t fn,uint8_t ep,uint8_t alt){
    (void)port;(void)ep;(void)alt;
    if(fn>1) return false;
    int16_t packet[16]={0};
    portENTER_CRITICAL(&guard);
    /* An active ISO IN transaction is also valid after a resume without SET_INTERFACE. */
    open_streams|=1u<<fn;
    if(live==(fn?SKY:CHAT) && primed) {
        if(used>=16) {
            for(unsigned i=0;i<16;i++) packet[i]=buf[(head+i)%CAP];
            head=(head+16)%CAP; used-=16;
        } else primed=false;
    }
    portEXIT_CRITICAL(&guard);
    return tud_audio_n_write(fn,packet,sizeof packet)==sizeof packet;
}

/* Only dictation data is sent over CDC. Other modes send status, never samples. */
bool emit(uint8_t kind,uint8_t route,uint32_t id,uint16_t seq,const int16_t *data) {
    if(!tud_cdc_connected() || (kind==PCM && (route!=DICTATE || !data))) return false;
    Frame f={.tag=PTT_TAG,.id=id,.seq=seq,.kind=kind,.route=route};
    if(kind==PCM) memcpy(f.data,data,sizeof f.data);
    uint8_t packet[sizeof(Frame)+4];
    size_t n=wire_len(&f);
    memcpy(packet,&f,n);
    uint32_t crc=esp_crc32_le(0,packet,n);
    memcpy(packet+n,&crc,4);n+=4;
    if(tud_cdc_write_available()<n) return false;
    size_t done=tud_cdc_write(packet,n);
    tud_cdc_write_flush();
    return done==n;
}
void tud_cdc_rx_cb(uint8_t itf) {
    /* No commands or flash operations over the dictation port. */
    tud_cdc_n_read_flush(itf);
}
#ifndef PTT_SIM
static void pump(void *arg){
    (void)arg;
    while(true) tud_task();
}
void device_init(void) {
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_read_mac(mac,ESP_MAC_WIFI_STA));
    snprintf(serial_no,sizeof serial_no,"PT60%02X%02X%02X%02X%02X%02X",
             mac[0],mac[1],mac[2],mac[3],mac[4],mac[5]);
    usb_phy_config_t spec={.controller=USB_PHY_CTRL_OTG,.target=USB_PHY_TARGET_INT,
                           .otg_mode=USB_OTG_MODE_DEVICE,.otg_speed=USB_PHY_SPEED_FULL};
    ESP_ERROR_CHECK(usb_new_phy(&spec,&phy));
    if(!tud_init(0) || xTaskCreate(pump,"usb",6144,NULL,12,NULL)!=pdPASS) abort();
}
#endif
