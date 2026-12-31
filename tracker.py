"""MediaPipe Hand Landmarker。可在攝影機所在的程序或 WSL 子程序裡執行。"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import urllib.request

from gesture import analyze

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "hand_landmarker.task"
URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
       "hand_landmarker/float16/1/hand_landmarker.task")
SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def prepare_model():
    if MODEL.is_file() and hashlib.sha256(MODEL.read_bytes()).hexdigest() == SHA256:
        return
    print("Downloading hand_landmarker.task ...", file=sys.stderr)
    with urllib.request.urlopen(URL, timeout=90) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise RuntimeError("模型檔案驗證失敗，請檢查網路後重試。")
    MODEL.parent.mkdir(exist_ok=True)
    temporary = MODEL.with_suffix(".part")
    temporary.write_bytes(data)
    temporary.replace(MODEL)


@contextmanager
def local_detector():
    import cv2
    import mediapipe as mp

    vision = mp.tasks.vision
    options = vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=MODEL.read_bytes()),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
    )
    with vision.HandLandmarker.create_from_options(options) as detector:
        previous = -1

        def detect(frame):
            nonlocal previous
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            previous = max(previous + 1, time.monotonic_ns() // 1_000_000)
            result = detector.detect_for_video(image, previous)
            if not result.hand_landmarks:
                return [], "lost", 0.0
            points = [(p.x, p.y) for p in result.hand_landmarks[0]]
            if not result.hand_world_landmarks:
                return points, "track", 0.0
            world = [(p.x, p.y, p.z) for p in result.hand_world_landmarks[0]]
            pose, gap = analyze(world)
            return points, "track" if pose == "lost" else pose, gap

        yield detect


def worker():
    # WSL 無攝影機裝置時，由 Windows 透過 stdin 傳入每一幀，只回傳點位。
    import cv2
    import numpy as np

    stream = sys.stdin.buffer
    with local_detector() as detect:
        print("READY", flush=True)
        while header := stream.read(4):
            if len(header) != 4:
                break
            size, = struct.unpack("<I", header)
            data = stream.read(size)
            if len(data) != size:
                break
            frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            print(json.dumps(detect(frame)), flush=True)


@contextmanager
def wsl_detector():
    import cv2

    cmd = ["wsl.exe", "-d", "Ubuntu", "--cd", str(ROOT), "--exec", "bash", "-c",
           'exec "$HOME/.venvs/whitathon/bin/python" -u tracker.py']
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        def detect(frame):
            ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
            if not ok:
                raise RuntimeError("攝影機畫面編碼失敗")
            child.stdin.write(struct.pack("<I", jpg.nbytes) + jpg.tobytes())
            child.stdin.flush()
            line = child.stdout.readline()
            if not line:
                raise RuntimeError("WSL 辨識程序已中斷，請改用 Windows 模式。")
            return json.loads(line)

        try:
            if child.stdout.readline().strip() != b"READY":
                raise RuntimeError("無法啟動 Ubuntu 的 whitathon，請改用 Windows 模式。")
            yield detect
        finally:
            child.stdin.close()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.terminate()


if __name__ == "__main__":
    worker()
