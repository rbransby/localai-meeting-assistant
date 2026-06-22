import os
import site
import sys
from pathlib import Path


def add_nvidia_dll_paths():
    for site_packages in site.getsitepackages():
        base = Path(site_packages) / "nvidia"

        dll_dirs = [
            base / "cublas" / "bin",
            base / "cudnn" / "bin",
            base / "cuda_runtime" / "bin",
        ]

        for dll_dir in dll_dirs:
            if dll_dir.exists():
                os.add_dll_directory(str(dll_dir))
                os.environ["PATH"] = str(dll_dir) + os.pathsep + os.environ.get("PATH", "")
                print(f"Added DLL path: {dll_dir}")


add_nvidia_dll_paths()

from faster_whisper import WhisperModel


if len(sys.argv) < 2:
    print("Usage: python process_meeting.py <audio_or_video_file>")
    sys.exit(1)


audio_file = sys.argv[1]

print(f"Transcribing: {audio_file}")

model = WhisperModel(
    "large-v3",
    device="cuda",
    compute_type="float16"
)

segments, info = model.transcribe(
    audio_file,
    vad_filter=True
)

output_file = Path(audio_file).with_suffix(".txt")

with open(output_file, "w", encoding="utf-8") as f:
    for segment in segments:
        line = f"[{segment.start:.2f}-{segment.end:.2f}] {segment.text.strip()}"
        print(line)
        f.write(line + "\n")

print(f"Transcript written to {output_file}")