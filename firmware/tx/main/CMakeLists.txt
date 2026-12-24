idf_component_register(SRCS "main.c" INCLUDE_DIRS "." "../../common"
 REQUIRES esp_wifi esp_netif esp_event nvs_flash esp_timer esp_driver_gpio esp_driver_i2s esp_partition)
