# 安全与隐私 / Security and privacy

设备内 OCR 不向模型服务传图。文字接口只接收题文和解题指令。视觉接口接收选区或整页，批量处理时还会附上相邻原页。发送前应检查个人信息。服务地址变更后需重新填写密钥。密钥不写入字库和草稿。网站及 Windows 便携版需服务商支持 CORS。Linux 由本机回环接口转发，Android 由应用直连。

「我的笔迹」在应用私有存储、本机用户目录或浏览器本地存储中保存样本。个人字库不随草稿分发。草稿内可能有完整试卷、OCR 文字、手绘笔画和答案。图片与 PDF 包含可见笔迹。不要在公开问题报告里附上未脱敏文件。

携带字库的成品包含授权单字墨迹，收件人可提取。原始手写资料和服务商密钥不随成品发布。静态网站或安装包的分发与请求模型是两件事，调用模型不会把程序字库一起发送。Windows 完整工作区的文字识题模式另有附图开关。

The packaged clients include authorized glyphs that recipients can extract. Model requests contain the confirmed image region and instructions, not the bundled glyph atlas. Only enter credentials on trusted devices and sites. Inspect the original image for identifying details before sending it.

## 问题报告 / Reporting

若怀疑有越权访问、数据泄露或凭据暴露，请使用维护者提供的私密联系渠道，提供版本、运行环境和脱敏的复现步骤。公开问题使用合成数据。

Report privilege, privacy, and credential findings through a private maintainer channel. Include the version, environment, and redacted reproduction steps. Use synthetic data in public issues.
