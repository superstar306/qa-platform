"""JUnit XML reader: turns CI test reports into `CiFailure` records.

Replaces the manual "download the report zip, unpack, correlate" step.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from qa_platform.models import CiFailure


def parse_junit(path: str | Path, run_id: str, attempt: int = 1) -> list[CiFailure]:
    failures: list[CiFailure] = []
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else root.iter("testsuite")
    for suite in suites:
        job = suite.get("name", "unknown")
        for case in suite.iter("testcase"):
            problem = case.find("failure")
            if problem is None:
                problem = case.find("error")
            if problem is None:
                continue
            message = problem.get("message") or (problem.text or "").strip()
            test_id = case.get("name", "unknown")
            failures.append(CiFailure(run_id, test_id, job, message, attempt))
    return failures


def parse_junit_dir(directory: str | Path, run_id: str, attempt: int = 1) -> list[CiFailure]:
    failures: list[CiFailure] = []
    for xml in sorted(Path(directory).glob("*.xml")):
        failures.extend(parse_junit(xml, run_id, attempt))
    return failures
