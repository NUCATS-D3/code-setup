def main() -> None:
    from .medeval.cli import main as cli_main

    raise SystemExit(cli_main())
