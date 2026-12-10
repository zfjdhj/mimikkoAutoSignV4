import os
import sys
from pathlib import Path


DATA_DIR = Path("/data")
DEFAULT_CHARACTERS = Path("/app/defaults/助手列表.json")


def main():
    config = DATA_DIR / "config.yaml"
    if not config.is_file():
        sys.exit("缺少 /data/config.yaml。请先准备 mimikko-autosign/config.yaml。")

    os.umask(0o077)
    try:
        (DATA_DIR / "log").mkdir(exist_ok=True)
        characters = DATA_DIR / DEFAULT_CHARACTERS.name
        if not characters.exists():
            seed_characters(characters)
    except OSError as error:
        sys.exit(f"初始化 Docker 数据目录失败：{error}")

    os.execvp(sys.argv[1], sys.argv[1:])


def seed_characters(characters):
    content = DEFAULT_CHARACTERS.read_bytes()
    try:
        destination = characters.open("xb")
    except FileExistsError:
        return
    try:
        with destination:
            destination.write(content)
    except OSError:
        characters.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    main()
