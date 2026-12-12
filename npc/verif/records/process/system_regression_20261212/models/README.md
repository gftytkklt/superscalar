# 系统补测的模型身份与隔离重建

从本工作区根目录运行，准备新的空目录。默认模型和参考库先按照[上轮记录](../../system_repairs_20261212/integration/README.md)核验。编译在副本中完成，直接请求二进制目标，避开课程的自动提交入口。

```bash
set -eu
d=npc/verif/records/process
sha256sum -c "$d/system_repairs_20261212/integration/installed.sha256"
r="$d/system_regression_20261212"
work=$(mktemp -d)
python3 -B "$r/models/build_models.py" "$work" --compare-old
```

仅需快速 DIFF=1 整机时，把 `--compare-old` 换成 `--fast-only`，使用 `$work/models/fast/ysyxSoCFull`。使用 NVBoard 时，首次从空目录构建需先执行 `nvboard-archive`。现场原来已有库，干净副本首次直接链接会找不到 `nvboard.a`，[脚本](build_models.py)已显式处理这一步。没有更改生产 Makefile。副本路径、编译时刻和应用的 `__FILE__` 等都会影响重建哈希。进行前后对照时要共用同一份镜像及 REF。

| 本轮实际输入 | SHA-256 或前缀 | 用途与边界 |
|---|---|---|
| 根分支基线和上轮文档 | `65edf6c`、独立提交 `06158ca` | 两者现有 RTL 相同，待审阅修复在工作树。未提交 |
| 修复后核心 | `176c6639cdbd0413535d4e489999891bd1956b06483ee690392a2f4ad8305531` | 本次生产源码不变 |
| R45 DIFF=1 | `187dbad5a8e5eab191156084a8c706de04f563d94eb4a90b62ece58311cb71e9` | 当前默认 NPC，APB/AXI 延迟比 4.5 |
| 历史备份 R45 | `a9a2f8b7b76fe71149ad493feea44b3e4dcaad632578af8691ffd0ecc9274595` | 旧默认文件，早于修复前源码。不能把与此文件的全部差异归因于本次修复 |
| 新建直通 DIFF=1 | `9a8b58d94d4afa9089ba40c74ef82a44bc429553dea265b480c31e1d4b95dd36` | 原核工作树，PERF=0，WITH_SDL=0，WITH_TRACE=0 |
| 新建直通 NVBoard | `01e63b55`，接收观测版 `c2f38304`，串口交互版 `ec65b135` | 仅加链接层观察与 SDL 测试事件，详见[板卡实测](../nvboard/README.md) |
| 复原的 65edf6c 源码，不启用板卡 | 直通 `51f1027a`，R45 `f7f10133` | 同镜像 [RT 原始回归](../rt/README.md)和[延迟模式对照](../compare/README.md)。不使用更早备份代替改前源码 |
| 临时限定 D-cache 写回 | 直通 `49818453`，R45 `4db6c18b` | 仅[因果实验](../compare/README.md)，不属于正式模型 |
| 复原的旧源码 NVBoard | `7888a54f`，观察版 `14d23c7a` | 导出 65edf6c 的核、宿主和探针。在独立 SoC 副本仅撤销[本轮嵌套补丁](../../system_repairs_20261212/fabric/ysyxSoC.patch)中的外设部分，保留改前其他现场差异 |
| NPC 所用 RV64 REF | `e43d0863c43980ec1dcdeabfbee193aa97f575b747af452d8c30b80ecf74c972` | 与旧备份 NPC 比较时也共用此版本，避免混入已知的旧 REF 中断错误 |
| NEMU 独立解释器 | `c64535dce805465ab2ed90aaaafb0939db9306e75e6b04ef1b51599772ccfc57` | NEMU 应用和系统路径，不能替代 NPC 上的设备和时序验证 |

直通模式保留计数器，延迟等式仅在启用 PERF 延迟的配置下解释。开对拍的普通退出程序须核对真实 DIFF、错误标记、返回码和两侧结束 PC。原本常驻的 shell、图形或事件循环只按实际观测到的内容判断。旧宿主把部分失败和限时返回成 0，故始终核对日志。
