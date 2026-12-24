# ChessLab

ChessLab 是一款 Windows x64 离线国际象棋复盘工具。导入已结束对局的 PGN，就能用 Stockfish 19 分析实战、试走其他变化，并在棋盘上查看中文战略计划。

[下载 Windows 便携版](https://github.com/a69463688a-creator/ChessLab/releases/latest) · [使用说明](使用说明.md) · [局面分析与构建](position/README.md) · [Maia-2 模型说明](engine/maia2/README.md)

## 开始复盘

下载发行页中的 `ChessLab-Windows-x64.zip`，完整解压到可写目录，双击 `ChessLab.exe`。首次运行会在程序目录下创建 `data/`，棋谱、复盘报告、训练进度、设置和自定义音效保存在本机。

- **对局复盘**　支持批量导入、自动识别执色、按开局或着法标记筛选。可直接在棋盘上推演，原谱保持不变。
- **战术嗅觉**　错过弃子妙手或强制战术时先隐藏推荐着法。点击「揭示」或按一次右方向键查看答案，再按一次继续走谱。
- **局面分析**　查看双方计划、子力调动路线、兵形和弱格。点击具体步骤可在棋盘上查看对应格位。
- **开局研习**　按英文开局和变例名称查找线路，可选执白或执黑练习。

`!!` 和 Tricky 由本地规则及引擎复核判定。Maia-2 用于估计人类选着概率。分析结果可能与 Chess.com 的标记不同。

## 从源码运行

使用 Windows x64、Python 3.12 和 PowerShell。在仓库根目录创建虚拟环境并安装依赖。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

源码仓库包含棋谱示例、开局库、前端资源和引擎适配代码。Stockfish 可执行文件、局面分析程序和两个 ONNX 模型随便携版提供。将对应发行版的压缩包放在仓库根目录，按下面的命令提取这四个文件。

```powershell
$zip = 'ChessLab-Windows-x64.zip'
$expected = 'be16e1a6125befbbc997f20af7272ddb790fff365e180c6e3a1a42d17d60a148'
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $expected) { throw '请使用 v2026.12.24 发行包并检查下载完整性。' }
Expand-Archive -LiteralPath $zip -DestinationPath build/runtime -Force
Copy-Item build/runtime/ChessLab/engine/stockfish/*.exe engine/stockfish/
Copy-Item build/runtime/ChessLab/engine/maia2/*.onnx engine/maia2/
Copy-Item build/runtime/ChessLab/engine/chesslab-plans.exe engine/
.\.venv\Scripts\python.exe studio.py
```

## 测试与打包

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe -m PyInstaller --distpath build/bin ChessLab.spec
Copy-Item build/bin/ChessLab.exe .
```

可选的浏览器测试需要 Playwright 和 Microsoft Edge。局面分析模块的 Rust 与 TypeScript 构建步骤见 [position/README.md](position/README.md)。

本地的 `data/`、`build/`、私人 PGN、模型和可执行文件不纳入 Git 版本管理。备份棋库时请在退出程序后单独复制 `data/`。第三方代码、模型与素材的来源和许可见 [使用说明](使用说明.md)、[licenses](licenses/)、[engine](engine/) 和 [position](position/)。
