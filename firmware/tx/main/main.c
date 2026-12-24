#include "audio.h"
#ifndef PTT_TX_SIM
#include "link.h"
#include <esp_random.h>
#include <stdatomic.h>
#include <esp_sleep.h>
#include <driver/gpio.h>
#include <driver/i2s_std.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/semphr.h>
#endif

#define A_PIN GPIO_NUM_1
#define B_PIN GPIO_NUM_2
#define SCK_PIN GPIO_NUM_4
#define WS_PIN GPIO_NUM_5
#define DATA_PIN GPIO_NUM_6
#define PIN_MASK ((1ULL<<A_PIN)|(1ULL<<B_PIN))
#define SLEEP_AFTER_MS 60000u
#define SETTLE_FRAMES 18 /* 90 ms at 3.072 MHz covers the INMP441 cold-start clocks. */

static i2s_chan_handle_t mic;
static int32_t raw[SAMPLES*3*2];
static Dsp dsp;
static Keys keys;
static Frame f;
static unsigned settle, errors;
static SemaphoreHandle_t free_tx;
static uint32_t idle_since, click_id;
static bool running;
static _Atomic uint32_t active_id,ack_ms;
static _Atomic bool ready;
static TaskHandle_t restore_task;
typedef struct {uint32_t id,when;uint8_t kind;} Deferred;
static Deferred early_clicks[8];
static unsigned early_count;
/* Keep the audio collected after mic warm-up while deciding tap vs hold.
   No PCM leaves the unit until a genuine hold or a latched start. */
enum { BACKLOG=32 };
static int16_t ring[BACKLOG][SAMPLES];
static unsigned queued,first;
#define ACTIVITY_PIN GPIO_NUM_48

static void sent(const esp_now_send_info_t *info,esp_now_send_status_t status) {
    (void)info; (void)status;
    xSemaphoreGive(free_tx);
}

static bool deliver(const Frame *p,TickType_t wait) {
    if(!xSemaphoreTake(free_tx,wait)) return false;
    if(esp_now_send(pair_cfg.remote,(const uint8_t*)p,wire_len(p))==ESP_OK) return true;
    xSemaphoreGive(free_tx);
    return false;
}

static void command(uint8_t op,int count) {
    f.kind=op;
    for(int i=0;i<count;i++) deliver(&f,pdMS_TO_TICKS(5));
}

#ifndef PTT_TX_SIM
static void setup_mic(void) {
    i2s_chan_config_t cfg=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
    cfg.dma_desc_num=8; cfg.dma_frame_num=SAMPLES*3;
    ESP_ERROR_CHECK(i2s_new_channel(&cfg,NULL,&mic));
    i2s_std_config_t fmt={
        .clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(48000),
        .slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT,I2S_SLOT_MODE_STEREO),
        .gpio_cfg={.mclk=I2S_GPIO_UNUSED,.bclk=SCK_PIN,.ws=WS_PIN,.dout=I2S_GPIO_UNUSED,.din=DATA_PIN}
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(mic,&fmt));
}

#endif
static uint32_t nonce(void) {
    uint32_t n;
    do {n=esp_random();} while(!n);
    return n;
}
static void acknowledged(const esp_now_recv_info_t *info,const uint8_t *data,int len) {
    if(!info || !data || len!=HEADER || memcmp(info->src_addr,pair_cfg.remote,6) ||
       memcmp(info->des_addr,pair_cfg.local,6))return;
    Frame ack={0};memcpy(&ack,data,HEADER);
    if(ack.tag==PTT_TAG && ack.kind==LINK_OK && ack.id && ack.id==atomic_load(&active_id))
        atomic_store(&ack_ms,now_ms());
}
static void transmit_control(uint8_t op,uint32_t id) {
    Frame ctrl={.tag=PTT_TAG,.id=id,.kind=op,
                .route=(op==A_TAP || op==A_TOUCH)?KEY_A:KEY_B};
    for(int i=0;i<3;i++)deliver(&ctrl,pdMS_TO_TICKS(3));
}
static void flush_clicks(void) {
    if(!early_count || !atomic_load(&ready))return;
    for(unsigned i=0;i<early_count;i++) {
        Deferred *d=&early_clicks[i];
        if(now_ms()-d->when<900)transmit_control(d->kind,d->id);
    }
    early_count=0;
}
static void send_control(uint8_t op,uint32_t id) {
    if(atomic_load(&ready)){
        flush_clicks();
        transmit_control(op,id);
    } else if(early_count<8) {
        early_clicks[early_count++]=(Deferred){id,now_ms(),op};
    }
}
static void reset_audio(void) {
    if(running){ESP_ERROR_CHECK(i2s_channel_disable(mic));running=false;}
    memset(&dsp,0,sizeof dsp);memset(&f,0,sizeof f);
    memset(raw,0,sizeof raw);memset(ring,0,sizeof ring);
    first=queued=0;idle_since=now_ms();
}
static void prepare(void) {
    if(running)return;
    settle=SETTLE_FRAMES;errors=0;first=queued=0;
    ESP_ERROR_CHECK(i2s_channel_enable(mic));running=true;
}
static void start(uint8_t key) {
    prepare();
    f=(Frame){.tag=PTT_TAG,.id=nonce(),.route=key};
    atomic_store(&ack_ms,now_ms());atomic_store(&active_id,f.id);
    gpio_set_level(ACTIVITY_PIN,1);
    command(START,3);
}
static void pump_pcm(unsigned limit,TickType_t wait) {
    while(queued && limit--) {
        f.kind=PCM;
        ++f.seq;
        memcpy(f.data,ring[first],sizeof f.data);
        if(!deliver(&f,wait)){--f.seq;break;}
        first=(first+1)%BACKLOG;--queued;
    }
}
static void finish(bool cancel) {
    if(running){ESP_ERROR_CHECK(i2s_channel_disable(mic));running=false;}
    gpio_set_level(ACTIVITY_PIN,0);
    atomic_store(&active_id,0);
    if(f.id) {
        if(!cancel)pump_pcm(BACKLOG,pdMS_TO_TICKS(3));
        ++f.seq;
        command((cancel || queued)?ABORT:END,3);
    }
    reset_audio();
}
static void fault_stop(void) {
    finish(true);keys=(Keys){.interlock=true,.since=now_ms()};
}
static bool sample_buttons(void) {
    flush_clicks();
    bool a=!gpio_get_level(A_PIN),b=!gpio_get_level(B_PIN);
    uint32_t now=now_ms();
    Change c=keys_tick(&keys,a,b,now);
    if(c.stop)finish(c.discard);
    if(c.touch) {
        click_id=nonce();
        if(!keys.active)prepare();
        send_control(c.touch==KEY_A?A_TOUCH:B_TOUCH,click_id);
    }
    if(c.start && keys.latched && running)reset_audio();
    if(c.start) {
        if(!atomic_load(&ready)) {fault_stop();return true;}
        flush_clicks();
        start(c.start);
    }
    if(!keys.active && !keys.pressed && running)reset_audio();
    if(c.action)send_control(c.action,click_id);
    if(a || b || keys.count || running)idle_since=now;
    if(f.id) {
        uint32_t last=atomic_load(&ack_ms);
        if(now_ms()-last>ACK_LIMIT_MS){fault_stop();return true;}
    }
    return c.stop || !running;
}

#ifndef PTT_TX_SIM
static void restore_radio(void *arg) {
    (void)arg;
    while(true) {
        ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
        radio_start();
        ESP_ERROR_CHECK(esp_now_register_send_cb(sent));
        ESP_ERROR_CHECK(esp_now_register_recv_cb(acknowledged));
        atomic_store(&ready,true);
    }
}
#endif
static void sleep_if_idle(void) {
    if(running || keys.raw || keys.count || now_ms()-idle_since<SLEEP_AFTER_MS) return;
    if(!atomic_load(&ready) || early_count)return;
    if(!gpio_get_level(A_PIN) || !gpio_get_level(B_PIN)) return;
    /* A full reboot can eat the first tap of B-B-B. Resume immediately on
       a level wake and count buttons while the radio comes back in parallel. */
    ESP_ERROR_CHECK(gpio_wakeup_enable(A_PIN,GPIO_INTR_LOW_LEVEL));
    ESP_ERROR_CHECK(gpio_wakeup_enable(B_PIN,GPIO_INTR_LOW_LEVEL));
    ESP_ERROR_CHECK(esp_sleep_enable_gpio_wakeup());
    atomic_store(&ready,false);
    ESP_ERROR_CHECK(esp_now_deinit());
    ESP_ERROR_CHECK(esp_wifi_stop());
    if(gpio_get_level(A_PIN) && gpio_get_level(B_PIN)) {
        esp_err_t err=esp_light_sleep_start();
        if(err!=ESP_OK && err!=ESP_ERR_SLEEP_REJECT)ESP_LOGW("PTT","Light sleep: %d",err);
    }
    ESP_ERROR_CHECK(gpio_wakeup_disable(A_PIN));
    ESP_ERROR_CHECK(gpio_wakeup_disable(B_PIN));
    ESP_ERROR_CHECK(esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_GPIO));
    idle_since=now_ms();
    sample_buttons();
    xTaskNotifyGive(restore_task);
}

/* The host test drives the exact acquisition loop with mock GPIO, I2S and radio. */
static void tx_iteration(void) {
    sample_buttons();
    if(!running) {
        sleep_if_idle();
        vTaskDelay(pdMS_TO_TICKS(2));return;
    }
    if(f.id && queued)pump_pcm(2,pdMS_TO_TICKS(2));
    size_t n=0;
    esp_err_t err=i2s_channel_read(mic,raw,sizeof raw,&n,12);
    if(sample_buttons())return;
    if(err!=ESP_OK || n!=sizeof raw) {
        if(++errors>=3)fault_stop();
        return;
    }
    errors=0;
    if(settle) {
        --settle;
        if(f.id && (settle==8 || settle==1))command(START,1);
        return;
    }
    if(queued>=BACKLOG){fault_stop();return;}
    convert_audio(&dsp,raw,ring[(first+queued)%BACKLOG]);
    if(sample_buttons())return;
    ++queued;
}

#ifndef PTT_TX_SIM
void app_main(void) {
    gpio_config_t io={.pin_bit_mask=PIN_MASK,.mode=GPIO_MODE_INPUT,.pull_up_en=GPIO_PULLUP_ENABLE};
    ESP_ERROR_CHECK(gpio_config(&io));
    /* A button held through an ordinary reset cannot initiate a recording. */
    keys.interlock=true;
    gpio_config_t indicator={.pin_bit_mask=1ULL<<ACTIVITY_PIN,.mode=GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&indicator));
    gpio_set_level(ACTIVITY_PIN,0);
    free_tx=xSemaphoreCreateBinary();
    configASSERT(free_tx); xSemaphoreGive(free_tx);
    if(!link_init(1)) return;
    ESP_ERROR_CHECK(esp_now_register_send_cb(sent));
    ESP_ERROR_CHECK(esp_now_register_recv_cb(acknowledged));
    atomic_store(&ready,true);
    if(xTaskCreate(restore_radio,"radio_wake",4608,NULL,2,&restore_task)!=pdPASS)abort();
    setup_mic();
    idle_since=now_ms();
    for(;;)tx_iteration();
}
#endif
