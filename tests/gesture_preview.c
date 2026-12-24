/* The offline preview compiles the physical device's event recognizer.
   No microphone, USB, desktop application or network access. */
#include "gestures.h"
static Keys state;
void reset(void) {state=(Keys){0};}
unsigned tick(unsigned a,unsigned b,uint32_t now) {
    Change c=keys_tick(&state,a!=0,b!=0,now);
    return state.active | (state.latched<<2) | (c.start<<3) | (c.stop<<5) |
        (c.discard<<7) | (c.action<<8) | (c.touch<<12) | (state.count<<14);
}
