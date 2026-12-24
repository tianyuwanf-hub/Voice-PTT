#pragma once
#include "ptt.h"
#include <esp_now.h>
#include <esp_event.h>
#include <esp_wifi.h>
#include <esp_mac.h>
#include <esp_log.h>
#include <esp_partition.h>
#include <esp_crc.h>
#include <esp_timer.h>
#include <nvs_flash.h>
#include <stdlib.h>
typedef struct {
    uint8_t magic[4], version, role, channel, zero, local[6], remote[6], pmk[16], lmk[16];
    uint32_t crc;
} Pair;
_Static_assert(sizeof(Pair)==56,"pair size");
static Pair pair_cfg;
static inline uint32_t now_ms(void){return (uint32_t)(esp_timer_get_time()/1000);}
static void radio_start(void) {
    const Pair *c=&pair_cfg;
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    ESP_ERROR_CHECK(esp_wifi_set_channel(c->channel,WIFI_SECOND_CHAN_NONE));
    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(esp_now_set_pmk(c->pmk));
    esp_now_peer_info_t peer={.ifidx=WIFI_IF_STA,.channel=c->channel,.encrypt=true};
    memcpy(peer.peer_addr,c->remote,6); memcpy(peer.lmk,c->lmk,ESP_NOW_KEY_LEN);
    ESP_ERROR_CHECK(esp_now_add_peer(&peer));
    esp_now_rate_config_t rate={.phymode=WIFI_PHY_MODE_11G,.rate=WIFI_PHY_RATE_6M};
    ESP_ERROR_CHECK(esp_now_set_peer_rate_config(peer.peer_addr,&rate));
}
static bool link_init(uint8_t role) {
    const esp_partition_t *p=esp_partition_find_first(ESP_PARTITION_TYPE_DATA,0x40,"pair");
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_read_mac(mac,ESP_MAC_WIFI_STA));
    ESP_LOGI("PTT","Station " MACSTR,MAC2STR(mac));
    Pair *c=&pair_cfg;
    if(!p || esp_partition_read(p,0,c,sizeof *c)!=ESP_OK ||
       memcmp(c->magic,"PTK1",4) || c->version!=1 || c->role!=role ||
       c->channel<1 || c->channel>11 || memcmp(c->local,mac,6) ||
       (c->remote[0]&1) || !memcmp(c->remote,mac,6) ||
       c->crc!=esp_crc32_le(0,(const uint8_t*)c,offsetof(Pair,crc))) {
        ESP_LOGE("PTT","Missing or wrong pair partition. Radio disabled."); return false;
    }
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t cfg=WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    radio_start();
    return true;
}
