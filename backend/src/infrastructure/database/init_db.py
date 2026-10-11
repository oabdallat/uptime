import pkgutil
import importlib
import logging


logger = logging.getLogger(__name__)


def _import_aggregate_modules(package: str = "src.domain.entities.aggregates") -> None:
    try:
        pkg = importlib.import_module(package)
    except Exception as e:
        logger.warning("Could not import aggregates package %s: %s", package, e)
        return

    for finder, name, ispkg in pkgutil.walk_packages(pkg.__path__, package + "."):
        try:
            importlib.import_module(name)
        except Exception as e:
            logger.debug("Skipping import of %s: %s", name, e)
