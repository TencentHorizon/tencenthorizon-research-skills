# Tencent Horizon 调研技能库

腾讯调研（Tencent Horizon）是腾讯旗下以调研能力为核心的独立内容研究品牌。

可信的调研结论，建立在规范的数据处理和严格的成果质检之上。本技能库源自腾讯调研多年的一线研究实践，是在大量调研项目中反复验证、长期沉淀形成的调研工作方法体系，现面向公众开源，供研究者参照专业调研团队的工作标准开展问卷研究。

技能库以 plugin 形式提供，包含五个技能，可由支持技能的 AI 工具调用，按照调研行业的规范流程完成问卷数据的清洗加权、交叉统计、可视化呈现与建模分析，以及报告文稿的发布前质检。

## 技能构成

![技能构成与数据流程](assets/workflow.png)

<table>
<tr><th nowrap="nowrap">技能</th><th>功能</th><th>输入</th><th>输出</th></tr>
<tr><td nowrap="nowrap"><a href="skills/survey-weight/SKILL.md">survey-weight</a><br>清洗加权</td><td>自动识别性别、年龄、学历等人口学题目，完成去重、专注度检验与异常筛查，并按人口结构进行 IPF 加权</td><td>原始问卷数据（xlsx 或 csv）</td><td>完成清洗并附权重列的数据表</td></tr>
<tr><td nowrap="nowrap"><a href="skills/survey-stats/SKILL.md">survey-stats</a><br>交叉统计</td><td>按性别、年龄、学历、城市等级等维度进行交叉统计，维度档位由数据自动识别，支持题目间交叉与加权计算</td><td>清洗加权后的数据表</td><td>含封面的统计结果 Excel</td></tr>
<tr><td nowrap="nowrap"><a href="skills/survey-dashboard/SKILL.md">survey-dashboard</a><br>可视化看板</td><td>将统计结果转换为可离线浏览的交互式看板，支持多种图表、分组对比与图片导出</td><td>统计结果 Excel</td><td>单个 HTML 文件</td></tr>
<tr><td nowrap="nowrap"><a href="skills/smart-modeling/SKILL.md">smart-modeling</a><br>智能建模</td><td>面向不熟悉数据建模的使用者，依据数据特征自动选择回归、分类或问卷分析路径并完成建模</td><td>结构化数据表</td><td>模型结果与解读</td></tr>
<tr><td nowrap="nowrap"><a href="skills/report-qc/SKILL.md">report-qc</a><br>报告质检</td><td>对报告文稿进行发布前质检，覆盖错别字与用词、表达规范、格式、事实核验四个维度，并可对专家引用进行专项核验</td><td>报告文稿</td><td>按优先级排序的校验结果与修改建议</td></tr>
</table>

前三个技能依次衔接，构成完整的问卷分析流程，也可单独使用。smart-modeling 与 report-qc 独立使用，后者用于报告成稿后的发布前检查。

## 使用方法

**方式一　交给 AI 工具**

将下面这句话发给所用的 AI 工具，并附上需要处理的问卷数据或报告文稿。

```text
请阅读 https://github.com/TencentHorizon/tencenthorizon-research-skills 中的 AGENTS.md，按其中的说明使用调研技能，帮我处理这份问卷数据。
```

**方式二　手动安装**

1. 下载或克隆本仓库。
2. 将 `skills/` 目录下所需的技能文件夹置于所用 AI 工具的技能目录，或由 AI 工具直接读取对应的 `SKILL.md`。
3. 按各技能 `SKILL.md` 中“运行环境”一节安装依赖，所需均为常用的 Python 数据分析库。report-qc 不含脚本，无需安装依赖。
4. 向 AI 工具提供数据文件并说明需求，例如“对这份问卷数据进行清洗和加权”“基于加权后的数据生成交叉统计表”“将统计表生成看板”“对这份报告进行校验”。

清洗规则、加权维度、交叉题目、缺失值处理等影响分析结果的事项，技能将在执行前提请使用者确认。

AI 工具使用本仓库前，请先阅读 [AGENTS.md](AGENTS.md)。

## 数据安全

数据处理类技能均在使用者本地环境运行，脚本不联网，不上传任何数据，不修改原始数据文件。report-qc 不含脚本，其事实核验环节依赖 AI 工具自身的联网检索能力，仅检索待核验的公开信息。

## 数据与组件来源

| 项目 | 来源 |
|---|---|
| 人口结构比例 | 第七次全国人口普查公开数据 |
| 城市分级表 | 依据第一财经 2025 年发布的城市分级榜单整理 |
| 看板集成的第三方开源组件 | 名称与许可信息详见 [THIRD_PARTY_NOTICES.md](skills/survey-dashboard/THIRD_PARTY_NOTICES.md) |

## 相关资源

腾讯调研公开发布的调研文章与研究报告，收录于[腾讯调研内容库](https://github.com/TencentHorizon/tencenthorizon-research)。如需获取调研数据，请访问[腾讯调研数据开放平台](https://openresearch.tencent.com)。

## 开源许可

本仓库依据 [Apache License 2.0](LICENSE) 开源。
