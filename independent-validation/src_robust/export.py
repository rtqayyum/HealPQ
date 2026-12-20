import csv
from pathlib import Path
import numpy as np

def export(folder, case, policies, weights):
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    scale = 10**9
    numerators = [max(0, int(w*scale) - 1) for w in weights]
    assert sum(numerators) <= scale
    with (folder / (case + "_weights.csv")).open("w",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["table","weight"])
        for i,(p,num) in enumerate(zip(policies,numerators)):
            name = f"{case}_{i+1}.csv"
            writer.writerow([name,f"{num}/{scale}"])
            with (folder / name).open("w",newline="") as t:
                output = csv.writer(t)
                output.writerow(["credits","progress","observation","carrier","send_bits_h1_to_h32"])
                for idx in np.ndindex(p.shape[1:]):
                    output.writerow([*idx,"".join(map(str,p[(slice(1,None),)+idx]))])
        writer.writerow(["idle",f"{scale-sum(numerators)}/{scale}"])
