"""Chinese catalog copy, using the same app titles as the Launcher."""

from pathlib import Path
import json


CHINESE = {
    "agenda": ("日程", "查看日历和近期安排"),
    "blocks": ("方块", "移动下落的方块，填满整行"),
    "calculator": ("计算器", "进行计算和单位换算"),
    "cards": ("卡片", "用记忆卡片复习"),
    "cascade": ("叠落方块", "滑动数字解谜"),
    "chess": ("国际象棋", "在 Kindle 上下国际象棋"),
    "crateshift": ("推箱子", "把箱子推到目标位置"),
    "crossword": ("纵横填字", "根据提示完成字谜"),
    "dictionary": ("词典", "查找单词和释义"),
    "files": ("文件", "浏览 Kindle 上的文件"),
    "focus": ("专注", "为专注时段计时"),
    "habits": ("习惯", "记录每天的习惯"),
    "hello": ("你好", "最初的 Kindle 问候应用"),
    "language-practice": ("语言练习", "练习外语"),
    "math-practice": ("数学练习", "练习算术"),
    "memorypairs": ("记忆配对", "翻牌找出相同的卡片"),
    "minesweeper": ("扫雷", "找出藏有地雷的格子"),
    "music": ("音乐", "浏览和播放音乐"),
    "notes": ("笔记", "记录和整理笔记"),
    "picturelogic": ("数织", "根据行列提示画出图案"),
    "primitive-browser": ("Primitive 浏览器", "适合墨水屏的网页浏览器"),
    "primitive-store": ("应用商店", "浏览和安装 Kindle 应用"),
    "primitive-terminal": ("终端", "在 Kindle 上使用命令行"),
    "primitive-viewer": ("文档查看器", "查看本地文档和图片"),
    "reader": ("阅读器", "阅读 EPUB、PDF 等电子书"),
    "reading-practice": ("阅读练习", "练习阅读"),
    "ships": ("海战", "找出并击沉对方舰队"),
    "snake": ("贪吃蛇", "操控小蛇并避开障碍"),
    "solitaire": ("纸牌接龙", "单人纸牌游戏"),
    "starship": ("星舰", "在太空中驾驶星舰"),
    "sudoku": ("数独", "根据规则填满数字网格"),
    "switchyard": ("铁路调度", "调度列车，让它们驶向正确的目的地"),
    "tasks": ("待办事项", "管理待办清单"),
    "tidefork": ("2048", "滑动并合并相同数字的方块"),
    "trailcarrier": ("包裹快递", "沿路线运送货物"),
    "words": ("单词", "在字母网格中寻找单词"),
}

NOTES = {
    "Runtime support for Oasis 2 and Paperwhite 3 and a Launcher-selected catalog.":
        "支持 Oasis 2、Paperwhite 3，以及在桌面设置中选择商店目录源。",
    "Shared hard-float build verified on Oasis 2 and Paperwhite 3.":
        "共用 armhf 版本已在 Oasis 2 和 Paperwhite 3 上验证。",
    "Follows the Launcher language and recognizes existing library installations.":
        "界面和应用目录跟随桌面语言，并识别已安装的应用。",
    "Finishes localization of update, installation, and removal dialogs.":
        "补齐更新、安装和移除对话框的中英文显示。",
}


def add_translation(listing):
    name, subtitle = CHINESE[listing["id"]]
    notes = {version["version"]: NOTES[version["notes"]]
             for version in listing["versions"] if version["notes"] in NOTES}
    listing.setdefault("translations", {})["zh-CN"] = dict(
        name=name, subtitle=subtitle, description=subtitle, version_notes=notes)


if __name__ == "__main__":
    docs = Path(__file__).resolve().parent.parent / "docs/v1/apps"
    for path in sorted(docs.glob("*.json")):
        listing = json.loads(path.read_text())
        if listing["id"] in CHINESE:
            add_translation(listing)
            path.write_text(json.dumps(listing, ensure_ascii=False, indent=2) + "\n")
