"""Command-line entry point: ``python -m phybora``."""
import argparse
import json
import sys
import numpy as np
from . import FAMILIES, PROJECT_NAME, PROJECT_SUITE, make_placed_instance

def _legacy_main(argv):
    parser = argparse.ArgumentParser(description="Generate a reproducible PHYBORA instance")
    parser.add_argument("--family", choices=FAMILIES, default="disordered_field")
    parser.add_argument("--dimension", type=int, default=2)
    parser.add_argument("--instance-seed", type=int, default=1001)
    parser.add_argument("--placement-seed", type=int, default=1409)
    parser.add_argument("--geometry-seed", type=int, default=0)
    parser.add_argument("--pattern", choices=("identity", "local", "disjoint", "overlap"), default="local")
    parser.add_argument("--strength", type=float, default=1.4)
    parser.add_argument("--regime", choices=("single", "mixed", "split"), default="mixed")
    parser.add_argument("--mode", choices=("free", "anchored"), default="free")
    parser.add_argument("--controls", default="{}", help="JSON object of physical controls")
    parser.add_argument("--source-mode", choices=("spread", "legacy"), default="spread")
    args=parser.parse_args(argv)
    controls=json.loads(args.controls)
    if not isinstance(controls,dict):parser.error("--controls must be a JSON object")
    obj=make_placed_instance(args.family,args.dimension,args.instance_seed,
        args.placement_seed,args.geometry_seed,args.pattern,args.strength,
        mode=args.mode,regime=args.regime,controls=controls,source_mode=args.source_mode)
    m=obj.manifest()
    output={"generator":PROJECT_NAME,"suite":PROJECT_SUITE,
            "family":args.family,"dimension":args.dimension,"minimizer":obj.minimizer.tolist(),
            "minimum_value":float(obj(obj.minimizer)),"manifest_sha256":m["instance_sha256"],
            "archived_instance_sha256":m["archived_instance_sha256"]}
    print(json.dumps(output,indent=2,sort_keys=True))

def _campaign_main(argv):
    from . import __version__, list_versions, describe, list_algorithms, run_experiment
    from .optimizers import resolve_optimizer
    parser = argparse.ArgumentParser(description="PHYBORA scientific benchmark platform")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="List available benchmark editions and variants")
    listing.add_argument("--kind", choices=["edition", "variant"], default=None)
    desc = sub.add_parser("describe", help="Describe one registered edition")
    desc.add_argument("edition")
    sub.add_parser("algorithms", help="List local optimizer adapters")
    run = sub.add_parser("run", help="Run an objective-only serial benchmark campaign")
    run.add_argument("edition", help="Example: PHYBORA-v1.0")
    run.add_argument("--algorithm", nargs="+", default=["de"])
    run.add_argument("--families", "--family", nargs="+", required=True)
    run.add_argument("--dimensions", "--dimension", nargs="+", type=int, required=True)
    run.add_argument("--instance-seeds", "--instance-seed", nargs="+", type=int, default=[0])
    run.add_argument("--runs", type=int, default=1)
    run.add_argument("--budget", type=int, required=True, help="Researcher-selected number of FEs; no upper limit")
    run.add_argument("--algorithm-seed", type=int, default=0)
    run.add_argument("--instance-config", default="{}", help="Additional version-specific generation settings (JSON)")
    run.add_argument("--algorithm-settings", default="{}", help="JSON mapping canonical algorithm IDs to keyword options")
    run.add_argument("--algorithm-path", help="Reviewed local directory containing the explicit optimizer module")
    run.add_argument("--algorithm-source", help="Declared upstream repository or package for a single explicit adapter")
    run.add_argument("--algorithm-revision", help="Declared upstream commit or release for a single explicit adapter")
    run.add_argument("--target-error", type=float, default=1e-8)
    run.add_argument("--trace-every", type=int, default=100)
    run.add_argument("--out", required=True, help="New output directory (never overwrites)")
    args = parser.parse_args(argv)
    added_path = None
    try:
        if args.command == "run" and args.algorithm_path:
            from pathlib import Path
            local = Path(args.algorithm_path).expanduser().resolve()
            if not local.is_dir() or not any(":" in a and not a.startswith("plugin:") for a in args.algorithm):
                parser.error("--algorithm-path requires a local directory and an explicit module:callable")
            added_path = str(local)
            sys.path.insert(0, added_path)
        if args.command == "list":
            value = [describe(v) for v in list_versions(kind=args.kind)]
        elif args.command == "describe":
            value = describe(args.edition)
        elif args.command == "algorithms":
            value = list_algorithms()
        else:
            if (args.algorithm_source or args.algorithm_revision) and (
                    len(args.algorithm) != 1 or ":" not in args.algorithm[0] or args.algorithm[0].startswith("plugin:")):
                parser.error("source/revision applies only to a single explicit module:callable")
            algorithms = [resolve_optimizer(a, source=args.algorithm_source, revision=args.algorithm_revision)
                          for a in args.algorithm]
            value = run_experiment(version=args.edition, families=args.families, dimensions=args.dimensions,
                                   instance_seeds=args.instance_seeds, algorithms=algorithms, runs=args.runs,
                                   budget=args.budget, out=args.out, algorithm_seed=args.algorithm_seed,
                                   instance_config=json.loads(args.instance_config),
                                   algorithm_settings=json.loads(args.algorithm_settings),
                                   target_error=args.target_error, trace_every=args.trace_every)
    except (TypeError, ValueError, ImportError, OSError, AttributeError) as exc:
        parser.error(str(exc))
    finally:
        if added_path is not None:
            sys.path.remove(added_path)
    print(json.dumps(value, indent=2, allow_nan=False))
    return 1 if args.command == "run" and value["failed"] else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("list", "describe", "algorithms", "run", "--version"):
        return _campaign_main(argv)
    if argv and argv[0] == "generate":
        argv = argv[1:]
    if argv in (["--help"], ["-h"]):
        print("Commands: list, describe, algorithms, run, generate. Use 'phybora run --help' for campaigns.\n")
    return _legacy_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
