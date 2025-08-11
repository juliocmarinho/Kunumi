# run_tpch.py
import psycopg2
import time
import os
import psutil
import sys
import csv
import re

DB_CONFIG = {
    "dbname": "tpch",
    "user": "postgres",
    "password": "postgres",
    "host": "localhost",
    "port": 5432
}
QUERIES_DIR = r"tpch-kit/dbgen/queries_resolved"
OPTIMIZER_DIR = r"tpch-kit/dbgen/plan_optimizer"
REVERT_OPTIMIZATION_DIR = r"tpch-kit/dbgen/plan_delete_optimization"
RESULTS_CSV_FILE = 'tpch_benchmark_results.csv'

def parse_execution_time(explain_output):
    if not explain_output:
        return None
    time_line = [line[0] for line in explain_output if 'Execution Time' in line[0]]
    if not time_line:
        return None
    match = re.search(r'Execution Time: ([\d\.]+)\s*ms', time_line[0])
    if match:
        return float(match.group(1))
    return None

def run_queries(optimize=False):
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    psql_proc = [p for p in psutil.process_iter(['name']) if 'postgres' in p.info['name'].lower()]

    file_exists = os.path.exists(RESULTS_CSV_FILE)

    with open(RESULTS_CSV_FILE, 'a', newline='') as csvfile:
        fieldnames = [
            'query_number', 
            'status', 
            'execution_time_ms', 
            'total_duration_s', 
            'cpu_usage_percent', 
            'ram_usage_mb'
        ]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        if not file_exists:
            writer.writeheader()

        for i in range(1, 2):
            cursor.execute('DISCARD PLANS')
            conn.commit()
            print("Planos Discartados")
            query_file = os.path.join(QUERIES_DIR, f"q{i}.sql")
            with open(query_file, 'r') as f:
                sql = f.read()

            if optimize:
                optimization_file = os.path.join(OPTIMIZER_DIR, f"po{i}.sql")
                with open(optimization_file, 'r') as f:
                    optimization = f.read()
                
                cursor.execute('SET enable_seqscan = OFF;')
                conn.commit()
                cursor.execute(optimization)
                conn.commit()

            sql = (
                sql.replace("day (3)", "day")
                   .replace("limit -1", "")
                   .replace(");\nlimit", "\nlimit")
                   .replace(";\nlimit", "\nlimit")
                   .strip()
            )

            status_str = 'With' if optimize else 'Without'
            print(f"Q{i} EXPLAIN ANALYZE {status_str} Optimization... \n", end="")
            
            start = time.perf_counter()
            cpu_before = sum(p.cpu_percent(interval=None) for p in psql_proc)
            mem_before = sum(p.memory_info().rss for p in psql_proc)

            cursor.execute("EXPLAIN ANALYZE " + sql)
            textual_plan = cursor.fetchall() if cursor.description else None
            for row in textual_plan:
                print(row[0])

            cpu_after = sum(p.cpu_percent(interval=0.1) for p in psql_proc)
            mem_after = sum(p.memory_info().rss for p in psql_proc)
            end = time.perf_counter()

            duration = end - start
            cpu = cpu_after
            ram = (mem_after - mem_before) / (1024**2)
            
            execution_time_ms = parse_execution_time(textual_plan)

            print(f"Total Duration: {duration:.2f}s | Execution Time: {execution_time_ms or 'N/A'}ms | CPU: {cpu:.1f}% | RAM: {ram:.1f}MB")

            result_data = {
                'query_number': f'Q{i}',
                'status': 'Optimized' if optimize else 'Non-Optimized',
                'execution_time_ms': execution_time_ms,
                'total_duration_s': f'{duration:.4f}',
                'cpu_usage_percent': f'{cpu:.2f}',
                'ram_usage_mb': f'{ram:.2f}'
            }
            writer.writerow(result_data)

            if optimize:
                revert_optimization_file = os.path.join(REVERT_OPTIMIZATION_DIR, f"pdo{i}.sql")
                with open(revert_optimization_file, 'r') as f:
                    revert_optimization = f.read()
                cursor.execute(revert_optimization)
                conn.commit()
                print("Optimization reverted.")
            
            print("-" * 50)

    cursor.close()
    conn.close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[0] == "run_tpch.py":
        optimize = (sys.argv[1] == "optimize")
        run_queries(optimize)
    else:
        import subprocess

        def run_and_optimize():
            ### ALTERAÇÃO PRINCIPAL ###
            # A seção que deletava o arquivo foi removida daqui.
            # Agora, o script vai sempre adicionar novas linhas ao arquivo existente.
            
            print("Verificando se o arquivo de resultados existe...")
            if not os.path.exists(RESULTS_CSV_FILE):
                print(f"Arquivo '{RESULTS_CSV_FILE}' não encontrado. Um novo será criado.")
            else:
                print(f"Arquivo '{RESULTS_CSV_FILE}' encontrado. Novos resultados serão adicionados ao final.")

            # 1) Executa a query sem otimização em processo separado
            print("\nRunning query without optimization...")
            subprocess.run(["python3", "run_tpch.py", "no-optimize"])

            # 2) Executa a query com otimização em processo separado
            print("\nRunning query with optimization...")
            subprocess.run(["python3", "run_tpch.py", "optimize"])

            print(f"\nBenchmark finished. Results appended to '{RESULTS_CSV_FILE}'")

        run_and_optimize()