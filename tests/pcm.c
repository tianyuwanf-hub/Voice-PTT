/* Test bridge for the exact firmware sample converter, stdin: L,R signed
   32-bit sample pairs at 48 kHz. stdout: mono S16_LE at 16 kHz. */
#include <stdio.h>
#include "audio.h"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
int main(void) {
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    Dsp d={0};
    int32_t in[SAMPLES*6];
    int16_t out[SAMPLES];
    while(fread(in,sizeof in,1,stdin)==1){
        convert_audio(&d,in,out);
        if(fwrite(out,sizeof out,1,stdout)!=1)return 1;
    }
    return 0;
}
