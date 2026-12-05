import os
import sys
import glob
import matplotlib
matplotlib.use('Agg') # Khong can GUI desktop, luu truc tiep ra file anh
import matplotlib.pyplot as plt
import pandas as pd
from tabulate import tabulate

script_dir = os.path.dirname(os.path.abspath(__file__))
# Them thu muc goc va thu muc plots vao sys.path
sys.path.append(os.path.abspath(os.path.join(script_dir, '../../')))
sys.path.append(script_dir)

import plot_utils
from skyburst.plot import *

def main():
    sweep_logs_dir = os.path.abspath(os.path.join(script_dir, '../sweep_logs'))
    if not os.path.exists(sweep_logs_dir):
        print(f"Loi: Khong tim thay thu muc {sweep_logs_dir}")
        return

    # Tim sweep log moi nhat
    subdirs = [d for d in os.listdir(sweep_logs_dir) if os.path.isdir(os.path.join(sweep_logs_dir, d)) and d.isdigit()]
    if not subdirs:
        print(f"Loi: Chua co thu muc log nao trong {sweep_logs_dir}")
        return
    
    subdirs.sort(key=lambda x: int(x))
    latest_id = subdirs[-1]
    print(f"\n>>> Tim thay phien chay (Sweep ID) moi nhat: {latest_id}")

    # Chay process_logs de cap nhat pod nodes truoc neu can
    log_path = os.path.join(sweep_logs_dir, latest_id)
    try:
        from starburst.sweep.process_logs import update_pod_nodes
        update_pod_nodes(log_path)
    except Exception as e:
        pass

    # Parse sweep log
    try:
        jobs_df = plot_utils.parse_sweep(event_number=latest_id, log_path=sweep_logs_dir)
        jobs_df = plot_utils.index_mapping(jobs_df)
        
        print("\n================ THONG KE CAC JOBS ================")
        df_display = pd.DataFrame({
            'Job ID': jobs_df['idx'],
            'Runtime (s)': [round(r * 3600, 1) for r in jobs_df['runtime']],
            'Arrival (s)': [round(a * 3600, 1) for a in jobs_df['arrival']],
            'Start (s)': [round(s * 3600, 1) for s in jobs_df['start']],
            'Wait Time (s)': [round(w * 3600, 1) for w in jobs_df['wait_times']],
            'State': jobs_df['state']
        })
        print(tabulate(df_display, headers='keys', tablefmt='psql', showindex=False))

        stats_dict = plot_utils.compute_stats(jobs_df, warmup_jobs=0)
        print(f"\n>>> TONG CHI PHI CLOUD (TOTAL CLOUD COST): {stats_dict.get('total_cloud_cost', 0)}")
        
        # Ve bieu do va luu ra file anh PNG
        output_png = os.path.join(script_dir, f"starburst_gantt_{latest_id}.png")
        
        # Override plt.show de khong bi block ma luu ra file
        original_show = plt.show
        def save_and_close():
            plt.savefig(output_png, bbox_inches='tight', dpi=150)
            plt.close()
        plt.show = save_and_close
        
        plot_trace_spacetime_and_spillover(jobs_df, num_nodes=2)
        plt.show = original_show

        print(f"\n====================================================")
        print(f">>> BIEU DO DA DUOC XUAT THANH CONG RA FILE ANH:")
        print(f"    {output_png}")
        print(f"====================================================\n")
    except Exception as e:
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()
