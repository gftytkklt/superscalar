// Freestanding single-worker queue. Let the compiler select the atomic
// sequences, including compare/exchange on both the match and mismatch paths.
__asm__(".section .text.startup,\"ax\"\n"
        ".globl _start\n"
        "_start: li sp, 0x0f002000\n"
        "call process_jobs\n"
        "ebreak\n"
        ".previous\n");

struct queue {
    unsigned next;
    unsigned completed;
    unsigned long total;
};

int process_jobs(void) {
    struct queue *q = (struct queue *)0x0f000000;
    volatile unsigned long *signature = (volatile unsigned long *)0x0f000100;
    q->next = q->completed = 0;
    q->total = 0;

    for (;;) {
        unsigned job = __atomic_fetch_add(&q->next, 1, __ATOMIC_RELAXED);
        if (job == 32) break;
        unsigned long value = job + 1;
        __atomic_fetch_add(&q->total, value * value, __ATOMIC_RELAXED);
        unsigned expected = job;
        if (!__atomic_compare_exchange_n(&q->completed, &expected, job + 1, 0,
                                         __ATOMIC_RELEASE, __ATOMIC_RELAXED))
            return 1;
    }
    unsigned stale = 0;
    if (__atomic_compare_exchange_n(&q->completed, &stale, 1, 0,
                                    __ATOMIC_ACQUIRE, __ATOMIC_ACQUIRE) || stale != 32)
        return 2;
    // 1² + ... + 32² = 11440.
    *signature = q->total;
    return q->next != 33 || q->completed != 32 || q->total != 11440;
}
