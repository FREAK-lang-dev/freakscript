"""Independent negative controls for the common-core comparison harness."""
import os
import pathlib
import shutil
import subprocess
import tempfile

HARNESS = pathlib.Path(__file__).with_name("common_check.sh")


def executable(path, stdout, stderr, status):
    path.write_text("#!/usr/bin/env python3\nimport sys\n"
                    f"sys.stdout.buffer.write({stdout!r})\n"
                    f"sys.stderr.buffer.write({stderr!r})\n"
                    f"sys.exit({status})\n")
    path.chmod(0o755)


def run_case(case, expected, *, build_status=0, native=(b"v\n", b"", 0),
             script=(b"v\n", b"", 0), fixture=True):
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        (root / "common").mkdir()
        if fixture:
            (root / "common" / "sample.fk").write_text("mock fixture\n")
        shutil.copyfile(HARNESS, root / "common_check.sh")
        executable(root / "native", *native)
        executable(root / "fks", *script)
        compiler = root / "freak"
        compiler.write_text("#!/bin/sh\n"
                            f"[ {build_status} -eq 0 ] || exit {build_status}\n"
                            f'cp "{root / "native"}" "${{2%.fk}}"\n')
        compiler.chmod(0o755)
        env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"])
        result = subprocess.run(["sh", str(root / "common_check.sh"), str(root / "fks")],
                                env=env, capture_output=True, timeout=30)
        assert result.returncode == expected, (case, result.returncode, result.stdout, result.stderr)
        print(case, "PASS")


run_case("exact bytes and zero status", 0)
run_case("build failure", 1, build_status=7)
run_case("matching runtime failures", 1, native=(b"v\n", b"", 7), script=(b"v\n", b"", 7))
run_case("one runtime failure", 1, script=(b"v\n", b"", 3))
run_case("trailing newline mismatch", 1, script=(b"v", b"", 0))
run_case("stderr differs", 1, script=(b"v\n", b"unexpected\n", 0))
run_case("matching stderr", 0, native=(b"v\n", b"warn\n", 0), script=(b"v\n", b"warn\n", 0))
run_case("missing fixtures", 1, fixture=False)
