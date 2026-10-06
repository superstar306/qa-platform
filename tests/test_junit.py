from qa_platform.sources.junit import parse_junit, parse_junit_dir

REPORT = """<testsuites>
  <testsuite name="api">
    <testcase name="tc_1"/>
    <testcase name="tc_2"><failure message="Timeout after 3000ms">trace</failure></testcase>
    <testcase name="tc_3"><error>boom at line 4</error></testcase>
  </testsuite>
</testsuites>"""


def test_parse_junit_collects_failures_and_errors(tmp_path):
    p = tmp_path / "r.xml"
    p.write_text(REPORT)
    failures = parse_junit(p, "run9", attempt=2)
    assert [(f.test_id, f.job, f.attempt) for f in failures] == [
        ("tc_2", "api", 2),
        ("tc_3", "api", 2),
    ]
    assert failures[0].message == "Timeout after 3000ms" and failures[1].message == "boom at line 4"


def test_single_testsuite_root_and_directory(tmp_path):
    (tmp_path / "a.xml").write_text(
        '<testsuite name="s"><testcase name="x"><failure message="m"/></testcase></testsuite>'
    )
    (tmp_path / "b.xml").write_text(REPORT)
    (tmp_path / "ignore.txt").write_text("nope")
    assert len(parse_junit_dir(tmp_path, "r")) == 3
