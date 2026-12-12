# 裸核回归证据摘录

2026-12-12。返回[修复说明与复测入口](../README.md)。本页截取最终完整运行的时标、检查器输出和负控摘要，省略大段 AXI 逐拍日志与临时目录前缀。重新运行会产生不同的目录、运行耗时和日志哈希。下列哈希仅供核对原始副本。

## 正常程序

每个 flash/PMEM 终态均为签名 MATCH、模型 PASS。两个断言列来自最初的正向批次汇总，未使用后续注入覆盖的单例文件。时标含复位。

| 程序 | flash t | PMEM t | assert | assert-cache |
|---|---:|---:|---|---|
| bug2_csr | 112 | 112 | PASS | PASS |
| bug3_div | 374 | 374 | PASS | PASS |
| bug4_fencei | 238 | 238 | PASS | PASS |
| cache_data | 229 | 229 | PASS | PASS |
| cache_region | 988 | 988 | PASS | PASS |
| fencei_cache | 491 | 491 | PASS | PASS |
| fencei_pipeline | 702 | 702 | PASS | PASS |
| inst_misaligned | 343 | 343 | PASS | PASS |
| lduse_fwd | 810 | 810 | PASS | PASS |
| mret_status | 590 | 590 | PASS | PASS |
| partial_store | 782 | 782 | PASS | PASS |
| pmem_stress | 52408 | 52408 | PASS | PASS |
| psram_burst | 504 | 504 | PASS | PASS |
| residual_mret | 114 | 114 | PASS | PASS |
| shift_fwd | 101 | 101 | PASS | PASS |

## 正向求解与故意错判

下列 cover 次序由求解器决定。任务、源文件、位置和深度取自 SBY 输出。

```text
axiburst-bmc DONE (PASS, rc=0)
props_axiburst.sv:179.46-180.42 ($cover$props_axiburst.sv:179$4140) in step 5.
props_axiburst.sv:186.43-186.56 ($cover$props_axiburst.sv:186$4141) in step 26.
axiburst-cover DONE (PASS, rc=0)
div-bmc DONE (PASS, rc=0)
props_div.sv:67.32-68.34 ($cover$props_div.sv:67$4138) in step 67.
div-cover DONE (PASS, rc=0)
icache-bmc DONE (PASS, rc=0)
props_icache.sv:174.34-175.46 ($cover$props_icache.sv:174$4282) in step 5.
props_icache.sv:173.37-174.33 ($cover$props_icache.sv:173$4281) in step 13.
icache-cover DONE (PASS, rc=0)
pipeline-bmc DONE (PASS, rc=0)
props_pipeline.sv:341.51-342.39 ($cover$props_pipeline.sv:341$4501) in step 9.
props_pipeline.sv:345.50-346.27 ($cover$props_pipeline.sv:345$4505) in step 9.
props_pipeline.sv:346.28-347.25 ($cover$props_pipeline.sv:346$4506) in step 10.
props_pipeline.sv:343.30-344.27 ($cover$props_pipeline.sv:343$4503) in step 10.
props_pipeline.sv:347.26-348.24 ($cover$props_pipeline.sv:347$4507) in step 10.
props_pipeline.sv:342.40-343.29 ($cover$props_pipeline.sv:342$4502) in step 11.
props_pipeline.sv:344.28-345.49 ($cover$props_pipeline.sv:344$4504) in step 11.
pipeline-cover DONE (PASS, rc=0)
注入后 failed assertion pipeline_equiv.$assert$props_pipeline.sv:335$4499 at props_pipeline.sv:335.36-336.31 step 9
```

## 失败路径与边界

```text
fail-run  [SIGNATURE] inst_misaligned wrote failure slot +16
fail-a0  [SIGNATURE] inst_misaligned missing or nonzero a0
no-store-bug3_div  [SIGNATURE] bug3_div +24 width=8 expected=0000000000000000 got=0000000000000000 written=0
wrong-value  [SIGNATURE] cache_data +8 width=8 expected=00000000aabbccdd got=00000000aabbccdc written=1
bad-assert  [0] %Error: div_zero_check.sv:26: Assertion failed in TOP.ysyx_22040750.cpu_core_e.alu_e.gpr_alu_e.radix2_div_e.u_div: DIV-zero: quotient=ffffffffffffffff, expected -1(0xff..f)
unmapped  [TB] unmapped memory address 0x50000000
bridge-early  [FAIL] RLAST at beat 0: expected 0, got 0
bridge-late  [FAIL] RLAST at beat 3: expected 1, got 1
bridge-missing    [FAIL] t=1007 T1 read burst completes
bridge-range  [FAIL] mock address out of range: 80100000
t=71        A  addr=0x2ff00000 size=3 strb=0x00 data=0x00000000
t=72        A  addr=0x30120000 size=2 strb=0x00 data=0x00000000
t=88        A  addr=0x30fffff8 size=2 strb=0x00 data=0x00000000
[TB] unmapped memory address 0x31000000
BOUNDARY OK
[519] %Error: dcache_write_check.sv:37: Assertion failed in top.mon: DCACHE: B response pending >256 cycles state=0000 aw=0 wb=0
```

## 逐组返回值

脚本退出 0。29 组预期成功，40 组预期失败，均符合预期。文件名按脚本中的日志标签定位。

```text
all rc=0 expected=success
assert rc=0 expected=success
assert-cache rc=0 expected=success
ptest-bug2_csr rc=0 expected=success
ptest-bug3_div rc=0 expected=success
ptest-bug4_fencei rc=0 expected=success
ptest-cache_data rc=0 expected=success
ptest-cache_region rc=0 expected=success
ptest-fencei_cache rc=0 expected=success
ptest-fencei_pipeline rc=0 expected=success
ptest-inst_misaligned rc=0 expected=success
ptest-lduse_fwd rc=0 expected=success
ptest-mret_status rc=0 expected=success
ptest-partial_store rc=0 expected=success
ptest-pmem_stress rc=0 expected=success
ptest-psram_burst rc=0 expected=success
ptest-residual_mret rc=0 expected=success
ptest-shift_fwd rc=0 expected=success
axiburst rc=0 expected=success
pboot rc=0 expected=success
pboot-small rc=0 expected=success
bad-size-0 rc=2 expected=failure
bad-size-7 rc=2 expected=failure
bad-size-4194312 rc=2 expected=failure
empty-set rc=2 expected=failure
empty-assert rc=2 expected=failure
empty-formal rc=2 expected=failure
timeout rc=2 expected=failure
bad-timeout rc=2 expected=failure
old-mtime rc=0 expected=success
image-0 rc=1 expected=failure
image-120000 rc=0 expected=success
image-120001 rc=0 expected=success
image-200000 rc=0 expected=success
image-200001 rc=1 expected=failure
unknown rc=1 expected=failure
build-no-store rc=0 expected=success
no-store-bug2_csr rc=1 expected=failure
no-store-bug3_div rc=1 expected=failure
no-store-bug4_fencei rc=1 expected=failure
no-store-cache_data rc=1 expected=failure
no-store-cache_region rc=1 expected=failure
no-store-fencei_cache rc=1 expected=failure
no-store-fencei_pipeline rc=1 expected=failure
no-store-inst_misaligned rc=1 expected=failure
no-store-lduse_fwd rc=1 expected=failure
no-store-mret_status rc=1 expected=failure
no-store-partial_store rc=1 expected=failure
no-store-pmem_stress rc=1 expected=failure
no-store-psram_burst rc=1 expected=failure
no-store-residual_mret rc=1 expected=failure
no-store-shift_fwd rc=1 expected=failure
fail-all rc=2 expected=failure
fail-run rc=2 expected=failure
fail-ptest rc=2 expected=failure
fail-assert rc=2 expected=failure
fail-assert-cache rc=2 expected=failure
fail-a0 rc=2 expected=failure
wrong-value rc=2 expected=failure
unmapped rc=2 expected=failure
bridge-early rc=2 expected=failure
bridge-late rc=2 expected=failure
bridge-missing rc=2 expected=failure
bridge-range rc=2 expected=failure
bridge-restore rc=0 expected=success
bad-assert rc=2 expected=failure
assert-restore rc=0 expected=success
formal rc=0 expected=success
bad-formal rc=2 expected=failure
PASS 69 controls
```

## SHA-256

源清单取实际工作区的文件内容。脚本只在临时副本向 linker-soc.ld 追加注释检查依赖，以下为注入前版本。日志和裁剪件取本次运行输出。

```text
176c6639cdbd0413535d4e489999891bd1956b06483ee690392a2f4ad8305531  ../vsrc/ysyx_22040750.v
bb68b7e208b6606b93c07385b080195f665f90395cb246218a148fb9acebdb90  ../scripts/linker-soc.ld
6dd9cc850791174e5fa8fcc0de7aa1e3b5a0798be6686f7a4eb3f743425e1d0e  ../scripts/linker-sram.ld
789f95dcf7268ab8b62654f71e056b7117c020e23240c1590ec3921f622d0319  Makefile
5c9422cd056309d99e24a0d61fc490ab2fb0b8671e139259f0c11b8a6f0b0d39  test_verif.py
980efa9fba1882383a6bc13963e49d862e0003c83b725dff44f570dfd1929eee  tb_axiburst.cpp
0712f8916af49b2e4b5f184c1c34c2dd808510c22e16a3d89d04adbf79d30816  tb_main.cpp
e4faf7b122a461c3c74bd2e7b991842aea0477cfeb63d25b3c8ef38acba7d6be  tb_signatures.h
ccae5b196068e4b2f094ff86a8ac5cbf5c4519fef2f1128622ee6c3d4a332655  boot/boot.S
c0ddb3abf2e53eb3ad5cb07187c47e8e0a4c7d1a40395e95fafbe7e925be19de  boot/psram_memtest.S
4c4f5825e5c138098eb26ccb689f4d080bebf55d6fc9c01aa14fb1ea8fcc538e  tests/bug2_csr.S
c00dc72b582594999159c911aa315d6b4bac661a74eefd0ffe01113b13da53ab  tests/bug3_div.S
3ca75b9ab50e2098d7c89fe3b55a392ce4065fe4d96ac2c0cb4bcf2113e5fe9d  tests/bug4_fencei.S
24494d6d0cffc126967e433a5a2fc50a13394975e995faf1cc7398476821f209  tests/cache_data.S
1cb8bec876c87a83049694f2b10b93db23c8f34382a30688156b3a5fce918798  tests/cache_region.S
51aaa14e3c2d62deb2c4ccd03c4c14f53c0b28be5c4c0469d5286aa65688a125  tests/fencei_cache.S
d83e6b9f6cdbf2912263c3fdc04bc1bed06b3c77c760ab051d196c0fbb7f23a6  tests/fencei_pipeline.S
a0ec1c8421dc1d137ce6616d38be9d62da8d6b1f5be91ea168557e160202b06e  tests/inst_misaligned.S
c6e88dae0efbac8669c071317e3ff8959aba34a16cb89b0d4dfc06b18d69ba7e  tests/lduse_fwd.S
0e469e2b56681b4066662ce95978e94e55c203df89b08291ae111e60397e0be6  tests/mret_status.S
32eb7955d932edd54d11ad13e74e457e91a88e804e36696d342a151afa633f47  tests/partial_store.S
c34e827135d1a6d8dad7eeccffc2e9cf0ae30a8c8a971cfce760143ac563a046  tests/pmem_stress.S
a3e72158d7a7781946ebde2bb755d097b9e46c661a2db0cbfae4aea171e156fe  tests/psram_burst.S
337466aefeae6ce8d7442a39eba9c1b42adb71cb9f62b0bc620a297ab11f86ea  tests/residual_mret.S
c9cdac1981f38fefe4d19ec01c5ed1710cbd8ff53de95626194d4e148763876c  tests/shift_fwd.S
4b14302765ec28f757ceb918ec727f84f526c0d55e154573d4616f7596694365  assert/axi_crossbar_check.sv
963fe4026871817acce21560c40caaf7abfacb2c0be73542fac34618e41212bc  assert/axi_protocol_check.sv
e21a452666b523e16b5aa77eb70b5563369221b9852256a23b5e67a0353a8d76  assert/cache_bypass_check.sv
4f1fd808477b90547a24ab286a3402324425d1a9b6591d84c17822ac025f10cc  assert/csr_hazard_check.sv
91d89a09fc286d2f02bad51ee447a61eb6a070f87bb586bc99dc4de8a79a7e03  assert/csr_intr_check.sv
5129a6d932399c4859fc782c01dbec0685d579a21cac704f1dffd73a2a97be64  assert/dcache_write_check.sv
c264d2cb42cc878bdacbb1faa488d3ab242453ff6e157aa127ae85a8787432cf  assert/div_zero_check.sv
6203106a5bcc90929890092408bfd3f53164aa022b2373f5d7cb518072a70b4c  assert/ex_mem_check.sv
9932051bc6700528885b2946fb280d0f34770664f4ca70b85f420e6f23c47e87  assert/hazard_forward_check.sv
fb3a3ea97b62b3838ef9f53c76fe86cb9055693d316019bac73d07c1ff1c042e  assert/mdu_pair_check.sv
32777b8ee9caabaef2bff945abb8e13416e518eb08fc7ff7bb5da2ce964a8430  assert/pc_fetch_check.sv
48172a9b0c41beb153e742d624102d0d0413be6d627a6b94fd0301f2d20e01fe  assert/slave_crossbar_check.sv
5f84e15400ee7d345154b10ed0f2e0aff02bb8b3d7428d1ab596e107a2a0ec63  formal/axiburst.sby
c4d37518995a948d526199f67933d1969971f9237cfa02ca1a784bdbcf7f6bd0  formal/div.sby
3795051e8b068e192afac4320169ecffb2a89a1591d5c73a8201ba0eb092b599  formal/icache.sby
c53b78b3542d077ec1357e1de7a3f63ca65d4446c83de81725eaf3e4c5ea383f  formal/pipeline.sby
99ce01555540e9e39a652ffe19b307d807eca9d7cca5dd1eff027825d160d07e  formal/props_axiburst.sv
983326debae023605e3e9b9d9491699ff4bd71be717e3f06351c4c43aaa30c9d  formal/props_dcache.sv
c93b5d5169dcf6dfdd5097a08e40051f2bfbe8224961defc76fcf885a11d37b2  formal/props_div.sv
c827e001db55a6fbb29a9f000a6139199f8eea3e4da01c0554800ff63665f6fc  formal/props_icache.sv
0c1a96bafef22423f215accecde90f183aba02ce955da97264b8d68a2efbfc1f  formal/props_pipeline.sv
e4a49f180e0c0add2c53a4fc853396824f3de47732e76e9dc84205c007264b99  formal/trim_rtl.py
603b25a4ac053d65addffdf41f36e6b475ec4d493948ec959c506287e567fb4a  build/vsrc_fm.v
91cfe2eb82935157122310426decedddc62f290c1f290958fe2b73fd41144bea  logs/all.log
89191e46d36246f3b82a633f21fff975cc2bb4ea852b6ae67923551845cab285  logs/assert.log
cd42497be4d5362bce1813f2eea0e23bb91f2e785aa2a107e2d557e8b0903449  logs/assert-cache.log
18f9090ad4fe786004093cf46faa35063a0c7ad997e11198ed5a4f4918374136  logs/axiburst.log
43853ddfbcc3141e3b18c2018d51c4e370a4b0ddb4a666062a881182156a1a5f  logs/pboot.log
e5eb8d73be715585c983ea826cc2dddc6e242ad2f5f47d5b7ebc1dca167db8a2  logs/formal.log
ddf0efbc92b2c6da0cd0e9a41166e018239d02add8c962e1068d0df930122849  logs/bad-formal.log
8a69e19268527eb7cbdb28412f54920316672617c5bf3adf915c8518e1c23aec  logs/bad-assert.log
c28a5eedf15df5efd37218225b520b76e95224dd493762e1436073e3ce9204a2  logs/fail-run.log
```
