"""Validate issue-level annotations and count agreement. No automatic semantic grading."""
import argparse
import csv
from pathlib import Path
import re
from collections import Counter, defaultdict
from review import ROOT, NOTICE, read_csv

BENCH = ROOT / "benchmark"
LABELS = ("일치", "부분", "누락", "반대")
FIELDS = ("issue", "group", "reference", "missing_context")


def index(rows):
    items = {}
    for row in rows:
        key = row["issue"]
        if not re.fullmatch(r"[\w-]+\.[1-9]\d*", key) or key in items:
            raise ValueError(f"쟁점 번호 중복 또는 형식 오류 · {key}")
        if not all(row.values()):
            raise ValueError(f"판정·사유 또는 기준 누락 · {key}")
        items[key] = row
    return items


def compare(reference, ratings, versions=("before", "after"), group=None):
    expected = index(read_csv(reference, FIELDS))
    if group:
        expected = {i: r for i, r in expected.items() if r["group"] == group}
        if not expected:
            raise ValueError("기준에 없는 그룹")
    columns = ["issue"]
    for version in versions:
        columns.extend((version, "rationale_" + version))
    actual = index(read_csv(ratings, columns))
    if actual.keys() != expected.keys():
        raise ValueError("기준과 판정 번호 불일치 · " + ", ".join(sorted(actual.keys() ^ expected.keys())))
    groups = {}
    for key, row in expected.items():
        case = key.split(".")[0]
        if groups.setdefault(case, row["group"]) != row["group"]:
            raise ValueError(f"사례 그룹 불일치 · {case}")
        for version in versions:
            if actual[key][version] not in LABELS:
                raise ValueError(f"판정 종류 확인 · {key}")
    return [dict(row, **actual[key]) for key, row in expected.items()]


def count(rows, version):
    totals = Counter(row[version] for row in rows)
    cases = defaultdict(set)
    for row in rows:
        cases[row["issue"].split(".")[0]].add(row[version])
    return (len(rows), *(totals[label] for label in LABELS),
            sum(grades == {"일치"} for grades in cases.values()), len(cases))


def summary(runs):
    lines = ["|구분|쟁점|일치|부분|누락|반대|일치율|부분 포함 포착률|전부 일치한 사례|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for title, rows, version in runs:
        n, full, part, miss, opp, all_ok, cases = count(rows, version)
        lines.append(f"|{title}|{n}|{full}|{part}|{miss}|{opp}|{full/n:.1%}|{(full+part)/n:.1%}|{all_ok}/{cases}|")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=BENCH / "reference.csv")
    parser.add_argument("--ratings", type=Path, default=BENCH / "ratings.csv")
    parser.add_argument("--group", help="선택한 그룹만 포함한 판정표 검사")
    parser.add_argument("--single", action="store_true", help="초안 한 편만 채점")
    args = parser.parse_args()
    versions = ("draft",) if args.single else ("before", "after")
    try:
        rows = compare(args.reference, args.ratings, versions, args.group)
        print("> " + NOTICE + "\n")
        runs = []
        for group in dict.fromkeys(row["group"] for row in rows):
            items = [r for r in rows if r["group"] == group]
            runs.extend((f"{group} · {v}", items, v) for v in versions)
        print(summary(runs))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
