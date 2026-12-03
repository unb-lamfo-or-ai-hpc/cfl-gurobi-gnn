"""Author CLI only: a new dependency supplement; no solver or scheduler calls."""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

INHERITED = {"gurobipy": "14.0.0", "numpy": "2.5.2", "psutil": "7.2.2"}
PROTECTED = {*INHERITED, "torch", "torch-geometric", "pyarrow", "pip"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def content_sha(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def snapshot():
    require("gurobipy" not in sys.modules, "Solver must remain unimported")
    require(
        sys.flags.isolated
        == sys.flags.ignore_environment
        == sys.flags.no_user_site
        == 1,
        "Use python -I -B",
    )
    return {
        name: {
            "version": importlib.metadata.version(name),
            "root": str(importlib.metadata.distribution(name).locate_file("")),
            "origin": importlib.util.find_spec(name).origin,
        }
        for name in INHERITED
    }


def parse_lock(path):
    result = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(
            r"([a-z0-9-]+)==([a-zA-Z0-9.]+)((?: --hash=sha256:[0-9a-f]{64})+)", line
        )
        require(match is not None, "Only exact pins and SHA256 wheel hashes allowed")
        name, version = match.group(1, 2)
        require(name not in result and name not in PROTECTED, "Repeated/protected pin")
        result[name] = version
    require(
        len(result) == 38
        and result.get("jsonschema") == "4.26.0"
        and result.get("gurobi-logtools") == "4.0.1"
        and result.get("pandas") == "2.2.3",
        "Reviewed 38-package supplement required",
    )
    return result


def verified_bundle(bundle, expected):
    require(sha(bundle / "bundle-manifest.json") == expected, "Bundle manifest changed")
    sys.path.insert(0, str(bundle / "src"))
    from cfl_gnn.mvp3.production.release import verify_bundle

    return verify_bundle(bundle, expected)


def run_logged(argv, folder, label, environment, timeout):
    with (folder / f"{label}.log").open("xb") as log:
        subprocess.run(
            argv,
            cwd=folder,
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=timeout,
        )


SMOKE = r"""
import importlib.abc, importlib.metadata as m, importlib.util, json, pathlib, site, sys
class NoSolver(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'gurobipy' or fullname.startswith('gurobipy.'):
            raise ImportError('Solver import forbidden in environment preparation')
pins, inherited = json.loads(sys.argv[1]), json.loads(sys.argv[2])
assert sys.flags.isolated == sys.flags.no_user_site == sys.flags.ignore_environment == 1
assert site.ENABLE_USER_SITE is False
for name, value in inherited.items():
    assert m.version(name) == value['version']
    assert str(m.distribution(name).locate_file('')) == value['root']
    assert importlib.util.find_spec(name).origin == value['origin']
assert 'gurobipy' not in sys.modules
sys.meta_path.insert(0, NoSolver())
for name, version in pins.items():
    assert m.version(name) == version
    assert pathlib.Path(m.distribution(name).locate_file('')).is_relative_to(sys.prefix)
from packaging.requirements import Requirement
from packaging.markers import default_environment
marker_env = default_environment()
marker_env['extra'] = ''
for name in pins:
    for raw in m.requires(name) or []:
        item = Requirement(raw)
        if item.marker is None or item.marker.evaluate(marker_env):
            assert item.specifier.contains(m.version(item.name), prereleases=True), raw
import jsonschema
jsonschema.Draft202012Validator({'type':'integer'}).validate(3)
import gurobi_logtools
assert callable(gurobi_logtools.parse)
assert 'gurobipy' not in sys.modules
print(json.dumps({'prefix':sys.prefix, 'pins':pins, 'all_scoped_requirements_satisfied':True,
    'jsonschema_validation_passed':True, 'logtools_import_passed':True,
    'gurobipy_imported':False, 'native_calls':0}))
"""


def prepare(args, *, runner=run_logged, verifier=verified_bundle, reader=snapshot):
    requested_root = Path(args.execution_root).absolute()
    root = requested_root.resolve()
    require(root.name == "cfl-gurobi-gnn-mvp30", "Dedicated project root required")
    paths = [
        Path(getattr(args, name)).absolute()
        for name in ("bundle", "discovery", "output")
    ]
    for path in paths:
        require(
            path.resolve().is_relative_to(root / "runs")
            and path.absolute().is_relative_to(requested_root / "runs"),
            "Run paths must remain inside the dedicated runs tree",
        )
    bundle, discovery_path, output = paths
    require(
        not output.exists() and not output.is_symlink(), "Preserve existing attempt"
    )
    require(not output.is_relative_to(bundle), "Outputs cannot alter source bundle")
    require(output.parent.is_dir(), "Create only a new child of an existing run")
    require(sha(args.requirements) == args.requirements_sha256, "Requirements changed")
    pins = parse_lock(args.requirements)
    discovery = json.loads(discovery_path.read_text(encoding="utf-8"))
    require(
        content_sha(discovery) == args.discovery_content_sha256, "Discovery changed"
    )
    manifest = verifier(bundle, args.manifest_sha256)
    require(
        discovery["source_commit"] == manifest["source_commit"]
        and Path(discovery["execution_root"]).resolve() == root
        and not discovery["commands_failed"]
        and not discovery["inventory"]["own_jobs"]
        and discovery["license_file_exists"] is True,
        "Complete closed-job discovery with existing license route required",
    )
    provenance = discovery["environment_provenance"]
    require(
        provenance["runtime_isolation"]
        == {
            "isolated": 1,
            "ignore_environment": 1,
            "no_user_site": 1,
            "user_site_enabled": False,
        }
        and provenance["gurobipy_already_imported"] is False,
        "Isolated solver-free discovery required",
    )
    require(
        Path(discovery["python_executable"]).absolute()
        == Path(sys.executable).absolute()
        and discovery["python_prefix"] == sys.prefix
        and sys.version_info[:2] == (3, 13),
        "Use the originally reviewed CPython3.13 interpreter",
    )
    before = reader()
    require(
        importlib.util.find_spec("pip") is not None, "Existing base pip is required"
    )
    require(
        all(before[name]["version"] == version for name, version in INHERITED.items())
        and before["gurobipy"]["origin"] == provenance["gurobipy_module_origin"],
        "Original inherited package selection changed",
    )
    output.mkdir(mode=0o700)
    for name in ("tmp", "cache", "wheels"):
        (output / name).mkdir(mode=0o700)
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PIP_", "PYTHON"))
    }
    environment.update(
        PIP_CONFIG_FILE=os.devnull,
        TMPDIR=str(output / "tmp"),
        TMP=str(output / "tmp"),
        TEMP=str(output / "tmp"),
        XDG_CACHE_HOME=str(output / "cache"),
        IPYTHONDIR=str(output / "cache/ipython"),
        JUPYTER_CONFIG_DIR=str(output / "cache/jupyter"),
    )
    venv = output / "venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    journal = {
        "source_commit": manifest["source_commit"],
        "preparation_script_sha256": sha(Path(__file__)),
        "discovery_content_sha256": args.discovery_content_sha256,
        "requirements_sha256": args.requirements_sha256,
        "pins": pins,
        "inherited_before": before,
        "native_calls": 0,
        "Slurm_jobs_submitted": 0,
        "scientific_release": False,
        "automatic_retry": False,
    }
    write_new(output / "preparation-intent.json", journal)
    stage = "create-venv"
    try:
        runner(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "venv",
                "--system-site-packages",
                "--without-pip",
                str(venv),
            ],
            output,
            stage,
            environment,
            180,
        )
        stage = "verify-inheritance"
        inheritance = "import json,sys;sys.path.insert(0,sys.argv[1]);from cfl_gnn.mvp3.production.environment import environment_provenance;print(json.dumps(environment_provenance()))"
        runner(
            [str(python), "-I", "-B", "-c", inheritance, str(bundle / "src")],
            output,
            stage,
            environment,
            60,
        )
        actual = json.loads((output / f"{stage}.log").read_text())
        require(
            actual["python_prefix"] == str(venv)
            and actual["gurobipy_module_origin"] == before["gurobipy"]["origin"]
            and actual["gurobipy_already_imported"] is False,
            "New venv changed inherited solver selection",
        )
        pip = [
            str(python),
            "-I",
            "-B",
            "-m",
            "pip",
            "--disable-pip-version-check",
            "--no-input",
            "--require-virtualenv",
        ]
        common = [
            "--no-deps",
            "--require-hashes",
            "--only-binary=:all:",
            "--no-cache-dir",
            "--retries",
            "0",
            "--timeout",
            "30",
            "-r",
            str(Path(args.requirements).absolute()),
        ]
        stage = "download-wheels"
        runner(
            pip
            + [
                "download",
                "--index-url",
                "https://pypi.org/simple",
                "--dest",
                str(output / "wheels"),
                *common,
            ],
            output,
            stage,
            environment,
            900,
        )
        wheels = list((output / "wheels").iterdir())
        allowed = set(
            re.findall(
                r"--hash=sha256:([0-9a-f]{64})", Path(args.requirements).read_text()
            )
        )
        require(
            len(wheels) == len(pins)
            and sum(p.stat().st_size for p in wheels) <= 256 * 1024**2
            and all(p.suffix == ".whl" and sha(p) in allowed for p in wheels),
            "Wheel set/hash/size does not match reviewed supplement",
        )
        stage = "install-supplement"
        runner(
            pip
            + [
                "install",
                "--no-index",
                "--find-links",
                str(output / "wheels"),
                "--ignore-installed",
                "--no-compile",
                "--report",
                str(output / "pip-install-report.json"),
                *common,
            ],
            output,
            stage,
            environment,
            300,
        )
        stage = "scoped-import-check"
        runner(
            [
                str(python),
                "-I",
                "-B",
                "-c",
                SMOKE,
                json.dumps(pins),
                json.dumps(before),
            ],
            output,
            stage,
            environment,
            120,
        )
        smoke = json.loads((output / f"{stage}.log").read_text())
        require(
            smoke["gurobipy_imported"] is False and smoke["native_calls"] == 0,
            "Unsafe smoke return",
        )
        stage = "fresh-discovery"
        runner(
            [
                str(python),
                "-I",
                "-B",
                str(bundle / "scripts/mvp3/qualify_production.py"),
                "--bundle",
                str(bundle),
                "--manifest-sha256",
                args.manifest_sha256,
                "--execution-root",
                str(root),
                "discover",
                "--output",
                str(output / "discovery"),
                "--license-file",
                discovery["license_file_path"],
                "--installed-repo",
                "/home/vrrcelestino/cfl-gurobi-gnn",
                "--data-root",
                discovery["storage"]["data_root"],
            ],
            output,
            stage,
            environment,
            180,
        )
        fresh = json.loads((output / "discovery/discovery.json").read_text())
        require(
            fresh["source_commit"] == manifest["source_commit"]
            and fresh["python_prefix"] == str(venv)
            and fresh["package_versions"]["gurobipy"] == "14.0.0"
            and all(
                fresh["package_versions"].get(n) == pins[n]
                for n in ("jsonschema", "gurobi-logtools")
            )
            and fresh["native_environments_started"]
            == fresh["native_optimization_calls"]
            == fresh["Slurm_jobs_submitted"]
            == 0,
            "Fresh discovery failed supplement admission",
        )
        require(reader() == before, "Original environment metadata changed")
        verifier(bundle, args.manifest_sha256)
        write_new(
            output / "environment-result.json",
            {
                **journal,
                "status": "prepared_not_native_qualified",
                "original_environment_metadata_unchanged": True,
                "scoped_import_check": smoke,
                "discovery": fresh,
            },
        )
    except Exception as error:
        write_new(
            output / "environment-failure.json",
            {
                **journal,
                "failed_stage": stage,
                "exception_type": type(error).__name__,
                "message": str(error),
            },
        )
        raise
    return output / "environment-result.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "bundle",
        "manifest-sha256",
        "discovery",
        "discovery-content-sha256",
        "requirements",
        "requirements-sha256",
        "output",
        "execution-root",
    ):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if os.name == "posix":
        os.umask(0o077)
    try:
        result = prepare(args)
        print(
            json.dumps(
                {"result": str(result), "native_calls": 0, "scientific_release": False}
            )
        )
        return 0
    except (
        ValueError,
        OSError,
        ImportError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as error:
        print(f"ENVIRONMENT_PREPARATION_FAILED:{type(error).__name__}:{error}")
        return 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
