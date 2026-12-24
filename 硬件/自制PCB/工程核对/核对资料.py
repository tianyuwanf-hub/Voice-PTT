"""本地只读检查 R1 交付文件、位号和坐标。只使用 Python 标准库。"""
from __future__ import annotations
import csv
import hashlib
import json
import math
import sys
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def table(path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    require(bool(rows) and all(None not in row and None not in row.values() for row in rows), path.name)
    return rows


def refs(row, name):
    return [v.strip() for v in row[name].split(",") if v.strip()]


def manifest():
    files = (HERE / "SHA256.txt").read_text(encoding="utf-8-sig").splitlines()
    seen = set()
    for item in files:
        expected, rel = item.split("  ", 1)
        path = (ROOT / rel).resolve()
        require(path.is_relative_to(ROOT) and path not in seen, "无效清单项 " + rel)
        seen.add(path)
        require(path.is_file(), "缺少文件 " + rel)
        require(digest(path) == expected, "与导出时不同 " + rel)
    require(len(seen) > 35, "文件清单不完整")
    actual = {p.resolve() for p in (ROOT / "生产资料").rglob("*") if p.is_file()}
    require(len(actual) == 6 and actual.issubset(seen), "生产资料出现额外文件或缺少文件")
    print("交付文件内容一致，共", len(seen), "项")


def inspect_board(t, name, w, h, n, kinds, manual_count, parts):
    stem = "PTT60-" + t + "-R1"
    directory = ROOT / "生产资料" / (t + "_" + name)
    bom = table(directory / (stem + "_BOM.csv"))
    cpl = table(directory / (stem + "_CPL.csv"))
    qa = json.loads((HERE / (t + "_核对.json")).read_text(encoding="utf8"))
    metrics = json.loads((HERE / (t + "_加工间距.json")).read_text(encoding="utf8"))
    archive = directory / (stem + "_Gerber.zip")
    require(digest(archive) == qa["gerber"]["archive_sha256"] == metrics["gerber_sha256"], t + " Gerber 版本")
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None, t + " ZIP 文件损坏")
        suffixes = {Path(f).suffix.upper() for f in z.namelist()}
        require({".GTL", ".GBL", ".G1", ".G2", ".GTP", ".GTS", ".GBS", ".GKO", ".DRL"} <= suffixes,
                t + " 板层或钻孔文件缺失")
    allparts = {x["ref"]: x for x in parts if x["kind"] != "留孔"}
    smt = {r: v for r, v in allparts.items() if v["kind"] == "机贴"}
    hand = set(allparts) - set(smt)
    require(len(smt) == n and len(hand) == manual_count, t + " 手焊与机贴数量")
    require(len(bom) == kinds and len(cpl) == n, t + " 生产表数量")
    auto_refs = [ref for row in bom for ref in refs(row, "Designator")]
    require(len(set(auto_refs)) == len(auto_refs) == n, t + " BOM 位号重复")
    require(set(auto_refs) == set(smt) == {row["Designator"] for row in cpl}, t + " 机贴位号不符")
    for row in bom:
        for ref in refs(row, "Designator"):
            r = smt[ref]
            require((r["id"], r["part"], r["foot"]) == (row["Supplier Part"], row["Comment"], row["Footprint"]),
                    t + " BOM 料号或封装 " + ref)
    for row in cpl:
        r = smt[row["Designator"]]
        x, y = float(row["Mid X"].removesuffix("mm")), -float(row["Mid Y"].removesuffix("mm"))
        require(0 < x < w and 0 < y < h and math.dist((x, y), (r["x"], r["y"])) < .02, t + " 坐标 " + r["ref"])
        require(row["Layer"] == "Top" and r["side"] == "F" and float(row["Rotation"]) % 360 == r["a"] % 360,
                t + " 贴装面或角度 " + r["ref"])
    actual = {ref: (row["立创编号"], row["装配"]) for row in table(ROOT / "双板物料总表.csv")
              if row["板"] == t for ref in refs(row, "位号")}
    require(actual == {r: (v["id"], v["kind"]) for r, v in allparts.items()}, t + " 物料总表")
    require(not qa["gerber"]["shorts"] and not qa["gerber"]["opens"] and
            qa["paste"]["bottom_paste"] == 0 and qa["paste"]["parts"] == n and
            qa["rules"]["EDA_PCB"] and not qa["rules"]["schematic_violations"] and not qa["rules"]["pcb_violations"],
            t + " 检查记录异常")
    print(t, "四层制造文件已核对，顶面机贴", n, "件，手焊", len(hand), "件")


def main():
    manifest()
    text = (ROOT / "先看这里.html").read_text(encoding="utf8")
    rows = json.loads(text.split('<script id="parts" type="application/json">', 1)[1].split("</script>", 1)[0])
    inspect_board("TX", "手持端", 39, 53, 34, 19, 6, rows["TX"])
    inspect_board("RX", "接收器", 24, 37, 11, 9, 4, rows["RX"])
    for choice, filename in enumerate(("推荐_双板单面机贴.csv", "备选_TX机贴_RX全手焊.csv")):
        counts = Counter(p["id"] for t, values in rows.items() for p in values
                         if p["kind"] == "手焊" or (choice and t == "RX" and p["kind"] == "机贴"))
        order = table(ROOT / "个人采购" / filename)
        for num in (1, 2, 5):
            actual = {p["立创编号"]: int(p[f"装{num}套净用量"]) for p in order if p["立创编号"]}
            require(actual == {i: q*num for i, q in counts.items()}, filename + " 个人采购量")
    print("两种个人采购表已核对。此工具不重新执行 EDA 检查或验证实物。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, zipfile.BadZipFile) as exc:
        print("核对未通过，先检查是否改版、漏文件或混入其他版本。", exc, file=sys.stderr)
        sys.exit(1)
