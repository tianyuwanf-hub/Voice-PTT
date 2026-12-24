#pragma once
#include <stdint.h>
#include <stdbool.h>
enum { OFF=0, KEY_A=1, KEY_B=2, DICTATE=3, CHAT=4, SKY=5, SKY_WAIT=6 };
enum { START=1, PCM=2, END=3, ABORT=4, READY=5,
       A_TAP=6, B_TRIPLE=7, A_TOUCH=8, B_TOUCH=9, LINK_OK=10 };
enum { SAMPLES=80, TICK_MS=5, GAP_MS=160, LIMIT_MS=120000, ARM_MS=10 };
