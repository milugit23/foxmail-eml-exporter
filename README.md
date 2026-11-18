# Foxmail EML Exporter

把 Foxmail 7.x 的本地邮件批量导出为标准 `.eml` 文件。

纯离线：不启动 Foxmail、不联网、不需要账号密码，直接读本地存储目录。

- 单文件、纯 Python 标准库，无第三方依赖
- 支持多账户，自动遍历 `Storage` 下所有账户（含远程账户）
- 输出文件名自动带日期和主题
- 附带合成测试数据，可离线自检

---

## 快速开始

```bash
# 自动探测 Foxmail 安装目录
python foxmail_eml_export.py

# 指定 Foxmail 程序目录（其下需有 Storage）
python foxmail_eml_export.py --foxmail "C:\Program Files\Foxmail 7.2"

# 直接指定 Storage 和输出目录
python foxmail_eml_export.py --storage "D:\Foxmail\Storage" --out "D:\mails"
```

### 参数

| 参数 | 说明 |
|---|---|
| `--foxmail` | Foxmail 程序目录，取其下的 `Storage` |
| `--storage` | 直接指定 `Storage` 目录（优先级最高） |
| `--out` | 输出目录，默认脚本同级的 `export` |
| `--quiet` | 只输出汇总信息 |

### 输出

```
[*] Storage : C:\Foxmail\Storage
[*] 输出目录: C:\Foxmail\export

[+] 账户 example@example.com
    Index.key : 5e40a909b93af64dbef4f1f662a0fe66
    DES key   : ad27c2c5c80899e4
    [+] #1          346 B  example@example.com_20240101_000000_Synthetic test message.eml
        主题: Synthetic test message
        发件: Example Sender <sender@example.com>

[=] 完成: 共 1 封，成功 1，失败 0，耗时 0.02s
```

文件名格式：`账户_日期时间_主题.eml`，特殊字符会替换，重名自动加序号。

---

## 测试

仓库自带一份**合成数据**（`examples/`），不含任何真实邮件，可离线验证。

```bash
# 1. 重新生成合成数据并自检
python tools/make_testdata.py

# 2. 用工具导出合成数据
python foxmail_eml_export.py --storage examples/Storage --out examples/out

# 3. 对比
#    examples/out/*.eml 应与 examples/expected.eml 字节完全一致
```

`make_testdata.py` 会打印密钥派生结果和几组 DES 单块向量，便于单独验证实现。

---

## 格式说明

存储结构、密钥派生、DES 变种规格、测试向量详见：

**[docs/format.md](docs/format.md)**

---

## 目录

```
.
├─ foxmail_eml_export.py     主程序
├─ docs/
│  └─ format.md              格式与算法说明
├─ tools/
│  └─ make_testdata.py       合成测试数据生成 + 自检
└─ examples/                 合成测试数据（非真实邮件）
   ├─ Storage/example@example.com/Mails/...
   └─ expected.eml
```

---

## 限制

- 仅验证 Foxmail 7.2 系列
- 只处理已下载到本地的邮件；纯远程模式通常没有正文
- `Index.key` 缺失或损坏的账户无法解析
- 建议导出前关闭 Foxmail，避免读到正在写入的不完整文件
- 导出的是原始 MIME，加密附件（S/MIME）保持原样，需由邮件客户端处理

---

## License

MIT，见 [LICENSE](LICENSE)。
