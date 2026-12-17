# CoEvolve

CoEvolve 是一个人和 AI 共用的实验记录工具。双方先独立预测，再交换理由、约定行动，最后用真实结果分别核对个人、模型和共同决定。适合想长期和 AI 一起工作，又想知道自己究竟学会了什么的人。

## 五分钟试一次

使用 Python 3.10 或更高版本，在仓库根目录执行。离线演示和测试只用标准库。

```sh
python3 demo.py
python3 -m unittest -v
```

演示的起点是一个人像摄影师。两位找产品摄影的用户认为他不合适。下次有人要拍人像，还应该展示他的个人站吗？

七组虚构样例比较两种策略。旧规则在不同查询下各收一次否定就屏蔽整站。候选规则去掉几个固定的查询前缀，只在同类需求下累计两次否定才过滤。这是一个用于讨论的简化策略。

| 模拟结果 | 误删应保留的站 | 误留应过滤的站 |
|---|---:|---:|
| 跨查询屏蔽 | 2 | 1 |
| 按需求过滤 | 1 | 0 |

七组中的一个关键反例是 repeat.example。同一个人重复点击两次，候选策略也会误删。样例的期望标签预先写在 demo.py 中。这些数字只说明固定样例，真实搜索效果仍要用独立需求验证。

## 用 SuperOPCHub 现场演示

需要你自己的可信 [SuperOPCHub](https://github.com/xiaGuangHui1/SuperOPCHub) 源码。指向包含 services/evolve/evolve.py 且提供 analyse() 的 api 目录。下例假设两个仓库并排放置。

```sh
python3 demo.py --api ../SuperOPCHub/api
python3 demo.py --api ../SuperOPCHub/api --live
```

第一条命令把虚构反馈传给真实的 analyse()，在内存里比较候选规则。第二条还会调用模型并记录现场交互。演示会导入指定目录中的 Python 代码，请只使用自己信任的版本。

1. 展示问题，模型先独立预测，等人写下判断和理由再揭晓。
2. 讨论后记录方案。程序始终回放两种固定策略，现场意见保留为文字。
3. 观察重复点击导致的误删，请参与者在新领域提出反例。用新案例检验他有没有学会区分「某次不匹配」和「证据足以排除所有任务」。
4. 将现场判断和迁移练习加入本地 notes。用 nightly.py 提出下一轮可推翻的实验。现场演示本身不生成个人能力分数。

## 建立自己的实验记录

默认的模型入口是已登录的 Codex CLI。new、demo.py --live 和有新材料的 nightly.py 会调用模型，消耗对应额度。其他命令可离线执行。以下是命令格式，参数需换成实际判断和证据。

```sh
python3 evolve.py new '修改排序能降低误删吗？' '在同一批未见需求上误删减少，且误留不增加'
python3 evolve.py status
python3 evolve.py vote 1 是 '在看模型答案前写下理由'
python3 evolve.py decide 1 是 '约定样本和验收办法'
python3 evolve.py result 1 否 '填写真实结果与可核查的证据'
python3 evolve.py accept 1 '经验' '适用范围' '哪些结果足以推翻它'
python3 evolve.py retire 1 '出现的新证据'
```

题号由程序分配。先提交个人判断，再显示模型判断。封存由程序界面控制，数据库由本机用户管理。核验完成后由人决定是否采纳。撤回会保留历史，同时从当前共同知识中移除。三组命中数反映同一批预测的结果，跨期比较还要考虑题目难度和样本量。

## 协作记录与复盘

```sh
python3 evolve.py record '记录一次分歧、预期或实际结果'
python3 nightly.py --preview
python3 nightly.py
python3 evolve.py export
```

record 省略正文时从标准输入接收，可接入本地回答结束钩子。预览保留原进度，正式复盘每天最多一份，每次最多取 20 条新记录。可用本机调度器按日运行 nightly.py。一个模型从观察、评审、质疑、研究、教学、执行、实验和分工八个角度提出建议。程序把人采纳的经验带入后续复盘。算法修改需要另行实施和验证。

## 数据归属与模型替换

- 运行记录在 ~/.coevolve，设置 COEVOLVE_HOME 可以换到源码树之外的目录。SQLite 保存原始记录，Markdown 供阅读，export.json 供迁移。未揭晓的模型预测从导出中隐藏，完整备份请保留本地数据库。
- 模型会收到本次题目和标准，或本批记录、最近已揭晓的决定与已采纳经验。只导入你愿意交给对应模型处理的材料。个人协作约定可参考 [模板](examples/profile.md)。
- 可将 COEVOLVE_COMMAND 设为 JSON 格式的命令数组，例如 ["python3","/absolute/path/adapter.py"]。适配器从标准输入读取含 prompt 和 schema 的 JSON，向标准输出返回符合 schema 的 JSON 对象。程序在临时目录调用适配器，使用绝对路径。
- 核心工具独立于具体知识库和操作系统的调度器。发布到外部服务前可以自行选择导出的内容。

## 许可

[GNU Affero General Public License v3.0](LICENSE)

## 接入 SuperOPCHub

在 nightly.py 之前运行 `python3 superopchub.py`，通过 curl 获取公开汇总，提取报告日期和计数，写入本地 notes。同一份数据只导入一次。导入本身不调用模型。相邻日期的 30 天窗口重叠，不能直接相加。四个互动案例可在[搜索实验室](https://superopchub.com/evolution.html)独立回放。
