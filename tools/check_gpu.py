"""Report the current PyTorch build and test a small CUDA operation."""
import os
import sys

import torch


def main() -> None:
    """Check allocation and execution on each visible GPU."""
    available = torch.cuda.is_available()
    print(f"PyTorch {torch.__version__} | CUDA runtime: {torch.version.cuda or 'CPU-only'}")
    print(f"torch.cuda.is_available(): {available}")
    if torch.version.cuda is None:
        print("For a compatible NVIDIA driver on Windows/Linux, run:")
        prefix = "& " if os.name == "nt" else ""
        print(f'{prefix}"{sys.executable}" -m pip install --upgrade --force-reinstall '
              'torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu128')
        return
    if not available:
        print("CUDA runtime present. Check the NVIDIA driver and device visibility with nvidia-smi.")
        return
    for index in range(torch.cuda.device_count()):
        device = torch.device("cuda", index)
        free, total = torch.cuda.mem_get_info(device)
        print(f"{device}: {torch.cuda.get_device_name(index)} | "
              f"VRAM: {total/2**30:.2f} GiB total, {free/2**30:.2f} GiB free")
        matrix = torch.ones((32, 32), device=device)
        if (matrix @ matrix)[0, 0].item() != 32:
            raise RuntimeError(f"CUDA calculation failed on {device}")
        print("CUDA matrix multiplication passed")


if __name__ == "__main__":
    main()
