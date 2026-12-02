# QFLIScript

[English](../README.md) | [简体中文](README.zh-CN.md) | 繁體中文

QFLIScript 是桌面與行動裝置上的離線程式編輯和學習 App。
它適合編寫 Lua 等指令碼的使用者。

## 功能

- 編寫並執行 Lua 原始碼與位元組碼，也就是編譯後的 Lua 程式碼。
- 建立並執行 JavaScript、TypeScript 與 Shell 專案。
- 檢查 Lua 語法，並將 Lua 檔案編譯成位元組碼。
- 學習 240 個 Lua 範例與 23 篇教學。
- 在專案中開啟範例，繼續編輯程式碼。
- 在中斷點暫停 Lua 程式，逐步檢視原始碼。
- 使用終端管理檔案並執行 Lua 命令。
- 檢視語法訊息，並跳到訊息對應的原始碼位置。

## 支援平台

Android、HarmonyOS、Windows、Linux、macOS、iOS 與 Web。

Web 版可在瀏覽器中編輯和儲存檔案。
安裝版會在本機執行程式，Shell 專案需要可用的系統 Shell。

## 開始使用

1. 開啟 App，建立專案或選擇 Lua 範例。
2. 在編輯器開啟原始碼檔案，或從內容頁開始教學。
3. 編寫或修改程式碼，然後儲存檔案。
4. 在安裝版選擇「執行」。

## 隱私與權限

安裝版關閉登入、社群和雲端服務，專案與語言工具保留在裝置上。
HarmonyOS 貼上時要求剪貼簿權限，Web 工作區存於瀏覽器。

## 不支援

- TypeScript 語意與專案型別檢查。
- JavaScript 專案中的 Node.js 與瀏覽器 API。
- Web 版的原生執行、除錯與編譯。

## 相關專案

- [QFLIStudio Core](https://github.com/azurekiln2333/qflistudio-core)
- [QFLIStudioN](https://github.com/azurekiln2333/qflistudio-next)
- [QFLIForge](https://github.com/azurekiln2333/qflistudio-cpp)
- [QFLIDartWing](https://github.com/azurekiln2333/qflistudio-dart)
- [QFLIStudio Git](https://github.com/azurekiln2333/qflistudio-git)
- [QFLIGoShift](https://github.com/azurekiln2333/qflistudio-go)
- [QFLIJVMX](https://github.com/azurekiln2333/qflistudio-java)
- [QFLIJson](https://github.com/azurekiln2333/qflistudio-json)
- [QFLINote](https://github.com/azurekiln2333/qflistudio-note)
- [QFLIPyFlow](https://github.com/azurekiln2333/qflistudio-python)
- [QFLIRustCore](https://github.com/azurekiln2333/qflistudio-rust)
- [QFLISQLab](https://github.com/azurekiln2333/qflistudio-sql)
- [QFLIWebForge](https://github.com/azurekiln2333/qflistudio-web)

## 授權

QFLIScript 採用 [GNU GPL v3.0](../LICENSE)。
另有授權聲明的內容沿用其授權。
[Lua](../native/third_party/lua-5.4.8/doc/readme.html#license) 與 [QuickJS](../native/script/quickjs/LICENSE) 採用 MIT。
[TypeScript](../assets/runtime/TYPESCRIPT-LICENSE.txt) 採用 Apache-2.0。

開發者文件：[docs/development.md](development.md)
