/* Observe SDL2 host output and enqueue keyboard events in this process only. */
#define _GNU_SOURCE
#include <SDL2/SDL.h>
#include <dlfcn.h>
#include <stdio.h>
#include <fcntl.h>
#include <stdint.h>
#include <time.h>
#include <unistd.h>
#include <stdlib.h>

static long ms(void) {
  static long epoch;
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC,&t);
  long now=t.tv_sec*1000L + t.tv_nsec/1000000;
  if (!epoch) epoch=now;
  return now-epoch;
}

static void key(void) {
  static int fd=-1;
  static long next;
  long t=ms();
  if(t<next) return;
  if(fd<0) fd=open("control",O_RDONLY);
  char c;
  if(fd<0 || read(fd,&c,1)!=1) return;
  SDL_Event ev={0};
  if(c=='>') {
    ev.type=SDL_QUIT;
    fprintf(stderr,"\nONSTEST quit %ld %d\n",t,SDL_PushEvent(&ev));
    return;
  }
  SDL_Scancode code = c=='^' || c=='~'?SDL_SCANCODE_LSHIFT : c=='*'?SDL_SCANCODE_F2 : c=='!'?SDL_SCANCODE_RETURN :
    c=='?'?SDL_SCANCODE_ESCAPE : c=='/'?SDL_SCANCODE_SLASH : c==' '?SDL_SCANCODE_SPACE :
    c=='-'?SDL_SCANCODE_MINUS : c=='<'?SDL_SCANCODE_LEFT : c=='+'?SDL_SCANCODE_RIGHT :
    (c>='a' && c<='z')?SDL_SCANCODE_A+c-'a':SDL_SCANCODE_UNKNOWN;
  if(!code) return;
  next=t+85;
  for(int i=0;i<2;i++) {
    if((c=='^' && i==1) || (c=='~' && i==0)) continue;
    ev.type=i?SDL_KEYUP:SDL_KEYDOWN;
    ev.key.state=i?SDL_RELEASED:SDL_PRESSED;
    ev.key.keysym.scancode=code;
    ev.key.keysym.sym=SDL_GetKeyFromScancode(code);
    int rc=SDL_PushEvent(&ev);
    fprintf(stderr,"\nONSTEST send %ld code=%d edge=%d rc=%d\n",t,code,i,rc);
  }
}

/* FNV-1a over all RGB pixels, masked off alpha. No image is exported. */
static void sample(const uint32_t *p, int pitch, int throttle) {
  static uint64_t prev=0;
  static unsigned n;
  static long last;
  long t=ms();
  if(!p || pitch<3200 || (throttle && n && t-last<80)) return;
  last=t;
  int nonzero=0;
  uint64_t h=UINT64_C(14695981039346656037);
  for(int y=0;y<600;++y) for(int x=0;x<800;++x) {
    uint32_t rgb=p[y*(pitch/4)+x]&0xffffff;
    nonzero+=rgb!=0;
    h=(h^rgb)*UINT64_C(1099511628211);
  }
  if(h!=prev || !(n%60)) {
    fprintf(stderr,"\nONSTEST frame %ld n=%u rgb=%d hash=%016lx\n",t,n,nonzero,(unsigned long)h);
    prev=h;
  }
  n++;
}

int SDL_PollEvent(SDL_Event *e) {
  int (*real)(SDL_Event *)=dlsym(RTLD_NEXT,"SDL_PollEvent");
  key();
  int rc=real(e);
  if(rc && e && (e->type==SDL_KEYUP || e->type==SDL_KEYDOWN))
    fprintf(stderr,"\nONSTEST recv %ld code=%d state=%d\n",ms(),e->key.keysym.scancode,e->key.state);
  return rc;
}
int SDL_WaitEvent(SDL_Event *e) {
  int (*real)(SDL_Event *)=dlsym(RTLD_NEXT,"SDL_WaitEvent");
  int rc=real(e);
  if(rc && e && (e->type==SDL_KEYUP || e->type==SDL_KEYDOWN))
    fprintf(stderr,"\nONSTEST recv %ld code=%d state=%d\n",ms(),e->key.keysym.scancode,e->key.state);
  return rc;
}
int SDL_UpdateTexture(SDL_Texture *tex,const SDL_Rect *r,const void *p,int pitch) {
  int (*real)(SDL_Texture *,const SDL_Rect *,const void *,int)=dlsym(RTLD_NEXT,"SDL_UpdateTexture");
  int rc=real(tex,r,p,pitch);
  int w,h;
  if (!rc && !r && SDL_QueryTexture(tex,NULL,NULL,&w,&h)==0 && w==800 && h==600) sample(p,pitch,0);
  return rc;
}
int SDL_UpdateWindowSurface(SDL_Window *win) {
  int (*real)(SDL_Window *)=dlsym(RTLD_NEXT,"SDL_UpdateWindowSurface");
  int rc=real(win);
  static int warned;
  if (rc && !warned++) fprintf(stderr,"\nONSTEST invalid surface %s\n",SDL_GetError());
  if(!rc) {
    SDL_Surface *s=SDL_GetWindowSurface(win);
    if(s && s->w==800 && s->h==600 && s->format->BytesPerPixel==4) sample(s->pixels,s->pitch,1);
  }
  key();
  return rc;
}
