#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

/* Wire format is little endian. USB-CDC uses the same packet plus a trailing CRC32. */
#include "events.h"
static inline bool button_cmd(uint8_t k) {return k>=A_TAP && k<=B_TOUCH;}
#define PTT_TAG 0x30365450u  /* PT60 */
typedef struct {
    uint32_t tag, id;
    uint16_t seq;
    uint8_t kind, route;
    int16_t data[SAMPLES];
} Frame;
enum { HEADER=offsetof(Frame,data) };
_Static_assert(HEADER==12 && sizeof(Frame)==172, "Unexpected ABI");
static inline int wire_len(const Frame *p){return p->kind==PCM ? sizeof(Frame) : HEADER;}
static inline bool valid_wire(const Frame *p,int n) {
    if(n<HEADER || p->tag!=PTT_TAG || !p->id ||
       (p->route!=KEY_A && p->route!=KEY_B) || wire_len(p)!=n) return false;
    if(button_cmd(p->kind)){
        bool a=p->kind==A_TAP || p->kind==A_TOUCH;
        return p->seq==0 && p->route==(a?KEY_A:KEY_B);
    }
    return p->kind>=START && p->kind<=ABORT && (p->kind!=START || p->seq==0);
}

#include "gestures.h"

static inline uint8_t pick_route(uint8_t key,bool chat_on,bool sky_on) {
    if(key==KEY_B) return sky_on ? SKY : SKY_WAIT;
    return key==KEY_A ? (chat_on?CHAT:DICTATE) : OFF;
}
typedef struct {
    uint32_t id,last_ms,start_ms,closed[8];
    uint16_t last_seq;
    uint8_t key,route,closed_pos;
} Session;
static inline void close_session(Session *s) {
    if(s->id) s->closed[(s->closed_pos++)%8]=s->id;
    s->key=0; s->route=0; s->id=0; s->last_seq=0;
}
static inline bool may_start(const Session *s, const Frame *f) {
    if(f->kind!=START || f->id==s->id || (s->key==KEY_B && f->route!=KEY_B)) return false;
    for(int i=0;i<8;i++) if(f->id==s->closed[i]) return false;
    return true;
}
static inline void session_open(Session *s,const Frame *p,uint32_t now,bool chat_on,bool sky_on){
    close_session(s);
    s->id=p->id; s->last_ms=s->start_ms=now; s->key=p->route;
    s->route=pick_route(p->route,chat_on,sky_on);
}
static inline bool match_frame(const Session *s,const Frame *p) {
    uint16_t distance=(uint16_t)(p->seq-s->last_seq);
    return s->id && p->id==s->id && p->route==s->key && distance && distance<=32767;
}
static inline bool timed_out(const Session *s,uint32_t now){
    return s->id && (uint32_t)(now-s->last_ms)>=GAP_MS;
}
