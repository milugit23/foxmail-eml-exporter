#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成合成测试数据

仓库里不能放真实邮件，所以用本脚本构造一份「格式正确、内容虚构」的
Foxmail 邮箱目录，并验证工具能把它正确解回来。

用法：
    python tools/make_testdata.py
"""

import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from foxmail_eml_export import (  # noqa: E402
    des_block, derive_account_key, decrypt_mail, _key_schedule,
)

SEED = 20241119

# 虚构的邮件正文
PLAIN = (
    "From: Example Sender <sender@example.com>\r\n"
    "To: Example User <user@example.com>\r\n"
    "Subject: Synthetic test message\r\n"
    "Date: Mon, 01 Jan 2024 00:00:00 +0000\r\n"
    "Message-ID: <test-0001@example.com>\r\n"
    "MIME-Version: 1.0\r\n"
    "Content-Type: text/plain; charset=\"utf-8\"\r\n"
    "\r\n"
    "This is a synthetic message generated for testing only.\r\n"
    "It contains no real personal data.\r\n"
).encode("utf-8")


def build_mail_file(plain, key, rng):
    """按存储格式构造密文文件"""
    subs = _key_schedule(key)

    # 1. 随机 orderTable（解密后应得到它）
    order = bytes(rng.randrange(256) for _ in range(256))

    # 2. OTM = 加密(orderTable)，因为解密时 orderTable = 解密(OTM)
    otm = b"".join(
        des_block(order[off:off + 8], key, decrypt=False, subs=subs)
        for off in range(0, 256, 8)
    )

    # 3. 选一个随机置换 perm，令 DTM[i] = orderTable[i] ^ perm[i]
    #    这样解密时 (orderTable[i] ^ DTM[i]) 恰好是 perm，是个合法置换
    perm = list(range(256))
    rng.shuffle(perm)
    dtm = bytes(order[i] ^ perm[i] for i in range(256))

    # 4. 反推密文：解密时 plain[i] = byteTable[(CIPHER[i] ^ orderTable[i%256])]
    #    而 byteTable[perm[j]] = j，所以需要 (CIPHER ^ orderTable) == perm[plain[i]]
    cipher = bytes(
        perm[plain[i]] ^ order[(i % 256)]
        for i in range(len(plain))
    )

    return otm + dtm + cipher


def main():
    rng = random.Random(SEED)

    idx_key = bytes(rng.randrange(256) for _ in range(16))
    key = derive_account_key(idx_key)

    raw = build_mail_file(PLAIN, key, rng)

    mail_dir = os.path.join(ROOT, "examples", "Storage", "example@example.com", "Mails")
    os.makedirs(os.path.join(mail_dir, "1", "0"), exist_ok=True)

    with open(os.path.join(mail_dir, "Index.key"), "wb") as f:
        f.write(idx_key)

    mail_path = os.path.join(mail_dir, "1", "0", "1")
    with open(mail_path, "wb") as f:
        f.write(raw)

    expected_path = os.path.join(ROOT, "examples", "expected.eml")
    with open(expected_path, "wb") as f:
        f.write(PLAIN)

    # 自检：用工具的解密函数还原
    got = decrypt_mail(raw, key)
    ok = got == PLAIN

    print("Index.key      :", idx_key.hex())
    print("derived key    :", key.hex())
    print("mail file size :", len(raw))
    print("plain size     :", len(PLAIN))
    print("decrypt check  :", "OK" if ok else "FAILED")
    print()
    print("DES test vectors (input, key, decrypt, output):")
    for i in range(3):
        blk = raw[i * 8:i * 8 + 8]
        out = des_block(blk, key, True)
        print("  %s  %s  True  %s" % (blk.hex(), key.hex(), out.hex()))

    if not ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
