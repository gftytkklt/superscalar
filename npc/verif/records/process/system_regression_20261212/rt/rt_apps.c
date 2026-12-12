/* Only linked into the isolated AM/RT integration test image. */
#include <am.h>
#include <klib.h>
#include <rtthread.h>
#include <finsh.h>
void __real_ioe_read(int reg, void *buf);
void __real_ioe_write(int reg, void *buf);
static unsigned active, frames[3], pixels[3], typed, quit1, quit2;
static void game1(void) { active = 1; }
static void game2(void) { active = 2; }
MSH_CMD_EXPORT(game1, mark typing game);
MSH_CMD_EXPORT(game2, mark snake);
void __wrap_ioe_write(int reg, void *buf) {
  __real_ioe_write(reg, buf);
  if (active && reg == AM_GPU_FBDRAW) {
    AM_GPU_FBDRAW_T *f = buf;
    if (f->w > 0 && f->h > 0 && f->pixels) pixels[active] += f->w * f->h;
    if (f->sync) frames[active]++;
  }
}
void __wrap_ioe_read(int reg, void *buf) {
  __real_ioe_read(reg, buf);
  if (active && reg == AM_INPUT_KEYBRD) {
    AM_INPUT_KEYBRD_T *ev = buf;
    if (active == 1) {
      if (frames[1] >= 2 && !typed) {
        ev->keydown = 1; ev->keycode = AM_KEY_A; typed = 1;
      } else if (frames[1] >= 4) {
        ev->keydown = 1; ev->keycode = AM_KEY_ESCAPE; quit1++;
      }
    } else if (active == 2 && frames[2] >= 3) {
      ev->keydown = 1; ev->keycode = AM_KEY_Q; quit2++;
    }
  }
}
static void done(void) {
  printf("RT APPS typing.frames=%u pixels=%u A=%u ESC=%u snake.frames=%u pixels=%u Q=%u\n",
      frames[1], pixels[1], typed, quit1, frames[2], pixels[2], quit2);
  int ok = typed && quit1 && quit2 && frames[1] >= 4 && frames[2] >= 3 &&
           pixels[1] > 1000 && pixels[2] > 1000;
  halt(ok ? 0 : 1);
}
MSH_CMD_EXPORT(done, inspect frame counts and exit to simulator);
