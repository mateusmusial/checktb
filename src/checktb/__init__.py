from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("checktb")
except PackageNotFoundError:
    # Package is not installed (e.g. running the source files directly)
    __version__ = "0.0.0+unknown"
