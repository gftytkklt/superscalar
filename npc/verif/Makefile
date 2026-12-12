# ---------------------------------------------------------------------------
# Standalone RTL micro-verification for npc/vsrc/ysyx_22040750.v
#
# The CPU core is compiled by Verilator together with tb_main.cpp (a tiny
# AXI4-slave memory model + clock/reset harness) and booted from a binary
# image at 0x30000000 (PC reset 0x2ffffffc, snpc = pc+4 does the boot jump).
#
# 依赖完整性：每个构建产物都带一个"依赖指纹"文件(.deps_*)。
#   - 源文件内容变化  -> md5 变 -> 指纹更新 -> 产物重建；
#   - 断言文件增删    -> 文件清单变化 -> 指纹更新 -> 产物重建
#     （普通 mtime 比较感知不到"删除"，这是靠指纹清单兜底的）
# 杜绝"改了源码却拿旧模型跑出新结论"。修改 RTL 后直接跑任意目标即可，
# 不需要手动 clean。
#
# Usage:
#   make                 build the model, then run every tests/*.S
#   make run  T=bug2_csr run a single test
#   make fst  T=bug2_csr run a single test and keep its waveform
#   make ptest T=pmem_stress 主存模式(0x80000000 boot)：验证可缓存区 icache/dcache
#   make pfst  T=pmem_stress 主存模式并保留波形
#   make assert          阶段2断言回归（关 bug1 检查，聚焦 bug2/bug3）
#   make assert-cache    阶段2断言回归（含 bug1：cache 旁路检查全开）
#   make formal          阶段2形式化（sby + yosys + z3/boolector，BMC 与 cover）
#   make clean
# ---------------------------------------------------------------------------

BUILD    := build
VJOBS    ?= 4
OBJ      := $(BUILD)/obj_dir
AOBJ     := $(BUILD)/obj_dirA
AOBJ2    := $(BUILD)/obj_dirA2
POBJ     := $(BUILD)/obj_dirP# 主存模式(0x80000000 boot)模型目录
IMG      := $(BUILD)/img
MODEL    := $(OBJ)/Vnpc
PMODEL   := $(POBJ)/VnpcP
AMODEL   := $(AOBJ)/VnpcA     # 断言模型（含全部检查）
CMODEL   := $(AOBJ2)/VnpcA    # 断言模型（关掉 cache 旁路检查，聚焦 CSR/除零断言）
RTL      := ../vsrc/ysyx_22040750.v
LDS      := ../scripts/linker-soc.ld
XC       := riscv64-linux-gnu
ASSERTS  := $(wildcard assert/*.sv)
SBYS     := $(wildcard formal/*.sby)
VTRIM    := $(BUILD)/vsrc_fm.v        # 供 yosys/sby 解析的裁剪版 RTL

DEPS_MODEL  := tb_main.cpp tb_signatures.h $(RTL)
DEPS_AMODEL := $(DEPS_MODEL) $(ASSERTS)
STAMP_MODEL  := $(BUILD)/.deps_model
STAMP_AMODEL := $(BUILD)/.deps_amodel
STAMP_CMODEL := $(BUILD)/.deps_cmodel
STAMP_VTRIM  := $(BUILD)/.deps_vtrim

CFLAGS  += -fno-pic -march=rv64g -mcmodel=medany -O0 -nostdlib
LDFLAGS := -melf64lriscv -T $(LDS) \
           --defsym=_pmem_start=0x30000000 --defsym=_entry_offset=0x0 \
           --defsym=_sram_start=0x0f000000 --defsym=_stack_offt=0x2000

# 固定回归清单，拒绝缺项、空集或命令行覆盖后不完整的 PASS。
REQUIRED_TESTS := bug2_csr bug3_div bug4_fencei cache_data cache_region fencei_cache \
                  fencei_pipeline inst_misaligned lduse_fwd mret_status partial_store \
                  pmem_stress psram_burst residual_mret shift_fwd
REQUIRED_ASSERTS := axi_crossbar axi_protocol cache_bypass csr_hazard csr_intr dcache_write \
                    div_zero ex_mem hazard_forward mdu_pair pc_fetch slave_crossbar
REQUIRED_FORMAL := axiburst div icache pipeline
SOURCES := $(wildcard tests/*.S)
TESTS   := $(basename $(notdir $(SOURCES)))
BINS    := $(patsubst tests/%.S,$(IMG)/%.bin,$(SOURCES))
T       ?= $(firstword $(TESTS))

# 指纹生成：清单+md5。与旧内容一致则不落盘（保持 mtime，避免无谓重建），
# 有差异才替换 —— 之后下游目标因指纹变新而重建。
# $(1)=stamp 路径, $(2)=依赖列表, $(3)=工具列表, $(4)=附加变量
MODEL_TOOLS := verilator $(CXX)
IMAGE_TOOLS := $(XC)-gcc $(XC)-ld $(XC)-objcopy
IMAGE_FLAGS := CFLAGS=$(CFLAGS) LDFLAGS=$(LDFLAGS)
define deps_stamp
	@mkdir -p $(BUILD)
	@set -e; { echo "# auto deps fingerprint"; \
	   printf '%s\n' '$(strip $(4))'; \
	   for t in $(strip $(3)); do command -v "$$t"; "$$t" --version; done; \
	   md5sum Makefile $(strip $(2)); } > $(1).tmp
	@if cmp -s $(1) $(1).tmp; then rm -f $(1).tmp; else mv -f $(1).tmp $(1); fi
endef

.PHONY: all run fst ptest pfst pboot assert assert-cache axiburst formal bins clean FORCE \
        check-tests check-asserts check-formal
.DEFAULT_GOAL := all
.DELETE_ON_ERROR:
FORCE: ;

check-tests:
	@test "$(sort $(TESTS))" = "$(sort $(REQUIRED_TESTS))" && \
	 test "$(words $(TESTS))" = "$(words $(REQUIRED_TESTS))" && \
	 test "$(sort $(SOURCES))" = "$(sort $(addprefix tests/,$(addsuffix .S,$(REQUIRED_TESTS))))" || \
	 { echo "ERROR: incomplete or unregistered tests: $(TESTS)" >&2; exit 1; }

check-asserts:
	@test "$(sort $(ASSERTS))" = "$(sort $(addprefix assert/,$(addsuffix _check.sv,$(REQUIRED_ASSERTS))))" || \
	 { echo "ERROR: assertion source list mismatch: $(ASSERTS)" >&2; exit 1; }

check-formal:
	@test "$(sort $(SBYS))" = "$(sort $(addprefix formal/,$(addsuffix .sby,$(REQUIRED_FORMAL))))" || \
	 { echo "ERROR: formal config list mismatch: $(SBYS)" >&2; exit 1; }

all: check-tests $(MODEL) $(BINS)
	@set -e; for n in $(TESTS); do echo "== $$n =="; $(MODEL) $(IMG)/$$n.bin; done

run: $(MODEL) $(IMG)/$(T).bin
	$(MODEL) $(IMG)/$(T).bin

fst: $(MODEL) $(IMG)/$(T).bin
	$(MODEL) $(IMG)/$(T).bin $(BUILD)/$(T).fst

# ---- 主存模式（0x80000000 boot）：验证可缓存区 icache/dcache ----
ptest: $(PMODEL) $(IMG)/$(T).bin
	$(PMODEL) $(IMG)/$(T).bin

pfst: $(PMODEL) $(IMG)/$(T).bin
	$(PMODEL) $(IMG)/$(T).bin $(BUILD)/$(T).fst

bins: check-tests $(BINS)

$(BUILD)/.deps_bins: FORCE $(SOURCES) $(LDS)
	$(call deps_stamp,$@,$(SOURCES) $(LDS),$(IMAGE_TOOLS),$(IMAGE_FLAGS))

$(IMG)/%.bin: tests/%.S $(LDS) $(BUILD)/.deps_bins
	mkdir -p $(OBJ) $(IMG)
	$(XC)-gcc $(CFLAGS) -c $< -o $(OBJ)/$*.o
	$(XC)-ld $(LDFLAGS) $(OBJ)/$*.o -o $(OBJ)/$*.elf
	$(XC)-objcopy -O binary -j .text $(OBJ)/$*.elf $@

# ---- 常规模型 --------------------------------------------------------------
$(MODEL): $(DEPS_MODEL) $(STAMP_MODEL)
	mkdir -p $(OBJ)
	verilator --binary --trace-fst -O3 -j $(VJOBS) -Wno-fatal -Wno-DECLFILENAME \
		-Mdir $(OBJ) --top-module ysyx_22040750 --timescale 1ns/1ns --no-timing \
		-o Vnpc $(RTL) tb_main.cpp

$(STAMP_MODEL): $(DEPS_MODEL) FORCE
	$(call deps_stamp,$@,$(DEPS_MODEL),$(MODEL_TOOLS))

# ---- 主存模式模型（NPC_PMEM_BOOT：PC 复位 0x80000000，映像入 pmem）-----
# 注意：这个 bin 是 flash 链接产物，仅用于"代码段内容"；pmem 模式把整段
# .text 装到 0x80000000。数据/链接基址差异由测试程序自身控制在 0x80000000。
$(BUILD)/.deps_pmodel: $(DEPS_MODEL) FORCE
	$(call deps_stamp,$@,$(DEPS_MODEL),$(MODEL_TOOLS))

$(PMODEL): $(DEPS_MODEL) $(BUILD)/.deps_pmodel
	mkdir -p $(POBJ)
	verilator --binary --trace-fst -O3 -j $(VJOBS) -Wno-fatal -Wno-DECLFILENAME \
		+define+NPC_PMEM_BOOT \
		-Mdir $(POBJ) --top-module ysyx_22040750 --timescale 1ns/1ns --no-timing \
		-o VnpcP $(RTL) tb_main.cpp -CFLAGS -DNPC_PMEM_BOOT

# ---- S3: mem-test 经 bootloader 加载到 SRAM 运行(测试 PSRAM 访存) ----
# 流程: flash 0x30000000 放 bootloader(entry), 程序 .text LMA 紧跟 flash、VMA=SRAM。
#   CPU 复位 -> flash bootloader XIP -> 搬运程序到 SRAM -> 跳 SRAM 执行 mem-test
#   (mem-test 访存目标为 PSRAM 0x80000000, 验证 dcache/axiburst 通路)。
PB_BOOT := boot/boot.S
PB_TEST := boot/psram_memtest.S
PB_LD   := ../scripts/linker-sram.ld
PB_OBJ  := $(BUILD)/obj_pboot
PB_N    ?= 0x100
pboot: $(MODEL) $(PB_OBJ)/memtest.bin
	$(MODEL) $(PB_OBJ)/memtest.bin

$(PB_OBJ)/memtest.bin: $(PB_BOOT) $(PB_TEST) $(PB_LD) $(BUILD)/.deps_pboot
	mkdir -p $(PB_OBJ)
	$(XC)-gcc $(CFLAGS) -c $(PB_BOOT) -o $(PB_OBJ)/boot.o
	$(XC)-gcc $(CFLAGS) -DN_BYTES=$(PB_N) -c $(PB_TEST) -o $(PB_OBJ)/memtest.o
	$(XC)-ld -melf64lriscv -T $(PB_LD) $(PB_OBJ)/boot.o $(PB_OBJ)/memtest.o -o $(PB_OBJ)/memtest.elf
	$(XC)-objcopy -O binary $(PB_OBJ)/memtest.elf $(PB_OBJ)/memtest.bin

# PB_N 变化触发 pboot 重编（避免旧产物）
$(BUILD)/.deps_pboot: FORCE $(PB_BOOT) $(PB_TEST) $(PB_LD)
	@python3 -c 'import sys; n=int(sys.argv[1],0); sys.exit(0 if 0<n<=0x400000 and n%8==0 else "PB_N must be a multiple of 8 in [8,4194304]")' '$(PB_N)'
	$(call deps_stamp,$@,$(PB_BOOT) $(PB_TEST) $(PB_LD),$(IMAGE_TOOLS),$(IMAGE_FLAGS) PB_N=$(PB_N))

# ---- 仿真期断言（Verilator --assert + bind）--------------------------------
# assert 关闭 cache 旁路检查，assert-cache 启用全部检查。
assert: check-tests check-asserts $(CMODEL) $(BINS)
	@fail=0; \
	for n in $(TESTS); do \
	  $(CMODEL) $(IMG)/$$n.bin > $(BUILD)/assert_$$n.log 2>&1; \
	  if [ $$? -eq 0 ]; then echo "PASS $$n"; \
	  else echo "FAIL $$n"; fail=1; \
	       grep -m3 -E "%Error|SIGNATURE|TIMEOUT" $(BUILD)/assert_$$n.log; fi; \
	done; \
	exit $$fail

assert-cache: check-tests check-asserts $(AMODEL) $(BINS)
	@fail=0; \
	for n in $(TESTS); do \
	  $(AMODEL) $(IMG)/$$n.bin > $(BUILD)/assertc_$$n.log 2>&1; \
	  if [ $$? -eq 0 ]; then echo "PASS $$n"; \
	  else echo "FAIL $$n"; fail=1; \
	       grep -m3 -E "%Error|SIGNATURE|TIMEOUT" $(BUILD)/assertc_$$n.log; fi; \
	done; \
	exit $$fail

$(AMODEL): $(DEPS_AMODEL) $(STAMP_AMODEL)
	mkdir -p $(AOBJ)
	verilator --binary --assert --trace-fst -O1 -j $(VJOBS) -Wno-fatal -Wno-DECLFILENAME \
		-Mdir $(AOBJ) --top-module ysyx_22040750 --timescale 1ns/1ns --no-timing \
		-o VnpcA $(RTL) $(ASSERTS) tb_main.cpp

$(STAMP_AMODEL): $(DEPS_AMODEL) FORCE
	$(call deps_stamp,$@,$(DEPS_AMODEL),$(MODEL_TOOLS))

$(CMODEL): $(DEPS_AMODEL) $(STAMP_CMODEL)
	mkdir -p $(AOBJ2)
	verilator --binary --assert --trace-fst -O1 -j $(VJOBS) -Wno-fatal -Wno-DECLFILENAME \
		+define+CACHE_CHECK_OFF \
		-Mdir $(AOBJ2) --top-module ysyx_22040750 --timescale 1ns/1ns --no-timing \
		-o VnpcA $(RTL) $(ASSERTS) tb_main.cpp

$(STAMP_CMODEL): $(DEPS_AMODEL) FORCE
	$(call deps_stamp,$@,$(DEPS_AMODEL),$(MODEL_TOOLS))

# ---- S1：axiburst2xxx 模块级定向验证（独立 tb）---------------------------
ABURST_OBJ   := $(BUILD)/obj_dir_ab
ABURST_MODEL := $(ABURST_OBJ)/Vaxiburst

axiburst: $(ABURST_MODEL)
	$(ABURST_MODEL)

$(BUILD)/.deps_aburst: tb_axiburst.cpp $(RTL) FORCE
	$(call deps_stamp,$@,tb_axiburst.cpp $(RTL),$(MODEL_TOOLS))

$(ABURST_MODEL): tb_axiburst.cpp $(RTL) $(BUILD)/.deps_aburst
	mkdir -p $(ABURST_OBJ)
	verilator --build -cc -O3 -j $(VJOBS) -Wno-fatal -Wno-DECLFILENAME --noassert --trace-fst \
		-Mdir $(ABURST_OBJ) --top-module ysyx_22040750_axiburst2xxx --timescale 1ns/1ns --no-timing \
		--exe -o $(abspath $(ABURST_MODEL)) $(RTL) tb_axiburst.cpp

# 每次独立保留 BMC / cover 结果，不清理 formal/ 下用户已有工作目录。
formal: check-formal $(SBYS) $(VTRIM)
	@set -e; out=$$(mktemp -d "$(abspath $(BUILD))/formal.XXXXXX"); \
	echo "Formal output: $$out"; cd formal; \
	for f in $(notdir $(SBYS)); do \
	  for mode in bmc cover; do \
	    name=$$(basename "$$f" .sby)-$$mode; \
	    sed -e 's|^\.\./build/vsrc_fm.v$$|$(abspath $(VTRIM))|' \
	        -e "s/^mode bmc$$/mode $$mode/" "$$f" > "$$out/$$name.sby"; \
	    grep -qx "mode $$mode" "$$out/$$name.sby"; \
	    sby -d "$$out/$$name" "$$out/$$name.sby"; \
	  done; \
	done

$(VTRIM): formal/trim_rtl.py $(RTL) $(STAMP_VTRIM)
	mkdir -p $(BUILD)
	python3 formal/trim_rtl.py $(abspath $(RTL)) $(abspath $(VTRIM))

$(STAMP_VTRIM): formal/trim_rtl.py $(RTL) FORCE
	$(call deps_stamp,$@,formal/trim_rtl.py $(RTL),python3)

clean:
	rm -rf $(BUILD)
