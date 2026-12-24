#pragma once
#include <stdint.h>
#include "ptt.h"
/* 48 kHz stereo, 32-bit slots. Left I2S MEMS mic. Low-pass before 3:1
 * decimation, then a gentle DC/high-pass filter. No hard speech gate.
 * FIR: firwin(63,6900,fs=48000,window=('kaiser',6)), Q15, unity DC gain.
 */
typedef struct { int16_t history[64]; unsigned head; int32_t x,y; } Dsp;
#ifndef MIC_GAIN
#define MIC_GAIN 4
#endif
static inline void convert_audio(Dsp *d,const int32_t *in,int16_t *out) {
    static const int16_t taps[63]={
        1,8,12,3,-18,-36,-26,19,73,83,14,-103,-175,-111,87,284,293,33,-357,-561,-325,
        298,881,876,51,-1192,-1904,-1131,1418,5013,8166,9420,8166,5013,1418,-1131,
        -1904,-1192,51,876,881,298,-325,-561,-357,33,293,284,87,-111,-175,-103,14,
        83,73,19,-26,-36,-18,3,12,8,1
    };
    for(int i=0;i<SAMPLES;i++){
        for(int k=0;k<3;k++) {
            d->history[d->head++ & 63u]=(int16_t)(*in>>16); in+=2;
        }
        int64_t sum=0;
        for(unsigned k=0;k<63;k++) sum+=(int32_t)taps[k]*d->history[(d->head-1-k)&63u];
        int32_t x=(int32_t)(sum/32768);
        /* Pole near 75 Hz at 16 kHz. Rounded towards zero to avoid bias. */
        d->y=x-d->x+(int32_t)(((int64_t)31817*d->y)/32768);
        d->x=x;
        int32_t y=d->y*MIC_GAIN;
        out[i]=(int16_t)(y>32767 ? 32767 : (y<-32768 ? -32768 : y));
    }
}
