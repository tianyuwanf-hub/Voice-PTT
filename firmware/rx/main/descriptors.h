#pragma once
/* Two separate USB Audio functions with their own clock, mono stream, iFunction
 * and iTerminal. No speaker or volume controls, no system keyboard interface.
 * Demo VID/PID for a local prototype only. */
#include "tusb.h"
enum { A_CTRL=0,A_STREAM=1,B_CTRL=2,B_STREAM=3,SERIAL_CTRL=4,NITF=6 };
static const tusb_desc_device_t device_descriptor = {
    .bLength=sizeof(tusb_desc_device_t), .bDescriptorType=TUSB_DESC_DEVICE,
    .bcdUSB=0x0200, .bDeviceClass=TUSB_CLASS_MISC,
    .bDeviceSubClass=MISC_SUBCLASS_COMMON,.bDeviceProtocol=MISC_PROTOCOL_IAD,
    .bMaxPacketSize0=64, .idVendor=0xCAFE,.idProduct=0x4063,.bcdDevice=0x0100,
    .iManufacturer=1,.iProduct=2,.iSerialNumber=3,.bNumConfigurations=1
};
#define PTT_AC_SIZE (TUD_AUDIO_DESC_CLK_SRC_LEN+TUD_AUDIO_DESC_INPUT_TERM_LEN+TUD_AUDIO_DESC_OUTPUT_TERM_LEN)
#define PTT_MIC(ac,str,ep) \
    TUD_AUDIO_DESC_IAD(ac,2,str), \
    TUD_AUDIO_DESC_STD_AC(ac,0,str), \
    TUD_AUDIO_DESC_CS_AC(0x0200,AUDIO_FUNC_MICROPHONE,PTT_AC_SIZE,0), \
    TUD_AUDIO_DESC_CLK_SRC(4,AUDIO_CLOCK_SOURCE_ATT_INT_FIX_CLK,AUDIO_CTRL_R<<AUDIO_CLOCK_SOURCE_CTRL_CLK_FRQ_POS,0,0), \
    TUD_AUDIO_DESC_INPUT_TERM(1,AUDIO_TERM_TYPE_IN_GENERIC_MIC,0,4,1,0,0,0,str), \
    TUD_AUDIO_DESC_OUTPUT_TERM(3,AUDIO_TERM_TYPE_USB_STREAMING,0,1,4,0,str), \
    TUD_AUDIO_DESC_STD_AS_INT((ac)+1,0,0,str), \
    TUD_AUDIO_DESC_STD_AS_INT((ac)+1,1,1,str), \
    TUD_AUDIO_DESC_CS_AS_INT(3,0,AUDIO_FORMAT_TYPE_I,AUDIO_DATA_FORMAT_TYPE_I_PCM,1,0,0), \
    TUD_AUDIO_DESC_TYPE_I_FORMAT(2,16), \
    TUD_AUDIO_DESC_STD_AS_ISO_EP(ep,TUSB_XFER_ISOCHRONOUS|TUSB_ISO_EP_ATT_ASYNCHRONOUS,34,1), \
    TUD_AUDIO_DESC_CS_AS_ISO_EP(0,0,0,0)
enum { CFG_LEN=TUD_CONFIG_DESC_LEN + 2*PTT_MIC_LEN + TUD_CDC_DESC_LEN };
static const uint8_t config_descriptor[]={
    TUD_CONFIG_DESCRIPTOR(1,NITF,0,CFG_LEN,0,500),
    PTT_MIC(A_CTRL,4,0x81),
    PTT_MIC(B_CTRL,5,0x82),
    TUD_CDC_DESCRIPTOR(SERIAL_CTRL,6,0x83,8,0x04,0x84,64)
};
_Static_assert(sizeof(config_descriptor)==CFG_LEN,"USB descriptor length");
