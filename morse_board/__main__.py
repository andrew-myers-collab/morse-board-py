"""Command line: python -m morse_board demo [press-log.json]"""
import sys

from . import demo


def main(argv):
    if not argv or argv[0] != "demo" or len(argv) > 2:
        print("usage: python -m morse_board demo [press-log.json]", file=sys.stderr)
        return 2
    return demo.main(argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
