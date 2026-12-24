# Windows 端依赖与离线识别模型

原工作目录的本地依赖在 pc/lib 与 tools/lib，目标 Python 为 Windows x64 3.13。公开仓库仅发布源代码、项目生成物和依赖版本清单；完整本地副本仍有所有原始文件。

环境恢复时分别执行：

    python -m pip install -r requirements-pc.txt --target pc/lib
    python -m pip install -r requirements-tools.txt --target tools/lib

SenseVoice 转换模型可从 [sherpa-onnx 官方发布](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) 获取 sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2，依据上游模型许可并核对文件版本，将 model.int8.onnx 和 tokens.txt 放到 pc/model。原本地模型的 LICENSE 引用 [FunASR 模型许可](https://github.com/modelscope/FunASR/blob/main/MODEL_LICENSE)；转换来源 [SenseVoice](https://github.com/FunAudioLLM/SenseVoice)。不要默认源代码许可涵盖模型权重。

原本地模型 SHA-256：

- model.int8.onnx: C71F0CE00BEC95B07744E116345E33D8CBBE08CEF896382CF907BF4B51A2CD51
- tokens.txt: F449EB28DC567533D7FA59BE34E2ABCA8784F771850C78A47FB731A31429A1DC

如果下载文件的 SHA-256 不同，需确认版本，勿视为原模型的字节级复现。未在本次导入重新安装或运行。
