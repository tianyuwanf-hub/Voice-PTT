#pragma once
#include "ptt.h"
void device_init(void);
unsigned mic_bits(void);
void audio_reset(void);
void audio_finish(void);
void audio_put(uint8_t which,const int16_t *data);
bool emit(uint8_t kind,uint8_t route,uint32_t id,uint16_t seq,const int16_t *data);
