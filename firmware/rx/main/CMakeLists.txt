set(usb "tinyusb")
idf_component_register(
  SRCS "main.c" "device.c" "${usb}/tusb.c" "${usb}/common/tusb_fifo.c"
       "${usb}/device/usbd.c" "${usb}/device/usbd_control.c"
       "${usb}/class/audio/audio_device.c" "${usb}/class/cdc/cdc_device.c"
       "${usb}/portable/synopsys/dwc2/dcd_dwc2.c" "${usb}/portable/synopsys/dwc2/dwc2_common.c"
  INCLUDE_DIRS "." "../../common" "${usb}"
  REQUIRES esp_wifi esp_netif esp_event nvs_flash esp_timer esp_partition usb)
