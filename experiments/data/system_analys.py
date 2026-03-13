"""
系统分析代码，绘制 5.5 节系统性能测试与分析的图：

5.5.2 推理收敛行为分析：
  - 主图：收敛轮次分布直方图 (x=1..10, y=查询数量, 轮次10标注「触顶」)
  - 补充：累计执行成功率随推理轮次变化曲线

5.5.3 工具调用特征分析：
  - 主图：工具调用分布统计（水平条形图）

5.5.4 系统稳定性与安全性分析：
  - 终止原因分布条形图 (PlannerStop / MaxTurns / Blocked / DBError / Manual)
"""

import json
import os
import sys
from collections import Counter
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pymysql

# 项目根目录
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# 与 import_result_to_mysql 相同的 MySQL 配置
DEFAULT_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "123456"),
    "database": os.environ.get("MYSQL_DATABASE", "data_agent"),
    "charset": "utf8mb4",
}


def get_config() -> dict:
    """返回 MySQL 连接配置。"""
    return DEFAULT_CONFIG.copy()

# 使用支持中文的字体
matplotlib.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False


def load_data_from_mysql(config: dict | None = None, table: str = "bird_benchmark_result_30") -> list[dict]:
    """从指定表加载 data 列。"""
    cfg = config or get_config()
    conn = pymysql.connect(**cfg)
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT question_id, db_id, success, data FROM {table}")
            rows = cur.fetchall()
        return [
            {"question_id": r[0], "db_id": r[1], "success": r[2], "data": r[3]}
            for r in rows
        ]
    finally:
        conn.close()


def load_data_from_json(json_path: Path) -> list[dict]:
    """从 benchmark 结果 JSON 文件加载（与 import_result_to_mysql 格式一致）。"""
    if not json_path.exists():
        raise FileNotFoundError(f"文件不存在: {json_path}")
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = data.get("data", data.get("results", []))
    return [
        {"question_id": i.get("question_id"), "db_id": i.get("db_id"), "success": i.get("success"), "data": i.get("data")}
        for i in (data or []) if i and isinstance(i, dict)
    ]


def _parse_data(rec: dict) -> dict | None:
    """解析单条记录的 data 列为 dict。"""
    data_raw = rec.get("data")
    if data_raw is None:
        return None
    if isinstance(data_raw, str):
        try:
            return json.loads(data_raw)
        except (json.JSONDecodeError, TypeError):
            return None
    return data_raw if isinstance(data_raw, dict) else None


def extract_rounds_and_success(records: list[dict]) -> list[tuple[int, bool]]:
    """
    从 records 的 data 列提取 (轮次, 是否成功)。
    轮次 = 工具调用次数（tool_call_count 各值之和），若无则从 tool_call_history 长度推断。
    """
    result = []
    for rec in records:
        data = _parse_data(rec)
        if not data:
            continue
        tool_count = data.get("tool_call_count")
        if isinstance(tool_count, dict):
            rounds = sum(v for v in tool_count.values() if isinstance(v, (int, float)))
        else:
            history = data.get("tool_call_history") or []
            rounds = len(history)
        if rounds <= 0:
            continue
        success = bool(rec.get("success", data.get("success", False)))
        result.append((rounds, success))
    return result


def extract_stop_reasons(records: list[dict]) -> list[str]:
    """
    从 records 的 data 列提取终止原因。
    支持: data.stop_reason、reasoning_steps 中 final_status 的 stop_reason、
    或根据 tool_call_count 推断（sum>=10 → max_turns，否则 → planner_stop）。
    归一化为: PlannerStop / MaxTurns / Blocked / DBError / Manual。
    """
    STOP_REASON_MAP = {
        "planner_stop": "PlannerStop",
        "max_turns": "MaxTurns",
        "blocked": "Blocked",
        "db_error": "DBError",
        "manual": "Manual",
    }
    result = []
    for rec in records:
        data = _parse_data(rec)
        if not data:
            continue
        reason = data.get("stop_reason")
        if reason and isinstance(reason, str):
            reason = reason.strip().lower().replace("-", "_")
            result.append(STOP_REASON_MAP.get(reason, reason.capitalize()))
            continue
        # 从 reasoning_steps 中找 final_status
        steps = data.get("reasoning_steps") or []
        found = False
        for s in steps:
            if isinstance(s, dict) and s.get("step_type") == "final_status":
                r = s.get("stop_reason")
                if r and isinstance(r, str):
                    r = r.strip().lower().replace("-", "_")
                    result.append(STOP_REASON_MAP.get(r, r.capitalize()))
                    found = True
                    break
        if not found:
            # 根据 tool_call_count 推断（仅在有工具调用数据时）
            tc = data.get("tool_call_count") or {}
            total = sum(v for v in tc.values() if isinstance(v, (int, float)))
            if total > 0:
                result.append("MaxTurns" if total >= 10 else "PlannerStop")
            # 无 tool_call_count 时不推断，跳过该记录
    return result


def aggregate_tool_calls(records: list[dict]) -> Counter:
    """从 records 的 data 列聚合工具调用次数，优先使用 tool_call_count。"""
    total = Counter()
    for rec in records:
        data = _parse_data(rec)
        if not data:
            continue
        # 使用 tool_call_count
        tool_count = data.get("tool_call_count")
        if isinstance(tool_count, dict):
            for tool_name, count in tool_count.items():
                if isinstance(count, (int, float)) and count > 0:
                    total[tool_name] += int(count)
            continue
        # 否则从 tool_call_history 统计
        history = data.get("tool_call_history") or []
        for item in history:
            if isinstance(item, dict):
                name = item.get("tool_name")
            elif isinstance(item, str):
                try:
                    item = json.loads(item) if isinstance(item, str) else item
                    name = item.get("tool_name") if isinstance(item, dict) else None
                except (json.JSONDecodeError, TypeError):
                    name = None
            else:
                name = None
            if name:
                total[name] += 1
    return total


T_MAX = 10  # 推理轮次上界


def plot_rounds_distribution(
    rounds_success_pairs: list[tuple[int, bool]],
    output_path: Path | None = None,
    show: bool = True,
) -> None:
    """
    5.5.2 主图：推理收敛轮次分布。
    x=轮次(1..10), y=查询数量。证明多数查询在少数轮次内收敛，体现 T_max=10 的有界性。
    """
    if not rounds_success_pairs:
        print("无轮次数据，跳过绘图")
        return
    rounds = [min(r, T_MAX) for r, _ in rounds_success_pairs]  # 超出 T_MAX 的归入触顶
    fig, ax = plt.subplots(figsize=(8, 5))
    bins = list(range(1, T_MAX + 2))  # 1..11 使柱为 1..10
    counts, _, bars = ax.hist(rounds, bins=bins, edgecolor="black", alpha=0.7)
    ax.set_xlabel("收敛轮次")
    ax.set_ylabel("查询数量")
    ax.set_title("推理收敛轮次分布 / Convergence Rounds Distribution")
    ax.set_xticks(range(1, T_MAX + 1))
    ax.set_xlim(0.5, T_MAX + 0.5)
    # 轮次 10 单独标注为「触顶」
    if len(bars) >= T_MAX:
        bars[T_MAX - 1].set_facecolor("lightcoral")
        bars[T_MAX - 1].set_alpha(0.8)
        top_cnt = float(counts[T_MAX - 1]) if T_MAX - 1 < len(counts) else 0
        y_offset = (max(counts) * 0.02) if len(counts) and max(counts) > 0 else 1
        ax.text(T_MAX, top_cnt + y_offset, "触顶", ha="center", va="bottom", fontsize=9, color="darkred")
    plt.tight_layout()
    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        print(f"已保存: {output_path}")
    if show:
        plt.show()


def plot_cumulative_success_by_round(
    rounds_success_pairs: list[tuple[int, bool]],
    output_path: Path | None = None,
    show: bool = True,
) -> None:
    """绘制累计成功率随轮次曲线。"""
    if not rounds_success_pairs:
        print("无轮次数据，跳过绘图")
        return
    max_rounds = max(r for r, _ in rounds_success_pairs)
    # 对每个轮次 k，计算「轮次<=k 的样本中成功数/总数」
    cumulative_success = []
    cumulative_total = []
    for k in range(1, max_rounds + 1):
        subset = [(r, s) for r, s in rounds_success_pairs if r <= k]
        if subset:
            cumulative_success.append(sum(1 for _, s in subset if s))
            cumulative_total.append(len(subset))
        else:
            cumulative_success.append(0)
            cumulative_total.append(0)
    rates = [
        cumulative_success[i] / cumulative_total[i] if cumulative_total[i] > 0 else 0
        for i in range(len(cumulative_total))
    ]
    x = list(range(1, max_rounds + 1))
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(x, rates, "o-", markersize=6)
    ax.set_xlabel("推理轮次 k")
    ax.set_ylabel("累计执行成功率")
    ax.set_title("累计执行成功率随推理轮次变化")
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        print(f"已保存: {output_path}")
    if show:
        plt.show()


# 工具名 → 论文/展示用标签（5.5.3）
TOOL_DISPLAY_NAMES = {
    "schema_linker_tool": "schema_linking",
    "sql_generator_tool": "sql_generation",
    "explore_column_values": "explore_values",
    "sql_validation": "sql_validation",
    "sql_execution": "sql_execution",
    "sql_rewrite": "sql_rewrite",
}


def plot_tool_call_composition(
    tool_counts: Counter,
    output_path: Path | None = None,
    show: bool = True,
) -> None:
    """
    5.5.3 主图：工具调用分布统计（水平条形图）。
    证明 planner 调度合理、调用分布符合「执行优先」设计思想。
    """
    if not tool_counts:
        print("无工具调用数据，跳过绘图")
        return
    tools = list(tool_counts.keys())
    counts = [tool_counts[t] for t in tools]
    total = sum(counts)
    # 按调用次数降序
    pairs = sorted(zip(tools, counts), key=lambda x: -x[1])
    tools = [p[0] for p in pairs]
    counts = [p[1] for p in pairs]
    display_names = [TOOL_DISPLAY_NAMES.get(t, t) for t in tools]
    labels = [f"{d}\n({c} 次, {100*c/total:.1f}%)" for d, c in zip(display_names, counts)]

    fig, ax = plt.subplots(figsize=(8, max(4, len(tools) * 0.5)))
    y_pos = range(len(tools))
    ax.barh(y_pos, counts, color=plt.cm.Set3(range(len(tools))))
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=10)
    ax.set_xlabel("调用次数")
    ax.set_title("工具调用分布统计 / Tool Call Composition")
    ax.invert_yaxis()  # 最多调用的工具在顶部
    plt.tight_layout()
    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        print(f"已保存: {output_path}")
    if show:
        plt.show()


def plot_stop_reason_distribution(
    stop_reasons: list[str],
    output_path: Path | None = None,
    show: bool = True,
) -> None:
    """
    5.5.4 终止原因分布条形图。
    表达稳定性与安全性：PlannerStop 高→自主判定收敛；MaxTurns 低→死循环风险小；Blocked 有但低→安全门控有效。
    """
    if not stop_reasons:
        print("无终止原因数据，跳过绘图")
        return
    cnt = Counter(stop_reasons)
    total = len(stop_reasons)
    order = ["PlannerStop", "MaxTurns", "Blocked", "DBError", "Manual"]
    labels = [x for x in order if x in cnt]
    labels += [x for x in cnt if x not in order]
    counts = [cnt[l] for l in labels]
    pcts = [100 * c / total for c in counts]

    fig, ax = plt.subplots(figsize=(8, 5))
    x_pos = range(len(labels))
    bars = ax.bar(x_pos, pcts, color=plt.cm.Pastel1(range(len(labels))), edgecolor="black")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels)
    ax.set_ylabel("占比 (%)")
    ax.set_xlabel("终止原因")
    ax.set_title("推理终止原因统计 / Stop Reason Breakdown")
    for i, (c, p) in enumerate(zip(counts, pcts)):
        ax.text(i, p + 1, f"{c}\n({p:.1f}%)", ha="center", fontsize=9)
    plt.tight_layout()
    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        print(f"已保存: {output_path}")
    if show:
        plt.show()


def _debug_data_structure(records: list[dict], limit: int = 3) -> None:
    """打印前几条记录的 data 结构，便于排查无工具数据时的情况。"""
    for i, rec in enumerate(records[:limit]):
        data_raw = rec.get("data")
        if data_raw is None:
            print(f"  记录 {i+1}: data 为 None")
            continue
        data = json.loads(data_raw) if isinstance(data_raw, str) else data_raw
        if isinstance(data, dict):
            keys = list(data.keys())
            print(f"  记录 {i+1} data 的键: {keys}")
        else:
            print(f"  记录 {i+1}: data 类型为 {type(data).__name__}")


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="统计 data 列中工具调用情况并绘图")
    parser.add_argument(
        "--json",
        type=Path,
        help="从 JSON 文件加载（替代 MySQL），格式与 import_result_to_mysql 一致",
    )
    parser.add_argument("--table", default="bird_benchmark_results_50", help="MySQL 表名")
    parser.add_argument("--no-show", action="store_true", help="不弹出图形窗口（仅保存文件）")
    parser.add_argument("--stats-out", type=Path, help="将统计数据输出到 JSON 文件")
    args = parser.parse_args()
    if args.no_show:
        matplotlib.use("Agg")

    if args.json:
        records = load_data_from_json(args.json)
        print(f"从 JSON 加载 {len(records)} 条记录")
    else:
        config = get_config()
        records = load_data_from_mysql(config, table=args.table)
        print(f"从 MySQL 加载 {len(records)} 条记录")

    # ========== 第一阶段：统计计数 ==========
    rounds_success = extract_rounds_and_success(records)
    tool_counts = aggregate_tool_calls(records)
    stop_reasons = extract_stop_reasons(records)

    print("\n--- 统计结果 ---")
    if rounds_success:
        rounds_list = [r for r, _ in rounds_success]
        print(f"轮次: 有效样本 {len(rounds_success)} 条, 范围 1~{max(rounds_list)}")
        rounds_dist = Counter(rounds_list)
        for r in sorted(rounds_dist.keys()):
            print(f"  轮次 {r}: {rounds_dist[r]} 条")
        success_cnt = sum(1 for _, s in rounds_success if s)
        print(f"总成功率: {success_cnt}/{len(rounds_success)} = {100*success_cnt/len(rounds_success):.1f}%")
    if tool_counts:
        print("工具调用 (tool_call_count):")
        for name, count in tool_counts.most_common():
            print(f"  {name}: {count} 次")
        print(f"  合计: {sum(tool_counts.values())} 次")
    else:
        print("工具调用: 未找到 tool_call_count")
        _debug_data_structure(records)
    if stop_reasons:
        sr_cnt = Counter(stop_reasons)
        print("终止原因 (stop_reason):")
        for r in ["PlannerStop", "MaxTurns", "Blocked", "DBError", "Manual"]:
            if r in sr_cnt:
                print(f"  {r}: {sr_cnt[r]} ({100*sr_cnt[r]/len(stop_reasons):.1f}%)")
        for r in sr_cnt:
            if r not in ["PlannerStop", "MaxTurns", "Blocked", "DBError", "Manual"]:
                print(f"  {r}: {sr_cnt[r]}")
    else:
        print("终止原因: 未找到 stop_reason / reasoning_steps / tool_call_count")
    print("--- 统计结束 ---\n")

    # 可选：输出统计数据到文件
    if args.stats_out:
        stats = {
            "total_records": len(records),
            "rounds": {"valid": len(rounds_success), "distribution": dict(Counter(r for r, _ in rounds_success))}
            if rounds_success else None,
            "success_count": sum(1 for _, s in rounds_success if s) if rounds_success else 0,
            "success_rate": f"{100 * sum(1 for _, s in rounds_success if s) / len(rounds_success):.1f}%" if rounds_success else None,
            "tool_call_count": dict(tool_counts) if tool_counts else None,
            "tool_call_total": sum(tool_counts.values()) if tool_counts else 0,
            "stop_reasons": dict(Counter(stop_reasons)) if stop_reasons else None,
        }
        args.stats_out.parent.mkdir(parents=True, exist_ok=True)
        with open(args.stats_out, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        print(f"统计数据已输出: {args.stats_out}\n")

    # ========== 第二阶段：绘图 ==========
    print("开始绘制图表...")
    out_dir = REPO_ROOT / "experiments" / "data" / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    show = not args.no_show

    if rounds_success:
        plot_rounds_distribution(
            rounds_success,
            output_path=out_dir / "rounds_distribution.png",
            show=show,
        )
        plot_cumulative_success_by_round(
            rounds_success,
            output_path=out_dir / "cumulative_success_by_round.png",
            show=show,
        )
    plot_tool_call_composition(
        tool_counts,
        output_path=out_dir / "tool_call_composition.png",
        show=show,
    )
    if stop_reasons:
        plot_stop_reason_distribution(
            stop_reasons,
            output_path=out_dir / "stop_reason_distribution.png",
            show=show,
        )


if __name__ == "__main__":
    main()
