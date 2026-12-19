"""Insert a managed-ML summary into the existing repository README."""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
p = root / "README.md"
marker = "<!-- datasphere-managed-ml-extension -->"
section = """<!-- datasphere-managed-ml-extension -->
## Managed Machine Learning with Yandex DataSphere

The original OpenStack and Yandex Compute Cloud VM experiments are complemented by managed JupyterLab training, evaluation and notebook inference on DataSphere c1.4 (4 vCPU, 32 GB RAM). Identical benchmark code was executed for 30 measured repetitions on the local laptop and 30 in DataSphere. Mean LOOCV time was 752.53 ms locally and 741.68 ms in DataSphere; standard deviations were 384.66 ms and 5.85 ms, respectively. Local median time was lower (537.89 vs 742.06 ms). Results are descriptive and hardware/software environments differ.

The ONNX conversion and numerical check were reported successful, but managed model registration encountered a kernel-discovery error. No managed inference endpoint or autoscaling result is claimed.

[DataSphere methodology, measurements, charts and reproduction instructions](results/datasphere/README.md)

---

"""
raw = p.read_bytes()
text = raw.decode("utf-8")
if marker in text:
    print("DataSphere section already exists; README unchanged.")
else:
    newline = "\r\n" if b"\r\n" in raw else "\n"
    normalized = text.replace("\r\n", "\n")
    anchor = "## Project Overview"
    if anchor not in normalized:
        raise SystemExit("Expected README heading not found. No changes made.")
    normalized = normalized.replace(anchor, section + anchor, 1)
    p.write_bytes(normalized.replace("\n", newline).encode("utf-8"))
    print("Added DataSphere summary to root README.md.")
