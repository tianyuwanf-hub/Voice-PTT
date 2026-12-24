/* Deterministic host exercise of both entry points. Only the outer device
 * interfaces are fakes. There is no connection to a microphone, USB or radio. */
#include "ptt.h"
#include <stdatomic.h>
#include <stdio.h>
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#define PTT_SIM
#include "../firmware/rx/main/main.c"

static uint32_t sim_ms,rand_id=1234,reads,radio_restore_at,restore_delay;
static unsigned mask,wake_button,mics,restores,wire_audio,fail_reads;
static bool led,recording,restore_pending,suppress_ack,stall;
static unsigned calls[12][7],voice[7],wire_calls[12];
static uint32_t last_pcm_ms,first_pcm_ms;
static uint32_t now_ms(void){return sim_ms;}
unsigned mic_bits(void){return mics;}
void audio_reset(void){}
void audio_finish(void){}
void audio_put(uint8_t where,const int16_t *pcm){
    assert(where==CHAT || where==SKY);
    assert(pcm); /* all scheduled frames in these tests are lossless */
    ++voice[where];
}
bool emit(uint8_t kind,uint8_t route,uint32_t id,uint16_t seq,const int16_t *data){
    (void)seq;
    assert(kind<12 && route<7 && id);
    if(kind==PCM)assert(route==DICTATE && data);
    ++calls[kind][route];return true;
}

#define PTT_TX_SIM
typedef int esp_err_t,esp_now_send_status_t,esp_now_send_info_t;
typedef unsigned SemaphoreHandle_t,TaskHandle_t,i2s_chan_handle_t,TickType_t;
typedef struct {const uint8_t *src_addr,*des_addr;} esp_now_recv_info_t;
static struct {uint8_t local[6],remote[6];} pair_cfg={{2,0,0,0,0,1},{2,0,0,0,0,2}};
enum {GPIO_NUM_1=1,GPIO_NUM_2=2,GPIO_NUM_48=48, ESP_OK=0,ESP_ERR_SLEEP_REJECT=12};
#define ESP_ERROR_CHECK(fn) assert((fn)==ESP_OK)
#define ESP_LOGW(tag,fmt,err) assert(!"unexpected sleep error")
#define pdMS_TO_TICKS(x) (x)
#define gpio_wakeup_enable(pin,level) ESP_OK
#define gpio_wakeup_disable(pin) ESP_OK
#define esp_sleep_disable_wakeup_source(s) ESP_OK
#define esp_sleep_enable_gpio_wakeup() ESP_OK
#define esp_now_deinit() ESP_OK
#define esp_wifi_stop() ESP_OK
static uint32_t esp_random(void){return ++rand_id;}
static void vTaskDelay(unsigned duration){sim_ms+=duration;}
static int esp_light_sleep_start(void){
    assert(!recording && !mask && wake_button);
    sim_ms+=127000;
    mask=wake_button;return ESP_OK;
}
static void xTaskNotifyGive(unsigned task){
    (void)task;
    ++restores;restore_pending=true;
    radio_restore_at=sim_ms+restore_delay;
}
static int gpio_get_level(int pin){
    assert(pin==1 || pin==2);
    return !(mask&(pin==1?1u:2u));
}
static void gpio_set_level(int pin,int level){assert(pin==48);led=level;}
static void xSemaphoreGive(unsigned semaphore){(void)semaphore;}
static bool xSemaphoreTake(unsigned sem,unsigned wait){(void)sem;(void)wait;return !stall;}
static int i2s_channel_disable(unsigned channel){
    (void)channel;assert(recording);recording=false;return ESP_OK;
}
static int i2s_channel_enable(unsigned channel){
    (void)channel;assert(!recording);recording=true;return ESP_OK;
}
static int i2s_channel_read(unsigned channel,void *raw,size_t n,size_t *read,unsigned wait){
    (void)channel;(void)wait;
    assert(recording && n==sizeof(int32_t)*SAMPLES*6);
    sim_ms+=5; ++reads;
    if(fail_reads){--fail_reads;*read=0;return -1;}
    int32_t *out=raw;
    for(int i=0;i<SAMPLES*3;i++){
        out[2*i]=((i/16)%2 ? 800 : -800)*65536;out[2*i+1]=0;
    }
    *read=n;return ESP_OK;
}
static int esp_now_send(const uint8_t *dest,const uint8_t *data,int len);
#include "../firmware/tx/main/main.c"

static int esp_now_send(const uint8_t *dest,const uint8_t *data,int len){
    Frame p={0};assert(len==HEADER || len==(int)sizeof p);
    assert(atomic_load(&ready) && !memcmp(dest,pair_cfg.remote,6));
    memcpy(&p,data,len);assert(valid_wire(&p,len));
    ++wire_calls[p.kind];
    if(p.kind==PCM){
        if(!wire_audio++)first_pcm_ms=sim_ms;
        last_pcm_ms=sim_ms;
        assert(p.route==keys.active || (!running && !recording));
    }
    accept_packet(&p,sim_ms);
    sent(NULL,0);
    return ESP_OK;
}
static void iteration(void){
    if(restore_pending && (int32_t)(sim_ms-radio_restore_at)>=0){
        atomic_store(&ready,true);
        restore_pending=false;
    }
    tx_iteration();
    if(timed_out(&s,sim_ms))stop(ABORT,s.last_seq+1);
    if(s.id && s.route!=SKY_WAIT && sim_ms-atomic_load(&ack_ms)>=200){
        Frame back={.tag=PTT_TAG,.kind=LINK_OK,.route=s.key,.id=s.id+(suppress_ack?1u:0u)};
        esp_now_recv_info_t info={.src_addr=pair_cfg.remote,.des_addr=pair_cfg.local};
        acknowledged(&info,(const uint8_t*)&back,HEADER);
    }
    assert(running==recording && led==(f.id!=0));
    assert(queued<=BACKLOG);
}
static void run(unsigned keys_down,unsigned ms){
    mask=keys_down;
    uint32_t before=sim_ms;
    while(sim_ms-before<ms)iteration();
}
static void tap(unsigned button){run(button,62);run(0,65);}
static void wipe(void){
    assert(!keys.active && !recording && !running && !led && !f.id && !s.id);
    memset(calls,0,sizeof calls);memset(voice,0,sizeof voice);
    memset(wire_calls,0,sizeof wire_calls);
    wire_audio=0;
    for(unsigned i=0;i<BACKLOG;i++)for(int j=0;j<SAMPLES;j++)assert(!ring[i][j]);
}
static void sleep_wake(unsigned button,unsigned delay){
    assert(!mask && !running && !restore_pending);
    wake_button=button;restore_delay=delay;
    sim_ms+=SLEEP_AFTER_MS+1;unsigned n=restores;
    iteration();assert(restores==n+1 && keys.raw==button && !atomic_load(&ready));
}
int main(void){
    atomic_store(&ready,true);keys.interlock=true;
    run(1,400);run(0,30);assert(!reads && !wire_audio);
    uint32_t began=sim_ms;
    run(KEY_A,180);assert(recording && !wire_audio && queued>=10);
    run(KEY_A,420);unsigned nreads=reads;run(OFF,360);
    assert(reads==nreads && calls[START][DICTATE]==1 && calls[END][DICTATE]==1);
    assert(first_pcm_ms-began>=200 && first_pcm_ms-began<225 && last_pcm_ms-began<=615);
    assert(calls[PCM][DICTATE]==nreads-SETTLE_FRAMES && calls[PCM][DICTATE]==wire_audio);
    assert(!calls[A_TAP][DICTATE]);wipe();
    tap(KEY_A);run(OFF,180);assert(!calls[A_TAP][DICTATE]);
    run(OFF,140);assert(calls[A_TAP][DICTATE]==1 && wire_calls[A_TAP]==3 && !wire_audio);
    wipe();tap(KEY_A);tap(KEY_A);run(OFF,450);
    assert(led && calls[START][DICTATE]==1 && wire_audio>50 && !wire_calls[A_TAP]);
    tap(KEY_A);tap(KEY_A);run(OFF,350);
    assert(calls[END][DICTATE]==1 && !wire_calls[A_TAP]);wipe();

    /* Both apps have their inputs open. Interrupt without resuming held A. */
    mics=3;run(1,560);unsigned a=voice[CHAT];assert(a>60 && !voice[SKY]);
    run(3,2800);assert(calls[ABORT][CHAT]==1 && led && voice[CHAT]==a && voice[SKY]>400);
    run(1,660);run(0,330);
    assert(calls[END][SKY]==1 && voice[CHAT]==a && !wire_calls[B_TRIPLE]);wipe();

    /* B-B-B wakes a suspended unit. Control events wait for the radio.
       A triple press must not produce any start event or PCM packet. */
    mics=0;
    for(unsigned delay=10;delay<=550;delay+=45){
        sleep_wake(KEY_B,delay);tap(KEY_B);tap(KEY_B);tap(KEY_B);run(OFF,620);
        assert(!wire_audio && !wire_calls[START] && wire_calls[B_TRIPLE]==3);
        assert(calls[B_TRIPLE][SKY]==1 && sky_gate==GATE_ON);wipe();
        mics=2;tap(KEY_B);tap(KEY_B);run(0,190);assert(!wire_calls[START]);
        run(0,460);assert(led && voice[SKY]>40);
        tap(KEY_B);tap(KEY_B);tap(KEY_B);run(0,380);
        assert(calls[B_TRIPLE][SKY_WAIT]==1 && calls[END][SKY]==1);
        assert(calls[START][SKY]==1 && sky_gate==GATE_OFF);wipe();
        run(KEY_B,420);run(OFF,360);
        assert(!voice[SKY] && calls[START][SKY_WAIT]==1);wipe();
        mics=0;
    }
    /* Delayed radio and foreign ACKs must not keep or restart a recording. */
    sleep_wake(KEY_A,520);run(KEY_A,920);run(OFF,44);
    assert(!wire_audio && !wire_calls[START]);wipe();
    suppress_ack=true;run(KEY_A,3100);
    assert(!running && calls[ABORT][DICTATE]==1 && keys.interlock);
    run(OFF,60);suppress_ack=false;wipe();
    run(KEY_A,490);fail_reads=3;run(KEY_A,75);run(OFF,50);
    assert(calls[ABORT][DICTATE]==1);wipe();
    run(KEY_A,490);stall=true;run(KEY_A,330);stall=false;run(OFF,60);
    assert(calls[ABORT][DICTATE]==1);wipe();
    printf("PASS TX + RX: actual capture loop, buffer, release, A send, B takeover, %u wake triples, gate, ACK loss, I2S fault and stalled link\n",restores-1);
    return 0;
}
