# T04/T05 浏览器端 ONNX 小样

## 启动与资源

在项目根目录运行一次资源发布。将 `--artifacts` 改成训练脚本实际输出的目录。已有 Web 运行时和模型发布目录时，直接启动服务即可。

```powershell
npm.cmd --prefix .herbagent/onnx-web-deps install onnxruntime-web@1.23.2 --save-exact --ignore-scripts --no-audit --no-fund
.\.venv\Scripts\python.exe -m src.recognition_onnx_web --artifacts 'D:\HerbAgent\t04-onnx\artifacts\pilot-01'
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

打开 [手机端 ONNX 小样](http://127.0.0.1:8000/demo/onnx/)。看到「模型和页面已缓存」后，选择一张测试图，再点「运行本地识别」。页面使用同源的 ONNX Runtime Web 1.23.2 单线程 WASM 运行时，校验资源哈希后加载编码器和分类头。确认两者初始化成功后才保存模型清单和资源，以供离线刷新。[ONNX Runtime Web 部署](https://onnxruntime.ai/docs/tutorials/web/deploy.html)

## 当前实测

| 场景 | 结果 |
|---|---|
| 电脑 Chrome 联网运行 | 版本 `4a22631f8b2719b2`。金银花留出图预测为金银花，薄荷留出图也预测为金银花，与桌面 ONNX 小样一致。 |
| 电脑 Chrome 模拟断网后刷新 | 页面和资源从缓存加载，重新选择金银花留出图后得到同一个 ID。自动化测试没有观察到页面发起 POST 或访问其他域名。 |
| 旧版 Chrome 读图回归 | 在桌面 Chrome 模拟旧版对 `from-image` 的拒绝行为。旧版页面复现报错，更新至 v2 缓存后，连接和断网刷新均返回 `herb_jinyinhua`。另用带方向标签的 JPEG 验证默认解码会按 EXIF 旋转。 |
| Android 真机 | 手机 Chrome 108 在联网和离线时均报 `from-image` 无效。修复后的真机结果待复测。 |

## 真机验证顺序

1. 用 USB 转发手机端口 8000 到电脑端口 8000。在手机 Chrome 打开 `http://127.0.0.1:8000/demo/onnx/`。
2. 保持电脑服务可访问，先刷新一次，让浏览器更新离线缓存。等页面显示「模型和页面已缓存」，用手机里保存的金银花小样跑一次，记录返回 ID、模型版本和用时。
3. 拔掉 USB，开启飞行模式并确认 Wi-Fi 关闭。保持同一浏览器和网址，刷新页面，再从手机相册选图并运行。对照连接时的 ID 和模型版本，记录实际结果。

此入口实现单图推理。多视图融合、范围外拒识阈值及十类评测分别按 [T05/T12 判据](tasks.md#t05) 推进。
