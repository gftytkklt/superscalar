# 单核定向复现与修复

2026-12-12，依据[修复计划](../plan/README.md)和[静态候选路径](../../system_review_20261212/core/README.md)，对[单核 RTL](../../../../../vsrc/ysyx_22040750.v)运行[独立整核驱动](core_edges.cpp)。同一套 22 项断言仿真，旧 RTL 全部触发检查失败，修复版全部通过。另行运行 CLINT 地址探测，两版都在未支持偏移处等待超时。实验未安装软件，未调用项目自动提交入口。

## 实验结果

每项使用两档外存读延迟，AR 握手后分别在第 1 和第 3 拍开始给出 RVALID。地址和指令按十六进制列出。表内“下一条”以 `MEM_WB_valid && !MEM_WB_bubble` 判定，陷入事件本身不作为原指令执行次数。测试程序直接编码在 C++ 中，通过整核 AXI master 取指和读写，外存按 WSTRB 合并写入。只读窥探流水、CSR、寄存器和 CLINT，无层次强制赋值。退出由 RTL 的 `sim_end` 回调通知，最迟 1200 拍截断，每次测量重新复位。未编程 mtvec 时，EBREAK 可能在到达 WB 前预取地址 0，该地址单拍读仅返回 NOP。

| 检查和组数 | 旧 RTL | 本轮 RTL |
|---|---|---|
| timer-redirect ×2 | `8000003c` 接受定时陷入，下一条为 `80000040` 的人工 NOP，处理程序未执行 | A+4 取指仍在途、无可用 PC 握手、无预存目标时仍转到 `80000080`。处理程序计数 1，读回 mepc 为 `8000003c`，mcause 为 `8000000000000007`。清源、MRET 后 A 和 A+4 的两个增量均为 1 |
| timer-withdraw ×2 | DIV 占据 EX，ID 已观察 MTIP，较老的 SD 将 mtimecmp 改为全 1，MTIP 在 ID 获准发出前撤销。原版未真正陷入却丢失下一条增量，x8/x9 为 1/0 | x8/x9 为 1/1，无定时陷入、无提前请求 mtvec、处理程序计数为 0。同一位置保留 MTIP 的对照程序在解除阻塞后只陷入一次，返回后两项增量均为 1 |
| timer-exit ×2 | `80000038` 上的 EBREAK 被定时陷入替代，退出时原因仍是 `8000000000000007`，未进处理程序 | 首先执行同一入口，mepc 为 `80000038`，处理程序计数 1。返回后 EBREAK 只执行一次，退出原因 3 |
| csr-mip ×2 | MTIP 为 1，`csrw mip,x0` 后紧邻读得 0，隔开后读得 `80` | 两次均得 `80`，WB 无 CSR 写使能 |
| csr-edge ×2 | 两次纯读跨过 MTIP 上升沿，硬件位已变，返回仍为 `0/0` | 读得 `0/80`，WB 无 CSR 写使能 |
| csr-mepc ×2 | 实际读数正确，但七条 CSR 操作全部携带写使能 | 真正的 CSRRW 和写零的 CSRRWI 共两次写，四种零源 CSRRS/C 及其立即数读均得 `100`，清零后读得 0 |
| fence-next ×8 | 先用 SW 将顺序下一条从 `00140413` 改为 `00240413`。目标字序号 5、6、7、8 时外存已变，WB 均仍取旧值，x8 为 1。序号 8 还触发超时 | 四个位置均只执行一次 `00240413`，x8 为 2。序号 6、8 覆盖取指槽已满，序号 8 跨 32 B 行。两档读延迟下四个用例总拍数分别为 249/250/273/275 和 297/298/337/339 |
| fence-next 连续两条 ×2 | 目标字序号 7，指令和 x8 正确，但前端仅发一次失效 | 两次失效，目标仍只执行一次，x8 为 2，共 427 / 507 拍 |

timer-redirect 和 timer-exit 先用 `mtimecmp=1900` 验证不触发中断的执行结果，依据目标在 ID 被接受时的 mtime 调整下一次的比较值，并逐项要求目标确实被中断选中。两档实测 timer-redirect 用 62、94，timer-exit 用 61、93。timer-withdraw 以清源 SD 被 ID 接受时的 mtime 校准，两档分别用 61、93。csr-edge 在两档下分别用 59、91，仍关闭中断响应。22 项只统计正式检查，未将校准或另行探测加入通过数。

## 改动及边界

- RTL 931–933、3718–3746、3964–3974 行。定时陷入进入 EX 前，若前端未接受目标则保留它。只在陷入实际发出后记下未到达的冲刷对象，旧取指返回时连同替换 NOP 标成气泡。对 CSR 重定向额外要求 ID_EX_allowin，避免 EX 忙时先锁存随后撤销的中断。普通分支和已发出的 PC 请求等待握手的路径保持原条件。
- 872–880 行。`simend` 同时检查有效非气泡、EBREAK 原码、陷入有效和原因 3，防止原码在中断路径上触发终止。
- 2491–2512 行。区分 GPR 读结果与 CSR 写意图，依已有 CSR 写回集合过滤硬件 MIP 和无写端口地址，保留对可写 CSR 的真实旁路。未扩展 CSR 集合、权限或非法指令行为。
- 898–905、927–960、4010–4080 行。等待在途 I 缺失结束，按 ID 发出事件逐条触发 FENCE.I。前端撤销旧槽、已返回指令和旧目标，从栅栏 PC 重新计算顺序地址。D 侧仍走原清扫路径。此处只验证单核指令可见性，未覆盖多核自修改代码同步。
- 本次绑定 12 个现有检查器，旧版的失败由 C++ 结果判据检出。两版都没有触发检查器中止。静态 RTL lint 和已有跟踪文件差异空白检查通过。以上实验没有进行形式证明、时序分析或完整异常组合穷举。

### 对首轮修补的反向检查

独立复核提出了 timer-withdraw。首轮修补（RTL SHA-256 为 `2e16f17310520a28d9854033ad09da746fe4ab3a119aa353aadb85fc5ebfdd4f`）会在等待 EX 时提前保存 mtvec。两档均见 `waiting=1 dropped=1 trap=0 stray_fetch=1 handlers=1 x8/x9=1/1`，只检查两个增量会漏报。最终版仅在非气泡的 CSR 跳转确实可进入 EX 时保存重定向。计数排除了 EBREAK 正常发出后请求 mtvec 的情况。下方 `ungated` 只在临时副本移除这一条件，与首轮修补只差注释和缩进，保留这两个预期失败作为反向对照。

## CLINT 待定项

在两版各用 `--probe-clint` 单独复测。对 `0x02004000` 的 LD，AR/R 各一次，第 40 拍退出。对 `0x02004004` 的 LWU 和 `0x02004008` 的 LD，各自 AR 一次，1200 拍内 R 与退出均为零。探测返回 2，**未解决**。

RTL 615–635、4309、4486 行仍把整窗交给 CLINT，仅两个寄存器起始地址置读返回有效。现有 CLINT 至核的读通路没有错误响应到精确异常的约定。返回零会隐式定义未映射值，增加高半字映射也会改变访问规格。此轮保留既有单次对齐 LD 接口，未把上述两种访问改成成功。待确认支持宽度、偏移、错误终态及写侧行为后，再检测每次请求有界返回、无副作用及正确异常归属。

## 复测

在工作区根目录执行以下 Bash。实测工具为 Verilator 5.050、g++ 13.3.0。旧 RTL 来自 `65edf6c`，首次文档提交未变更该文件。所有构建和日志留在新临时目录。第一段检查原版、修复版和负对照的退出码及命中数，第二段保留地址探测的非零状态。

```bash
set -eu
export CCACHE_DISABLE=1
tmp=$(mktemp -d)
echo "$tmp"
src="$PWD/npc/verif/records/process/system_repairs_20261212/core/core_edges.cpp"
git show 65edf6c:npc/vsrc/ysyx_22040750.v > "$tmp/base.v"
sed 's/ && (!dnpc_sel\[2\] || ID_EX_allowin)//' npc/vsrc/ysyx_22040750.v > "$tmp/ungated.v"
for side in fixed original ungated; do
  f=npc/vsrc/ysyx_22040750.v
  if [ "$side" = original ]; then f="$tmp/base.v"; fi
  if [ "$side" = ungated ]; then f="$tmp/ungated.v"; fi
  verilator --cc --exe --build -j 3 --assert -Wno-fatal \
    --public-flat-rw -DNPC_PMEM_BOOT --top-module ysyx_22040750 \
    --Mdir "$tmp/$side" "$f" npc/verif/assert/*_check.sv "$src" \
    > "$tmp/$side.log" 2>&1 || { tail -n 20 "$tmp/$side.log"; exit 1; }
  rc=0
  "$tmp/$side/Vysyx_22040750" > "$tmp/$side.txt" || rc=$?
  cat "$tmp/$side.txt"
  if [ "$side" = fixed ]; then
    test "$rc" -eq 0
    test "$(grep -c '^PASS ' "$tmp/$side.txt")" -eq 22
  elif [ "$side" = ungated ]; then
    test "$rc" -eq 1
    test "$(grep -c '^FAIL timer-withdraw ' "$tmp/$side.txt")" -eq 2
    test "$(grep -c '^PASS ' "$tmp/$side.txt")" -eq 20
  else
    test "$rc" -eq 1
    test "$(grep -c '^FAIL ' "$tmp/$side.txt")" -eq 22
  fi
done
sha256sum "$tmp/base.v" npc/vsrc/ysyx_22040750.v "$src" "$tmp/original.txt" "$tmp/fixed.txt" "$tmp/ungated.txt"
```

```bash
for side in original fixed; do
  rc=0
  "$tmp/$side/Vysyx_22040750" --probe-clint || rc=$?
  echo "$side CLINT exit=$rc"
done
```

| 对象 | SHA-256 |
|---|---|
| 原 RTL | `beab7992c594cd0ba32cfc56cc15a787c4355f4660c84954d7052398bf4e5e74` |
| 本轮 RTL | `176c6639cdbd0413535d4e489999891bd1956b06483ee690392a2f4ad8305531` |
| core_edges.cpp | `13f7c7ded4630631d1b148f1d9fa10ce1e0f69fc9fdfa81a6e6c2a7dfb9b8879` |
| original.txt | `316b2f0493effed39986950ea497f58c200fd813f5dcf6042a5e49caeaf05b80` |
| fixed.txt | `e4b9ebb6849f1d9ea1390655b0599533a83c53161a79c67a657dd4dc85ebd6c0` |
| ungated.txt | `d0d87edc841d11f6ea89ff039e9d06a7b5ed3e2dc9e954494d094b4ea4660061` |
