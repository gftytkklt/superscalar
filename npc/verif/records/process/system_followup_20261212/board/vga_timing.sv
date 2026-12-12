// Independent external-pin timing oracle. Program the entire framebuffer through APB.
// A nonzero, unique first pixel distinguishes a blank from a dropped first sample.
module vga_timing;
  reg clock = 0, reset = 0, psel = 0, penable = 0;
  reg [31:0] paddr = 0, pwdata = 0;
  wire [7:0] r,g,b;
  wire [31:0] prdata;
  wire ready,error,hsync,vsync,valid;

  vga_top_apb dut (
    .clock(clock), .reset(reset), .in_paddr(paddr), .in_psel(psel),
    .in_penable(penable), .in_pprot(3'b0), .in_pwrite(1'b1),
    .in_pwdata(pwdata), .in_pstrb(4'hf), .in_pready(ready), .in_prdata(prdata),
    .in_pslverr(error), .vga_r(r), .vga_g(g), .vga_b(b),
    .vga_hsync(hsync), .vga_vsync(vsync), .vga_valid(valid));

  task automatic tick;
    begin
      #1 clock=1;
      #1 clock=0;
    end
  endtask

  task automatic check_blank;
    begin
      if ({valid,r,g,b} !== 25'b0 || hsync !== 0 || vsync !== 0)
        $fatal(1,"reset must blank valid=%b rgb=%h sync=%b%b", valid,{r,g,b},hsync,vsync);
    end
  endtask

  integer early_valid=0;
  task automatic check_reset(input integer n);
    integer t;
    begin
      reset=1;
      #1;
      check_blank();
      for (t=0; t<n; t=t+1) begin
        tick();
        check_blank();
      end
      reset=0;
      #1;
      // Track any output in the release-to-edge interval. Continue through
      // the first active edge so a missing pixel is independently diagnosed.
      if ({valid,r,g,b,hsync,vsync} !== 27'b0) begin
        early_valid=early_valid+1;
        $display("premature output valid=%b rgb=%h",valid,{r,g,b});
      end
    end
  endtask

  task automatic frame;
    integer x,y,pixels;
    reg expect_valid;
    reg [23:0] rgb;
    begin
      pixels=0;
      for (y=0; y<525; y=y+1)
        for (x=0; x<800; x=x+1) begin
          tick();
          expect_valid=(x<640 && y<480);
          rgb=expect_valid ? y*640+x+1 : 0;
          if (valid !== expect_valid || {r,g,b} !== rgb)
            $fatal(1,"phase x=%0d y=%0d valid=%b rgb=%h expected=%h",x,y,valid,{r,g,b},rgb);
          if (hsync !== (x>=640 && x<736) || vsync !== (y>=480 && y<482))
            $fatal(1,"sync x=%0d y=%0d got=%b%b",x,y,hsync,vsync);
          if (valid) pixels=pixels+1;
        end
      if (pixels != 307200) $fatal(1,"wrong visible count %0d", pixels);
      $display("frame PASS cycles=420000 active=%0d first=000001 last=04b000",pixels);
    end
  endtask

  integer i;
  initial begin
    check_reset(1);
    psel=1;
    for (i=0; i<307200; i=i+1) begin
      penable=0; paddr=32'h21000000+i*4; pwdata=i+1; tick();
      penable=1; tick();
      if (ready !== 1 || error !== 0) $fatal(1,"APB write rejected at %0d",i);
    end
    psel=0; penable=0;
    check_reset(1); frame(); frame();
    // Interrupt an active row. The next raster must start at (0,0) again.
    repeat (37) tick();
    check_reset(3); frame();
    check_reset(10); frame();
    check_reset(29); frame();
    if (early_valid != 0) $fatal(1,"premature output at %0d releases", early_valid);
    $display("timing PASS reset_lengths=1,3,10,29 frames=5");
    $finish;
  end
endmodule
