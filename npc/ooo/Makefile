# Standalone flow. No recursive invocation of the workbench build hooks.
.DEFAULT_GOAL := test
.DELETE_ON_ERROR:
BUILD := build
DIV ?= compact
ifeq ($(DIV),legacy)
DEFS := -DOOO_LEGACY_DIV
else ifneq ($(DIV),compact)
$(error DIV must be compact or legacy)
endif
OUT := $(BUILD)/$(DIV)
export CCACHE_DISABLE := 1
LEGACY := $(BUILD)/legacy_mdu.v
RTL := rtl/ooo_core.sv rtl/ooo_execute.sv rtl/ooo_mdu.sv rtl/ooo_div.sv $(LEGACY)
TESTS := shift_fwd bug3_div lduse_fwd
IMAGES := $(addprefix $(BUILD)/img/,$(addsuffix .bin,$(TESTS)))
CROSS := riscv64-linux-gnu-
VFLAGS := --top-module ooo_core --assert $(DEFS)
JOBS ?= 4

.PHONY: test test4 test8 lint unit ppa ppa4 ppa8 compare
test: unit test4 test8
ppa: ppa4 ppa8

compare:
	$(MAKE) DIV=legacy test
	$(MAKE) DIV=compact test
	diff -u $(BUILD)/legacy/test4.log $(BUILD)/compact/test4.log
	diff -u $(BUILD)/legacy/test8.log $(BUILD)/compact/test8.log

# Select the three unmodified module bodies, excluding SoC/DPI dependencies.
$(LEGACY): ../vsrc/ysyx_22040750.v Makefile
	@mkdir -p $(@D)
	awk '/^module ysyx_22040750_(radix2_div|radix4_unit|booth_mul_serial)\(/ {copy=1; n++} copy {print} /^endmodule/ {copy=0} END {exit (n!=3)}' $< > $@

$(BUILD)/img/%.bin: ../verif/tests/%.S Makefile
	@mkdir -p $(@D)
	$(CROSS)gcc -march=rv64im -mabi=lp64 -nostdlib -static -Wl,--build-id=none,-Ttext=0x30000000 -o $@.elf $<
	$(CROSS)objcopy -O binary -j .text $@.elf $@

lint: $(RTL)
	verilator --lint-only $(VFLAGS) $(RTL)

unit: $(RTL) sim/exec_vectors.py sim/exec_tb.sv
	@mkdir -p $(OUT)/unit
	iverilog -g2012 $(DEFS) -s exec_tb -o $(OUT)/unit/tb sim/exec_tb.sv $(RTL)
	cd $(OUT)/unit && python3 -B $(abspath sim/exec_vectors.py) && vvp tb

test4 test8: test%: $(RTL) $(IMAGES) sim/tb.cpp sim/reference.h ../verif/tb_signatures.h
	@mkdir -p $(OUT)
	verilator $(VFLAGS) -GROB_DEPTH=$* --cc --exe --build -j $(JOBS) --Mdir $(OUT)/obj$* \
	  -CFLAGS "-std=c++17 -I$(abspath ../verif) -DROB_DEPTH=$*" $(RTL) $(abspath sim/tb.cpp)
	@log=$(OUT)/test$*.log; rc=0; \
	  $(OUT)/obj$*/Vooo_core $(BUILD)/img > $$log 2>&1 || rc=$$?; \
	  cat $$log; test $$rc -eq 0 && test "$$(grep -c '^\[PASS\]' $$log)" = 20
	@log=$(OUT)/inject$*.log; rc=0; \
	  $(OUT)/obj$*/Vooo_core $(BUILD)/img --inject > $$log 2>&1 || rc=$$?; \
	  test $$rc -eq 1 && grep -Fxq '[FAIL] retire_data' $$log || { cat $$log; exit 1; }
	@echo "ROB=$* negative control PASS (bad retirement rejected)"

ppa4 ppa8: ppa%: $(RTL) ppa.py
	python3 ppa.py --depth $* --divider $(DIV) --out $(OUT)/ppa$* $(RTL)
