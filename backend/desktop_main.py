import sys

if __name__ == "__main__":
    if sys.platform == "win32":
        from src.desktop.app import main
    else:
        from src.desktop.linux.app import main
    main()
