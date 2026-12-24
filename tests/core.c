#include "ptt.h"
#include "audio.h"
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <stdio.h>
#include <limits.h>
#include <math.h>

static Keys k;
static uint32_t t;
static int start[3],stop[3],sends,toggles,cancel;
static void reset_at(uint32_t now) {
    k=(Keys){0};t=now;
    memset(start,0,sizeof start);memset(stop,0,sizeof stop);
    sends=toggles=cancel=0;
}
static void step(unsigned mask,int ms) {
    for(int i=0;i<ms;i++,t++) {
        Change c=keys_tick(&k,mask&1,mask&2,t);
        if(c.start)start[c.start]++;
        if(c.stop)stop[c.stop]++;
        if(c.action==A_TAP)sends++;
        if(c.action==B_TRIPLE)toggles++;
        cancel+=c.discard;
        if(mask&2)assert(k.active!=KEY_A && c.action!=A_TAP);
    }
}
static void taps(unsigned key,int n,int span,int gap) {
    for(int j=0;j<n;j++){step(key,span);step(0,j==n-1?1:gap);}
}
int main(void) {
    reset_at(0);k.interlock=true;step(1,400);assert(!k.active);
    step(0,20);step(1,350);assert(k.active==KEY_A);
    step(0,1);assert(!k.active && stop[1]==1 && !sends);
    step(0,400);assert(!sends);
    for(unsigned key=1;key<=2;key++)for(int duration=35;duration<=195;duration+=10)
    for(int gap=24;gap<=295;gap+=15){
        reset_at(UINT32_MAX-110);taps(key,1,duration,gap);
        step(0,CLICK_MS-1);assert(!sends && !k.active && !toggles);
        step(0,10);assert(sends==(key==KEY_A) && !k.active && !toggles);
        reset_at(0);taps(key,2,duration,gap);step(0,CLICK_MS+10);
        assert(k.active==key && k.latched && !sends && !toggles);
        t+=720000;step(0,100);
        assert(k.active==key && k.latched && start[key]==1);
        taps(key,2,duration,gap);assert(!k.active && stop[key]==1);
        step(0,CLICK_MS+10);assert(!sends && !toggles && !k.active);
        if(key==2){
            reset_at(0);taps(2,3,duration,gap);step(0,400);
            assert(!start[2] && !k.active && toggles==1 && !sends);
            taps(2,3,duration,gap);assert(toggles==2);
            reset_at(0);taps(2,2,duration,gap);step(0,310);
            taps(2,3,duration,gap);step(0,310);
            assert(start[2]==1 && stop[2]==1 && !k.active && toggles==1);
        }
    }
    reset_at(0);step(1,400);step(3,1);assert(!k.active && cancel==1);
    step(3,1600);assert(k.active==KEY_B && !toggles);
    step(1,600);assert(!k.active && !sends);
    step(0,50);step(1,400);assert(k.active==KEY_A);
    reset_at(0);taps(1,2,55,90);assert(k.latched && k.active==1);
    taps(2,3,55,90);assert(!k.active && cancel==1 && toggles==1);
    reset_at(0);taps(1,1,45,0);taps(2,1,45,0);step(0,400);assert(!sends);
    reset_at(0);taps(2,2,65,55);step(0,310);
    step(1,550);step(0,330);assert(k.active==KEY_B && !sends);
    reset_at(0);step(1,500);t+=LIMIT_MS;step(1,100);
    assert(cancel==1 && k.interlock && !k.active);
    reset_at(0);taps(1,1,14,100);step(0,350);assert(!sends);
    for(unsigned bits=0;bits<4;bits++) {
        assert(pick_route(KEY_A,bits&1,bits&2)==((bits&1)?CHAT:DICTATE));
        assert(pick_route(KEY_B,bits&1,bits&2)==((bits&2)?SKY:SKY_WAIT));
    }
    Session s={0};
    Frame a={.tag=PTT_TAG,.kind=START,.id=42,.route=KEY_A};
    assert(valid_wire(&a,HEADER)); assert(!valid_wire(&a,HEADER-1));
    assert(may_start(&s,&a));session_open(&s,&a,100,false,true);
    assert(!may_start(&s,&a) && s.route==DICTATE);
    Frame tap=a;tap.kind=A_TAP;assert(valid_wire(&tap,HEADER));
    tap.route=KEY_B;assert(!valid_wire(&tap,HEADER));
    tap.kind=B_TRIPLE;assert(valid_wire(&tap,HEADER));
    Frame pcm=a;pcm.kind=PCM;pcm.seq=1;assert(valid_wire(&pcm,sizeof pcm));
    assert(!valid_wire(&pcm,HEADER));assert(match_frame(&s,&pcm));
    s.last_seq=1;assert(!match_frame(&s,&pcm));
    s.last_seq=65535;pcm.seq=0;assert(match_frame(&s,&pcm) && valid_wire(&pcm,sizeof pcm));
    s.last_seq=0;pcm.seq=65535;assert(!match_frame(&s,&pcm));
    Frame b=a;b.route=KEY_B;b.id=99;
    assert(may_start(&s,&b));session_open(&s,&b,120,true,true);
    assert(s.route==SKY && !may_start(&s,&a) && !match_frame(&s,&pcm));
    Frame fresh=a;fresh.id=111;assert(!may_start(&s,&fresh));
    assert(timed_out(&s,120+GAP_MS));assert(!timed_out(&s,119+GAP_MS));
    close_session(&s);
    assert(!may_start(&s,&b) && !may_start(&s,&a) && may_start(&s,&fresh));
    session_open(&s,&fresh,UINT32_MAX-20,true,true);assert(timed_out(&s,180));
    Frame bad=a;bad.kind=0;assert(!valid_wire(&bad,HEADER));
    bad=a;bad.tag=0;assert(!valid_wire(&bad,HEADER));
    bad=a;bad.seq=1;assert(!valid_wire(&bad,HEADER));
    bad=a;bad.route=CHAT;assert(!valid_wire(&bad,HEADER));
    int32_t raw[SAMPLES*6]={0};int16_t out[SAMPLES];Dsp d={0};
    for(unsigned i=0;i<SAMPLES*3;i++)raw[2*i+1]=INT32_MAX;
    convert_audio(&d,raw,out);
    for(unsigned i=0;i<SAMPLES;i++)assert(out[i]==0);
    for(unsigned i=0;i<SAMPLES*3;i++)raw[2*i]=(i&16)?INT32_MAX:INT32_MIN;
    convert_audio(&d,raw,out);
    bool lo=false,hi=false;
    for(unsigned i=0;i<SAMPLES;i++){lo|=out[i]==INT16_MIN; hi|=out[i]==INT16_MAX;}
    assert(lo && hi);
    /* Exhaust all 4^9 possible raw switch histories including contact bounce and long stable levels. */
    for(uint32_t code=0;code<(1u<<18);code++) {
        Keys state={0};
        for(unsigned j=0;j<9;j++) {
            bool pa=(code>>(2*j))&1,pb=(code>>(2*j+1))&1;
            uint8_t prev=state.active;
            Change c=keys_tick(&state,pa,pb,(j/3)*320+6*j);
            if(pb) assert(state.active!=KEY_A);
            if(!pa&&!pb && !state.latched) assert(!state.active);
            if(state.active==KEY_A) assert((pa||state.latched)&&!pb);
            if(state.active==KEY_B) assert(pb||state.latched);
            if(prev==KEY_B&&!pb && !state.latched) assert(!state.active);
            if(prev==KEY_A&&pb) assert(c.discard && c.stop==KEY_A);
        }
    }
    puts("PASS: 262144 key histories, tap/double/triple/hold, takeover, cancel, 12 min latch, timeout, sequence wrap, routing, stale frames, DSP");
    return 0;
}
