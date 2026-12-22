<h1 align="center">
  <a href="https://uni-medical.github.io/med-e1/">
    <img src="../.github/assets/engine-title.svg" width="100%" alt="med-e1 演化引擎">
  </a>
</h1>

<p align="center">
  <a href="README.md" title="English"><strong>English</strong></a> ·
  <a href="../README_cn.md">项目</a> ·
  <a href="#只跑一轮">运行</a> ·
  <a href="#参考">参考</a>
</p>

演化引擎保持 DeepSeek Harness 框架不变，逐步改进**插件库**。任务智能体先解题，提案模型查看会话记录，把插件改动提交到 Git。引擎再用新任务检验效果，决定是否保留改动。

<p align="center">
  <a href="#本地演示"><img src="../.github/assets/engine-try-cn.svg" width="32%" height="46" alt="运行本地演示"></a>
  <a href="#主机配置"><img src="../.github/assets/engine-host-cn.svg" width="32%" height="46" alt="配置运行主机"></a>
  <a href="#运行记录"><img src="../.github/assets/engine-records-cn.svg" width="32%" height="46" alt="查看运行记录"></a>
</p>

## 本地演示

在 Linux 上准备好 Git、Python 3.10+ 和 PyYAML，从**仓库根目录**运行下面的[单元测试](tests/unit_test.py)。测试在临时 Git 仓库里模拟两轮演化，无需 root 权限、模型密钥或 Docker。

```bash
/usr/bin/python3 \
  engine/tests/unit_test.py \
  -v -k a_run_from
```

每轮都要在起始版本 **A** 和候选版本 **B** 之间选一个。下图使用测试预设的分数。

<img src="../.github/assets/engine-trace.svg" width="100%" height="172" alt="演示从 0.50 开始。第 1 轮保留得分 0.60 的 B，第 2 轮放弃得分 0.40 的 B，保留得分 0.60 的 A。">

第 1 轮从 **0.50** 提升到 **0.60**，保留 B（`keeps B`）。它就是第 2 轮的 A。新改动只得 **0.40**，于是保留 A（`keeps A`）。最后，`the frontier moves` 表示胜出的版本成为后续运行的起点。看到 **`OK`** 即为测试通过。

## 引擎如何工作

[![论文图 2。任务智能体使用当前插件，提案模型根据结果修改插件，验证任务筛选版本，外层提案模型调整下一轮策略。](../.github/assets/engine.png)](../.github/assets/engine.png)

**[论文图 2](https://arxiv.org/abs/2612.35112)** · 点击图片可放大查看。

1. **一步（图中 1–4）** · 同一批任务分别在独立会话中使用同一版插件。这个版本对应一次 Git 提交，称为**检查点**。校验脚本给每个任务打分。提案模型查看整批结果，最多提交一次改动，通过[提交检查](#提交检查)后供下一步使用。
2. **一轮（图中 5–6）** · 在同一批任务上执行若干步后，引擎用验证任务比较本轮起点 **A** 和末尾版本 **B**。筛选脚本选出一个版本。外层提案模型还可以调整下一轮的提案策略。
3. **一次运行** · 结束演化时，可以用评测任务比较最近一次选中的版本和 **`frontier`**。只有候选版本胜出，这条分支才会前移，后续运行就从新版本开始。

[论文](https://arxiv.org/abs/2612.35112)给出了研究中采用的筛选条件。自己运行时，可以用[三个脚本](#评分与筛选)定义指标和取舍规则。

## 主机配置

如果只想使用已发布的插件，请看[插件安装指南](../README_cn.md#安装)。下面介绍如何接入真实模型，运行自己的演化实验。所有命令都从仓库根目录执行，使用 Bash 和默认路径。

> [!IMPORTANT]
> 请在专用的 Ubuntu 22.04 或更高版本主机上，以 root 身份执行。[安装脚本](install/install.sh)会修改系统软件包、Docker、网络和防火墙，还会创建一个提案账户和 **1,024 个任务账户**。请先核对[软件版本](install/versions.env)，确认 UID 2000–3024 可用。

```bash
engine/install/install.sh
engine/install/install.sh --check
```

检查通过时会显示 `the host is ready for the engine`。同一台主机一次只能运行一个实验或一套端到端测试。

<details>
<summary>主机状态、数据存储与并发数</summary>

- 安装脚本会准备 Docker 和无根模式的 Docker、Node.js、DeepSeek Harness（`dsh`）、SSH 密钥和 Dropbear、`ae-holder` 镜像、`container-net` 网桥，并阻止集群主动连接宿主机。引擎状态保存在 `/lib/auto-evolving`。如果 `/run/auto-evolving.lock` 已被占用，新启动的运行会直接退出。
- `AE_ROOT` 默认为仓库根目录。初始化前，可以把流程目录中的 `raw_resources/`、`datasets/` 和 `plugins/blobs/` 软链接到其他磁盘上的已有目录。引擎会在初始化和每次启动时检查链接目标。请使用常规的文件属主和权限位。如果改用绑定挂载，递归删除流程目录也会删除挂载点里的内容。
- 外层提案模型需要访问 blob 的实际路径。请避开 `/usr`、`/etc`、`/root`、`/run`、`/tmp` 及[会话保留路径](ae/process.py)。检查点没有引用 blob 时，任务会话不会挂载 blob 目录。
- `--batch-size` 可设为 1–1,024。第 *i* 个任务使用 `task-<i>` 账户。`--concurrency` 控制同时运行的会话数，默认等于批大小。每个并发任务从启动到校验结束都会占用一个网络命名空间、独立的服务网络和一个网页端口。建议先用低并发，观察模型调用量、内存和服务容器的开销。

</details>

## 创建演化流程

一个**流程**（process）管理一套插件仓库、任务和多次运行的历史。下面用[流程模板](process_template/)创建 `processes/demo/`。初始化和准备任务可以先在本地完成。

### 初始化插件仓库

先选任务模型和提案模型。两层提案共用同一个模型。模型名的格式为 `<provider>/<model>[,<effort>]`。

```bash
engine/bin/init_process --process-id demo \
  --model-effort-task deepseek/deepseek-flash \
  --model-effort-proposer deepseek/deepseek-flash

git -C processes/demo/plugins branch -v
```

应当能看到 **`run-0`** 和 **`frontier`** 两条分支。它们最初指向同一次提交。`processes/demo/configs.json` 记录了模型和初始提交。新流程自带提案策略，**不会自动导入**已发布的[插件库](../plugins/)、论文任务或历史运行记录。如需从已有插件开始，请在初始化前把插件放进 `processes/demo/plugins/`，只复制文件，排除原仓库的 `.git` 目录。

### 连接模型

首次调用真实模型前，请在仓库根目录创建 `models.yml`，执行 `chmod 600 models.yml`，再将占位符换成自己的密钥。示例中两种角色共用一个服务端点。`models.yml` 和 `processes/` 都只保留在本地。

```yaml
endpoints:
  - id: main
    provider: deepseek
    api_key: "REPLACE_WITH_YOUR_KEY"
```

<details>
<summary>自定义端点、裁判模型与密钥</summary>

[模型配置代码](ae/models.py)优先读取 `AE_MODELS` 指定的文件。每个端点都要有唯一的 `id`、服务商 `provider` 和密钥 `api_key`。可选的 `models` 列表限定这个端点提供的模型。

- **DeepSeek** 用专用适配器。兼容端点可以指定 `base_url`，请省略 `api` 字段。
- **其他服务商** 走 pi-ai 适配器。内置路由包括 `anthropic`、`openai`、`google`、`openrouter`、`xai`、`groq` 和 `mistral`。自定义路由必须提供 `base_url` 和 `api`，协议例如 `openai-completions`、`openai-responses` 或 `anthropic-messages`。模型能力按相应适配器的格式填写。
- **裁判模型** 可以用 `served_as` 映射模型名，用 `efforts` 映射推理强度。切换服务端使用的名称时可以保留原始任务定义。任务智能体和提案模型不能使用这两个字段。
- 每个会话只会收到自身模型的密钥。端点配置文件保留在宿主机上，提交检查会拦截已知密钥。

</details>

### 创建任务

三类任务分别回答三个问题。把它们分开，才能观察改动对新任务是否有效。

| 任务集 | 要回答的问题 |
| --- | --- |
| `evolve` | 哪些地方可以改进？ |
| `validate` | 下一轮从 A 还是 B 开始？ |
| `evaluate` | 候选版本能否替代当前版本？ |

```bash
engine/bin/new_task --process-id demo --bench sample \
  --kind evolve --name alpha
engine/bin/new_task --process-id demo --bench sample \
  --kind validate --name beta
engine/bin/new_task --process-id demo --bench sample \
  --kind evaluate --name gamma
```

每条命令都会把[任务模板](task_template/README.md)复制到流程内的 `tasks/<kind>-tasks/<bench>/<name>/`。任务 ID 的格式为 `task_<bench>_<name>`，例如 `task_sample_alpha`。名称使用小写字母、数字和连字符，ID 在三类任务中必须唯一。

**模板默认给零分。** 需要在 `task/TASK.md` 中说明任务，替换 `verify/verify_last.sh` 中的校验逻辑。会话结束后，脚本从 `$AE_WORKDIR` 读取交付文件，将结果写到 `$AE_VERIFY_LAST/result.json`。每一步的得分是这批任务的 `environment_reward` 平均值。分值范围为 0 到 1，缺失或无效按零分计。

```json
{"environment_reward": 0.75, "summary": "3/4"}
```

### 评分与筛选

本次运行需要在 `processes/demo/reproduce/run-1/verifications/` 下提供以下脚本。每次运行各有一个目录。只做评测时只需第一个脚本。

1. **生成报告** · `report_verification.sh` 接收检查点，输出一个 JSON 对象，例如 `{"scores":{"accuracy":0.8}}`。
2. **选择版本** · `select_validation.sh` 依次读取 A 和 B 的报告，最后一行输出 `A` 或 `B`。
3. **决定是否更新** · `compare_verification.sh` 依次读取 `frontier` 和候选版本的报告，最后一行输出 `+` 接受候选，输出 `-` 保留原版本。

**跟着示例操作时，请展开下方代码并执行一次**，填好刚才的三个任务模板并生成评分脚本。接入自己的任务时，请参阅[报告的输入](#报告的输入)和[复现实验指南](process_template/reproduce/README.md)。

<details>
<summary><strong>生成三个示例任务和配套评分脚本</strong></summary>

这段代码利用[测试辅助函数](tests/make_engine_test.py)生成三道加法题，分别用于演化、验证和评测。它会替换 `demo` 下刚创建的任务说明和校验脚本，请仅对上面的空白模板执行。这个步骤不会调用模型。

```bash
PYTHONPATH=engine/tests /usr/bin/python3 - <<'PY'
from make_engine_test import REPORT, SELECT, COMPARE, verify_file
from ae.process import Process

p = Process("demo")
for kind, name, question, answer in [
    ("evolve",   "alpha", "17 + 25", "42"),
    ("validate", "beta",  "19 + 34", "53"),
    ("evaluate", "gamma", "28 + 39", "67"),
]:
    task = p.task_dir(kind) / "sample" / name
    with (task / "verify/expected.txt").open("x") as expected:
        print(answer, file=expected)
    (task / "task/TASK.md").write_text(
        f"Compute {question}. Write only the integer to "
        "answer.txt in your working directory. Exact match scores 1.\n"
    )
    check = task / "verify/verify_last.sh"
    check.write_text(verify_file("answer.txt", answer))
    check.chmod(0o755)

hooks = p.reproduce / "run-1/verifications"
hooks.mkdir(parents=True)
for name, code in [
    ("report_verification.sh", REPORT),
    ("select_validation.sh", SELECT),
    ("compare_verification.sh", COMPARE),
]:
    path = hooks / name
    path.write_text(code)
    path.chmod(0o755)
PY
```

示例中，只有平均分提高，验证阶段才保留 B。最终评测平分时，脚本选择候选版本。简单的加法题可能一开始就得满分，因此 `frontier` 也可能保持不变。这套计分脚本适用于新建的演示流程。重复使用同一任务 ID 并修改题目后，需要按任务哈希筛选旧结果。

</details>

## 只跑一轮

在[完成配置的主机](#主机配置)上，确认模型密钥、三个任务和[评分脚本](#评分与筛选)都已就绪。接下来的命令会**实际调用模型**。请在同一个交互式 Bash 终端中依次执行。

**第一步，在验证后暂停。** 引擎先测基线，再对一个任务执行两步演化，最后比较 A 和 B。`--cycle-steps` 控制每轮有几步。如果没有设置停止条件，演化会一轮接一轮地继续。

```bash
run=(engine/bin/run_process --process-id demo --run-id run-1
     --evolve-tasks task_sample_alpha
     --validate-tasks task_sample_beta
     --evaluate-tasks task_sample_gamma
     --batch-size 1 --cycle-steps 2)

"${run[@]}" --break cycle-1:validate
```

看到 `breakpoint cycle-1:validate` 时，**退出码 `3` 表示按计划暂停**。打开 `processes/demo/runs-data/validate-steps/validation.md`，可以看到本轮保留了哪个版本。

**第二步，结束运行。** 在同一终端中执行下面的命令，跳过外层提案，直接评测本轮选出的版本和 `frontier`。

```bash
"${run[@]}" --finish now
```

最终记录中，`+` 表示更新 `frontier`，`-` 表示保留原版本。如果两个版本对任务会话来说完全一样，引擎会跳过评测，记录 `=`。

<details>
<summary>只评测某个检查点，保持插件不变</summary>

下面另开一次运行，评测初始提交 `run-0`。引擎会复用符合条件的已有结果，`frontier` 保持不变。请使用新的运行 ID，并给它复制一份报告脚本。

```bash
mkdir -p processes/demo/reproduce/run-2/verifications
cp processes/demo/reproduce/run-1/verifications/report_verification.sh \
   processes/demo/reproduce/run-2/verifications/

engine/bin/run_process --process-id demo --run-id run-2 \
  --evaluate-tasks task_sample_gamma --batch-size 1 \
  --ckpt run-0
```

省略 `--ckpt` 时评测当前的 `frontier`。指定 `--ckpt` 后，还可以用 `--model-effort-task` 换一个已配置的模型测试同一版本。引擎会在首次启动时解析分支，把对应提交固定在 `run.json` 中。恢复运行时，两个参数都应保持原样。

单独评测时可以使用任意任务集里的 ID。请省略 `--evolve-tasks`、`--validate-tasks`、`--cycle-steps`、`--finish` 和 `--redo`。

</details>

<details>
<summary>多跑几轮、暂停、续跑或撤销某一步</summary>

- **继续下一轮**。在第一次暂停处执行 `"${run[@]}" --break cycle-2:validate`，在第二轮验证后再次暂停。外层提案模型可以在新分支 `run-1_cycle-2` 调整策略。每轮按列表顺序取下一批任务，取到末尾后从头补齐。多个 ID 用逗号分隔。`--validate-repeats` 和 `--evaluate-repeats` 默认都是 1。
- **暂停**。`--break` 可以指定 `step-3:tasks`、`step-3:propose`、`cycle-0:validate` 或 `cycle-2:outer` 等位置，也可以多次指定。只写 `tasks`、`propose`、`validate` 或 `outer`，会在每次完成该阶段时暂停。记录中的 `stopped_at` 会标明位置。
- **恢复**。沿用原运行 ID、任务定义、列表、批大小、每轮步数和重复次数。可以调整并发数和停止选项。Ctrl+C 或 SIGTERM 会关闭集群，返回 `130`。恢复时保留已完成的任务，未完成的工作移到 `unfinished/`，基础设施故障导致的失败会重试。
- **结束**。`--finish now` 立即比较上一次验证选出的版本。`--finish cycle` 先完成正在进行的这一轮，再比较。`--finish stop` 直接结束，跳过比较。在两轮之间，`--finish cycle` 会立即比较，所以从头运行时加它可能测完基线就结束。
- **撤销**。本轮验证开始前，可以用 `--redo step-3:tasks` 或 `--redo step-3:propose` 回退。引擎会**删除**指定阶段及其后的工作，回退分支，并清理这些步骤新引入且已无提交引用的 blob。多次指定时从最早的阶段重做。下次续跑请去掉 `--redo`。评测记录中的 `redos` 会列出已撤销的内容。

</details>

## 运行记录

先看 Git 提交历史、每轮保留的版本和最后几行运行日志。

```bash
git -C processes/demo/plugins log --oneline --graph --all -12
cat processes/demo/runs-data/validate-steps/validation.md
tail -n 20 processes/demo/reproduce/run-1/run/run.log
```

下面的文件都位于 `processes/demo/runs-data/` 下。

- **任务做得怎样？** 查看 `evolve-steps/history.md` 和每一步的 `digest.md`。
- **为什么保留 A 或 B？** 对照 `validate-steps/validation.md` 和 `validate-steps/run-1/reports/`。
- **哪一版成为新起点？** 查看 `evaluate-steps/run-1/run-1-record-evaluate.json` 的 `compares` 和 `frontier_after`。

<details>
<summary>从一条评测结果追溯到完整会话</summary>

1. 在 `validate-steps/validations.jsonl` 或 `evaluate-steps/evaluations.jsonl` 中，按[报告的输入](#报告的输入)筛选任务 ID 和重复序号。
2. 以流程目录为起点找到 `dir` 对应的目录。检查 `workdir/`、`verify_last/result.json`、`services/` 和 `engine/`。把会话目录传给 [`ae-transcript`](runtime/bin/ae-transcript) 即可查看完整轨迹。运行期间，[`ae-enter task-1`](bin/ae-enter) 可以打开对应任务环境中的 root 终端。
3. 对于演化步骤，`evolve-steps/<run>/step-<j>/step.json` 记录了已完成的阶段，`digest.json` 汇总事件，`proposer/` 保存提案会话。外层提案记录位于 `validate-steps/<run>/cycle-<k>/outer/outer.json`。

每个阶段的运行目录都有一份 `<run>-record-<stage>.json`。`evaluate-steps/<run>/run.json` 固定了运行参数和任务哈希。每次启动都会把日志追加到流程目录下的 `reproduce/<run>/run/run.log`。

</details>

## 参考

[报告的输入](#报告的输入) · [原始资源](#原始资源) · [会话隔离](#各个角色能看到什么) · [提交检查](#提交检查) · [测试](#测试) · [源码](#源码导航)

### 报告的输入

`AE_RESULTS` 指向**整个流程共享**的 JSON Lines 文件。计算平均分之前，先筛选属于当前任务、重复序号和版本的记录。每条匹配记录对应的校验结果在 `<AE_PROCESS_DIR>/<dir>/verify_last/result.json` 中。

<details>
<summary>按任务版本、验证时可见的文件和评测模型筛选</summary>

- [`run.py`](ae/run.py) 提供 `AE_PROCESS_DIR`、`AE_RUN_ID`、`AE_SET`、`AE_CKPT`、`AE_TREE`、`AE_MODEL`、`AE_TASKS`、`AE_REPEATS` 和 `AE_RESULTS`。用逗号分隔的任务列表匹配 `task_id`，用 `run.json` 中的哈希匹配 `task_hash`，再取 `repeat` 从 1 到 `AE_REPEATS` 的记录。之前的运行可能已经生成了可复用的结果。
- **验证**（`AE_SET=validate`）时，`tree` 必须匹配 `AE_TREE`。这棵文件树只保留任务能看到的内容，去掉了提案策略和演化记录。裁判模型发生重映射时，键名会附加 `+j` 和十位十六进制字符。更换裁判后，A 和 B 都可能需要重测。如果两者的任务文件树相同，引擎保留 A。
- **评测**（`AE_SET=evaluate`）时，`ckpt` 必须匹配 `AE_CKPT`，`model` 必须匹配 `AE_MODEL`。使用流程默认模型时，记录会省略 `model`，比较时按空字符串处理。推理强度不同的结果也分开统计。
- 报告可以包含 `scores`（各指标 0–1 的分数）、`labels`（指标显示名）以及自定义字段。报告脚本的标准输出只写 JSON。筛选脚本还会收到 `AE_A`、`AE_B`、`AE_CYCLE`，最终比较脚本会收到 `AE_FRONTIER`、`AE_CANDIDATE`。

</details>

<details>
<summary>任务设置、网页会话与裁判凭证</summary>

- [`task.engine.yml`](task_template/task.engine.yml) 设置 `profile`、允许的程序 `allow`、原生工具 `native_tools`，以及可选的 `judge` 和 `verify_raw_resources`。[`task.patch.yml`](task_template/task.patch.yml) 按插件配置行 ID 覆盖参数，例如步数上限和 MCP 设置。
- 默认使用 `headless` 模式。设置 `profile: web` 后，打开日志中的本机回环地址。从远程连接时，按日志中的端口转发，例如 `ssh -L 39001:127.0.0.1:39001 <host>`。在会话中输入 `/finish` 即可开始校验。
- [校验脚本](task_template/README.md)在单独的隔离环境中以 root 身份执行。它可以在 `/raw_resources/<id>/` 只读访问指定资源。资源缺失会阻止启动或校验，恢复资源后可以续跑。配置 `judge` 后，脚本会收到实际端点、密钥、模型和推理强度。请勿把密钥写入任务文件。
- `result.json` 中的 `summary` 是可选字段。历史记录会在得分旁显示单行、最多 16 个字符的摘要，例如 `0.75:3/4`。

</details>

### 原始资源

原始文件和凭证存放在插件仓库之外。每个流程用[资源索引](process_template/raw_resources/index.json)记录 `id`、`status`、`get_idx` 和 `note`。

<details>
<summary>响应资源请求、更新版本或开启通知</summary>

1. 提案模型调用 `request_raw_resource` 后，查看 `raw_resources/<id>/get_<n>/request_human.md`。同一资源一次只保留一个待处理请求，备注为 `human 正在找`。更新期间，上一个版本可以继续使用，除非请求明确要求停用。
2. 写入 `human_response.md`，把原始文件放进 `files/`。将 `status` 设为 `可用`，把 `get_idx` 设为新编号，清空或更新 `note`。如果无法获取，请说明原因和替代方案。状态为 `不可用` 且备注不再是待处理标记，表示请求已经结束。
3. 下次运行会生成 `files_checksum`，记录哈希、大小和路径。封存后请保留原文件，更新时新建 `get_<n>`。插件在 `raw_resources.yml` 中声明 `mount: true` 后，其服务就可以通过 `/raw_resources/<id>/` 只读访问资源。
4. 如需飞书通知，将自定义机器人地址写入 `lark-webhook` 资源的 `files/lark_webhook`，权限设为 `600`。资源请求、验证结果和等待人工参与的网页会话都可以触发通知。设置 `AE_NOTIFY_WEBHOOK=off` 即可关闭。

</details>

## 各个角色能看到什么

每个会话都在对应的用户账户下运行，拥有隔离的文件系统、进程和网络命名空间。两层提案模型都看不到最终评测记录。

- **任务智能体** 可以读取自己的 `/task/` 和只读插件版本，看不到 Git 历史、策略、演化记录或校验脚本。引擎保留它的工作目录和会话状态。
- **单步提案模型** 可以读取所有演化任务及其校验脚本、本轮步骤、经过筛选的 Git 历史、策略提示词和只读原始资源。它看不到验证任务，也看不到前几轮的记录。
- **外层提案模型** 可以查看全部分支、演化和验证任务、对应的校验脚本及历史记录。它只能修改提案策略并记录变更，无法访问原始资源、Docker 或网页工具。

<details>
<summary>仓库视图、静态插件与服务隔离</summary>

- 单步提案模型在经过筛选的仓库副本中修改插件。[`make_view` 和 `graft`](ae/gitx.py) 负责在副本和完整仓库之间映射提交，因此两边的提交 ID 可能不同。策略位于 `bundles/evolve-proposer/`，不会安装到任务会话中。
- 每个[静态插件](process_template/static-plugins/)都有独立的 Git 仓库。单步提案模型加载 `ae-session`、`deepseek-harness-docs` 和 `clinical-norms`，其中 `clinical-norms` 从同名原始资源构建索引。外层提案模型只加载 `ae-session`。任务会话不加载提案专用插件。
- 默认使用静态插件的 `master` 分支。可通过 `--static-commits static_<name>=<commit>,...` 固定版本。[`engine/bin/update_static --process-id demo`](bin/update_static) 会把模板更新提交到对应仓库，保留被 Git 忽略的构建产物。续跑可能使用更新后的引擎和静态插件。
- 插件服务的名称为 `<plugin>_<service>`，可以访问自身插件、blob 和声明挂载的资源。`ssh <service-id>` 使用当前会话对应的服务账户。[镜像准备代码](ae/images.py)会为 `service-image.tar.zst` 添加用户、公钥和 SSH 服务。并发加载同一镜像时只处理一次。
- 任务专属的 `back/<service>/` 只在它自己的网络中运行。下个任务接手前，引擎会清理服务。服务启动失败会产生 `infra_error`，演化时按零分计，验证和评测阶段最多尝试三轮。

</details>

## 提交检查

[提交检查代码](ae/gate.py)限定了每层提案模型可以改动的内容。在提案会话里运行 [`ae-check --compose`](runtime/bin/ae-check)，可以在提交前检查改动。

<details>
<summary>插件改动、策略更新与重试规则</summary>

**单步提案模型**在本轮分支上提交一次改动。它只能修改插件，并为每个改动过的插件追加 `evolutions/<run>/step-<j>/proposer.md`。`bundles/` 和已有记录都必须保持原样。引擎会检查改动是否违反[插件规则](runtime/lib/aerules.py)、是否含有已知密钥、服务镜像能否加载，以及插件能否一起用于任务会话。超过 10 MiB 的文件用 [`ae-blob`](runtime/bin/ae-blob) 管理。

没有提交或提交被拒绝时，引擎会在同一份副本中给出原因，允许再试一次。重试失败就保留原检查点。提交被拒绝或撤销后，引擎只会清理本阶段引入且已无任何提交引用的 blob。

**外层提案模型**在下一轮的分支上修改 `bundles/evolve-proposer/prompts/*.md`，并在同一目录树下追加 `evolutions/<run>/cycle-<k>/outer.md`。每项修改都要注明依据的演化步骤。至少保留一个可用的提示词，并用 [`ae-strategy-check`](runtime/bin/ae-strategy-check) 检查。

策略中不能出现任务类别、验证集独有的文本、验证任务名、密钥或可选文件 `verifications/forbidden_terms.txt` 中列出的词条（每行一个）。提交被拒绝时允许重试一次。如果没有提交，则沿用原策略。

</details>

## 测试

- **本地演示** · 普通 Linux 用户可以直接[跟随两轮演化](#本地演示)。
- **完整单元测试** · 在 Linux 主机上以 root 身份执行[整套测试](tests/unit_test.py)，以便修改文件属主和创建网络命名空间。测试使用临时目录，无需集群或模型。部分用例还会使用 Git、rsync、`pdftotext`、Node.js 和已安装的 `dsh` 软件包。

```bash
/usr/bin/python3 engine/tests/unit_test.py
```

<details>
<summary>在专用主机上执行端到端测试，共 13 次运行</summary>

**脚本会重建 `processes/engine-test/`。** 请在[完成配置](#主机配置)、可随时重置的测试主机上以 root 身份执行。如果设置了 `AE_TEST_SHARED`，测试还会替换对应的 `engine-test_*` 数据目录。预计耗时约 20 分钟，具体取决于主机。

```bash
engine/tests/run_engine_test.sh
```

[测试脚本](tests/run_engine_test.sh)使用[按脚本应答的模型](tests/scripted_llm/)，覆盖版本筛选、提交重试、中断恢复、网页任务、服务隔离、裁判访问、单批 1,024 个任务、指定检查点评测和更换任务模型。[检查程序](tests/check_engine_test.py)会核对运行记录、会话隔离、Git 仓库、blob 存储及主机状态。各阶段日志位于 `processes/engine-test/reproduce/<run>/run/test-<part>.log`。

</details>

## 源码导航

- **命令与配置** · [命令行](ae/cli.py) · [流程](ae/process.py) · [模型](ae/models.py) · [任务](ae/taskconf.py) · [原始资源](ae/rawres.py)
- **执行与决策** · [运行](ae/run.py) · [步骤](ae/step.py) · [提交检查](ae/gate.py) · [历史汇总](ae/digest.py)
- **运行环境** · [集群](ae/cluster.py) · [镜像](ae/images.py) · [防火墙](ae/firewall.py) · [会话工具](runtime/bin/)

[返回本地演示](#本地演示) · [项目主页](../README_cn.md) · [English](README.md)
