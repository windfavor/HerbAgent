# 资料依据与核验范围

查阅日期：2026-12-09。以下只核实技术路线或资料版本，不证明本项目准确率、费用、端侧兼容或数据使用授权。

1. 用户提供的项目案例、Demo.zip及两份Word模板：项目业务、协作结构与课程报告章节的直接依据。
2. Qwen团队官方仓库：https://github.com/QwenLM/Qwen3-VL 。用于核实图文模型与部署/API路线；实际服务模型ID、价格和账号尚待确认。
3. LangGraph官方文档：https://docs.langchain.com/oss/python/langgraph/overview 。用于状态、节点、分支与工具工作流设计，不等于项目已实现多智能体。
4. BAAI官方模型卡：https://huggingface.co/BAAI/bge-small-zh-v1.5 。中文向量模型候选；实际阈值要用验证集调校，不能把相似度当概率。
5. ONNX Runtime官方Web文档：https://onnxruntime.ai/docs/tutorials/web/ 。作为浏览器WASM推理路线的验证入口；实际模型导出/算子/手机内存由T04测试。
6. Torchvision官方MobileNetV3文档：https://docs.pytorch.org/vision/stable/models/mobilenetv3.html 。轻量视觉骨干候选；通用预训练权重须迁移训练，不能直接宣称识别目标药材。
7. 国家药监局、国家卫生健康委《中国药典》公告（2025年第29号）政府发布页：https://app.www.gov.cn/govdata/gov/202503/26/525844/article.html 。核实2025年版药典已施行。此页仅为公告/目录，不是可直接建库的药典全文，也不授予全文复制许可。

知识入库仅使用已核对的可用材料；古籍保存书名、版本、卷/篇、页码或稳定定位、原文、授权/开放状态。现代注解、网站整理和原始古籍分开标注；临床相关资料须标来源与适用限制。不得把公告链接冒充具体药材功效出处。
