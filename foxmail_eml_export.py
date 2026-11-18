#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Foxmail 本地邮件导出工具

读取 Foxmail 7.x 的本地存储目录，把邮件导出为标准 .eml 文件。
纯离线处理：不启动 Foxmail、不联网、不需要账号密码。

存储路径：
    Storage/<account>/Mails/<N%32>/<N//32>/<N>
    Storage/<account>/Mails/Index.key

格式与算法说明见 docs/format.md。
"""
import argparse
import os
import re
import sys
import time
from datetime import datetime

# ----------------------------------------------------------------------------
# 标准 DES 表（Foxmail 二进制里用的是同一套表）
# ----------------------------------------------------------------------------
IP = [58, 50, 42, 34, 26, 18, 10, 2, 60, 52, 44, 36, 28, 20, 12, 4,
      62, 54, 46, 38, 30, 22, 14, 6, 64, 56, 48, 40, 32, 24, 16, 8,
      57, 49, 41, 33, 25, 17, 9, 1, 59, 51, 43, 35, 27, 19, 11, 3,
      61, 53, 45, 37, 29, 21, 13, 5, 63, 55, 47, 39, 31, 23, 15, 7]
FP = [40, 8, 48, 16, 56, 24, 64, 32, 39, 7, 47, 15, 55, 23, 63, 31,
      38, 6, 46, 14, 54, 22, 62, 30, 37, 5, 45, 13, 53, 21, 61, 29,
      36, 4, 44, 12, 52, 20, 60, 28, 35, 3, 43, 11, 51, 19, 59, 27,
      34, 2, 42, 10, 50, 18, 58, 26, 33, 1, 41, 9, 49, 17, 57, 25]
E = [32, 1, 2, 3, 4, 5, 4, 5, 6, 7, 8, 9, 8, 9, 10, 11,
     12, 13, 12, 13, 14, 15, 16, 17, 16, 17, 18, 19, 20, 21, 20, 21,
     22, 23, 24, 25, 24, 25, 26, 27, 28, 29, 28, 29, 30, 31, 32, 1]
P = [16, 7, 20, 21, 29, 12, 28, 17, 1, 15, 23, 26, 5, 18, 31, 10,
     2, 8, 24, 14, 32, 27, 3, 9, 19, 13, 30, 6, 22, 11, 4, 25]
PC1 = [57, 49, 41, 33, 25, 17, 9, 1, 58, 50, 42, 34, 26, 18, 10, 2,
       59, 51, 43, 35, 27, 19, 11, 3, 60, 52, 44, 36, 63, 55, 47, 39,
       31, 23, 15, 7, 62, 54, 46, 38, 30, 22, 14, 6, 61, 53, 45, 37,
       29, 21, 13, 5, 28, 20, 12, 4]
PC2 = [14, 17, 11, 24, 1, 5, 3, 28, 15, 6, 21, 10, 23, 19, 12, 4,
       26, 8, 16, 7, 27, 20, 13, 2, 41, 52, 31, 37, 47, 55, 30, 40,
       51, 45, 33, 48, 44, 49, 39, 56, 34, 53, 46, 42, 50, 36, 29, 32]
SHIFT = [1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1]
SBOX = [
    [14, 4, 13, 1, 2, 15, 11, 8, 3, 10, 6, 12, 5, 9, 0, 7,
     0, 15, 7, 4, 14, 2, 13, 1, 10, 6, 12, 11, 9, 5, 3, 8,
     4, 1, 14, 8, 13, 6, 2, 11, 15, 12, 9, 7, 3, 10, 5, 0,
     15, 12, 8, 2, 4, 9, 1, 7, 5, 11, 3, 14, 10, 0, 6, 13],
    [15, 1, 8, 14, 6, 11, 3, 4, 9, 7, 2, 13, 12, 0, 5, 10,
     3, 13, 4, 7, 15, 2, 8, 14, 12, 0, 1, 10, 6, 9, 11, 5,
     0, 14, 7, 11, 10, 4, 13, 1, 5, 8, 12, 6, 9, 3, 2, 15,
     13, 8, 10, 1, 3, 15, 4, 2, 11, 6, 7, 12, 0, 5, 14, 9],
    [10, 0, 9, 14, 6, 3, 15, 5, 1, 13, 12, 7, 11, 4, 2, 8,
     13, 7, 0, 9, 3, 4, 6, 10, 2, 8, 5, 14, 12, 11, 15, 1,
     13, 6, 4, 9, 8, 15, 3, 0, 11, 1, 2, 12, 5, 10, 14, 7,
     1, 10, 13, 0, 6, 9, 8, 7, 4, 15, 14, 3, 11, 5, 2, 12],
    [7, 13, 14, 3, 0, 6, 9, 10, 1, 2, 8, 5, 11, 12, 4, 15,
     13, 8, 11, 5, 6, 15, 0, 3, 4, 7, 2, 12, 1, 10, 14, 9,
     10, 6, 9, 0, 12, 11, 7, 13, 15, 1, 3, 14, 5, 2, 8, 4,
     3, 15, 0, 6, 10, 1, 13, 8, 9, 4, 5, 11, 12, 7, 2, 14],
    [2, 12, 4, 1, 7, 10, 11, 6, 8, 5, 3, 15, 13, 0, 14, 9,
     14, 11, 2, 12, 4, 7, 13, 1, 5, 0, 15, 10, 3, 9, 8, 6,
     4, 2, 1, 11, 10, 13, 7, 8, 15, 9, 12, 5, 6, 3, 0, 14,
     11, 8, 12, 7, 1, 14, 2, 13, 6, 15, 0, 9, 10, 4, 5, 3],
    [12, 1, 10, 15, 9, 2, 6, 8, 0, 13, 3, 4, 14, 7, 5, 11,
     10, 15, 4, 2, 7, 12, 9, 5, 6, 1, 13, 14, 0, 11, 3, 8,
     9, 14, 15, 5, 2, 8, 12, 3, 7, 0, 4, 10, 1, 13, 11, 6,
     4, 3, 2, 12, 9, 5, 15, 10, 11, 14, 1, 7, 6, 0, 8, 13],
    [4, 11, 2, 14, 15, 0, 8, 13, 3, 12, 9, 7, 5, 10, 6, 1,
     13, 0, 11, 7, 4, 9, 1, 10, 14, 3, 5, 12, 2, 15, 8, 6,
     1, 4, 11, 13, 12, 3, 7, 14, 10, 15, 6, 8, 0, 5, 9, 2,
     6, 11, 13, 8, 1, 4, 10, 7, 9, 5, 0, 15, 14, 2, 3, 12],
    [13, 2, 8, 4, 6, 15, 11, 1, 10, 9, 3, 14, 5, 0, 12, 7,
     1, 15, 13, 8, 10, 3, 7, 4, 12, 5, 6, 11, 0, 14, 9, 2,
     7, 11, 4, 1, 9, 12, 14, 2, 0, 6, 10, 13, 15, 3, 5, 8,
     2, 1, 14, 7, 4, 10, 8, 13, 15, 12, 9, 0, 3, 5, 6, 11],
]


def _bytes_to_bits(data):
    bits = []
    for byte in data:
        for j in range(8):
            bits.append((byte >> j) & 1)
    return bits


def _bits_to_bytes(bits):
    out = bytearray(len(bits) // 8)
    for i in range(len(out)):
        v = 0
        base = i * 8
        for j in range(8):
            v |= bits[base + j] << j
        out[i] = v
    return bytes(out)


def _perm(bits, table):
    return [bits[t - 1] for t in table]


def _rotl(bits, n):
    n %= len(bits)
    return bits[n:] + bits[:n]


def _key_schedule(key8):
    cd = _perm(_bytes_to_bits(key8), PC1)
    c, d = cd[:28], cd[28:]
    subs = []
    for r in range(16):
        c = _rotl(c, SHIFT[r])
        d = _rotl(d, SHIFT[r])
        subs.append(_perm(c + d, PC2))
    return subs


def _feistel(half, subkey):
    x = [v ^ k for v, k in zip(_perm(half, E), subkey)]
    s = []
    for g in range(8):
        b = x[g * 6:g * 6 + 6]
        row = (b[0] << 1) | b[5]
        col = (b[1] << 3) | (b[2] << 2) | (b[3] << 1) | b[4]
        v = SBOX[g][row * 16 + col]
        for j in range(4):
            s.append((v >> j) & 1)
    return _perm(s, P)


def des_block(data8, key8, decrypt=True, subs=None):
    """Foxmail 变种 DES 单块（8 字节）。subs 可复用同一密钥的子密钥。

    加解密走两个互为逆变换的循环体：
        解密 (P,Q) -> (Q ^ F(P), P)   F 作用于前半，子密钥逆序
        加密 (P,Q) -> (Q, P ^ F(Q))   F 作用于后半，子密钥正序
    """
    if subs is None:
        subs = _key_schedule(key8)
    ip = _perm(_bytes_to_bits(data8), IP)
    a, b = ip[:32], ip[32:]
    if decrypt:
        for r in range(15, -1, -1):
            f = _feistel(a, subs[r])
            a, b = [x ^ y for x, y in zip(b, f)], a
    else:
        for r in range(16):
            f = _feistel(b, subs[r])
            a, b = b, [x ^ y for x, y in zip(a, f)]
    return _bits_to_bytes(_perm(a + b, FP))


def derive_account_key(index_key_bytes):
    """Index.key(16B) -> 账户 8 字节 DES 密钥"""
    return des_block(index_key_bytes[8:16], b"\x00" * 8, True)


def decrypt_mail(raw, key, subs=None):
    """解密单个邮件文件内容，返回 MIME 明文"""
    if len(raw) < 512:
        raise ValueError("file too short (%d)" % len(raw))
    otm = raw[0:256]
    dtm = raw[256:512]
    cipher = raw[512:]
    if subs is None:
        subs = _key_schedule(key)
    order = bytearray(256)
    for off in range(0, 256, 8):
        order[off:off + 8] = des_block(otm[off:off + 8], key, True, subs)
    table = bytearray(256)
    for i in range(256):
        table[(order[i] ^ dtm[i]) & 0xFF] = i
    out = bytearray(len(cipher))
    for i, c in enumerate(cipher):
        out[i] = table[(c ^ order[i & 0xFF]) & 0xFF]
    return bytes(out)


# ----------------------------------------------------------------------------
# 邮件头解析 / 命名
# ----------------------------------------------------------------------------
def _decode_header(value):
    if not value:
        return ""
    try:
        from email.header import decode_header, make_header
        return str(make_header(decode_header(value))).strip()
    except Exception:
        return value.strip()


def parse_summary(plain):
    """从明文 MIME 里取 Subject/Date/From/Message-ID"""
    head = plain.split(b"\r\n\r\n", 1)[0]
    if len(head) > 64 * 1024:
        head = head[:64 * 1024]
    text = head.decode("utf-8", "replace")
    lines = text.replace("\r\n", "\n").split("\n")
    merged = []
    for ln in lines:
        if ln[:1] in (" ", "\t") and merged:
            merged[-1] += " " + ln.strip()
        else:
            merged.append(ln)
    info = {"subject": "", "date": "", "from": "", "to": "", "message_id": ""}
    for ln in merged:
        if ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        k = k.strip().lower()
        if k in ("subject", "date", "from", "to", "message-id"):
            key = "message_id" if k == "message-id" else k
            if not info[key]:
                info[key] = v.strip()
    for k in list(info):
        if k != "message_id":
            info[k] = _decode_header(info[k])
    return info


_SAFE = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def safe_name(text, limit=80):
    text = _SAFE.sub("_", text).strip(" ._")
    if not text:
        return ""
    return text[:limit]


def looks_like_mail(plain):
    if len(plain) < 32:
        return False
    head = plain[:2048]
    printable = sum(1 for b in head if 9 <= b <= 13 or 32 <= b < 127 or b >= 128)
    if printable < len(head) * 0.92:
        return False
    lowered = head.lower()
    return any(tag in lowered for tag in (b"received:", b"subject:", b"from:", b"date:", b"mime-version:"))


# ----------------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------------
def find_accounts(storage_root):
    """返回 [(account_name, mails_dir)], 支持普通账户和 Remote 账户"""
    accounts = []
    for name in sorted(os.listdir(storage_root)):
        acc_dir = os.path.join(storage_root, name)
        if not os.path.isdir(acc_dir):
            continue
        for sub in ("Mails", os.path.join("Remote", "Mails")):
            mails = os.path.join(acc_dir, sub)
            if os.path.isfile(os.path.join(mails, "Index.key")):
                tag = name if sub == "Mails" else name + " [Remote]"
                accounts.append((tag, mails))
    return accounts


def iter_mail_files(mails_dir):
    """遍历 Mails/<a>/<b>/<N> 里的数字文件"""
    for bucket in sorted(os.listdir(mails_dir)):
        bdir = os.path.join(mails_dir, bucket)
        if not os.path.isdir(bdir):
            continue
        for sub in sorted(os.listdir(bdir)):
            sdir = os.path.join(bdir, sub)
            if not os.path.isdir(sdir):
                continue
            for fn in sorted(os.listdir(sdir)):
                if fn.isdigit():
                    yield os.path.join(sdir, fn), int(fn)


def default_foxmail_dir():
    for path in (r"C:\Program Files\Foxmail 7.2", r"C:\Program Files (x86)\Foxmail 7.2",
                 r"C:\Foxmail", r"D:\Foxmail"):
        if os.path.isdir(os.path.join(path, "Storage")):
            return path
    here = os.path.dirname(os.path.abspath(__file__))
    cand = os.path.join(here, "Foxmail")
    if os.path.isdir(os.path.join(cand, "Storage")):
        return cand
    return None


def main():
    ap = argparse.ArgumentParser(description="Foxmail 本地邮件导出为 EML")
    ap.add_argument("--foxmail", help="Foxmail 程序目录（含 Storage）")
    ap.add_argument("--storage", help="直接指定 Storage 目录")
    ap.add_argument("--out", default=None, help="输出目录，默认 <脚本目录>/export")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    storage = args.storage
    if not storage:
        fdir = args.foxmail or default_foxmail_dir()
        if not fdir:
            print("[!] 找不到 Foxmail 目录，请用 --foxmail 或 --storage 指定", file=sys.stderr)
            return 2
        storage = os.path.join(fdir, "Storage")
    if not os.path.isdir(storage):
        print("[!] Storage 不存在: %s" % storage, file=sys.stderr)
        return 2

    out_dir = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "export")
    os.makedirs(out_dir, exist_ok=True)

    accounts = find_accounts(storage)
    if not accounts:
        print("[!] 没找到任何账户（Mails\\Index.key）", file=sys.stderr)
        return 1

    print("[*] Storage : %s" % storage)
    print("[*] 输出目录: %s" % out_dir)
    total = ok = failed = 0
    t0 = time.time()

    for acc_name, mails_dir in accounts:
        idx_path = os.path.join(mails_dir, "Index.key")
        with open(idx_path, "rb") as f:
            idx_key = f.read()
        if len(idx_key) < 16:
            print("[!] %s Index.key 长度异常" % acc_name)
            continue
        key = derive_account_key(idx_key)
        subs = _key_schedule(key)
        if not args.quiet:
            print("\n[+] 账户 %s" % acc_name)
            print("    Index.key : %s" % idx_key.hex())
            print("    DES key   : %s" % key.hex())

        acc_safe = safe_name(acc_name.replace("[Remote]", "Remote"), 40)
        for path, num in iter_mail_files(mails_dir):
            total += 1
            try:
                with open(path, "rb") as f:
                    raw = f.read()
                plain = decrypt_mail(raw, key, subs)
                if not looks_like_mail(plain):
                    failed += 1
                    print("    [-] #%d 解密结果不像邮件，跳过 (%d bytes)" % (num, len(plain)))
                    continue
                info = parse_summary(plain)
                stamp = ""
                if info["date"]:
                    try:
                        from email.utils import parsedate_to_datetime
                        dt = parsedate_to_datetime(info["date"])
                        stamp = dt.strftime("%Y%m%d_%H%M%S")
                    except Exception:
                        stamp = ""
                parts = [acc_safe, stamp or ("mail%d" % num)]
                subj = safe_name(info["subject"], 60)
                if subj:
                    parts.append(subj)
                base = "_".join(p for p in parts if p)
                out_path = os.path.join(out_dir, base + ".eml")
                n = 1
                while os.path.exists(out_path):
                    out_path = os.path.join(out_dir, "%s_%d.eml" % (base, n))
                    n += 1
                with open(out_path, "wb") as f:
                    f.write(plain)
                ok += 1
                if not args.quiet:
                    print("    [+] #%-6d %7d B  %s" % (num, len(plain), os.path.basename(out_path)))
                    print("        主题: %s" % (info["subject"] or "(无)"))
                    print("        发件: %s" % (info["from"] or "(无)"))
            except Exception as exc:
                failed += 1
                print("    [!] #%d 解密失败: %s" % (num, exc))

    cost = time.time() - t0
    print("\n[=] 完成: 共 %d 封，成功 %d，失败 %d，耗时 %.2fs" % (total, ok, failed, cost))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
