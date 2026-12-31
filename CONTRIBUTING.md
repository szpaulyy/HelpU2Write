# 参与开发 / Contributing

在项目目录运行 `python tools/check.py`。拥有完整 Dragon 工作区时可加 `--full`。为行为改动提供可复现的最小示例，使用自制试题、合成照片和本机回环 API。

Run `python tools/check.py` from the project directory. Use `--full` with a complete Dragon workspace. Reproduce behavior changes with authored exercises, synthetic photos, and loopback API responses.

- 笔迹改动要检验种子复现、旧稿读回、试写和导出的效果。Check seeded replay, old drafts, previews, and exports for stroke changes.
- 位置改动要覆盖旋转、透视、裁切及落笔范围外的像素。For placement changes, exercise rotation, perspective, cropping, and pixels outside the inked region.
- 提交截图前移除姓名、个人笔迹、试卷记录和密钥。Remove identifying text, private handwriting, worksheets, and credentials from screenshots.
- 新文件若需进入源码归档，将其加入 `tools/release-files.txt`，然后验证归档。List new distributable files in `tools/release-files.txt`, then verify the source archive.

[数据与许可 / Third-party data and licensing](THIRD_PARTY.md)
