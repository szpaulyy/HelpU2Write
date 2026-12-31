# 来源与数据边界

- 便携客户端图集包含经本人明确授权的 36 个单字样本，共 34 个不同汉字。仅嵌入单字墨迹，不含原始照片、姓名或纸张上的其他信息。分发成品时接收者也能提取这些单字。开源源码包不包含图集。
- [Long Cang](https://github.com/googlefonts/longcang) 字体由 The Long Cang Project Authors 于 2018 年发布，按 SIL Open Font License 1.1 附原文。已安装的字体用于生成 6784 个补充字符，完整许可保留在 mobile/personal.js 与嵌入该脚本的成品内。补字不可计为本人手写样本。

- [UCI Pen-Based Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits)，E. Alpaydin 与 F. Alimoglu，1998，遵循 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。可选的训练集笔画按提笔分段，翻转纵轴后归一化和简化，存为本机坐标库。未使用独立测试集。
- [Google Research MathWriting](https://github.com/google-research/google-research/tree/master/mathwriting)，Google LLC，2024，遵循 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。只使用官方节选包 symbols 中人工书写的单字符轨迹，过滤部分易混笔形后归一化，在本机供非商业练习使用。衍生轨迹遵守原许可，未打入源码、APK 或移动网页。

- PaperReaper 原工程保留在本项目中，版权声明与原始许可证见 [LICENSE](LICENSE)。发布衍生版本时保留原始声明。
- [中科院自动化所 CASIA 手写数据库](https://nlpr.ia.ac.cn/databases/handwriting/Download.html) 提供离线灰度字样和在线笔画轨迹。本机补字使用 OLHWDB 1.2 的 Pot1.2Train 训练部分。按[数据库使用条件](https://www.nlpr.ia.ac.cn/databases/handwriting/Application_form.html)限学术研究使用。训练数据、轨迹、派生样本及其索引不随代码发布。其他用途需先向权利方确认。
- [NIST Special Database 19](https://www.nist.gov/srd/nist-special-database-19) 提供英文及数字手写样本。使用者应自行取得原始材料并保留来源说明。面板内的书写样本编号用于本机查找。
- [游清松的清松手写体](https://github.com/jasonhandwriting/JasonHandwriting) 与 [Steve-Yuu 写意体](https://github.com/Steve-Yuu/YShi-Written) 作者仓库标注 SIL Open Font License。工作区中按原文件安装，作者说明和写意体许可随本地安装保留。若另行分发字体，应保留字体自身的版权、许可及保留字体名称要求。
- [CROHME 公式数据说明](https://zenodo.org/records/8428035) 用于了解公式结构和轨迹标注方式。本轮角标实现使用本地生成的手绘路径，无需下载该库。
- 个人笔迹、字库拟合数据、原卷、照片、答案、模型和用户导出的作品不适用代码许可。请勿随源码或测试日志发布。

## 1.3.0 便携版依赖

- PDF.js 5.4.624 和 pdf-lib 1.17.1 的许可及内置 CMap、标准字体声明在 mobile/pdf-runtime.js 中。使用 esbuild 0.27.2 构建，执行 `node tools/build_pdf.cjs <node_modules 路径>`。本地 PDF 解析不访问外部 CDN。
- YShiWrittenSC-Regular、JasonHandwriting2、JasonHandwriting4 由原始文件压缩为 WOFF2。版权信息和 OFL 声明见 mobile/faces.js。用 tools/build_faces.py 重新生成需本机已校验字体及 FontTools、Brotli。


## 1.4.0 便携版依赖

- tesseract.js-core 6.1.2 和 @tesseract.js-data/chi_sim、eng 的 4.0.0_best_int 数据用于设备内识别。Apache 2.0 许可随 mobile/scan-data.js 提供，构建脚本为 tools/build_scan.cjs。
- @wllama/wllama 3.13.0 用于设备内模型推理。MIT 许可随 mobile/llama.js 提供。tools/build_llama.cjs 使用 esbuild 构建，并为本地文件加载适配 Worker。用户自行提供 GGUF 权重和图像投影文件。
- 「我的笔迹」在用户设备上提取和保存样本。发行包与源码包不收集或附带用户新建的笔迹库。
