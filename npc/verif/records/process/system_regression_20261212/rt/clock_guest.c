#include <am.h>
#include <klib.h>
#include <klib-macros.h>
#include <rtthread.h>
#include <rthw.h>
static volatile unsigned soft_fired,peer_count,stop_peer,isr_switches;
static void fail(const char *stage,unsigned long x) {
 printf("F47 FAIL stage=%s value=%lu\n",stage,x);halt(1);
}
static uint64_t time_us(void) { return io_read(AM_TIMER_UPTIME).us; }
static void sched_hook(struct rt_thread *from,struct rt_thread *to) {
 if(rt_interrupt_get_nest() && from->current_priority==8 && to->current_priority==8) isr_switches++;
}
static void soft_callback(void *p) { soft_fired++; }
static void peer(void *p) {
 register uintptr_t guard asm("s3")=0x13579bdf;
 while(!stop_peer) { asm volatile("" : "+r"(guard)); if(guard!=0x13579bdf) fail("peer-context",guard);peer_count++; }
}
static void test(void *p) {
 uint64_t begin=time_us();rt_tick_t start=rt_tick_get();
 while(time_us()-begin<1000000) { asm volatile("" ::: "memory"); }
 uint64_t elapsed=time_us()-begin;rt_tick_t delta=rt_tick_get()-start;
 printf("F47 CLOCK ticks=%lu elapsed_us=%lu\n",(unsigned long)delta,(unsigned long)elapsed);
 if(delta<90 || delta>110) fail("clock",delta);
 struct rt_semaphore sem;
 if(rt_sem_init(&sem,"f47sem",0,RT_IPC_FLAG_FIFO)!=RT_EOK) fail("sem-init",0);
 start=rt_tick_get();int result=rt_sem_take(&sem,5);delta=rt_tick_get()-start;
 if(result!=-RT_ETIMEOUT || delta<5 || delta>10) fail("timeout",delta);
 rt_sem_detach(&sem);printf("F47 TIMEOUT ticks=%lu result=%d\n",(unsigned long)delta,result);
 rt_timer_t timer=rt_timer_create("f47soft",soft_callback,RT_NULL,10,RT_TIMER_FLAG_ONE_SHOT|RT_TIMER_FLAG_SOFT_TIMER);
 if(!timer || rt_timer_start(timer)!=RT_EOK) fail("timer-start",0);
 begin=time_us();
 while(!soft_fired && time_us()-begin<500000) { asm volatile("" ::: "memory"); }
 if(soft_fired!=1) fail("soft-timer",soft_fired);
 rt_timer_delete(timer);printf("F47 SOFT callback=1 elapsed_us=%lu\n",(unsigned long)(time_us()-begin));
 rt_scheduler_sethook(sched_hook);
 rt_thread_t t=rt_thread_create("f47peer",peer,RT_NULL,8192,8,2);
 if(!t || rt_thread_startup(t)!=RT_EOK) fail("peer-start",0);
 register uintptr_t guard asm("s2")=0x2468ace0;volatile unsigned own=0;
 begin=time_us();
 while(time_us()-begin<300000) { asm volatile("" : "+r"(guard));if(guard!=0x2468ace0)fail("own-context",guard);own++; }
 stop_peer=1;
 if(!peer_count || !own || isr_switches<3) fail("preempt",isr_switches);
 printf("F47 PREEMPT peer=%u own=%u isr_switches=%u\n",peer_count,own,isr_switches);
 printf("F47 RT GUEST PASS\n");halt(0);
}
static int start_test(void) {
 rt_thread_t t=rt_thread_create("f47test",test,RT_NULL,16384,8,2);
 if(!t || rt_thread_startup(t)!=RT_EOK) fail("test-start",0);
 return 0;
}
INIT_APP_EXPORT(start_test);
