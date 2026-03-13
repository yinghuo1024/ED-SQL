import os
import sys
import json
import argparse
import sqlite3
import multiprocessing as mp
from func_timeout import func_timeout, FunctionTimedOut
from tqdm import tqdm
import pymysql

exec_result = []
pbar = None

DEFAULT_MYSQL_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "123456"),
    "database": os.environ.get("MYSQL_DATABASE", "data_agent"),
    "charset": "utf8mb4",
}


def load_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as j:
        return json.load(j)


def load_json_lines(file_path):
    data = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                data.append(json.loads(line))
    return data


def load_predictions_from_mysql(mysql_config: dict, db_root_path: str):
    clean_sqls = {}
    db_path_list = {}
    difficulty_dict = {}
    all_token = 0
    token_by_question_id = {}
    conn = pymysql.connect(**mysql_config)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT question_id, db_id, data FROM bird_benchmark_results_coding_plan")
            for row in cur.fetchall():
                question_id, db_id, data_raw = row
                if question_id is None or not db_id:
                    continue
                data = json.loads(data_raw) if isinstance(data_raw, str) else (data_raw or {})
                sql_raw = data.get("generated_sql")
                if isinstance(sql_raw, str):
                    sql = sql_raw
                elif isinstance(sql_raw, list) and sql_raw:
                    if len(sql_raw) > 1:
                        sql = sql_raw[1]  # 列表时取第二条
                    else:
                        sql = sql_raw[0]  # 列表时取第一条
                    # sql = sql_raw[-1]
                else:
                    sql = " "
                clean_sqls[question_id] = sql
                base = os.path.normpath(db_root_path.rstrip("/").rstrip("\\"))
                db_path_list[question_id] = os.path.join(base, db_id + ".sqlite")
                difficulty_dict[question_id] = "simple"
                t = data.get("usage", {}).get("total_tokens", 0)
                all_token += t
                token_by_question_id[question_id] = t
    finally:
        conn.close()
    return clean_sqls, db_path_list, difficulty_dict, all_token, token_by_question_id


def result_callback(result):
    global exec_result, pbar
    exec_result.append(result)
    if pbar is not None:
        pbar.update(1)


def _normalize_row_set(rows):
    if not rows:
        return frozenset()
    return frozenset(tuple(str(v).strip() if v is not None else "" for v in row) for row in rows)


def _rows_to_jsonable(rows):
    """将查询结果转为可 JSON 序列化的列表"""
    if not rows:
        return []
    return [[str(v).strip() if v is not None else "" for v in row] for row in rows]


def execute_sql(predicted_sql, ground_truth, db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(predicted_sql)
        predicted_res = cursor.fetchall()
        cursor.execute(ground_truth)
        ground_truth_res = cursor.fetchall()
    finally:
        conn.close()
    is_match = 1 if _normalize_row_set(predicted_res) == _normalize_row_set(ground_truth_res) else 0
    return is_match, _rows_to_jsonable(predicted_res), _rows_to_jsonable(ground_truth_res)


def execute_model(predicted_sql, ground_truth, db_place, idx, question_id, meta_time_out):
    try:
        res, pred_rows, gt_rows = func_timeout(
            meta_time_out, execute_sql, args=(predicted_sql, ground_truth, db_place)
        )
        return {
            'sql_idx': idx, 'res': res, 'error': None,
            'question_id': question_id,
            'predicted_sql': predicted_sql, 'ground_truth_sql': ground_truth,
            'predicted_result': pred_rows, 'ground_truth_result': gt_rows,
        }
    except KeyboardInterrupt:
        sys.exit(0)
    except FunctionTimedOut:
        return {
            'sql_idx': idx, 'res': 0, 'error': 'timeout',
            'question_id': question_id,
            'predicted_sql': predicted_sql, 'ground_truth_sql': ground_truth,
            'predicted_result': None, 'ground_truth_result': None,
        }
    except Exception as e:
        return {
            'sql_idx': idx, 'res': 0, 'error': str(e),
            'question_id': question_id,
            'predicted_sql': predicted_sql, 'ground_truth_sql': ground_truth,
            'predicted_result': None, 'ground_truth_result': None,
        }


def package_sqls(sql_path, db_root_path, mode):
    clean_sqls = {}
    db_path_list = {}
    difficulty_dict = {}
    base = os.path.normpath(db_root_path.rstrip("/").rstrip("\\"))

    if mode == 'gt':
        sql_data = load_json(sql_path)
        for item in sql_data:
            if isinstance(item['SQL'], str):
                question_id, sql = item['question_id'], item['SQL']
                db_name = item['db_id']
                difficulty = item.get('difficulty', 'simple')
            else:
                question_id, sql, db_name, difficulty = 1534, " ", "financial", "simple"
            clean_sqls[question_id] = sql
            db_path_list[question_id] = os.path.join(base, db_name + ".sqlite")
            difficulty_dict[question_id] = difficulty
    elif mode == 'bird_result':
        sql_data = load_json(sql_path)
        for item in sql_data:
            question_id = item['question_id']
            db_name = item['db_id']
            difficulty = item.get('difficulty', 'simple')
            data = item.get('data') or {}
            sql_raw = data.get('sql')
            if isinstance(sql_raw, str):
                sql = sql_raw
            elif isinstance(sql_raw, list) and sql_raw:
                sql = sql_raw[-1]  # 列表时取最后一条
            else:
                sql = " "
            clean_sqls[question_id] = sql
            db_path_list[question_id] = os.path.join(base, db_name + ".sqlite")
            difficulty_dict[question_id] = difficulty
    else:
        sql_data = load_json_lines(sql_path)
        for item in sql_data:
            if isinstance(item.get("sql_1", item.get("sql_2", "")), str):
                question_id = item['question_id']
                sql = item.get("sql_1", item.get("sql_2", ""))
                db_name = item['db']
                difficulty = item.get('difficulty', 'simple')
            else:
                question_id, sql, db_name, difficulty = 1534, " ", "financial", "simple"
            clean_sqls[question_id] = sql
            db_path_list[question_id] = os.path.join(base, db_name + ".sqlite")
            difficulty_dict[question_id] = difficulty
    return clean_sqls, db_path_list, difficulty_dict


def match_predictions_with_ground_truth(
    predicted_sqls, ground_truth_sqls, predicted_db_paths, predicted_difficulties, gt_difficulties=None
):
    matched_sqls = []
    matched_db_paths = []
    matched_difficulties = []
    matched_question_ids = []
    for question_id, predicted_sql in predicted_sqls.items():
        if question_id not in ground_truth_sqls:
            continue
        ground_truth_sql = ground_truth_sqls[question_id]
        predicted_db_path = predicted_db_paths.get(question_id, "")
        diff = gt_difficulties[question_id] if gt_difficulties and question_id in gt_difficulties else predicted_difficulties.get(question_id, "simple")
        matched_sqls.append((predicted_sql, ground_truth_sql))
        matched_db_paths.append(predicted_db_path)
        matched_difficulties.append(diff)
        matched_question_ids.append(question_id)
    return matched_sqls, matched_db_paths, matched_difficulties, matched_question_ids


def run_sqls_parallel(sqls, db_places, question_ids, num_cpus=1, meta_time_out=30.0):
    global pbar, exec_result
    exec_result = []
    pool = mp.Pool(processes=num_cpus)
    pbar = tqdm(total=len(sqls), desc="执行 SQL", ncols=80)
    for i, ((predicted_sql, ground_truth), qid) in enumerate(zip(sqls, question_ids)):
        pool.apply_async(
            execute_model,
            args=(predicted_sql, ground_truth, db_places[i], i, qid, meta_time_out),
            callback=result_callback,
        )
    pool.close()
    pool.join()
    pbar.close()


def sort_results(list_of_dicts):
    return sorted(list_of_dicts, key=lambda x: x['sql_idx'])


def compute_acc_by_diff(exec_results, difficulty_list):
    num_queries = len(exec_results)
    results = [r['res'] for r in exec_results]
    simple_results = [exec_results[i] for i, d in enumerate(difficulty_list) if d == 'simple']
    moderate_results = [exec_results[i] for i, d in enumerate(difficulty_list) if d == 'moderate']
    challenging_results = [exec_results[i] for i, d in enumerate(difficulty_list) if d == 'challenging']
    simple_acc = sum(r['res'] for r in simple_results) / len(simple_results) if simple_results else 0
    moderate_acc = sum(r['res'] for r in moderate_results) / len(moderate_results) if moderate_results else 0
    challenging_acc = sum(r['res'] for r in challenging_results) / len(challenging_results) if challenging_results else 0
    all_acc = sum(results) / num_queries if num_queries else 0
    count_lists = [len(simple_results), len(moderate_results), len(challenging_results), num_queries]
    return simple_acc * 100, moderate_acc * 100, challenging_acc * 100, all_acc * 100, count_lists


def print_data(score_lists, count_lists):
    levels = ['simple', 'moderate', 'challenging', 'total']
    print("{:12} {:>12} {:>12} {:>12} {:>12}".format("", *levels))
    print("{:12} {:>12} {:>12} {:>12} {:>12}".format('count', *count_lists))
    print("{:12} {:>11.2f}% {:>11.2f}% {:>11.2f}% {:>11.2f}%".format('accuracy', *score_lists))


if __name__ == '__main__':
    _script_dir = os.path.dirname(os.path.abspath(__file__))
    _default_gt = os.path.abspath(os.path.join(_script_dir, '..', 'data', 'bird_dev', 'dev.json'))
    _default_db_root = os.environ.get("BIRD_DB_ROOT") or os.path.abspath(os.path.join(_script_dir, '..', '..', 'sqlite', 'bird'))
    parser = argparse.ArgumentParser()
    parser.add_argument('--ground_truth_path', type=str, default=_default_gt)
    parser.add_argument('--predicted_sql_path', type=str, default=None)
    parser.add_argument('--db_root_path', type=str, default=_default_db_root)
    parser.add_argument('--meta_time_out', type=float, default=60.0)
    parser.add_argument('--mode_predict', type=str, default='db')
    parser.add_argument('--mode_gt', type=str, default='gt')
    parser.add_argument('--num_cpus', type=int, default=max(1, mp.cpu_count() - 1))
    parser.add_argument('--mysql_host', type=str, default=None)
    parser.add_argument('--mysql_port', type=int, default=None)
    parser.add_argument('--mysql_user', type=str, default=None)
    parser.add_argument('--mysql_password', type=str, default=None)
    parser.add_argument('--mysql_database', type=str, default=None)
    parser.add_argument('--output_comparison', type=str, default=None,
                        help='保存预测与标准答案 SQL 执行结果对比的 JSON 文件路径')
    parser.add_argument('--question_id_start', type=int, default=0,
                        help='仅评估 question_id >= 该值的样本（含），不传则无下限')
    parser.add_argument('--question_id_end', type=int, default=1534,
                        help='仅评估 question_id <= 该值的样本（含），不传则无上限')
    args = parser.parse_args()

    mysql_config = DEFAULT_MYSQL_CONFIG.copy()
    for key, arg_key in [("host", "mysql_host"), ("port", "mysql_port"), ("user", "mysql_user"),
                         ("password", "mysql_password"), ("database", "mysql_database")]:
        val = getattr(args, arg_key, None)
        if val is not None:
            mysql_config[key] = val

    token_by_question_id = None
    if args.mode_predict == 'db':
        pred_queries, db_paths, difficulty, _all_token, token_by_question_id = load_predictions_from_mysql(mysql_config, args.db_root_path)
        if not pred_queries:
            print("未从 bird_benchmark_results 读取到任何记录")
            sys.exit(1)
    else:
        if not args.predicted_sql_path:
            parser.error("--predicted_sql_path 必填")
        pred_queries, db_paths, difficulty = package_sqls(args.predicted_sql_path, args.db_root_path, args.mode_predict)

    gt_queries, _, difficulty_gt = package_sqls(args.ground_truth_path, args.db_root_path, args.mode_gt)
    matched_queries, matched_db_paths, difficulty_list, matched_question_ids = match_predictions_with_ground_truth(
        pred_queries, gt_queries, db_paths, difficulty,
        gt_difficulties=difficulty_gt if args.mode_predict == 'db' else None,
    )

    # 按 question_id 区间过滤
    if args.question_id_start is not None or args.question_id_end is not None:
        filtered = []
        for i, qid in enumerate(matched_question_ids):
            if args.question_id_start is not None and qid < args.question_id_start:
                continue
            if args.question_id_end is not None and qid > args.question_id_end:
                continue
            filtered.append(i)
        matched_queries = [matched_queries[i] for i in filtered]
        matched_db_paths = [matched_db_paths[i] for i in filtered]
        difficulty_list = [difficulty_list[i] for i in filtered]
        matched_question_ids = [matched_question_ids[i] for i in filtered]
        if not matched_question_ids:
            print("指定 question_id 区间内无匹配样本，退出")
            sys.exit(1)
        print(f"评估 question_id 区间: [{args.question_id_start or '无下限'}, {args.question_id_end or '无上限'}]，共 {len(matched_question_ids)} 条")

    if matched_db_paths and not os.path.isfile(matched_db_paths[0]):
        print(f"数据库文件不存在: {matched_db_paths[0]!r}")
        print("请设置 BIRD_DB_ROOT 或 --db_root_path，目录下需有 <db_id>.sqlite 文件")
        sys.exit(1)

    run_sqls_parallel(matched_queries, matched_db_paths, matched_question_ids, args.num_cpus, args.meta_time_out)
    exec_result = sort_results(exec_result)

    if args.output_comparison:
        comparison = [{
            'question_id': r['question_id'],
            'correct': r['res'] == 1,
            'error': r.get('error'),
            'predicted_sql': r.get('predicted_sql'),
            'ground_truth_sql': r.get('ground_truth_sql'),
            'predicted_result': r.get('predicted_result'),
            'ground_truth_result': r.get('ground_truth_result'),
        } for r in exec_result]
        with open(args.output_comparison, 'w', encoding='utf-8') as f:
            json.dump(comparison, f, ensure_ascii=False, indent=2)
        print(f"执行结果对比已保存至: {args.output_comparison}")

    failed = sum(1 for r in exec_result if r.get('error') is not None)
    correct = sum(1 for r in exec_result if r.get('res') == 1)
    if failed:
        print(f"执行异常: {failed} 条，正确: {correct} 条")

    simple_acc, moderate_acc, challenging_acc, acc, count_lists = compute_acc_by_diff(exec_result, difficulty_list)
    print_data([simple_acc, moderate_acc, challenging_acc, acc], count_lists)

    if token_by_question_id and matched_question_ids:
        total_matched_tokens = sum(token_by_question_id.get(q, 0) for q in matched_question_ids)
        avg_tokens = total_matched_tokens / len(matched_question_ids)
        print(f"平均 token 消耗: {avg_tokens:.1f} (评估样本数: {len(matched_question_ids)})")
