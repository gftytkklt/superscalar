/* Host observation/input only. The NEMU binary and all guest code stay intact.
 * Keys enter SDL's real queue, then NEMU's original SDL/keyboard/MMIO path.
 * Frame copies observe the original SDL_UpdateTexture pixels without edits.
 */
#define _GNU_SOURCE
#include <SDL2/SDL.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static long command_offset;
static unsigned long frames;
static void *pixels_copy;
static int saved_w, saved_h, saved_pitch;
static Uint32 saved_format;

static void control(void) {
  const char *input = getenv("CRP_CONTROL");
  const char *output = getenv("CRP_OBSERVE");
  if (!input || !output) return;
  FILE *f = fopen(input, "r");
  if (!f) return;
  fseek(f, command_offset, SEEK_SET);
  char line[128], verb[32], value[64];
  if (!fgets(line, sizeof(line), f)) { fclose(f); return; }
  command_offset = ftell(f);
  fclose(f);
  if (sscanf(line, "%31s %63s", verb, value) != 2) return;
  char path[1024];
  snprintf(path, sizeof(path), "%s/observe.log", output);
  FILE *log = fopen(path, "a");
  if (strcmp(verb, "key") == 0) {
    SDL_Scancode code = SDL_GetScancodeFromName(value);
    SDL_Event event = {0};
    event.key.type = SDL_KEYDOWN;
    event.key.state = SDL_PRESSED;
    event.key.keysym.scancode = code;
    event.key.keysym.sym = SDL_GetKeyFromScancode(code);
    int down = SDL_PushEvent(&event);
    event.key.type = SDL_KEYUP;
    event.key.state = SDL_RELEASED;
    int up = SDL_PushEvent(&event);
    if (log) fprintf(log, "key %s code=%d down=%d up=%d ticks=%u frames=%lu\n",
                     value, code, down, up, SDL_GetTicks(), frames);
  } else if (strcmp(verb, "capture") == 0 && pixels_copy) {
    SDL_Surface *surface = SDL_CreateRGBSurfaceWithFormatFrom(
        pixels_copy, saved_w, saved_h, 32, saved_pitch, saved_format);
    snprintf(path, sizeof(path), "%s/%s.bmp", output, value);
    int rc = surface ? SDL_SaveBMP(surface, path) : -2;
    if (surface) SDL_FreeSurface(surface);
    if (log) fprintf(log, "capture %s rc=%d ticks=%u frames=%lu\n",
                     value, rc, SDL_GetTicks(), frames);
  }
  if (log) fclose(log);
}

int SDL_PollEvent(SDL_Event *event) {
  static int (*real_poll)(SDL_Event *);
  if (!real_poll) real_poll = dlsym(RTLD_NEXT, "SDL_PollEvent");
  control();
  return real_poll(event);
}

int SDL_UpdateTexture(SDL_Texture *texture, const SDL_Rect *rect,
                      const void *pixels, int pitch) {
  static int (*real_update)(SDL_Texture *, const SDL_Rect *, const void *, int);
  if (!real_update) real_update = dlsym(RTLD_NEXT, "SDL_UpdateTexture");
  Uint32 format;
  int w, h;
  if (!rect && SDL_QueryTexture(texture, &format, NULL, &w, &h) == 0) {
    size_t size = (size_t)pitch * h;
    void *copy = realloc(pixels_copy, size);
    if (copy) {
      pixels_copy = copy;
      memcpy(pixels_copy, pixels, size);
      saved_w = w; saved_h = h; saved_pitch = pitch; saved_format = format;
      frames++;
    }
  }
  return real_update(texture, rect, pixels, pitch);
}
