// Test control only. NVBoard normally samples VGA during the ten reset ticks.
// Mask just these receiver calls, leave the SoC, event loop and UART unchanged.
extern "C" void __real__Z10vga_updatev();
extern "C" void __wrap__Z10vga_updatev(){
  static unsigned long n;
  if(++n>10) __real__Z10vga_updatev();
}
