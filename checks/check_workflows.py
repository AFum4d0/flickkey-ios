"""ワークフローとプロジェクト設定の検査:  python checks/check_workflows.py [調べるリポジトリの場所]

どれも過去に CI やビルドが壊れた原因で、括弧内は直したコミット。PyYAML が要る。
"""
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent)
problems = []


def step_problems(step):
    uses, run = step.get("uses", ""), step.get("run", "").replace("\\\n", " ")
    code = [line for line in run.splitlines() if not line.lstrip().startswith("#")]
    if uses and not uses.startswith(("actions/", "./")) and not re.search(r"@[0-9a-f]{40}$", uses):
        yield f"{uses} をコミットの番号で固定する（a23a492）"
    for url in re.findall(r"https://[^\s\"']+", "\n".join(code)):
        if re.search(r"/(main|master|HEAD)/", url):
            yield f"{url} は中身が変わる。コミットの番号で固定する（823bb36）"
    if "pipefail" not in run and any(re.search(r"\b(swift build|xcodebuild|dict build|git clone|curl)\b", x) and re.search(r"[^|]\|[^|]", x) for x in code):
        yield "ビルドや取得の失敗がパイプの後ろに隠れる。set -o pipefail を入れる（a23a492, ef64d3d）"
    patches = sum(len(re.findall(r"\b(?:sed -i|perl -\w*i)", x)) for x in code)
    if patches > sum(len(re.findall(r"\bgrep -\w*[qc]", x)) for x in code):
        yield "取ってきたコードの書き換えが空振りしても気づけない。書き換え 1 つごとに、結果を grep -q か -c で確かめる（予防。08032dd と ff5c842 で足した書き換えが対象）"


for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
    for job in yaml.safe_load(path.read_text(encoding="utf-8")).get("jobs", {}).values():
        for step in job.get("steps", []):
            problems += [f"{path.name}「{step.get('name', step.get('uses', '名前なし'))}」: {p}" for p in step_problems(step)]

# Engine はアプリとキーボード拡張の両方が使う。動的フレームワークにして、埋め込むのはアプリだけにする（a23a492: 拡張のリンクに失敗）
if ".dynamic" not in (ROOT / "Packages/Engine/Package.swift").read_text(encoding="utf-8"):
    problems.append("Packages/Engine/Package.swift: Engine は type: .dynamic にする（a23a492）")
for name, target in yaml.safe_load((ROOT / "project.yml").read_text(encoding="utf-8"))["targets"].items():
    app = target["type"] == "application"
    for dep in target.get("dependencies", []):
        if dep.get("package") == "Engine" and (app or target["type"] == "app-extension") and dep.get("embed") is not app:
            problems.append(f"project.yml: {name} の Engine は embed: {str(app).lower()} にする（a23a492）")

sys.stdout.reconfigure(encoding="utf-8")
for p in problems:
    print("FAIL:", p)
print(f"{'NG' if problems else 'OK'} workflows: 違反 {len(problems)} 件")
sys.exit(1 if problems else 0)
