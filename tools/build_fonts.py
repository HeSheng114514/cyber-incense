"""Build small, static, redistributable UI font subsets for 赛博上香.

Source fonts (Noto Serif SC / Noto Sans SC, SIL Open Font License 1.1) are
instanced from their variable axes and renamed to the app's own families.  Run
from the project root:  python -X utf8 tools/build_fonts.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = Path(r"C:\Windows\Fonts")
OUT_DIR = ROOT / "assets" / "fonts"

FACES = [
    # output file, source file, family name, weight
    ("XuanjiSerif.ttf", "NotoSerifSC-VF.ttf", "Xuanji Serif", 600),
    ("XuanjiSans.ttf", "NotoSansSC-VF.ttf", "Xuanji Sans", 400),
    ("XuanjiSansMedium.ttf", "NotoSansSC-VF.ttf", "Xuanji Sans Medium", 500),
]


def collect_text() -> str:
    chars = set(chr(i) for i in range(0x20, 0x7F))
    chars.update("·…✦◇—–→＋×℃°「」『』《》、。，：；！？（）￥")
    for folder in ("src",):
        for path in (ROOT / folder).rglob("*.py"):
            chars.update(path.read_text(encoding="utf-8"))
    # Every string the UI can show, including the rare failure notices.
    chars.update("香火簿读取失败受损已备份旧记录从次重新开始且原文件未能请检查磁盘权限暂时无法写入本次窗口仅保留在")
    chars = {c for c in chars if c.isprintable() and c not in "\r\n\t"}
    return "".join(sorted(chars))


def build_face(src: Path, dst: Path, family: str, weight: int, text: str) -> None:
    font = TTFont(str(src))
    font = instantiateVariableFont(font, {"wght": weight}, inplace=True)
    post = family.replace(" ", "") + "-Regular"
    names = {1: family, 2: "Regular", 3: family + " Regular", 4: family + " Regular", 6: post, 16: family, 17: "Regular"}
    for platform, enc, lang in ((3, 1, 0x409), (1, 0, 0)):
        for name_id, value in names.items():
            font["name"].setName(value, name_id, platform, enc, lang)
    font["OS/2"].usWeightClass = weight
    # Keep the unique name (3) aligned across both records as well.
    options = subset.Options()
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.recalc_timestamp = False
    options.notdef_outline = True
    options.glyph_names = False
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(text=text)
    subsetter.subset(font)
    dst.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(dst))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-dir", type=Path, default=SRC_DIR)
    args = parser.parse_args()
    text = collect_text()
    print(f"subset characters: {len(text)}")
    for out_name, src_name, family, weight in FACES:
        out = OUT_DIR / out_name
        build_face(args.src_dir / src_name, out, family, weight, text)
        print(f"{out.name}: {out.stat().st_size / 1024:.1f} KiB")


if __name__ == "__main__":
    main()
