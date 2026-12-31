# 帮你写 · HelpU2Write

[自动测试配置](.github/workflows/check.yml) · [独立站发布配置](.github/workflows/pages.yml)

在试卷原页上书写公式、批注和答案。支持 Windows、Android、Linux 和浏览器。扫描、个人字库、草稿、手写与导出可在本机完成。作答可选自备 GGUF 模型，或分别填写文字、视觉服务的 Chat Completions 接口。


[产品官网](https://help-u2-write-dca3f847.base44.app/) · [在线使用](https://help-u2-write-dca3f847.base44.app/editor) · [下载 v1.5.1](https://github.com/szpaulyy/HelpU2Write/releases/tag/v1.5.1)

导入试卷后，设置字形、笔势和字号，再点「一键自动作答」。整卷 PDF 可选「整卷自动作答」。还没配置 API 时，可以用演示样卷体验自动落笔。

![手写方程示例](website/ink2.png)

## 从源码运行 1.5.1

需要 Python 3.10 或更新版本。建议用 3.12。进入仓库根目录执行以下命令。

```sh
python tools/package_apps.py --out dist
python tools/build_site.py --packages dist --out public-site
python -m http.server 8080 --bind 127.0.0.1 --directory public-site
```

打开 [本地官网](http://127.0.0.1:8080/) 进入工作台。也可解压 dist/HelpU2Write-web.zip 并双击 index.html。推荐使用新版本 Edge 或 Chrome。

- **试卷** 支持 48 MB 以内、最多 300 页的无密码 PDF，各页单独撤销和重做。用 JSON 保存可编辑草稿（支持旧版 .dragon 导入），用 DOCX 编辑和分享题文、答案及算式。草稿上限 64 MB。打印前导出整卷 PDF。
- **扫描** 优先读取 PDF 文字层，图片使用中英文 OCR。校对文字后发送给文字接口。图表题切换视觉接口并查看选区。整卷视觉请求包含相邻原页，发送前请检查敏感信息和服务费用。
- **个人笔迹** 拍摄自己的一行字或在旧笔记里框一行，输入对应内容，检查分割后保存。支持同字多种写法。其他字参考样本的宽窄、粗细和斜度。该功能未训练可生成任意新字的神经网络。
- **设备内模型** 自备兼容的 GGUF，图像模式另需配套 mmproj。浏览器、内存和设备性能会影响兼容性。识别、解题和落笔位置均需核对。

## 构建与发布

| 目标 | 入口 |
| --- | --- |
| 使用说明和隐私 | [操作指南](mobile/README.md) · [安全说明](SECURITY.md) |
| 独立站与 GitHub Pages | [部署指南](docs/PUBLISH.md) |
| Windows | 先构建 dist，再用 PowerShell 运行 `./desktop/build.ps1 -OutputDir (Resolve-Path dist).Path` |
| Android | [JDK 17 与 SDK 35 构建](android/README.md) |
| Linux | [DEB 和 TAR.GZ](linux/README.md) |
| 版本与许可 | [更新记录](RELEASE_NOTES.md) · [第三方声明](THIRD_PARTY.md) · [MIT](LICENSE) |

## 测试和源码包

安装 Node.js 22 和 Python 依赖后运行以下命令。源码导出只读取 tools/release-files.txt 中的路径。打包工具拒绝覆盖已有压缩包。

```sh
python -m pip install -r tests/requirements-portable.txt
python tools/check.py
python tools/package_source.py --output dist/HelpU2Write-1.5.1-source.zip
python tools/package_source.py --verify dist/HelpU2Write-1.5.1-source.zip
```

源码版包含可分发的手写字体、PDF 运行库、OCR 语言包与推理运行库，不含个人样本图集、试卷、模型权重、签名材料和 API 密钥。已授权的内置单字图集仅随官方成品分发。旧 Windows 完整工作区依赖另外准备的资源，独立使用请按上面的步骤构建。代码沿用 PaperReaper 的 MIT 许可，第三方材料按各自许可使用。

## English

HelpU2Write annotates worksheets in place. Open a PDF or image, review on-device OCR, draw or typeset handwritten answers and export a PDF, PNG or editable draft. A local handwriting bank stores only approved glyphs and style statistics. Text and vision endpoints are configured separately. For offline inference, supply compatible GGUF files. Verify all model results before use. Follow the commands above to build and serve the portable edition.
