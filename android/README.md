# 帮你写 Android

1.5.1 支持本地扫描、整卷 PDF、可编辑草稿和个人字库。可用自备 GGUF 离线推理，或用文字接口发送题文、视觉接口发送题图。[使用说明](../mobile/README.md)

安卓应用可以在手机上拍照、识题、核对作答并保存已落笔的原图。拍照后选择视觉模型，填写自己的 HTTPS 服务地址、模型名和密钥，确认发送选定图像。识题和作答通过 OpenAI 兼容的 `/chat/completions` 请求完成，需联网。请求由手机直接发给所填的服务，密钥只用于本次会话。第三方服务可能计费。

手动编辑、画圈、划线、勾叉、涂改、撤销和保存支持离线使用。导出 PNG 用系统文件选择器，分享用安卓系统分享面板。需要系统相机应用和较新的 Android System WebView，最低为 Android 7.0。

## 可选连接电脑工作台

如需使用电脑已有的本地项目、OCR 或字库，启动电脑版，使用 USB 数据线连接手机并启用调试，再执行以下命令。

```text
adb reverse tcp:8770 tcp:8770
```

再点应用内「打开电脑版」。系统浏览器会打开 `http://127.0.0.1:8770/book.html?mode=ink`。USB 转发可用 `adb reverse --remove tcp:8770` 取消。

## 离线构建

构建依赖 Windows PowerShell、JDK 17、Android SDK Build-Tools 35.0.0 和平台 35。直接调用 aapt2、javac、D8、zipalign 和 apksigner。脚本会读取同级的 `mobile/` 静态页面，不需要 Gradle。

从独立源码的仓库根目录执行下列命令。

```powershell
./android/build.ps1 -Scratch "$PWD/android/build" -OutputApk "$PWD/dist/帮你写-Android.apk"
```

默认读取 `JAVA_HOME` 和 `ANDROID_HOME`。也可分别传入 `-JdkHome -BuildTools -PlatformJar`。Windows 的 aapt2 需要纯 ASCII 的临时目录，可以用 `-NativeWorkRoot` 改路径。从独立源码包构建时，请用 `-Scratch` 和 `-OutputApk` 指定本地输出。

脚本验证 APK 对齐和签名。签名材料保存在 `-Scratch` 下的 `local-signing/`，用于本机测试包后续覆盖安装。开源发布和协作时仅提交源码。

[Android 命令行构建文档](https://developer.android.com/build/building-cmdline) · [Microsoft OpenJDK](https://learn.microsoft.com/java/openjdk/download)
