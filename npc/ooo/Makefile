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
RTL := rtl/ooo_core.sv rtl/ooo_decode.sv rtl/ooo_rename.sv rtl/ooo_iq.sv rtl/ooo_lsq.sv \
       rtl/ooo_execute.sv rtl/ooo_mdu.sv rtl/ooo_div.sv \
       rtl/ooo_atomic.sv rtl/ooo_ram_map.sv rtl/ooo_priv.sv rtl/ooo_sv39.sv $(LEGACY)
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

vpath %.S ../verif/tests system
$(BUILD)/img/%.bin: %.S Makefile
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
	verilator $(VFLAGS) -GROB_DEPTH=$* -GPRIVILEGED=0 -GWIDTH=1 -GPREDICT=0 --cc --exe --build -j $(JOBS) --Mdir $(OUT)/obj$* \
	  -CFLAGS "-std=c++17 -I$(abspath ../verif) -DROB_DEPTH=$*" $(RTL) $(abspath sim/tb.cpp)
	@log=$(OUT)/test$*.log; rc=0; \
	  $(OUT)/obj$*/Vooo_core $(BUILD)/img > $$log 2>&1 || rc=$$?; \
	  cat $$log; test $$rc -eq 0 && test "$$(grep -c '^\[PASS\]' $$log)" = 20
	@log=$(OUT)/inject$*.log; rc=0; \
	  $(OUT)/obj$*/Vooo_core $(BUILD)/img --inject > $$log 2>&1 || rc=$$?; \
	  test $$rc -eq 1 && grep -Fxq '[FAIL] retire_data' $$log || { cat $$log; exit 1; }
	@echo "ROB=$* negative control PASS (bad retirement rejected)"

ppa4 ppa8: ppa%: $(RTL) ppa.py
	python3 ppa.py --depth $* --divider $(DIV) $(if $(filter 1,$(PLATFORM)),--platform) --out $(OUT)/ppa$* $(RTL)

# Both bare harnesses backpressure PC=0 *before* I-cache arbitration.
# Legacy EBREAK redirects to reset mtvec while older data misses may be live.
# p2_top checks this is the only reason a zero PC can be offered.
P2 := $(BUILD)/p2
FETCH ?= pipeline
ifeq ($(FETCH),serial)
FETCH_DEFS := -DOOO_SERIAL_FETCH
else ifneq ($(FETCH),pipeline)
$(error FETCH must be pipeline or serial)
endif
WIDTH ?= 2
ifeq ($(WIDTH),1)
FETCH_DEFS += -DOOO_SINGLE
else ifneq ($(WIDTH),2)
$(error WIDTH must be 1 or 2)
endif
SOC := ../vsrc/ysyx_22040750.v
CORE := $(filter-out $(LEGACY),$(RTL)) rtl/ooo_cache_core.sv
P2_IMAGES := $(IMAGES) $(BUILD)/img/cache_data.bin $(BUILD)/img/cache_probe.bin
.PHONY: system atomic atomic-unit old-model ooo-model cache-unit axi-unit
ISA := ../../am-kernels/tests/riscv-tests/isa
UA := lrsc $(foreach op,add and max maxu min minu or swap xor,amo$(op)_w amo$(op)_d)
atomic priv sv39: atomic-unit $(BUILD)/img/atomic_probe.bin $(BUILD)/img/atomic_jobs.bin \
        $(addprefix $(BUILD)/img/ua_,$(addsuffix .bin,$(UA)))
system atomic priv sv39: cache-unit axi-unit old-model ooo-model $(P2_IMAGES)
	python3 -B system/run.py --build $(BUILD) $(if $(filter-out system,$@),--$@)

.PHONY: priv priv-unit
PRIV_CC := $(CROSS)gcc -march=rv64ima_zicsr_zifencei -mabi=lp64 -fno-pic -mno-relax \
           -nostdlib -static -Wl,--build-id=none,-Ttext=0x30000000,-Tdata=0x0f000000
PRIV_TESTS := m1_p5_priv m1_p5_tvm_tsr m1_p6_atomic priv_faults
priv sv39: priv-unit $(addprefix $(BUILD)/img/,$(addsuffix .bin,$(PRIV_TESTS)))
.PHONY: sv39 sv39-unit ptw-unit
sv39: sv39-unit $(BUILD)/img/sv39.bin $(BUILD)/img/sv39_alias.bin $(BUILD)/img/sv39_faults.bin
sv39-unit: ptw-unit
ptw-unit: sim/sv39_ptw_tb.sv rtl/ooo_sv39.sv rtl/ooo_ram_map.sv
	@mkdir -p $(BUILD)/sv39
	iverilog -g2012 -s sv39_ptw_tb -o $(BUILD)/sv39/ptw_tb $^
	vvp $(BUILD)/sv39/ptw_tb

$(BUILD)/img/sv39_alias.bin: system/sv39.S Makefile
	@mkdir -p $(@D)
	$(PRIV_CC) -DSV39_ALIAS -o $@.elf $<
	$(CROSS)objcopy -O binary -j .text $@.elf $@
$(BUILD)/img/priv_faults.bin $(BUILD)/img/sv39.bin $(BUILD)/img/sv39_faults.bin: $(BUILD)/img/%.bin: system/%.S Makefile
	@mkdir -p $(@D)
	$(PRIV_CC) -o $@.elf $<
	$(CROSS)objcopy -O binary -j .text $@.elf $@
$(BUILD)/img/m1_%.bin: ../../nemu/tests/m1_%.S Makefile
	@mkdir -p $(@D)
	$(PRIV_CC) -o $@.elf $<
	$(CROSS)objcopy -O binary -j .data $@.elf $@.data
	python3 -c 'import sys; sys.exit(any(open(sys.argv[1],"rb").read()))' $@.data
	$(CROSS)objcopy -O binary -j .text $@.elf $@

priv-unit sv39-unit: %-unit: $(RTL) sim/%_irq.S sim/%_irq_tb.sv
	@mkdir -p $(BUILD)/$*
	$(PRIV_CC) -o $(BUILD)/$*/$*_irq.elf sim/$*_irq.S
	$(CROSS)objcopy -O binary -j .text $(BUILD)/$*/$*_irq.elf $(BUILD)/$*/$*_irq.bin
	cd $(BUILD)/$* && od -An -v -tx4 -w4 --endian=little $*_irq.bin >$*_irq.hex
	iverilog -g2012 -s $*_irq_tb -o $(BUILD)/$*/irq_tb sim/$*_irq_tb.sv $(RTL)
	cd $(BUILD)/$* && vvp irq_tb

atomic-unit: $(RTL) sim/atomic_tb.sv
	@mkdir -p $(BUILD)/p3
	iverilog -g2012 -s atomic_tb -o $(BUILD)/p3/atomic_tb sim/atomic_tb.sv $(RTL)
	vvp $(BUILD)/p3/atomic_tb

$(BUILD)/img/atomic_probe.bin: system/atomic_probe.S Makefile
$(BUILD)/img/atomic_jobs.bin: system/atomic_jobs.c Makefile
$(BUILD)/img/atomic_probe.bin $(BUILD)/img/atomic_jobs.bin:
	@mkdir -p $(@D)
	$(CROSS)gcc -march=rv64ima -mabi=lp64 -O2 -ffreestanding -nostdlib -static \
	  -Wl,--build-id=none,-Ttext=0x30000000 -o $@.elf $<
	$(CROSS)objcopy -O binary -j .text $@.elf $@
	$(CROSS)objdump -d $@.elf > $@.dis

# Use the unmodified rv64ua test bodies with a bare entry/exit header.
# Their .data and .bss contain only zeros, as in the model at reset.
$(BUILD)/img/ua_%.bin: $(ISA)/rv64ua/%.S $(ISA)/macros/scalar/test_macros.h system/riscv_test.h Makefile
	@mkdir -p $(@D)
	$(CROSS)gcc -march=rv64ima -mabi=lp64 -nostdlib -static -fno-pic -mno-relax \
	  -Isystem -I$(ISA)/macros/scalar -Wl,--build-id=none,-Ttext=0x30000000,-Tdata=0x0f000000 -o $@.elf $<
	$(CROSS)objcopy -O binary -j .data $@.elf $@.data
	python3 -c 'import sys; sys.exit(any(open(sys.argv[1],"rb").read()))' $@.data
	$(CROSS)objcopy -O binary -j .text $@.elf $@

$(P2)/old_soc.v: $(SOC) Makefile
	@mkdir -p $(@D)
	awk '/\.I_pc_ready\(cpu_pc_ready\)/{a++; print "        .I_pc_ready(cpu_pc_ready && cpu_pc != 0),"; next} \
	     /\.I_cpu_pc_valid\(cpu_pc_valid\)/{b++; print "        .I_cpu_pc_valid(cpu_pc_valid && cpu_pc != 0),"; next} \
	     {print} END{exit a!=1 || b!=1}' $< > $@
# The original CLINT resets mtimecmp to zero. Allow the verification shell
# to disconnect its asserted line only for comparisons to the device-free REF.
$(P2)/adapter.v: $(P2)/old_soc.v
	awk '/^module ysyx_22040750\(/{a++; print; print "    input wire test_clint,"; next} \
	     /^[[:space:]]*ysyx_22040750_cpu_core cpu_core_e\(/{n++; sub(/ysyx_22040750_cpu_core/, "ooo_cache_core")} \
	     /\.I_mtip\(cpu_mtip\)/{b++; sub(/cpu_mtip/, "cpu_mtip \\&\\& test_clint")} \
	     {print} END{exit a!=1 || b!=1 || n!=1}' $< > $@

$(P2)/ooo_soc.v: $(P2)/adapter.v system/wide_soc.py
	python3 -B system/wide_soc.py $< $@
old-model: $(P2)/old_soc.v
old-model: SOURCES := $(P2)/old_soc.v
ooo-model: SOURCES := -DP2_OOO $(FETCH_DEFS) $(P2)/ooo_soc.v $(CORE)
ooo-model: $(P2)/ooo_soc.v
old-model ooo-model: %-model: system/p2_top.sv system/tb_system.cpp system/axi.h system/observe.h platform/uart.h
	@mkdir -p $(P2)
	verilator --cc --exe --build -j $(JOBS) --top-module p2_top --assert \
	  --Mdir $(P2)/$* --timescale 1ns/1ns --no-timing -Wno-fatal -Wno-DECLFILENAME \
	  -CFLAGS "-std=c++17 -I$(abspath ../verif)" $(SOURCES) system/p2_top.sv $(abspath system/tb_system.cpp)

.PHONY: ipc
ipc: old-model ooo-model
	python3 -B system/ipc.py --build $(BUILD) --width $(if $(filter serial,$(FETCH)),1,$(WIDTH))

.PHONY: wide wide-unit wide-flat
wide-unit: $(RTL) sim/wide_tb.sv
	@mkdir -p $(OUT)
	iverilog -g2012 -s wide_tb -o $(OUT)/wide_tb sim/wide_tb.sv $(RTL)
	vvp $(OUT)/wide_tb

wide-flat: $(RTL) $(IMAGES) sim/tb.cpp sim/reference.h ../verif/tb_signatures.h
	@mkdir -p $(OUT)
	verilator $(VFLAGS) -GROB_DEPTH=8 -GPRIVILEGED=0 --cc --exe --build -j $(JOBS) --Mdir $(OUT)/wide \
	  -CFLAGS "-std=c++17 -I$(abspath ../verif) -DROB_DEPTH=8" $(RTL) $(abspath sim/tb.cpp)
	$(OUT)/wide/Vooo_core $(BUILD)/img --wide

wide: ooo-model wide-unit wide-flat
	python3 -B system/wide_cases.py --build $(BUILD)

.PHONY: fetch-unit
cache-unit: fetch-unit
fetch-unit: $(RTL) rtl/ooo_cache_core.sv sim/cache_tb.sv sim/fetch_tb.sv
	@mkdir -p $(P2)
	@set -e; for tb in cache_tb fetch_tb; do for cfg in 0 1; do \
	  echo "$$tb PIPE_FETCH=$$cfg"; \
	  iverilog -g2012 -s $$tb -P$$tb.PIPE_FETCH=$$cfg -o $(P2)/$$tb-$$cfg \
	    sim/$$tb.sv rtl/ooo_cache_core.sv $(RTL); \
	  vvp $(P2)/$$tb-$$cfg; \
	done; done
	iverilog -g2012 -s wide_fetch_tb -o $(P2)/wide_fetch_tb sim/fetch_tb.sv rtl/ooo_cache_core.sv $(RTL)
	vvp $(P2)/wide_fetch_tb

axi-unit: system/axi_test.cpp system/axi.h platform/uart.h ../verif/tb_signatures.h
	@mkdir -p $(P2)
	$(CXX) -std=c++17 -Wall -Wextra -Werror -I../verif $< -o $(P2)/axi_test
	$(P2)/axi_test

# Isolated OpenSBI firmware profile. Reuse the existing P8 images read-only.
BOARD := $(BUILD)/platform
FW_DIR ?= ../verif/build/linux-boot/nemu-p8/opensbi/platform/generic/firmware
.PHONY: platform platform-model platform-images platform-unit
platform: platform-model platform-images platform-unit
	python3 -B platform/run.py --board $(BOARD) --firmware $(FW_DIR)

platform-unit: platform/uart_test.cpp platform/uart.h system/axi.h ../verif/tb_signatures.h
	@mkdir -p $(BOARD)
	$(CXX) -std=c++17 -Wall -Wextra -Werror -I../verif -Isystem $< -o $(BOARD)/uart_test
	$(BOARD)/uart_test

platform-images: $(BOARD)/boot.bin $(BOARD)/probe.bin $(BOARD)/bounds.bin $(BOARD)/translated.bin $(BOARD)/ooo.dtb
$(BOARD)/%.bin: platform/%.S Makefile
	@mkdir -p $(@D)
	$(CROSS)gcc -march=rv64ima_zicsr_zifencei -mabi=lp64 -fno-pic -mno-relax \
	  -nostdlib -static -Wl,--build-id=none,-Ttext=$(if $(filter probe,$*),0x80200000,0x30000000) -o $@.elf $<
	$(CROSS)objcopy -O binary -j .text $@.elf $@
	$(CROSS)objdump -d $@.elf > $@.dis
$(BOARD)/ooo.dtb: platform/ooo.dts.S Makefile
	@mkdir -p $(@D)
	dtc -I dts -O dtb -p 32768 -o $@ $<
$(BOARD)/soc.v: $(P2)/ooo_soc.v platform/soc.py
	@mkdir -p $(@D)
	python3 -B platform/soc.py $< $@
platform-model: $(BOARD)/soc.v $(CORE) system/p2_top.sv system/axi.h system/observe.h platform/model.cpp platform/uart.h
	verilator --cc --exe --build -j $(JOBS) --top-module p2_top --assert \
	  --Mdir $(BOARD)/obj --timescale 1ns/1ns --no-timing -Wno-fatal -Wno-DECLFILENAME \
	  -CFLAGS "-std=c++17 -I$(abspath ../verif) -I$(abspath system)" -DP2_OOO -DOOO_PLATFORM $(FETCH_DEFS) \
	  $(BOARD)/soc.v $(CORE) system/p2_top.sv $(abspath platform/model.cpp)

# Linux shares the DTB and peripherals, with one timer tick per 500 core cycles.
P8 ?= ../verif/build
.PHONY: linux-model linux-unit time-unit linux
time-unit: rtl/ooo_priv.sv sim/time_tb.sv
	@mkdir -p $(BOARD)
	iverilog -g2012 -s time_tb -o $(BOARD)/time_tb $^
	vvp $(BOARD)/time_tb
	iverilog -g2012 -DOOO_EXTERNAL_TIME -s time_tb -o $(BOARD)/external_time_tb $^
	vvp $(BOARD)/external_time_tb
linux-unit: time-unit platform-unit $(BOARD)/boot.bin $(BOARD)/ooo.dtb
	python3 -B platform/linux_images_test.py --board $(BOARD) --firmware $(FW_DIR) --p8 $(P8)
	python3 -B platform/linux_console_test.py
$(BOARD)/linux-soc.v: $(P2)/ooo_soc.v platform/soc.py
	@mkdir -p $(@D)
	python3 -B platform/soc.py $< $@ --linux
linux-model: $(BOARD)/linux-soc.v $(CORE) system/p2_top.sv system/axi.h system/observe.h platform/linux.cpp platform/uart.h
	verilator --cc --exe --build -j $(JOBS) --top-module p2_top --assert \
	  -MAKEFLAGS "OPT_FAST=-O3" --Mdir $(BOARD)/linux-obj --timescale 1ns/1ns --no-timing -Wno-fatal -Wno-DECLFILENAME \
	  -CFLAGS "-std=c++17 -I$(abspath ../verif) -I$(abspath system)" -DP2_OOO -DOOO_PLATFORM $(FETCH_DEFS) \
	  -DOOO_EXTERNAL_TIME $(BOARD)/linux-soc.v $(CORE) system/p2_top.sv $(abspath platform/linux.cpp)
linux: linux-model linux-unit
	python3 -B platform/linux_run.py --board $(BOARD) --firmware $(FW_DIR) --p8 $(P8)
