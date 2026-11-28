"""Read-only package provenance; never imports the solver or opens a license."""

import importlib.metadata
import importlib.util
import os
import site
import sys

from ..contract import require


def isolation_evidence():
    return {
        "isolated": sys.flags.isolated,
        "ignore_environment": sys.flags.ignore_environment,
        "no_user_site": sys.flags.no_user_site,
        "user_site_enabled": site.ENABLE_USER_SITE,
    }


def require_isolation_evidence(value):
    require(
        isinstance(value, dict)
        and all(
            type(value.get(name)) is int and value[name] == 1
            for name in ("isolated", "ignore_environment", "no_user_site")
        )
        and value.get("user_site_enabled") is False,
        "Production stages require python -I with the user site disabled",
    )


def require_isolated_runtime():
    require_isolation_evidence(isolation_evidence())


def environment_provenance(*, distributions=None, spec_finder=None):
    distributions = distributions or importlib.metadata.distributions
    spec_finder = spec_finder or importlib.util.find_spec
    records, missing = [], []
    try:
        for dist in distributions(name="gurobipy"):
            records.append(
                {
                    "name": dist.metadata.get("Name"),
                    "version": dist.version,
                    "installation_root": str(dist.locate_file("")),
                }
            )
    except (OSError, ValueError) as error:
        missing.append(
            {"field": "gurobipy_distributions", "exception_type": type(error).__name__}
        )
    origin = None
    try:
        spec = spec_finder("gurobipy")
        origin = None if spec is None else spec.origin
    except (ImportError, ValueError) as error:
        missing.append(
            {"field": "gurobipy_module_origin", "exception_type": type(error).__name__}
        )
    return {
        "python_executable": sys.executable,
        "python_prefix": sys.prefix,
        "python_base_prefix": sys.base_prefix,
        "runtime_isolation": isolation_evidence(),
        "sys_path": list(sys.path),
        "user_site_enabled": site.ENABLE_USER_SITE,
        "user_site_directory": site.getusersitepackages(),
        "path_environment": {
            name: os.environ.get(name)
            for name in (
                "PYTHONPATH",
                "PYTHONHOME",
                "PYTHONNOUSERSITE",
                "VIRTUAL_ENV",
                "CONDA_PREFIX",
            )
        },
        "gurobipy_distributions": sorted(
            records, key=lambda item: (item["installation_root"], item["version"])
        ),
        "gurobipy_module_origin": origin,
        "gurobipy_already_imported": "gurobipy" in sys.modules,
        "native_version": None,
        "native_version_missing_reason": "not_queried_solver_import_not_requested",
        "solver_import_requested_by_audit": False,
        "Env_or_optimize_called_by_audit": False,
        "license_contents_read": False,
        "missing": missing,
    }
