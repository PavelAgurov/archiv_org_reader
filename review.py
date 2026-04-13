import argparse
import msvcrt
import os
import shutil
from pathlib import Path

import yaml


def load_config(config_path: str) -> dict:
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def collect_files(data_dir: Path) -> list[Path]:
    skip = {"~trash", "~selected"}
    result = []
    for f in sorted(data_dir.rglob("*.txt")):
        if not any(part in skip for part in f.parts):
            result.append(f)
    return result


def move_file(f: Path, data_dir: Path, target_folder: str) -> None:
    rel = f.relative_to(data_dir)
    dest = data_dir / target_folder / rel.parent / f.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(f), str(dest))


def read_key() -> str:
    ch = msvcrt.getwch()
    if ch in ("\x00", "\xe0"):
        ch2 = msvcrt.getwch()
        return ch + ch2
    return ch


def main() -> None:
    parser = argparse.ArgumentParser(description="Review and sort downloaded articles")
    parser.add_argument("config", nargs="?", default="config.yaml", help="Path to YAML config")
    args = parser.parse_args()

    config = load_config(args.config)
    data_dir = Path(config["data_dir"])

    if not data_dir.exists():
        print(f"Directory not found: {data_dir}")
        return

    files = collect_files(data_dir)
    total = len(files)

    if total == 0:
        print("No files to review.")
        return

    i = 0
    while i < len(files):
        f = files[i]
        os.system("cls")

        rel = f.relative_to(data_dir)
        print(f"[{i + 1}/{total}]  {rel}\n")
        print(f.read_text(encoding="utf-8"))
        print("\n" + "-" * 60)
        print("[Enter] выбрать   [Del] в корзину   [Esc] выйти   [→] пропустить")

        key = read_key()

        if key == "\r":
            move_file(f, data_dir, "~selected")
            files.pop(i)
            total -= 1
        elif key in ("\xe0\x53", "\x00\x53"):
            move_file(f, data_dir, "~trash")
            files.pop(i)
            total -= 1
        elif key == "\x1b":
            break
        else:
            i += 1

    os.system("cls")
    print("Готово.")


if __name__ == "__main__":
    main()
