import argparse
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m impossible",
        description="Impossible refund recommendation service.",
    )
    parser.parse_args(argv)
    parser.print_help()


if __name__ == "__main__":
    main()
