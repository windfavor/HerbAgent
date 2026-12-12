# 中草药识别与知识科普智能体：实训方案与协作包

项目全称：基于多模态大模型的中草药图像识别与知识科普智能体。
项目编号：HERB-20261209。版本：V1.0（待评审）。编制日期：2026-12-09。
实训周期：2026-12-09—2026-12-18，10个自然日、8个工作日。两名成员，按功能纵向分工；全部案例技术点纳入首版。

## 今日交付

- reports/ 中两份可编辑Word：项目立项报告、软件项目计划。沿用上传模板的章节、封面字段与修订记录，并按实际周期重排甘特图。
- CODEBUDDY.md、drafts/需求调研.md、shared/需求、任务、交接矩阵和架构文件：对应Demo中的文档结构。
- roles/：可直接交给后续需求与规划、架构设计角色的提示词。

## 运行 A 线原型

在仓库根目录用 PowerShell 执行。已有 `.venv` 时，从第二条命令开始。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn recognition_demo:app --app-dir src
```

打开 [多图预览](http://127.0.0.1:8000/demo/preview)，选择 1–3 张测试图片，填写部位，阅读授权说明后提交。页面创建匿名会话并调用正式上传接口，成功后按顺序显示图片 ID、部位和到期时间。浏览器只在本页内存保存会话令牌。

净化后的图片保存在本机 SQLite，默认路径为 `.herbagent/runtime.sqlite3`，也可用环境变量 `HERBAGENT_DB_PATH` 指定。服务启动和运行期间会清理过期记录。当前页面用于验证本地上传，云端模型和 Android 真机验收见 [任务表](shared/tasks.md#t06)。

## 阅读顺序

1. 先读两份Word，把握目标、预算、功能分工和时间。
2. 阅读 CODEBUDDY.md → drafts/需求调研.md → shared/decisions.md，区分已知事实与拟定参数。
3. 需求角色按 roles/需求与规划.md 复核 requirements.md、tasks.md。
4. 架构角色按 roles/架构设计.md 复核 architecture.md，再交付开发。

## 使用说明

仓库包含立项与规划材料及 A 线本地原型。验收数值是建议目标；技术方案已经写成可执行的初稿，仍需在12月10日完成小样验证。
成员A、成员B仅为实名占位，不代表固定前端/后端岗位。两人均实现各自功能所需的页面、接口、数据与自测，并相互验收。
全部技术点均已安排；若出现数据授权、端侧兼容或效果问题，先记录证据，再由两名成员决定是否调整，更新任务表与计划，不自动删除功能。
需补充：两位成员姓名/学号、指导教师、最终10类识别清单、数据授权记录、可用模型账号。评审与批准栏保留待签，不预填通过。

## 运行 B 线知识卡

在仓库根目录安装共享的 Python 依赖，再启动同时提供识别和知识卡的后端。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir src
```

再开一个 PowerShell 终端运行知识卡前端。

```powershell
Set-Location src/frontend
npm.cmd ci
npm.cmd run dev
```

打开 [薄荷联调样例](http://127.0.0.1:5173/herbs/demo-mint)。
