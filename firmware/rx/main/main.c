#include "device.h"
#ifndef PTT_SIM
#include "link.h"
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>

typedef struct { uint32_t ms; Frame p; } Received;
static QueueHandle_t radio_q;

static void received(const esp_now_recv_info_t *info,const uint8_t *data,int len) {
    if(!info || !data || (len!=HEADER && len!=(int)sizeof(Frame)) ||
       memcmp(info->src_addr,pair_cfg.remote,6) || memcmp(info->des_addr,pair_cfg.local,6)) return;
    Received rx={.ms=now_ms()};
    memcpy(&rx.p,data,len);
    if(valid_wire(&rx.p,len)) xQueueSend(radio_q,&rx,0);
}
#endif
static Session s;
static uint32_t touch_a,touch_at;
/* AUTO accepts an already open B input. After a triple click the receiver
   owns the gate. A close silences B even if the PC cannot close the app. */
enum { GATE_AUTO=0,GATE_ON=1,GATE_OFF=2 };
static uint8_t sky_gate;
static struct {uint32_t id;uint8_t op;} seen[16];
static unsigned next_control;

static void stop(uint8_t reason,uint16_t seq) {
    if(reason==END && (s.route==CHAT || s.route==SKY))audio_finish();
    else audio_reset();
    if(s.id) emit(reason,s.route,s.id,seq,NULL);
    close_session(&s);
}
static void control_packet(const Frame *f,uint32_t now,unsigned bits) {
    for(unsigned i=0;i<16;i++)
        if(seen[i].id==f->id && seen[i].op==f->kind)return;
    unsigned i=next_control++ % 16;
    seen[i].id=f->id;seen[i].op=f->kind;
    if(f->route==KEY_B) {
        touch_a=0;
        if(s.id && (s.key==KEY_A || f->kind==B_TRIPLE))stop(ABORT,s.last_seq+1);
        if(!s.id)audio_reset();
        bool enabled=(bits&2)!=0;
        if(f->kind==B_TRIPLE) {
            bool was_on=sky_gate==GATE_ON || (sky_gate==GATE_AUTO && enabled);
            enabled=!was_on;
            sky_gate=enabled?GATE_ON:GATE_OFF;
        }
        /* Absolute requested state. Duplicate commands must never toggle twice. */
        emit(f->kind,enabled?SKY:SKY_WAIT,f->id,0,NULL);
        return;
    }
    if(s.id || (bits&1)) {touch_a=0;return;}
    if(f->kind==A_TOUCH) {
        touch_a=f->id;touch_at=now;
        if(!emit(A_TOUCH,DICTATE,f->id,0,NULL))touch_a=0;
    } else if(f->kind==A_TAP && f->id==touch_a && (now-touch_at)<900u) {
        touch_a=0;
        emit(A_TAP,DICTATE,f->id,0,NULL);
    }
}
static void accept_packet(const Frame *f,uint32_t now) {
    unsigned bits=mic_bits();
    if(button_cmd(f->kind)) {control_packet(f,now,bits);return;}
    if(sky_gate==GATE_OFF)bits&=~2u;
    if(f->kind==START) {
        if(!may_start(&s,f)) return;
        touch_a=0;
        if(s.id) stop(ABORT,s.last_seq+1);
        audio_reset();
        session_open(&s,f,now,bits&1,bits&2);
        emit(START,s.route,s.id,0,NULL);
        return;
    }
    if(!match_frame(&s,f)) return;
    if(f->kind==END || f->kind==ABORT){stop(f->kind,f->seq);return;}
    unsigned lost=(uint16_t)(f->seq-s.last_seq-1);
    s.last_seq=f->seq; s.last_ms=now;
    /* Lock the destination for this press. No cross-feed if a host changes input. */
    if((s.route==DICTATE && (bits&1)) || (s.route==CHAT && !(bits&1)) ||
       (s.route==SKY && !(bits&2))) {stop(ABORT,f->seq);return;}
    if(s.route==SKY_WAIT && (bits&2)) {
        s.route=SKY;
        emit(START,s.route,s.id,0,NULL);
    }
    if(s.route==DICTATE) {
        if(!emit(PCM,DICTATE,s.id,f->seq,f->data)) stop(ABORT,f->seq);
    } else if(s.route==SKY || s.route==CHAT) {
        if(lost>4) audio_reset();
        else for(unsigned n=0;n<lost;n++) audio_put(s.route,NULL);
        audio_put(s.route,f->data);
    }
}

#ifndef PTT_SIM
void app_main(void) {
    radio_q=xQueueCreate(12,sizeof(Received));
    configASSERT(radio_q);
    bool paired=link_init(2);
    device_init();
    if(paired) ESP_ERROR_CHECK(esp_now_register_recv_cb(received));
    uint32_t last=0,last_ack=0,ackid=0;
    for(;;){
        Received item;
        bool got=xQueueReceive(radio_q,&item,pdMS_TO_TICKS(5))==pdTRUE;
        uint32_t now=now_ms();
        if(timed_out(&s,now)) stop(ABORT,s.last_seq+1);
        if(got && (uint32_t)(now-item.ms)<45) accept_packet(&item.p,now);
        if(s.id && s.route!=SKY_WAIT && (s.id!=ackid || now-last_ack>=200)) {
            Frame ack={.tag=PTT_TAG,.id=s.id,.kind=LINK_OK,.route=s.key};
            if(esp_now_send(pair_cfg.remote,(uint8_t*)&ack,HEADER)==ESP_OK) {
                last_ack=now;ackid=s.id;
            }
        }
        if(now-last>=500) {
            emit(READY,(uint8_t)(mic_bits()|(paired?4u:0u)|(sky_gate<<3)),0,0,NULL);
            last=now;
        }
    }
}
#endif
