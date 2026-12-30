---
name: simulation
description: 选择 NPC 原核、新核与 REF 仿真判据和无越权副作用的入口。查阅命令不表示获得运行授权。
---

# NPC 仿真与验证命令

- **触发** 查阅或在授权范围内执行整机、裸核及调试操作。
- **输入** 原任务的验证范围，模型、镜像、REF 身份与配置，执行目录和允许的副作用。
- **交付** 按相应判据保留命令、日志、实际结果和未验范围。

1. 先分清独立新核、原五级核和 NEMU native/REF。新核按[实现与复现](../../../npc/ooo/README.md)及[阶段计划](../../../npc/verif/docs/ooo/README.md)选择单元。两条 Linux 路线的平台、镜像、时基和判据分开核对。
2. 原核从下列工程入口选命令。先读构建链，核实 tracer、目录写入、清理、输出覆盖和 REF 配对。无相应授权时只选能隔离且无越权副作用的路径。工具或模型缺失时记录 BLOCKED。
3. 按[验证体系](../../../npc/verif/docs/VERIF_TESTS.md)查签名、终态、逐条事件、负控和覆盖清单，长任务遵守[进程管理](../../../npc/verif/records/knowledge/LONG_SIM_PROC_MGMT.md)。失败保留首个分歧和原始日志，按[核验流程](../execute-verify/README.md)复核。

<a id="4-仿真执行方法"></a>
<a id="soc"></a>
<a id="41-全系统仿真soc--可选-difftest"></a>
- [整机、difftest、工具依赖与 Git 副作用](../../../npc/verif/docs/simulation/README.md#soc)

<a id="core"></a>
<a id="42-独立核微验证npcverif模块级微测试用"></a>
- [裸核与主存模式](../../../npc/verif/docs/simulation/README.md#core)

<a id="debug"></a>
<a id="43-调试辅助"></a>
- [调试辅助](../../../npc/verif/docs/simulation/README.md#debug)

<a id="quick"></a>
<a id="2-快速命令"></a>
- [验证目录命令](../../../npc/verif/docs/simulation/README.md#quick)

[操作目录](../../README.md) · [全局规则](../../../AGENTS.md)
