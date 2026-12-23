import sys

if __name__ == "__main__":
    if "--demo" in sys.argv:
        from .worker.demo import main
    else:
        from .ui.import_window import main
    main()
