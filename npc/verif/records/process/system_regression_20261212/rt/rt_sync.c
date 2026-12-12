/* Synchronous guest test. No changes to RT kernel / scheduler code. */
#include <am.h>
#include <klib.h>
#include <rtthread.h>
#include <rthw.h>
#include <finsh.h>
static struct rt_semaphore sem;
static volatile unsigned count;
static void fail(const char *stage) {
  printf("RT SYNC FAIL %s count=%u\n", stage, count);
  halt(1);
}
static void worker(void *arg) {
  register uintptr_t guard asm("s3") = 0x13579bdf;
  if (arg != &sem) fail("argument");
  for (unsigned i=0; i<8; i++) {
    if (rt_sem_take(&sem, RT_WAITING_FOREVER) != RT_EOK) fail("take");
    asm volatile("" : "+r"(guard));
    if (guard != 0x13579bdf || count != i) fail("worker");
    ++count;
  }
}
static void rtproof(void) {
  if (rt_sem_init(&sem, "check", 0, RT_IPC_FLAG_FIFO) != RT_EOK) fail("init");
  rt_thread_t t = rt_thread_create("regress", worker, &sem, 4096, 8, 2);
  rt_thread_t self = rt_thread_self();
  if (!t || rt_thread_startup(t) != RT_EOK) fail("start");
  register uintptr_t guard asm("s2") = 0x2468ace0;
  for (unsigned i=0; i<8; i++) {
    if (count != i || rt_sem_release(&sem) != RT_EOK) fail("release");
    asm volatile("" : "+r"(guard));
    if (guard != 0x2468ace0 || count != i+1 || self != rt_thread_self()) fail("resume");
  }
  if (rt_sem_detach(&sem) != RT_EOK) fail("detach");
  printf("RT SYNC PASS count=%u\n", count);
  halt(0);
}
MSH_CMD_EXPORT(rtproof, check semaphore and cooperative context switches);
