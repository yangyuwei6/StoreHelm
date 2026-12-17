"""用开发库的只读 SQL 核对用例中的金额、统计量和 SKU 清单。"""

import json
import subprocess

from .runner import ROOT, load_cases


def main():
    cases = load_cases()
    expected = {}
    for key, case in cases.items():
        turn = case.turns[0]
        if turn.pairs:
            expected[key] = {str(k): v for k, v in turn.pairs.items()}
        elif turn.numbers:
            expected[key] = turn.numbers

    # 使用容器内已有的应用账号。密码不进入宿主机命令行和报告。
    output = subprocess.check_output(
        ["docker", "compose", "exec", "-T", "mysql", "sh", "-c",
         'MYSQL_PWD=$MYSQL_PASSWORD mysql --batch --raw --skip-column-names -u$MYSQL_USER $MYSQL_DATABASE'],
        cwd=ROOT.parents[1] / "commerce-go", input=(ROOT / "baseline.sql").read_bytes(),
    )
    actual = {}
    for line in output.decode().splitlines():
        key, value = line.split("\t")
        actual[key] = json.loads(value)
    mismatch = [key for key in expected if actual.get(key) != expected[key]]
    for key in mismatch:
        print(f"{key} 用例值 {expected[key]}，数据库值 {actual.get(key)}")
    print(f"数据库基准匹配 {len(expected) - len(mismatch)}/{len(expected)}")
    return int(bool(mismatch))


if __name__ == "__main__":
    raise SystemExit(main())
