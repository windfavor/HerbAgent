# 中草药识别与知识科普智能体：实训方案与协作包

项目全称：基于多模态大模型的中草药图像识别与知识科普智能体。
项目编号：HERB-20261209。版本：V1.0（待评审）。编制日期：2026-12-09。
实训周期：2026-12-09—2026-12-18，10个自然日、8个工作日。两名成员，按功能纵向分工；全部案例技术点纳入首版。

## 今日交付

- reports/ 中两份可编辑Word：项目立项报告、软件项目计划。沿用上传模板的章节、封面字段与修订记录，并按实际周期重排甘特图。
- CODEBUDDY.md、drafts/需求调研.md、shared/需求、任务、交接矩阵和架构文件：对应Demo中的文档结构。
- roles/：可直接交给后续需求与规划、架构设计角色的提示词。

## 本地运行 A/B 线

从仓库根目录在 PowerShell 中启动。已有虚拟环境时可以跳过创建步骤。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.knowledge.import_data
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

另开一个 PowerShell 窗口，从仓库根目录启动 Vue 前端。

```powershell
npm.cmd --prefix src/frontend ci
npm.cmd --prefix src/frontend run dev
```

打开 [薄荷知识卡](http://127.0.0.1:5173/herbs/demo_mint) 或 [多图预览](http://127.0.0.1:5173/demo/preview)。Vite 将 `/api` 和 `/demo` 转发到同一个 FastAPI 后端。多图预览也可以 [直接从后端打开](http://127.0.0.1:8000/demo/preview)。选择 1–3 张测试图片、填写部位并确认授权后，页面创建匿名会话并提交图片。会话令牌只保存在当页内存。

图片使用 `.herbagent/runtime.sqlite3`，可用 `HERBAGENT_DB_PATH` 指定。知识库使用 `.herbagent/knowledge.sqlite3`，可用 `HERBAGENT_KNOWLEDGE_DB_PATH` 指定。两者分别保存。向量小样还需安装 `src/knowledge/requirements-vector.txt` 并准备固定版本权重，见 [技术小样报告](shared/poc-report.md#t04-扩充快照实测与逐项验收)。

## 阅读顺序

1. 先读两份Word，把握目标、预算、功能分工和时间。
2. 阅读 CODEBUDDY.md → drafts/需求调研.md → shared/decisions.md，区分已知事实与拟定参数。
3. 需求角色按 roles/需求与规划.md 复核 requirements.md、tasks.md。
4. 架构角色按 roles/架构设计.md 复核 architecture.md，再交付开发。

## 使用说明

仓库包含立项与规划材料、A 线本地上传原型及 B 线知识卡和 T04 数据小样。当前验收证据见 shared 目录的开发交接记录。
成员A、成员B仅为实名占位，不代表固定前端/后端岗位。两人均实现各自功能所需的页面、接口、数据与自测，并相互验收。
全部技术点均已安排；若出现数据授权、端侧兼容或效果问题，先记录证据，再由两名成员决定是否调整，更新任务表与计划，不自动删除功能。
需补充：两位成员姓名/学号、指导教师、最终10类识别清单、数据授权记录、可用模型账号。评审与批准栏保留待签，不预填通过。

## 运行 B 线知识卡

在仓库根目录安装共享的 Python 依赖，再启动同时提供识别和知识卡的后端。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

再开一个 PowerShell 终端运行知识卡前端。

```powershell
Set-Location src/frontend
npm.cmd ci
npm.cmd run dev
```

打开 [薄荷联调样例](http://127.0.0.1:5173/herbs/demo-mint)。
