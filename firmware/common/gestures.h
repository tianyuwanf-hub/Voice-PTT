#pragma once
#include "events.h"
/* Internal to ptt.h. Millisecond timestamps deliberately use modulo arithmetic.
   A pending single click cannot commit while a second press is being classified.
   A B double click cannot start recording until the third-click window closes. */
enum { HOLD_MS=200, CLICK_MS=300, MIN_TAP_MS=25, ACK_LIMIT_MS=1800 };
typedef struct {
    uint32_t since,down,up;
    uint8_t raw,pressed,active,tap_key,count;
    bool held,latched,interlock,block_a,stopped_pair;
} Keys;
typedef struct {
    uint8_t touch,start,stop,action;
    bool discard;
} Change;
static inline void clear_taps(Keys *k) {
    k->tap_key=0;k->count=0;k->stopped_pair=false;
}
static inline void stop_key(Keys *k,Change *c,bool discard) {
    c->stop=k->active;c->discard=discard;
    k->active=0;k->latched=false;
}
static inline void latch_key(Keys *k,Change *c,uint8_t key) {
    k->active=c->start=key;k->latched=true;
}
static inline void finish_taps(Keys *k,Change *c) {
    if(!k->active && !k->stopped_pair) {
        if(k->tap_key==KEY_A && k->count==1) c->action=A_TAP;
        if(k->tap_key==KEY_B && k->count==2) latch_key(k,c,KEY_B);
    }
    clear_taps(k);
}
static inline void click_release(Keys *k,Change *c,uint8_t key,uint32_t now) {
    if(k->tap_key!=key) clear_taps(k);
    k->tap_key=key;k->up=now;k->count++;
    if(k->count==2) {
        if(k->active==key && k->latched) {
            stop_key(k,c,false);
            k->stopped_pair=true;
        } else if(key==KEY_A && !k->active) {
            latch_key(k,c,KEY_A);
        }
        if(key==KEY_A)clear_taps(k);
    } else if(key==KEY_B && k->count==3) {
        c->action=B_TRIPLE;
        clear_taps(k);
    }
}
static inline Change keys_tick(Keys *k,bool a,bool b,uint32_t now) {
    Change c={0};
    if(!a && !b)k->block_a=false;
    if(b || (a && (k->active==KEY_B || k->tap_key==KEY_B)))k->block_a=true;
    uint8_t want=b?KEY_B:(a && !k->block_a?KEY_A:OFF);
    if(k->interlock) {
        if(a||b)k->since=now;
        else if((uint32_t)(now-k->since)>=ARM_MS){k->interlock=false;k->raw=OFF;}
        return c;
    }
    /* First observed B edge invalidates A, even while the new press debounces. */
    if(b) {
        if(k->active==KEY_A)stop_key(k,&c,true);
        if(k->pressed==KEY_A){k->pressed=0;k->held=false;}
        if(k->tap_key==KEY_A)clear_taps(k);
    }
    if(want!=k->raw) {
        if(want && k->count && (uint32_t)(now-k->up)>CLICK_MS) {
            /* A new press takes precedence over a stale send. */
            if(k->tap_key==KEY_A)clear_taps(k);
            else finish_taps(k,&c);
        }
        k->raw=want;k->since=now;
    }
    if(k->pressed && k->pressed!=want) {
        uint8_t key=k->pressed;
        uint32_t ms=now-k->down;
        if(k->active==key && !k->latched)stop_key(k,&c,false);
        else if(!k->held && ms>=MIN_TAP_MS && ms<HOLD_MS)
            click_release(k,&c,key,now);
        else if(ms>=HOLD_MS)clear_taps(k);
        k->pressed=0;k->held=false;
    }
    if(!want) {
        if(k->count && (uint32_t)(now-k->up)>=CLICK_MS)finish_taps(k,&c);
        return c;
    }
    if(!k->pressed && (uint32_t)(now-k->since)>=ARM_MS) {
        k->pressed=c.touch=want;k->down=k->since;k->held=false;
    }
    if(k->pressed && !k->held && (uint32_t)(now-k->down)>=HOLD_MS) {
        k->held=true;clear_taps(k);
        if(!k->active){k->active=c.start=k->pressed;k->latched=false;}
    }
    /* A physically stuck key has a timeout. A double-click recording is explicit,
       lasts through sequence wrap and ends by gesture, preemption or link loss. */
    if(k->active && !k->latched && (uint32_t)(now-k->down)>=LIMIT_MS) {
        stop_key(k,&c,true);
        *k=(Keys){.interlock=true,.since=now};
    }
    return c;
}
