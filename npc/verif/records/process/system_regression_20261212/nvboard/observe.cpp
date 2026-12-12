// Only wrap the test executable's own NVBoard/SDL calls. The guest and pins
// remain under the control of the original event loop, UART and VGA models.
#include <SDL.h>
#include <pins.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
static const std::string mode = getenv("NV_CASE") ? getenv("NV_CASE") : "";
static uint64_t cycles, ready;
static int stage;
static void push(SDL_Event e) {
  if (SDL_PushEvent(&e)!=1) { fprintf(stderr, "event rejected: %s\n", SDL_GetError()); std::exit(41); }
  fprintf(stderr,"event cycle=%lu type=%u\n",cycles,e.type);
}
static void key(bool down,SDL_Scancode code) {
  SDL_Event e = {};
  e.type=down?SDL_KEYDOWN:SDL_KEYUP;
  e.key.keysym.scancode=code;
  e.key.keysym.sym=SDL_GetKeyFromScancode(code);
  push(e);
}
static void click(int x,int y) {
  SDL_Event e = {};
  e.type=SDL_MOUSEBUTTONDOWN; e.button.x=x; e.button.y=y;
  push(e); e.type=SDL_MOUSEBUTTONUP; push(e);
}
extern "C" void __real__ZN4Term7feed_chEh(void*,unsigned char);
extern "C" void __wrap__ZN4Term7feed_chEh(void* obj,unsigned char ch) {
  static FILE *fp=fopen("term.txt","wb");
  if(!fp) std::exit(42);
  fputc(ch,fp); fflush(fp);
  static std::string line;
  if (ch=='\n') line.clear();
  else if(line.size()<500) line+=ch;
  if(!ready && mode=="k" && line.find("uart or keyboard)...")!=std::string::npos) ready=cycles;
  if (!ready && mode=="shell" && line.find("Press Q to Exit")!=std::string::npos) ready=cycles;
  __real__ZN4Term7feed_chEh(obj,ch);
}
extern "C" void __real__Z14nvboard_updatev();
extern "C" void __wrap__Z14nvboard_updatev() {
  ++cycles;
  __real__Z14nvboard_updatev();
  if(cycles%1024) return;
  if (mode=="k" && ready) {
    if (stage==0 && cycles-ready>50000) {key(true,SDL_SCANCODE_A); ++stage;}
    if (stage==1 && cycles-ready>300000) {key(false,SDL_SCANCODE_A); ++stage;}
    if (stage==2 && cycles-ready>650000) {
      click(800,100);
      SDL_Event e = {};e.type=SDL_TEXTINPUT;e.text.text[0]='Z';push(e);++stage;
    }
  }
  if (mode=="shell" && ready) {
    // No access to guest memory. PS/2 quits the game, real 16550 input
    // drives a fresh command after the two boot-time preset commands.
    if (stage==0 && cycles-ready>100000) {key(true,SDL_SCANCODE_Q); ++stage;}
    if (stage==1 && cycles-ready>300000) {key(false,SDL_SCANCODE_Q); ++stage;}
    if (stage==2 && cycles-ready>1500000) {click(800,100); ++stage;}
    const char text[]="version";
    if (stage>=3 && stage<10 && cycles-ready>uint64_t(1800000+(stage-3)*240000)) {
      SDL_Event e = {};e.type=SDL_TEXTINPUT;e.text.text[0]=text[stage-3];push(e);++stage;
    }
    if (stage==10 && cycles-ready>3500000) {key(true,SDL_SCANCODE_RETURN);++stage;}
    if (stage==11 && cycles-ready>3650000) {key(false,SDL_SCANCODE_RETURN);++stage;}
  }
  if (mode=="gpio") {
    static unsigned prev=~0u;
    if(cycles==102400) click(520,410);
    if(cycles==512000) click(70,410);
    unsigned in=*static_cast<uint16_t*>(pin_array[SW0].ptr);
    unsigned led=*static_cast<uint16_t*>(pin_array[LD0].ptr);
    if(prev!=(in<<16|led) || cycles%32768==0) {
      prev=in<<16|led;
      fprintf(stderr,"gpio %lu in=%04x led=%04x seg=",cycles,in,led);
      for(int i=7;i>=0;--i)fprintf(stderr,"%02x",*static_cast<uint8_t*>(pin_array[SEG0A+i*8].ptr));
      fputc('\n',stderr);
    }
  }
}
static bool changed=false;
extern "C" int __real_SDL_UpdateTexture(SDL_Texture*,const SDL_Rect*,const void*,int);
extern "C" int __wrap_SDL_UpdateTexture(SDL_Texture* tex,const SDL_Rect* area,const void* p,int pitch) {
  int rc=__real_SDL_UpdateTexture(tex,area,p,pitch);
  int w=0,h=0;
  if(!SDL_QueryTexture(tex,nullptr,nullptr,&w,&h) && w==640 && h==480) {
    if(rc!=0) std::exit(43);
    changed=true;
  }
  return rc;
}
extern "C" void __real_SDL_RenderPresent(SDL_Renderer*);
extern "C" void __wrap_SDL_RenderPresent(SDL_Renderer* ren) {
  if(changed) {
    changed=false;
    static std::vector<uint32_t> pixels(640*480);
    SDL_Rect rect{0,480,640,480};
    if(SDL_RenderReadPixels(ren,&rect,SDL_PIXELFORMAT_ARGB8888,pixels.data(),640*4)!=0) std::exit(44);
    uint32_t hash=2166136261u;
    int lit=0, bad=0;
    for(size_t i=0;i<pixels.size();++i) {
      uint32_t c=pixels[i]&0xffffff;
      hash=(hash^c)*16777619u;
      if(c)++lit;
      unsigned y=(i/640)&255, x=(i%640)&255;
      if(c!=(x<<16|y<<8|y))++bad;
    }
    fprintf(stderr,"vga %lu lit=%d hash=%08x gradient_bad=%d\n",cycles,lit,hash,bad);
    if(lit && (mode=="v" || mode=="rt" || mode=="fill")) {
      FILE *fp=fopen("frame.raw","wb");
      if (!fp || fwrite(pixels.data(),4,pixels.size(),fp)!=pixels.size() || fclose(fp)) std::exit(45);
    }
  }
  __real_SDL_RenderPresent(ren);
}
