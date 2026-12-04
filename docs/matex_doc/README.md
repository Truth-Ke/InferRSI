# InferRSI MetaX 适配说明

InferRSI 将 MetaX 注册为 `metax` 后端。主机探测从 `mx-smi` 读取设备清单和运行时信息，调用者可按设备 ID 选择一个或多个设备。芯片型号来自工具输出。只有显式传入 `--device-model` 时，才核对所选设备的型号。

## 实现位置

| 模块 | 适配内容 |
| --- | --- |
| [主机探测](../../src/inferrsi/apps/host/platforms/metax.py) | 用 `mx-smi -L` 读取设备行。规范化数字 ID，检查重复或缺失的设备。工具输出包含完整 UUID 时，将其用于识别设备。 |
| [环境快照](../../src/inferrsi/apps/host/inspection.py)与 [Dashboard](../../src/inferrsi/apps/views/dashboard_data.py) | 读取有明确标签的 MACA、驱动版本和目标 Python 包版本。Dashboard 结合设备 UUID 和运行时事实做环境比对，必需字段缺失时显示未验证。 |
| [本地知识](../../src/inferrsi/knowledge/data/skill_library/systems/platforms/metax/metax-sglang-readiness/SKILL.md) | 提供设备检查、运行时检查和 SGLang 就绪验证流程。该 Skill 以候选状态提供。 |
| [SGLang 示例](../../examples/metax_sglang_text_serving/README.md) | 使用现有外部命令执行器。试验和质量脚本共用服务启动、监听归属检查和进程组清理。设备、模型与服务选项由运行配置提供。 |

设备探测记录的兼容性状态为 `unverified`。服务启动、质量与性能各自依据对应的运行工件验收。

## 检查设备和知识入口

在已配置 MACA 的 Linux 环境中，从目标 Git checkout 运行设备发现。多卡可用 `--device-ids` 传入逗号分隔的 ID。需要检查另一套 Python 环境时再指定 `--python`。

```bash
inferrsi doctor --backend metax
inferrsi find 'MetaX MACA SGLang readiness' --backend metax --no-external --json
inferrsi skills show metax-device-health
```

检查 `device.status`、`selection_verified` 和设备清单，确认分配的卡均被识别。若验收方案指定了芯片型号，再加入 `--device-model '<expected-model>'`。离线检索使用仓库内置的知识。

## 配置服务试验

从[示例任务](../../examples/metax_sglang_text_serving/task.yaml)复制任务文件。一起填写设备、模型、Python、源码 checkout 和命令参数。冻结验收记录时明确两组的工作负载、服务参数和质量规则。候选压测与候选质量检查使用同一组启动条件。

```bash
inferrsi task validate '<task.yaml>' --json
inferrsi task preview '<task.yaml>' --json
inferrsi plan --task '<task.yaml>'
```

确认预览完整、实际命令与环境声明一致，再按[操作指南](../guides/operations.md)执行。服务示例检查实际请求完成数、质量响应记录和进程回收结果。原有 AB/BA 执行器负责试验顺序和工件归档。

此前单卡真机冒烟用临时随机权重模型验证了一条请求及清理流程。合成试验覆盖了 AB/BA 和候选质量记录。正式模型的性能、质量和多卡结果按[仓库验收规则](../contributing.md#evidence-and-claims)收集。

## 本地 Skill 粒度

平台 Skill 按任务组织，与 Ascend 的设备健康、模型适配、分布式并行、算子 profiling、算子调优和性能分析处于同一层级。vLLM 接入放在引擎目录。SGLang 的原有 Skill 保留为入口，可按阶段打开对应流程。

| 场景 | Skill ID |
| --- | --- |
| 设备、驱动和 SDK | `metax-device-health` |
| 模型加载和固定输入验证 | `metax-model-adaptation` |
| 拓扑与 rank 映射 | `metax-distributed-parallel` |
| 单算子性能采集 | `metax-operator-profiling` |
| 算子正确性与调优 | `metax-operator-tuning` |
| 服务性能归因 | `metax-performance-analysis` |
| vLLM 环境和运行时接入 | `vllm-metax` |

各 Skill 的步骤与判断条件随仓库提供，使用 `inferrsi skills show <name>` 可离线读取。设备、目标软件栈和测量工具由实际任务提供。首期 Skill 均为候选指导。若安装使用固定的 Knowledge 发布目录，先确认其清单包含所需 Skill，或从本仓库 checkout 使用上述命令。

## 通用入口与专项条件

设备发现使用 `--backend metax`。设备 ID、期望芯片型号及引擎描述均按任务填写。指定设备 ID 时，只要求所选设备的记录明确。

单机 SGLang 示例可根据所选 GPU 数量推导张量并行度。单独采集质量分数时可以省略最低分，进入 InferRSI 验收时则从冻结方案显式提供。UUID、驱动与 MACA 版本用于跨运行比对。缺少这些证据会影响比对结论，设备发现仍按工具输出报告。
