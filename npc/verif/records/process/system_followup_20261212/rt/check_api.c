/* Test-only MSH command. No new drivers, mounts, test registrations or fake clocks. */
#include <am.h>
#include <rtthread.h>
#include <rtdevice.h>
#include <finsh.h>
#include <sys/time.h>
#include <dfs.h>
#include <dfs_file.h>
#include <dfs_fs.h>
#include <errno.h>

extern const int __rt_utest_tc_tab_start, __rt_utest_tc_tab_end;
extern int memcheck(int argc, char *argv[]);

static void apiproof(void) {
    int uart = rt_device_find("uart") != RT_NULL;
    int rtc = rt_device_find("rtc") != RT_NULL;
    struct timeval tv = {0};
    struct timezone tz = {0};
    int time_rc = gettimeofday(&tv, &tz);
    int time_error = rt_get_errno();
    int root = dfs_filesystem_lookup("/") != RT_NULL;
    int dev = dfs_filesystem_lookup("/dev") != RT_NULL;
    struct dfs_file fd;
    fd_init(&fd);
    int dir_rc = dfs_file_open(&fd, "/", O_DIRECTORY);
    if (dir_rc == 0) dfs_file_close(&fd);

    volatile rt_ubase_t start = (rt_ubase_t)&__rt_utest_tc_tab_start;
    volatile rt_ubase_t end = (rt_ubase_t)&__rt_utest_tc_tab_end;
    rt_size_t total, used, peak;
    rt_memory_info(&total, &used, &peak);
    char *args[] = {"memcheck"};
    int heap_rc = memcheck(1, args);
    int heap_ok = total >= peak && peak >= used && used > 0 && heap_rc == 0;

    rt_kprintf("RTAPI uart=%d rtc=%d gettimeofday=%d errno=%d timestamp=%d\n",
               uart, rtc, time_rc, time_error, (int)tv.tv_sec);
    rt_kprintf("RTAPI root=%d dev=%d open_root=%d utest_bytes=%d heap_ok=%d\n",
               root, dev, dir_rc, (int)(end - start), heap_ok);
    int same = uart && !rtc && time_rc == -1 && time_error == EINVAL && tv.tv_sec == 0 &&
               !root && dev && dir_rc == -ENOENT && start == end && heap_ok;
    halt(same ? 0 : 1);
}
MSH_CMD_EXPORT(apiproof, inspect RTC filesystem utest and heap status);
