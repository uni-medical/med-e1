<p align="center">
  <a href="https://uni-medical.github.io/med-e1/?lang=zh-Hans" title="打开 med-e1 官网">
    <img src=".github/assets/med-e1.svg" width="100%" alt="med-e1 — 医疗智能体的行动基础设施">
  </a>
</p>

<p align="center">
  <a href="README.md" title="English"><img src=".github/assets/nav/language-cn.svg" width="19%" height="46" alt="English"></a>
  <a href="https://uni-medical.github.io/med-e1/?lang=zh-Hans" title="浏览医疗插件"><img src=".github/assets/nav/plugins-cn.svg" width="17%" height="46" alt="插件"></a>
  <a href="#参与贡献" title="了解如何参与贡献"><img src=".github/assets/nav/contribute-cn.svg" width="21%" height="46" alt="贡献"></a>
  <a href="#演化引擎" title="了解演化引擎"><img src=".github/assets/nav/engine-cn.svg" width="17%" height="46" alt="引擎"></a>
  <a href="https://arxiv.org/abs/2612.35112" title="在 arXiv 阅读论文"><img src=".github/assets/nav/paper-cn.svg" width="19%" height="46" alt="论文"></a>
</p>

[![med-e1](.github/assets/med-e1-inline.svg)](https://uni-medical.github.io/med-e1/) 为 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) 提供 [89 个医疗插件](#插件目录)，可用于检索医学文献、核对药品标签和计算临床评分。仓库还包含构建这些插件的[演化引擎](#演化引擎)。

<p align="center">
  <a href="https://uni-medical.github.io/med-e1/?lang=zh-Hans#.plugins" title="查找插件并查看安装步骤"><img src=".github/assets/guide-cn.svg" width="32%" height="46" alt="浏览插件指南"></a>
  <a href="https://uni-medical.github.io/med-e1/?lang=zh-Hans#drugbank.navigator" title="逐步体验 DrugBank 检索"><img src=".github/assets/demo-cn.svg" width="32%" height="46" alt="逐步体验 DrugBank 检索"></a>
  <a href="https://huggingface.co/datasets/med-e/med-e1/blob/main/README_cn.md" title="在 Hugging Face 下载数据包"><img src=".github/assets/data-cn.svg" width="32%" height="46" alt="从 Hugging Face 下载数据包"></a>
</p>

[![论文图 3。左侧色带的宽度表示每类来源的数量，右侧展示 15 个工具和 4 个临床技能。](.github/assets/library.png)](.github/assets/library.png)

<sub><strong>模型部署</strong> &nbsp;·&nbsp; 为遵守部分参考资料的使用条款，论文中的所有任务模型均由我们自行部署并通过 vLLM 提供服务，未通过在线 API 调用。</sub>

## 评测结果

启用插件后，**8 个模型在三项评测上均有提升**。下图和表格展示了它们在 4,190 项任务上的表现。

[![论文图 1。灰色条为基线，绿色斜纹条为同一模型启用插件后的得分，右侧数字为提升的分数。](.github/assets/benchmarks.png)](.github/assets/benchmarks.png)

每格上行是**基线得分 → 启用插件后的得分**，下行是配对分差，括号内为标准误。同一列内，绿色越深，提升越大。

<a href=".github/assets/benchmark-table.svg">
  <picture>
    <source media="(max-width: 700px)" srcset=".github/assets/benchmark-table-mobile.svg">
    <img src=".github/assets/benchmark-table.svg" width="100%" alt="图 1 中各模型在三项评测上启用插件前后的得分、配对分差和标准误。LingSante-3.1-flash 的 MentalHealthBench 仍在评测中。">
  </picture>
</a>

## 快速开始

**把临床计算器装进你的 DeepSeek Harness。** 内置 42 个公式，无需下载数据包。[安装其他插件 →](#安装单个插件)

<details>
<summary><strong>用终端安装</strong> · 可跳过下方第 1、2 步</summary>

在任意目录执行。以下命令用于 `dsh web`。使用其他配置时，把 `web` 换成 `tui`、`headless` 或自己的配置名。每个配置只需安装一次共享服务 `medref`，已有时可跳过这条命令。

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medref'
```

在同一配置中安装计算器。

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medical-calculator'
```

用 `dsh plugin --profile web list --depth=0` 查看已安装的包。如果原配置正在运行，请重启它。使用 `headless` 时，把第 3 步的提示词传给 `dsh headless "你的问题"`。[环境准备与配置选择](#安装)

</details>

**1. 添加插件市场。** 在 `dsh web` 中打开「插件」，在「实验性插件」下启用「自定义插件索引」。dsh 0.2 版请点「更多 → 自定义插件市场」。进入「发现 → 添加索引源」，粘贴以下地址，点击「添加」。每个配置只需添加一次。

```text
https://uni-medical.github.io/med-e1/index.json
```

**2. 安装并启用计算器。** 在「发现」中依次搜索下列名称。每次点击「安装」并确认，完成后点击「立即启用」。

- [`medref`](https://uni-medical.github.io/med-e1/?lang=zh-Hans#medref.install) 是共享服务，需 Python 3.10+ 和 SQLite FTS5。已启用时可跳过。
- [`medical-calculator`](https://uni-medical.github.io/med-e1/?lang=zh-Hans#medical-calculator.install) 提供 `medical_calculator` 工具。在「已安装」中确认两个开关均已打开。

[![DeepSeek Harness 中已启用 medical_calculator 和 medref](.github/assets/dsh-installed-cn.png)](.github/assets/dsh-installed-cn.png)

**3. 新建对话，试算 CURB-65。** 在已配置好模型的 Harness 中粘贴这段模拟病例。

```text
请用 medical_calculator 的 curb65 公式评分。
患者 72 岁，患社区获得性肺炎，无新发意识混乱，
呼吸频率 32 次/分，血压 112/68 mmHg。
先在缺少尿素结果时报告评分范围，
再补入 BUN 28 mg/dL 重新评分，解释每一分的依据。
```

检查智能体是否**调用了两次工具**。第一次因缺少尿素结果，评分范围为 **2–3 分**。第二次将 BUN 换算为尿素 10 mmol/L，最终为 **3 分**。[回放两次调用](https://uni-medical.github.io/med-e1/?lang=zh-Hans#medical-calculator.navigator) · [查看五项评分依据](plugins/medical-calculator/formulas/curb65/README.md) · [对照另一例评分](https://uni-medical.github.io/med-e1/?lang=zh-Hans#medical-calculator.compare-1)

## 安装

<details>
<summary><strong>还没有 DeepSeek Harness？</strong> 安装并启动 dsh</summary>

请准备 Git 和 Node.js 24。[medref 服务](plugins/medref/README.md)还需要 Python 3.10+，其中 SQLite 需支持 FTS5。Harness 会自动启动服务。计算器已在 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) 的 `0.2.1-rc.5` 和 `0.3.0-rc.4` 上测试。

```sh
npm install -g @deepseek-ai/dsh@0.3.0-rc.4
dsh web
```

在 Harness 中配置模型后，按[快速开始](#快速开始)安装插件。如需直接请求本地服务，可查看 [medref 文档](plugins/medref/README.md#without-dsh)。

</details>

### 安装单个插件

在[插件指南](https://uni-medical.github.io/med-e1/?lang=zh-Hans#.plugins)中选一个插件，先看「依赖」里还缺哪些服务或工具。可以用[插件市场](#快速开始)安装，也可以在「安装插件」中填入配置名，复制生成的命令。每条命令只安装当前插件，缺少的依赖也要装到**同一个配置**中。

| 你平时的启动方式 | 安装时使用 |
| --- | --- |
| `dsh web` | `--profile web` |
| `dsh tui` | `--profile tui` |
| `dsh headless` | `--profile headless` |
| `dsh --profile research` | `--profile research` |

例如，下面的命令只把 [MedlinePlus 数据源](https://uni-medical.github.io/med-e1/?lang=zh-Hans#medlineplus.install)装进 `web`。它的 [6.7 MB 数据包](#数据下载)需要有访问权限的 Hugging Face 账号才能下载。

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medlineplus'
```

<details>
<summary><strong>试用 MedlinePlus</strong> · 让智能体检索并阅读原文</summary>

数据源提供文档。智能体还需要 [medref 服务](plugins/medref/README.md)、[检索工具](plugins/search-medical-references/README.md)和[阅读工具](plugins/get-reference/README.md)才能使用这些文档。按需执行以下命令，跳过已安装的组件。

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medref'
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/search-medical-references'
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/get-reference'
```

[加载数据包](#数据下载)后，在同一配置中新建对话，粘贴以下请求。

```text
用 search_medical_references 在 medlineplus 中检索 asthma，
用 get_reference 读取第一条结果，返回条目编号、标题和网址。
```

核对返回的 [Asthma 原文](https://medlineplus.gov/asthma.html)和条目编号 `medlineplus:2`。[回放检索过程](https://uni-medical.github.io/med-e1/?lang=zh-Hans#medlineplus.navigator)

</details>

<details>
<summary><strong>管理插件</strong> · 检查安装、固定版本或卸载</summary>

在「插件」中检查开关是否已启用，也可以运行 `dsh plugin --profile web list --depth=0` 查看该配置中安装的包。插件市场会安装确认框中显示的 Git 提交版本。通过终端安装时，可把 `#main` 换成 `#` 加提交哈希来固定版本。

如需从 `web` 单独卸载计算器，运行 `dsh plugin --profile web remove @med-e1/medical-calculator`。其他工具仍在使用 `medref` 时，请保留它。

</details>

### 安装全部插件

<details>
<summary>可选 · 将全部 89 个插件装到单独的 headless 配置中</summary>

请在 Bash 中执行。脚本将当前仓库链接到名为 `med-e1` 的配置，如果配置不存在会自动创建。安装后请保留仓库目录。

```sh
git clone https://github.com/uni-medical/med-e1.git
cd med-e1
./install.sh
```

可用 `--profile NAME` 指定其他配置，用 `--git COMMIT` 安装指定版本。[70 个 SQLite 数据包](#数据下载)共 **2.38 GB**，本次从零安装时，合并后的全文索引另占约 **1.85 GB**。请先完成 [UpToDate](https://uni-medical.github.io/med-e1/?lang=zh-Hans#uptodate.install) 和 [AACOM 术语表](https://uni-medical.github.io/med-e1/?lang=zh-Hans#aacom-glossary.dependencies)的单独配置，再运行 `dsh --profile med-e1 "你的问题"`。

</details>

## 数据下载

内置计算器无需数据包。许多医学资料来源需要 [med-e/med-e1 数据集](https://huggingface.co/datasets/med-e/med-e1/blob/main/README_cn.md)中的 SQLite 文件。**数据集目前为私有**，需要有访问权限的账号才能下载。安装来源插件后，还需加载对应文件才能检索文档。

- **由 Harness 自动下载**　在启动 `dsh` 的环境中设置有读取权限的 `HF_TOKEN`。[medref](plugins/medref/README.md#configuration) 会下载已启用来源缺少的数据包，并校验 SHA-256。
- **手动下载**　打开插件页的「安装插件」，下载对应文件，保留原始文件名 `<sha256>.sqlite`。默认放在 `~/.dsh/med-e1/blobs/`，自定义了 `MEDREF_DATA` 时放在 `$MEDREF_DATA/blobs/`。放入文件后重启 Harness。
- **UpToDate**　已有服务时设置 `UPTODATE_MCP_URL`。[独立服务镜像](plugins/uptodate/README.md#data)仅供订阅机构内部部署。

<details>
<summary>下载并校验 70 个数据包 · 2.38 GB</summary>

使用有访问权限的账号，在[全量安装](#安装全部插件)的仓库根目录执行以下命令，将文件下载到仓库的 `blobs/` 目录。

```sh
python3 -m pip install -U huggingface_hub
hf auth login
python3 market/download.py
```

[下载脚本](market/download.py)按各插件清单校验文件大小和哈希值，跳过 UpToDate 镜像。首次使用时，`medref` 会把 67 个全文数据包合并为一个索引，后续会话可直接复用。

</details>

<details>
<summary>缓存路径、可选的 API 密钥和来源条款</summary>

- `MEDREF_DATA` 默认为 `~/.dsh/med-e1`。设置 `DSH_HOME` 后，默认为 `$DSH_HOME/med-e1`。手动下载的文件也可放入该目录的 `blobs/` 子目录，供不同配置共用。
- 如需登录下载，在运行 `dsh` 的环境中设置有读取权限的 `HF_TOKEN`。[PubMed](https://uni-medical.github.io/med-e1/?lang=zh-Hans#pubmed.credentials) 和 [openFDA](https://uni-medical.github.io/med-e1/?lang=zh-Hans#openfda.credentials) 分别支持可选的 `NCBI_API_KEY` 和 `OPENFDA_API_KEY`。
- 各来源有独立的使用条款，下载前请查看来源 README 的 **License** 一节。安装插件不代表获得内容授权。如有疑问，请[咨询维护者](https://github.com/uni-medical/med-e1/issues/new)或联系权利人。请勿在公开问题中提交凭证或患者信息。

</details>

### 数据流向与隐私

避免在查询中包含患者身份信息，并单独检查模型提供商和外部服务器的数据处理方式。客户端默认访问回环地址。Python HTTP 服务监听 `0.0.0.0`，请限制端口访问。

<details>
<summary>查看本地处理、外部请求和日志记录的范围</summary>

**服务主机上的处理**

9 个工具以 JSON 格式将参数发送给 `medref`，默认使用本地服务，也可以通过 `MEDREF_URL` 指定远程服务。数据就绪后，全文检索、索引文档读取、计算以及 LOINC 和 ClinVar 查询均在服务主机上完成。

**发往外部的请求**

- **文献与文档**　检索词、筛选条件和记录编号可能发给 `eutils.ncbi.nlm.nih.gov` 或 `www.ebi.ac.uk`。读取外部文档也可能将编号发给 `www.ncbi.nlm.nih.gov`。读取 Bookshelf 章节时，`web.archive.org` 和 `archive.org` 可能收到包含 NBK 编号的链接。
- **药品标签与召回**　药名、产品名和查询参数可能发给 `api.fda.gov`。NCBI 和 openFDA 可能分别收到对应的服务密钥。
- **术语表**　查询词保留在服务主机。缺少文件时，`web.archive.org` 可能收到固定的资源链接。
- **UpToDate**　工具参数发往 `UPTODATE_MCP_URL`，默认为 `http://127.0.0.1:8000/mcp`。
- **数据包**　`HF_ENDPOINT`（默认为 `huggingface.co`）可能收到数据集名、数据包编号和已配置的访问令牌。

**日志与缓存**

服务事件和错误保存在 `$MEDREF_DATA/run/medref.log`，HTTP 请求行与状态写入标准错误。Bookshelf 章节默认缓存在 `/tmp/medref-chapters`。分享日志或缓存前请检查内容。

</details>

## 插件目录

**来源**提供资料，**工具**负责检索、阅读或计算，**技能**指导智能体如何完成任务。比如，回答患者问题时，智能体可以先检索 MedlinePlus，读到相关段落，再根据[患者问答技能](plugins/patient-clinical-question-reply/README.md)用通俗的语言解释原文。

[89 个插件](catalog.json)包括 **75 个来源、9 个工具插件、4 个技能和 1 个共享服务** [medref](plugins/medref/README.md)。每个工具插件注册一个工具，来源之一 [UpToDate](plugins/uptodate/README.md) 还通过独立的 MCP 服务提供 6 个工具，合计 **15 个可调用工具**。

<details>
<summary><strong>15 个工具</strong> · 各自能返回什么</summary>

**检索和阅读**

- [`search_medical_references`](plugins/search-medical-references/README.md) 在本地全文索引中检索，返回命中片段和文档编号。
- [`get_reference`](plugins/get-reference/README.md) 根据编号读取原文或指定章节。
- [`pubmed_search`](plugins/pubmed-search/README.md) 检索 PubMed 或 Europe PMC，按需获取开放全文。

**药物查询与临床计算**

- [`drug_profile`](plugins/drug-profile/README.md) 汇总药物标识、标签和专论中的相关章节。
- [`drug_recall`](plugins/drug-recall/README.md) 查询 FDA 公布的产品召回等执法记录。
- [`medical_calculator`](plugins/medical-calculator/README.md) 计算 42 种临床公式和评分，附公式与出处。

**编码、变异与术语**

- [`loinc_lookup`](plugins/loinc-lookup/README.md) 在检验名称与 LOINC 编码之间双向查询。
- [`clinvar_lookup`](plugins/clinvar-lookup/README.md) 在 ClinVar 中按胚系变异或基因查询分类。
- [`osteopathic_terminology`](plugins/osteopathic-terminology/README.md) 返回 AACOM 术语表中的整骨医学定义。

**连接 UpToDate**

[6 个 MCP 工具](plugins/uptodate/README.md#tools)分别提供主题检索、原文阅读、药物专论、肾功能相关剂量、相互作用查询和计算器。

</details>

<details>
<summary><strong>4 个临床技能</strong> · 不同任务如何使用证据</summary>

| 技能 | 适用场景 |
|---|---|
| [临床决策](plugins/clinical-decision/README.md) | 结合病例比较下一步方案，并说明选择依据。 |
| [病历书写](plugins/ehr-clinical-note/README.md) | 核对病历、检验和用药记录，起草临床笔记、评估或计划。 |
| [患者问答](plugins/patient-clinical-question-reply/README.md) | 用读者能理解的语言解释症状、检查、报告或治疗。 |
| [心理支持](plugins/mental-health-support-reply/README.md) | 回应情绪和关系困扰，识别需要优先处理的安全问题。 |

</details>

<details>
<summary><strong>75 个来源</strong> · 按 11 个类别浏览</summary>

### 数据来源分类

[medref 服务](plugins/medref/README.md)接入 67 个全文索引来源（93,375 份文档）、3 个结构化数据库、3 个在线服务和 AACOM 术语表。UpToDate 单独接入。点击下方名称可查看对应来源的 README。

**教科书与参考书（23）**<br>
[Adams & Victor](plugins/adams/README.md) · [Braunwald](plugins/braunwald/README.md) · [Campbell’s Orthopaedics](plugins/campbell-ortho/README.md) · [Campbell Walsh Wein Urology](plugins/campbell-walsh/README.md) · [DSM-5-TR](plugins/dsm5/README.md) · [Foundations of Osteopathic Medicine](plugins/foundations-omt/README.md) · [Goodman & Gilman](plugins/goodman/README.md) · [Gordis](plugins/gordis/README.md) · [Guyton & Hall](plugins/guyton/README.md) · [Harrison’s](plugins/harrison/README.md) · [Jawetz](plugins/jawetz/README.md) · [Katzung](plugins/katzung/README.md) · [Langman](plugins/langman/README.md) · [Merck Manual](plugins/merck/README.md) · [Moore](plugins/moore/README.md) · [Neligan](plugins/neligan/README.md) · [Nelson](plugins/nelson/README.md) · [PathologyOutlines](plugins/pathologyoutlines/README.md) · [Robbins & Cotran](plugins/robbins/README.md) · [Savarese](plugins/savarese/README.md) · [StatPearls](plugins/statpearls/README.md) · [Williams Gynecology](plugins/williams-gyn/README.md) · [Williams Hematology](plugins/williams-hem/README.md)

**临床指南（30）**<br>
[AAD](plugins/aad/README.md) · [AAN](plugins/aan/README.md) · [AAO-HNS](plugins/aao-hns/README.md) · [AAO PPP](plugins/aao-ppp/README.md) · [AAOS](plugins/aaos/README.md) · [AAP](plugins/aap/README.md) · [ACC](plugins/acc/README.md) · [ACEP](plugins/acep/README.md) · [ACG](plugins/acg/README.md) · [ACOG](plugins/acog/README.md) · [ACR Rheumatology](plugins/acr/README.md) · [ACR Appropriateness Criteria](plugins/acr-ac/README.md) · [ADA](plugins/ada/README.md) · [AHA](plugins/aha/README.md) · [APA](plugins/apa/README.md) · [ASH](plugins/ash/README.md) · [ASPEN](plugins/aspen/README.md) · [ASTRO](plugins/astro/README.md) · [ATS/CHEST](plugins/ats-chest/README.md) · [AUA](plugins/aua/README.md) · [CDC MEC](plugins/cdc-mec/README.md) · [CDC STI](plugins/cdc-sti/README.md) · [CDC TB](plugins/cdc-tb/README.md) · [Endocrine Society](plugins/endocrine/README.md) · [ESC](plugins/esc/README.md) · [ESE](plugins/ese/README.md) · [IDSA](plugins/idsa/README.md) · [KDIGO](plugins/kdigo/README.md) · [NCCN](plugins/nccn/README.md) · [USPSTF](plugins/uspstf/README.md)

| 分类 | 来源 |
|---|---|
| 临床标准、政策与伦理（5） | [ACGME](plugins/acgme/README.md) · [AMA Ethics](plugins/ama-ethics/README.md) · [临床标准](plugins/criteria/README.md) · [FSMB](plugins/fsmb/README.md) · [Joint Commission](plugins/joint-commission/README.md) |
| 系统综述（1） | [Cochrane](plugins/cochrane/README.md) |
| 药物信息（5） | [DailyMed](plugins/dailymed/README.md) · [DrugBank](plugins/drugbank/README.md) · [NIH ODS](plugins/ods/README.md) · [openFDA](plugins/openfda/README.md) · [RxNorm](plugins/rxnorm/README.md) |
| 术语与编码（5） | [AACOM 术语表](plugins/aacom-glossary/README.md) · [HPO](plugins/hpo/README.md) · [ICD-10-CM](plugins/icd10/README.md) · [LOINC](plugins/loinc/README.md) · [Orphanet](plugins/orphanet/README.md) |
| 计算器与评分（1） | [MDCalc](plugins/mdcalc/README.md) |
| 公众健康信息（1） | [MedlinePlus](plugins/medlineplus/README.md) |
| 基因变异（1） | [ClinVar](plugins/clinvar/README.md) |
| 在线文献检索（2） | [Europe PMC](plugins/europepmc/README.md) · [PubMed](plugins/pubmed/README.md) |
| 临床决策参考（1） | [UpToDate](plugins/uptodate/README.md) |

</details>

## 演化引擎

[演化引擎](engine/README_cn.md)在保持智能体运行框架不变的情况下，逐步改进插件库。使用已发布的插件无需安装引擎。

[![论文图 2。任务智能体运行插件，提案模型修改插件，独立验证任务决定是否保留修改，外层提案模型调整下一轮策略。](.github/assets/engine.png)](.github/assets/engine.png)

- **步骤 1–4** · 智能体使用当前插件完成任务，提案模型查看会话记录并提交一次修改。
- **步骤 5–6** · 经过若干次修改后，引擎在独立验证任务上比较新旧版本。新版满足筛选条件才会保留。外层提案模型可以据此调整下一轮策略。

<details>
<summary>无需集群和模型即可测试引擎</summary>

在 Linux 上准备好 Git、Python 3.10+ 和 PyYAML，在仓库根目录运行[两轮演化演示](engine/README_cn.md#本地演示)。

```sh
/usr/bin/python3 \
  engine/tests/unit_test.py \
  -v -k a_run_from
```

依次看到 `keeps B`、`keeps A`，最后显示 `OK` 即为通过。[完整测试](engine/README_cn.md#测试)还会检查文件属主与网络隔离。

完整运行请参阅[主机配置](engine/README_cn.md#主机配置)和[流程说明](engine/README_cn.md#创建演化流程)。仓库提供运行环境和模板，任务与模型配置需自行准备。请将 `models.yml` 和 `processes/` 保留在本地。

</details>

## 参与贡献

[**阅读贡献指南**](https://uni-medical.github.io/med-e1/?lang=zh-Hans#contribute) · [报告问题](https://uni-medical.github.io/med-e1/?lang=zh-Hans#contribute.problem) · [推荐资料](https://uni-medical.github.io/med-e1/?lang=zh-Hans#contribute.source) · [提交 PR](https://uni-medical.github.io/med-e1/?lang=zh-Hans#contribute.structure)

<details>
<summary>仓库结构</summary>

| 路径 | 内容 |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | 插件开发、本地测试和 PR 流程 |
| [plugins/](plugins/) | 每个插件对应一个 `dsh` 软件包，内含清单和 README |
| [catalog.json](catalog.json) | 插件编号、类型、分类与路径 |
| [engine/](engine/) | 演化引擎、运行环境、模板和测试 |
| [install.sh](install.sh) | 全量安装脚本 |
| [market/](market/) | 在线指南、离线指南和插件市场索引 |
| [upload_blobs.py](upload_blobs.py) | 数据包校验与上传 |
| [NOTICE](NOTICE) | 来源署名与条款 |

</details>

<details>
<summary>构建离线指南</summary>

[GitHub Pages](https://uni-medical.github.io/med-e1/?lang=zh-Hans) 从 `gh-pages` 分支发布双语指南和[插件市场索引](https://uni-medical.github.io/med-e1/index.json)。要用已提交的版本生成离线指南，请在仓库根目录运行以下命令。

```sh
python3 -I market/build.py HEAD "$(mktemp -d)" --offline med-e1.html
```

在浏览器中打开 `med-e1.html`，即可查看插件文档、示例并进行搜索。数据库与服务镜像需另行下载。

</details>

## 引用

```bibtex
@misc{2026mede1,
      title={med-e1: Towards Building Action Infrastructure for Medical Agents by Recursive Self-Improvement},
      author={{MED-E1 Contributors}},
      howpublished={\url{https://github.com/uni-medical/med-e1}},
      year={2026},
}
```

```bibtex
@misc{xu2026mede1buildingactioninfrastructure,
      title={med-e1: Towards Building Action Infrastructure for Medical Agents by Recursive Self-Improvement},
      author={Huihui Xu and Lei Chen and Pengcheng Chen and Yirong Chen and Zhongxing Chen and Ziyang Chen and Ye Du and Qi Duan and Huachen Gao and Shujian Gao and Yun Gu and Xiaolong Hu and Jinhai Huang and Changkai Ji and Yuanfeng Ji and Mingyang Jiang and Jialu Li and Kexin Li and Tianbin Li and Wei Li and Xiaomeng Li and Buwen Liang and Cheng Liang and Wenjian Lin and Xinyao Liu and Sisuo Lyv and Chenglong Ma and Yuanpeng Nie and Rui Ning and Yifan Qi and Xiaoxiao Qin and Zhiwei Shang and Jie Shi and Shanshan Song and Bowen Tan and Cheng Tang and Wenhao Tang and Hongqiu Wang and Shujun Wang and Siqi Wang and Zheng Wang and Jinxuan Xiahou and Xiaobin Xu and Jiangtao Yan and Qiujuan Yan and Mei Yang and Guoli Zhao and Ziyan Huang and Junjun He and Yizhou Yu},
      year={2026},
      eprint={2612.35112},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2612.35112},
}
```

## 联系方式

[huihui.xu@connect.hku.hk](mailto:huihui.xu@connect.hku.hk)
