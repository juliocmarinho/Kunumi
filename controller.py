import subprocess

def run_and_optimize():
    # 1) Executa a query sem otimização em processo separado
    print("Running query without optimization...")
    subprocess.run(["python3", "run_tpch.py"])

    # 2) Executa a query com otimização em processo separado
    print("\nRunning query with optimization...")
    subprocess.run(["python3", "run_tpch.py", "optimize"])

    

if __name__ == "__main__":
    run_and_optimize()
