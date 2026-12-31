# 发布独立官网

## 自托管

使用 README 的命令构建到一个新的 public-site 目录。发布该目录内的文件，保留目录结构。所有资源及下载路径都是相对路径，支持域名根路径和仓库子路径。不要发布整个开发目录、签名材料、草稿或用户样本。网站无需配置服务商密钥。

需要 Windows 或 Android 下载按钮时，先把对应成品命名为 帮你写.exe 和 帮你写-Android.apk 放进 dist。Linux 与网页由 package_apps.py 生成。可先生成 dist/HelpU2Write-1.5.1-source.zip 以显示源码下载。构建脚本只展示已有成品，允许把 1.1.0 至 1.4.0 按原发行名放进 public-site/downloads，重新构建时会添加到历史版本。SHA256SUMS.txt 校验 downloads 下的文件。

使用可信 HTTPS 静态主机。JS 使用 application/javascript，APK 和其他安装包按原文件提供下载，不要将不存在的脚本或安装包重写为首页。只在自己的浏览器测试时可用 127.0.0.1。浏览器直连用户 API 需要服务商允许当前来源的跨域请求。首次打开时字体在后台载入，PDF、扫描与模型组件按需加载。为避免版本错配，请整体更新站点，HTML 和未带版本号的脚本使用重新验证缓存。

## 整理 GitHub 仓库

1. 新建空仓库。将源码 ZIP 解压到一个独立空目录，在该目录初始化 Git。不要在保存私人资料的上级目录直接执行批量提交。
2. 保留 .github、LICENSE 和 THIRD_PARTY.md。检查 git status 和 git diff --cached --stat，确认没有私有数据。推送到 main 后在 Actions 查看 Portable checks。
3. 可选用 Pages。设置 Pages 构建来源为 GitHub Actions，手动运行 Publish static site。它构建网页版、Linux 两种包和源码包。工作流不使用本机 Android 签名。完整官方成品请放在对应版本的 Release 中。
4. 创建 v1.5.1 标签，发布 RELEASE_NOTES.md 的本版内容。上传已签名 APK、Windows EXE、Linux 两个包、网页 ZIP、源码 ZIP 和对应校验文件。若将文件移出 downloads 目录，执行校验时要恢复相对路径。
5. 以未登录窗口访问首页及 editor.html，检查工作台、扫描、PDF 翻页和下载。涉及大陆访问时，另用实际的移动网与宽带复测。域名接入、证书及备案条件按提供商和部署地确认。

## 迁移与回退

每个应用和浏览器来源各自保存笔迹。旧网址的本地存储不会自动转到新域名。更新前保存 JSON 草稿，打印稿另存为 PDF。保留上一个静态目录和 SHA256SUMS.txt，回退时一并恢复。
