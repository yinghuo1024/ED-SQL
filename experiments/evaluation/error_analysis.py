"""
基于 sql_comparison.json 的错误分析脚本。
统计错误类型、结果对比模式，并输出错误样本便于人工分析。
"""
import json
import re
import argparse
from pathlib import Path
from collections import defaultdict


def load_comparison(path: str) -> list:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _tag_sql_patterns(sql: str) -> set:
    """对 SQL 做简单模式打标（不解析 AST，仅关键词）。"""
    if not sql:
        return set()
    u = sql.upper()
    tags = set()
    if "JOIN" in u or "INNER JOIN" in u:
        tags.add("JOIN")
    if "WHERE" in u:
        tags.add("WHERE")
    if "GROUP BY" in u:
        tags.add("GROUP_BY")
    if "ORDER BY" in u:
        tags.add("ORDER_BY")
    if "LIMIT" in u:
        tags.add("LIMIT")
    if "SELECT" in u and "SELECT" in u[u.index("SELECT") + 1 :]:
        tags.add("SUBQUERY")
    if "WITH " in u:
        tags.add("CTE")
    if "COUNT(" in u or "SUM(" in u or "AVG(" in u or "MAX(" in u or "MIN(" in u:
        tags.add("AGG")
    if "DISTINCT" in u:
        tags.add("DISTINCT")
    return tags


def _result_shape(pred, gt) -> str:
    """结果形态：都空、预测空、标准空、都有结果。"""
    pred_empty = not pred or (len(pred) == 1 and len(pred[0]) == 1 and pred[0][0] == "")
    gt_empty = not gt or (len(gt) == 1 and len(gt[0]) == 1 and gt[0][0] == "")
    if pred_empty and gt_empty:
        return "both_empty"
    if pred_empty and not gt_empty:
        return "pred_empty_gt_nonempty"
    if not pred_empty and gt_empty:
        return "pred_nonempty_gt_empty"
    return "both_nonempty"


def run_analysis(comparison_path: str, output_dir: str | None = None):
    data = load_comparison(comparison_path)
    total = len(data)
    correct = [r for r in data if r.get("correct") is True]
    wrong = [r for r in data if r.get("correct") is False]
    n_correct = len(correct)
    n_wrong = len(wrong)
    acc = 100.0 * n_correct / total if total else 0

    # 按执行错误类型分
    by_error = defaultdict(list)
    for r in data:
        e = r.get("error")
        if e is None:
            key = "no_error"
        elif e == "timeout":
            key = "timeout"
        else:
            key = "exception"
        by_error[key].append(r)

    # 错误样本中：执行异常 vs 结果不匹配
    wrong_with_error = [r for r in wrong if r.get("error") is not None]
    wrong_result_mismatch = [r for r in wrong if r.get("error") is None]

    # 结果不匹配的子类
    mismatch_shape = defaultdict(list)
    for r in wrong_result_mismatch:
        pred_res = r.get("predicted_result")
        gt_res = r.get("ground_truth_result")
        shape = _result_shape(pred_res or [], gt_res or [])
        mismatch_shape[shape].append(r)

    # 对错误样本的 SQL 做简单模式统计（预测 vs 标准）
    pred_tags = defaultdict(int)
    gt_tags = defaultdict(int)
    for r in wrong_result_mismatch:
        for t in _tag_sql_patterns(r.get("predicted_sql") or ""):
            pred_tags[t] += 1
        for t in _tag_sql_patterns(r.get("ground_truth_sql") or ""):
            gt_tags[t] += 1

    # 汇总报告
    lines = [
        "=" * 60,
        "SQL 对比结果 — 错误分析报告",
        "=" * 60,
        f"对比文件: {comparison_path}",
        f"总样本数: {total}",
        f"正确: {n_correct}  错误: {n_wrong}  准确率: {acc:.2f}%",
        "",
        "--- 按执行错误类型 ---",
        f"  无执行错误 (结果对比): {len(by_error['no_error'])}",
        f"  超时 (timeout):         {len(by_error['timeout'])}",
        f"  执行异常 (exception):   {len(by_error['exception'])}",
        "",
        "--- 错误样本分类 ---",
        f"  执行异常导致错误:       {len(wrong_with_error)}",
        f"  结果不匹配导致错误:     {len(wrong_result_mismatch)}",
        "",
        "--- 结果不匹配子类 ---",
    ]
    for shape, label in [
        ("both_empty", "预测与标准都为空"),
        ("pred_empty_gt_nonempty", "预测为空、标准有结果"),
        ("pred_nonempty_gt_empty", "预测有结果、标准为空"),
        ("both_nonempty", "都有结果但不一致"),
    ]:
        cnt = len(mismatch_shape.get(shape, []))
        if cnt > 0:
            lines.append(f"  {label}: {cnt}")

    lines.extend([
        "",
        "--- 错误样本中 SQL 模式 (预测 vs 标准) ---",
    ])
    all_tags = sorted(set(pred_tags) | set(gt_tags))
    for t in all_tags:
        lines.append(f"  {t}: 预测 {pred_tags[t]}  标准 {gt_tags[t]}")

    # 执行异常详情（前几条）
    if wrong_with_error:
        lines.extend([
            "",
            "--- 执行异常样本 (question_id, error) ---",
        ])
        for r in wrong_with_error[:20]:
            lines.append(f"  qid={r.get('question_id')}  error={r.get('error')!r}")
        if len(wrong_with_error) > 20:
            lines.append(f"  ... 共 {len(wrong_with_error)} 条")

    # 结果不匹配样本 ID 列表
    lines.extend([
        "",
        "--- 结果不匹配的 question_id 列表 ---",
    ])
    qids_mismatch = sorted(r["question_id"] for r in wrong_result_mismatch)
    lines.append("  " + ", ".join(map(str, qids_mismatch)))

    report_text = "\n".join(lines)
    print(report_text)

    # 写出错误样本（精简版，便于人工看）
    wrong_export = []
    for r in wrong:
        pred_res = r.get("predicted_result")
        gt_res = r.get("ground_truth_result")
        wrong_export.append({
            "question_id": r.get("question_id"),
            "error_type": r.get("error") or "result_mismatch",
            "result_shape": _result_shape(pred_res or [], gt_res or []) if r.get("error") is None else None,
            "predicted_sql": r.get("predicted_sql"),
            "ground_truth_sql": r.get("ground_truth_sql"),
            "predicted_result": pred_res if pred_res and len(str(pred_res)) < 500 else (f"<{len(pred_res or [])} rows>" if pred_res else []),
            "ground_truth_result": gt_res if gt_res and len(str(gt_res)) < 500 else (f"<{len(gt_res or [])} rows>" if gt_res else []),
        })

    if output_dir:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        report_path = out / "error_analysis_report.txt"
        report_path.write_text(report_text, encoding="utf-8")
        print(f"\n报告已保存: {report_path}")

        samples_path = out / "error_samples.json"
        with open(samples_path, "w", encoding="utf-8") as f:
            json.dump(wrong_export, f, ensure_ascii=False, indent=2)
        print(f"错误样本已保存: {samples_path}")

    return {
        "total": total,
        "correct": n_correct,
        "wrong": n_wrong,
        "accuracy": acc,
        "by_error": dict(by_error),
        "wrong_result_mismatch": wrong_result_mismatch,
        "mismatch_shape": dict(mismatch_shape),
    }


def main():
    parser = argparse.ArgumentParser(description="基于 sql_comparison.json 做错误分析")
    parser.add_argument(
        "--comparison",
        type=str,
        default=str(Path(__file__).parent / "sql_comparison.json"),
        help="对比结果 JSON 路径",
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default=None,
        help="报告与 error_samples.json 输出目录，不指定则只打印",
    )
    args = parser.parse_args()
    run_analysis(args.comparison, args.output_dir)


if __name__ == "__main__":
    main()
