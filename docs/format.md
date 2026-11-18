# Foxmail 本地邮件存储格式说明

本文描述 Foxmail 7.x 本地存储里邮件文件的组织方式与内容编码规则，供格式研究与数据迁移参考。

实现见仓库根目录 `foxmail_eml_export.py`。

---

## 1. 目录结构

```
Storage/
├─ <account-1>/
│  ├─ Accounts/         账户配置
│  ├─ Address/          通讯录
│  ├─ Boxes/            文件夹定义
│  ├─ Filter/           过滤规则
│  ├─ Indexes/          索引
│  ├─ Mails/            本地邮件
│  ├─ Mime/             MIME 解析缓存
│  ├─ Remote/           远程账户邮件
│  ├─ ShortCut/
│  ├─ Tags/
│  └─ ...
└─ <account-2>/
   └─ ...
```

每个账户目录下可能有两处邮件存储：

| 位置 | 说明 |
|---|---|
| `Mails/` | 已下载到本地的邮件 |
| `Remote/Mails/` | 远程模式（IMAP 等）的邮件 |

两处结构相同，各自有独立的 `Index.key`。

---

## 2. Mails 目录

```
Mails/
├─ Index.key          16 字节，账户级密钥材料
├─ Index              邮件索引
├─ idList             ID 映射
├─ mailHeadFile.log   邮件头日志
├─ DeletedMails.dat   已删除列表
├─ 0/                 ┐
├─ 1/                 │ 桶目录，桶号 = N % 32
├─ 2/                 │
├─ ...                ┘
│  └─ 0/              ┐ 子目录，序号 = N // 32
│     └─ 1            ┘ 邮件编号 N，文件即邮件本体
└─ 31/
```

**邮件路径规则**

```
Mails/<N % 32>/<N // 32>/<N>
```

其中 `N` 是账户内的邮件序号，从 1 开始。文件内容是二进制，扩展名省略。

> 枚举时直接递归找「纯数字文件名」即可，不依赖索引文件。

---

## 3. 邮件文件布局

| 偏移 | 长度 | 含义 |
|---|---|---|
| `0x000` | 256 | `orderTableMaterial`（下称 OTM） |
| `0x100` | 256 | `byteTableMaterial`（下称 DTM） |
| `0x200` | 剩余 | 正文密文（下称 CIPHER） |

固定头部 512 字节，其余全部是正文密文，无尾部结构。

明文长度为 `filesize - 512`，无填充、无对齐。

---

## 4. 密钥

`Mails/Index.key` 固定 16 字节，仅**后 8 字节**参与密钥派生：

```
key = DES_dec(Index.key[8:16], 密钥 = 00 00 00 00 00 00 00 00)
```

即：用全零密钥对这 8 字节做一次单块 DES 解密，得到 8 字节账户密钥。

前 8 字节在当前版本中不参与解密。

> 同一账户的所有邮件共用这一个 key。key 不落盘、不常驻，只在解析时派生。

---

## 5. 解密算法

```
输入：邮件文件 raw
输出：MIME 明文

OTM    = raw[0x000 : 0x100]
DTM    = raw[0x100 : 0x200]
CIPHER = raw[0x200 : ]

key        = DES_dec(Index.key[8:16], 0)
orderTable = DES_dec(OTM, key)                      // 256 字节，8 字节 ECB

for i in 0..255:
    byteTable[(orderTable[i] ^ DTM[i]) & 0xFF] = i

for i in 0..len(CIPHER)-1:
    plain[i] = byteTable[(CIPHER[i] ^ orderTable[i % 256]) & 0xFF]
```

要点：

1. `orderTable` 由 OTM 按 8 字节块 ECB 解密得到，共 32 块。
2. `byteTable` 是一个 256 字节的置换表。`DTM` 的作用是与 `orderTable` 异或后提供「下标」。
3. 正文解密是纯查表，逐字节独立，**没有块结构、没有链接、没有填充**。

### 为什么 byteTable 是置换

`i` 遍历 0..255 写入 `byteTable`，只要 `(orderTable[i] ^ DTM[i])` 恰好覆盖 0..255 每个值一次，`byteTable` 就是完整置换，可逆。这是格式自洽的必要条件，也可作为校验手段。

---

## 6. DES 变种规格

本格式使用的 DES 与标准 DES 有两处差异。

### 6.1 相同部分

- 全部置换表（IP / FP / E / P / S 盒 / PC1 / PC2 / 循环左移表）**与标准 DES 完全一致**
- 密钥调度：PC1 → 16 轮循环左移 + PC2
- 轮数：16
- S 盒索引方式：`row = b0<<1 | b5`，`col = b1<<3 | b2<<2 | b3<<1 | b4`

### 6.2 差异一：位序

字节展开成 bit 数组时，使用 **LSB-first**：

```
bits[i] = (byte >> i) & 1        // i = 0..7，bit[0] 是最低位
```

反转（bit 数组还原成字节）使用相同约定。

标准 DES 的位编号是 MSB-first，所以同样的表值在两种约定下指向的物理位不同。

### 6.3 差异二：轮函数作用位置与末尾处理

记 IP 之后的前 32 位为 `P`、后 32 位为 `Q`。

**解密方向**

```
for r = 16 down to 1:
    f  = F(P, subkey[r])
    (P, Q) <- (Q ^ f, P)

preout = P || Q
输出 = FP(preout)
```

F 作用于**前半 P**，子密钥**逆序**。

**加密方向**

```
for r = 1 to 16:
    f  = F(Q, subkey[r])
    (P, Q) <- (Q, P ^ f)

preout = P || Q
输出 = FP(preout)
```

F 作用于**后半 Q**，子密钥**正序**。

两个方向互为逆变换：

```
T(P,Q)   = (Q, P ^ F(Q))        加密
T^-1(P,Q)= (Q ^ F(P), P)        解密
```

> 注意：标准 DES 的 preout 是 `R16 || L16`（带末尾交换）。本格式**没有末尾交换**，直接输出 `P || Q`。
>
> 也正因为加解密是两套不同形式的循环体，「反转子密钥顺序就能解密」这句话在这里**只对解密方向成立**——加密必须走另一套形式。

### 6.4 F 函数

```
F(x, K):
    e = PERM(x, E)              // 32 → 48
    y = e XOR K
    s = []
    for g in 0..7:
        b = y[g*6 : g*6+6]
        row = (b[0] << 1) | b[5]
        col = (b[1] << 3) | (b[2] << 2) | (b[3] << 1) | b[4]
        v = SBOX[g][row * 16 + col]
        for j in 0..3:
            s.push((v >> j) & 1)     // LSB-first
    return PERM(s, P)                     // 32
```

S 盒输出的 4 个 bit 同样按 LSB-first 写入。

### 6.5 置换函数

```
PERM(in, table):
    for i in 0..len(table)-1:
        out[i] = in[table[i] - 1]
```

表值统一 1-based。

---

## 7. 测试向量

以下数据由 `tools/make_testdata.py` 生成，**全部为合成数据**，可放心用于验证实现。

### 7.1 密钥派生

```
Index.key       = 5e40a909b93af64dbef4f1f662a0fe66
Index.key[8:16] = bef4f1f662a0fe66
key             = ad27c2c5c80899e4
```

### 7.2 单块向量

均为**解密方向**（`DES_dec`）：

| 输入（8B） | 密钥（8B） | 输出（8B） |
|---|---|---|
| `a5796b6245ea07c5` | `ad27c2c5c80899e4` | `1642ec89ea68fc21` |
| `32475130dc9ec6e2` | `ad27c2c5c80899e4` | `c4938542c2633583` |
| `27fb3fba12c13bd7` | `ad27c2c5c80899e4` | `a99db4d4c5d86ee6` |

### 7.3 端到端

```
examples/Storage/example@example.com/Mails/Index.key
examples/Storage/example@example.com/Mails/1/0/1      858 字节

解密结果 = examples/expected.eml                     346 字节
```

自检：

```bash
python tools/make_testdata.py
python foxmail_eml_export.py --storage examples/Storage --out examples/out
# examples/out/*.eml 应与 examples/expected.eml 字节一致
```

---

## 8. 实现提示

### 8.1 性能

正文解密是 O(n) 查表，很快。真正耗时的是 DES：每封邮件需要

```
2 次密钥派生块 + 32 次 OTM 块 = 34 次单块运算
```

密钥调度（`_key_schedule`）对同一账户只算一次，34 次 DES 块复用同一组子密钥。

实测 146 KB 邮件约 0.03 秒（Python，纯标准库）。

### 8.2 合法性校验

解密后建议校验明文是否像邮件，避免把索引/缓存文件当邮件处理：

- 前 2 KB 可打印字符占比 > 92%
- 含有 `Received:` / `Subject:` / `From:` / `Date:` / `MIME-Version:` 之一

### 8.3 常见坑

**位序搞反**

表和标准 DES 一致，很容易顺手按 MSB-first 写。表现是：程序不报错，但明文全是乱码。

**末尾交换**

标准 DES 有 `R16||L16` 的末尾交换，本格式没有。加上这一行，结果就全错。

**加密方向**

只实现解密能跑通工具，但做测试数据时会发现加解密往返失败——因为加密是另一套循环体（见 6.3）。

**表地址**

如果从可执行文件里取置换表，注意常量位于数据段而非代码段，两段的文件偏移换算公式不同（差 0x400 量级）。取错位置会得到一堆看似随机的字节。

---

## 9. 已知限制

- 仅验证 Foxmail 7.2 系列。其它大版本的存储格式可能不同。
- 只有已下载到本地的邮件有正文。纯远程模式（`Remote/`）通常只有头部元数据。
- `Index.key` 缺失或损坏的账户无法解析。
- 邮件正文如含加密附件（S/MIME 等），导出的 EML 保留原始加密附件，需由邮件客户端解密。

---

## 10. 参考实现

`foxmail_eml_export.py` 是本文的完整实现，单文件、纯标准库、无外部依赖。

关键函数：

| 函数 | 作用 |
|---|---|
| `des_block(data8, key8, decrypt, subs)` | 单块加解密 |
| `derive_account_key(index_key_bytes)` | 从 Index.key 派生账户密钥 |
| `decrypt_mail(raw, key, subs)` | 解密整封邮件 |
| `_key_schedule(key8)` | 子密钥调度（可复用） |
