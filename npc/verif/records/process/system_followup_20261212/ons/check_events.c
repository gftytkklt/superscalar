// miniSDL event contract. On Navy the test uses the real NDL and event loop.
#include <SDL.h>
#include <NDL.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>

#ifdef NDEBUG
#error "event checks require assertions"
#endif

_Static_assert(SDL_KEYDOWN == 0 && SDL_KEYUP == 1 && SDL_USEREVENT == 2, "miniSDL ABI");
_Static_assert(SDL_NUMEVENTS == 10, "eight user slots");
_Static_assert(SDL_EVENTMASK(SDL_USEREVENT + 5) == 128u, "ONS break mask");
enum { MUSIC = SDL_USEREVENT + 1, BREAK = SDL_USEREVENT + 5, FADE = SDL_USEREVENT + 6 };
static int count;
static uint8_t *keys;

#ifndef __NAVY__
// Use deterministic time and device boundaries, keeping miniSDL callbacks real.
static uint32_t ticks;
static int pcm_frames;
static const char *input;
uint32_t NDL_GetTicks(void) { return ticks; }
int NDL_PollEvent(char *buf, int len) {
  if (!input) return 0;
  snprintf(buf, len, "%s", input);
  input = NULL;
  return 1;
}
void NDL_OpenAudio(int freq, int channels, int samples) {
  assert(freq == 1000 && channels == 1 && samples == 4);
}
void NDL_CloseAudio(void) {}
int NDL_QueryAudio(void) { return 8; }
int NDL_PlayAudio(void *buf, int len) {
  assert(len == 8 && !memcmp(buf, "00000000", 8));
  pcm_frames += 4;
  return len;
}
static uint32_t fade_cb(uint32_t interval, void *arg) {
  SDL_Event e = {.user = {.type = FADE, .code = 17, .data1 = arg}};
  assert(interval == 4 && SDL_PushEvent(&e) == 1);
  return 0;
}
static void music_cb(void *arg, uint8_t *stream, int len) {
  SDL_Event e = {.user = {.type = MUSIC, .data1 = arg}};
  assert(SDL_PushEvent(&e) == 1);
  memset(stream, '0', len);
}
static void callbacks(void) {
  SDL_Event e;
  input = "kd A\n";
  assert(SDL_PollEvent(&e) == 1 && e.type == SDL_KEYDOWN && keys[SDLK_A]);
  input = "ku A\n";
  assert(SDL_WaitEvent(&e) == 1 && e.type == SDL_KEYUP && !keys[SDLK_A]);
  SDL_AudioSpec spec = {.freq = 1000, .channels = 1, .samples = 4, .format = AUDIO_S16,
                        .callback = music_cb, .userdata = &count};
  assert(SDL_OpenAudio(&spec, NULL) == 0);
  SDL_PauseAudio(0);
  assert(SDL_AddTimer(4, fade_cb, keys));
  ticks = 3;
  assert(SDL_PollEvent(&e) == 0);
  ticks = 4;
  assert(SDL_WaitEvent(&e) == 1 && e.type == FADE && e.user.code == 17 && e.user.data1 == keys);
  assert(SDL_PollEvent(&e) == 1 && e.type == MUSIC && e.user.data1 == &count);
  assert(pcm_frames == 4 && SDL_PollEvent(&e) == 0);
  SDL_CloseAudio();
  puts("PASS NDL key state, timer and audio callbacks");
}
#endif

static int enqueue(SDL_Event *e, int batch) {
  return batch ? SDL_PeepEvents(e, 1, SDL_ADDEVENT, 0) : SDL_PushEvent(e);
}

static void boundaries(int batch) {
  SDL_Event out[2], guard = {.user = {.type = BREAK, .code = -1}};
  uint8_t state[83];
  memcpy(state, keys, count);
  assert(SDL_PushEvent(&guard) == 1);
  for (int t = 0; t < 256; ++t) {
    SDL_Event e = {.user = {.type = t, .code = t, .data1 = keys, .data2 = &count}};
    if (t < 2) e.key.keysym.sym = SDLK_A;
    assert(enqueue(&e, batch) == (t < 10));
    if (t < 10) {
      // A second break event shares the mask with the guard.
      int n = 1 + (t == BREAK);
      assert(SDL_PeepEvents(out, 2, SDL_PEEKEVENT, SDL_EVENTMASK(t)) == n);
      assert(SDL_PeepEvents(out, 2, SDL_GETEVENT, SDL_EVENTMASK(t)) == n);
      if (n == 2) {
        assert(out[0].user.code == -1);
        assert(SDL_PushEvent(&guard) == 1);
      }
      SDL_Event *p = &out[n-1];
      assert(p->type == t);
      if (t >= 2) assert(p->user.code == t && p->user.data1 == keys && p->user.data2 == &count);
    }
    assert(SDL_PeepEvents(out, 2, SDL_PEEKEVENT, ~0u) == 1);
    assert(out[0].type == BREAK && out[0].user.code == -1);
    if (t >= 1) assert(!memcmp(state, keys, count));
  }
  assert(SDL_PollEvent(out) == 1 && out[0].user.code == -1);
  for (int sym = 0; sym < 256; ++sym) {
    for (int t = 0; t < 2; ++t) {
      SDL_Event e = {.key = {.type = t, .keysym = {.sym = sym}}};
      assert(enqueue(&e, batch) == (sym < 83));
      assert(SDL_PeepEvents(out, 1, SDL_GETEVENT, ~0u) == (sym < 83));
      if (sym < 83) {
        assert(out[0].type == t && out[0].key.keysym.sym == sym);
        state[sym] = t == SDL_KEYDOWN;
      }
      assert(!memcmp(state, keys, count));
    }
  }
}

static void ring(void) {
  SDL_Event out, mixed[] = {
    {.type = 10}, {.type = MUSIC}, {.key = {.type = SDL_KEYDOWN, .keysym = {.sym = 83}}},
    {.type = FADE}, {.type = 255}, {.type = BREAK}
  };
  assert(SDL_PeepEvents(mixed, 6, SDL_ADDEVENT, 0) == 3);
  assert(SDL_PeepEvents(&out, 1, SDL_GETEVENT, SDL_EVENTMASK(FADE)) == 1 && out.type == FADE);
  assert(SDL_PollEvent(&out) == 1 && out.type == MUSIC);
  assert(SDL_WaitEvent(&out) == 1 && out.type == BREAK);
  for (int i = 0; i < 385; ++i) {
    if (i == 256) {
      SDL_Event key = {.key = {.type = SDL_KEYDOWN, .keysym = {.sym = 82}}};
      assert(SDL_PushEvent(&key) == 0 && !keys[82]);
      assert(SDL_PeepEvents(mixed, 6, SDL_ADDEVENT, 0) == 0);
      for (int j = 0; j < 129; ++j) assert(SDL_PollEvent(&out) == 1 && out.user.code == j);
    }
    SDL_Event e = {.user = {.type = SDL_USEREVENT + i % 8, .code = i}};
    assert(SDL_PushEvent(&e) == 1);
  }
  for (int i = 129; i < 385; ++i) if (i % 8 == 6) {
    assert(SDL_PeepEvents(&out, 1, SDL_GETEVENT, SDL_EVENTMASK(FADE)) == 1);
    assert(out.type == FADE && out.user.code == i);
  }
  for (int i = 129; i < 385; ++i) if (i % 8 != 6) {
    assert(SDL_PollEvent(&out) == 1 && out.user.code == i);
  }
  assert(SDL_PeepEvents(&out, 1, SDL_PEEKEVENT, ~0u) == 0);
#ifdef __NAVY__
  // nterm execs on Return down. Its paired up event can still be in NDL.
  if (SDL_PollEvent(&out)) {
    assert(out.type == SDL_KEYUP && out.key.keysym.sym == SDLK_RETURN);
    puts("PASS NDL Return release after nterm exec");
  }
#endif
  assert(SDL_PollEvent(&out) == 0);
}

int main(void) {
#ifdef __NAVY__
  assert(SDL_Init(0) == 0);
#endif
  keys = SDL_GetKeyState(&count);
  assert(count == 83 && keys);
  assert(SDL_PushEvent(NULL) == 0 && SDL_PeepEvents(NULL, 1, SDL_ADDEVENT, ~0u) == 0);
  boundaries(0);
  boundaries(1);
  ring();
#ifdef __NAVY__
  SDL_Quit();
#else
  callbacks();
#endif
  puts("PASS miniSDL 256 types, 2x256 symbols, Push/Add, masks, wrap");
  return 0;
}
