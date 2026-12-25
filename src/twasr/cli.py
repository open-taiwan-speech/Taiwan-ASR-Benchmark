import argparse

from twasr import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="twasr", description="Taiwan ASR Benchmark toolkit")
    parser.add_argument("--version", action="version", version=f"twasr {__version__}")
    parser.parse_args(argv)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
