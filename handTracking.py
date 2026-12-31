"""手勢預覽與 Unity 控制器。用 --help 查看所有模式。"""
import argparse
from collections import deque
from dataclasses import asdict
from functools import lru_cache
import json
import math
import secrets
import socket
from statistics import median
import sys
import time

from gesture import Frame, Trigger, thresholds
import tracker

CALIBRATION = tracker.ROOT / "calibration.json"


def load_trigger(up, down):
    if up is not None or down is not None:
        return Trigger(.65 if up is None else up, .40 if down is None else down)
    if CALIBRATION.exists():
        try:
            config = json.loads(CALIBRATION.read_text(encoding="utf-8"))
            return Trigger(float(config["up"]), float(config["down"]))
        except (KeyError, ValueError, TypeError):
            print("Invalid calibration.json. Using defaults.", file=sys.stderr)
    return Trigger(adaptive=True)


class Sender:
    def __init__(self, sock, port):
        self.sock = sock
        self.address = ("127.0.0.1", port)
        self.session = secrets.randbelow(2**30) + 1
        self.seq = 0

    def send(self, frame):
        self.seq += 1
        packet = dict(v=1, session=self.session, seq=self.seq, **asdict(frame))
        self.sock.sendto(json.dumps(packet, allow_nan=False).encode("ascii"), self.address)


def demo(sender, shots):
    # 和 Unity 場景的三個目標對應。畫面座標左上角是 (0, 0)。
    targets = [(0.50, 0.42), (0.24, 0.60), (0.76, 0.60)]
    prev = (0.5, 0.5)
    i = 0
    print("DEMO  |  127.0.0.1:%d  |  Ctrl+C to stop" % sender.address[1], flush=True)
    while not shots or i < shots:
        target = targets[i % len(targets)]
        for step in range(36):
            t = (1 - math.cos(math.pi * min(1, step / 20))) / 2
            x, y = (a + (b - a) * t for a, b in zip(prev, target))
            sender.send(Frame(x, y, True, 12 <= step < 28, step == 28))
            time.sleep(1 / 30)
        i += 1
        prev = target
        print(f"SHOT {i}   {x:.2f}, {y:.2f}", flush=True)


@lru_cache(maxsize=4)
def ui_font(size):
    from PIL import ImageFont
    for font in ("msjhbd.ttc", "msjh.ttc", "NotoSansCJK-Regular.ttc"):
        try:
            return ImageFont.truetype(font, size)
        except OSError:
            pass
    return ImageFont.load_default()


def draw_preview(cv, image, points, frame, state, gap, flash, count, fps, preview,
                 trigger, prompt, calibrating=False):
    import numpy as np
    from PIL import Image, ImageDraw

    h, w = image.shape[:2]
    pixels = [(round(x * w), round(y * h)) for x, y in points]
    color = (100, 230, 110) if frame.armed else (50, 210, 255)
    if pixels:
        for chain in ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12),
                      (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (17, 0)):
            for a, b in zip(chain, chain[1:]):
                cv.line(image, pixels[a], pixels[b], color, 2, cv.LINE_AA)
        for p in pixels:
            cv.circle(image, p, 3, (255, 255, 255), -1, cv.LINE_AA)
    if frame.aiming:
        if flash:
            color = (30, 100, 255)
        center = round(frame.x * w), round(frame.y * h)
        cv.circle(image, center, 16, (36, 24, 19), 4, cv.LINE_AA)
        cv.circle(image, center, 14, color, 2, cv.LINE_AA)
        cv.drawMarker(image, center, color, cv.MARKER_CROSS, 38, 2)
        cv.circle(image, center, 4, (255, 255, 255), -1, cv.LINE_AA)
    # 指示欄放在攝影機畫面外，避免遮住靠近上緣的食指。
    title = {"lost": "請把手掌和指尖放入鏡頭",
             "track": "AIM  已追蹤指尖，請讓手掌入鏡",
             "index": "AIM  伸出食指即可準備射擊",
             "curl": "AIM  中指、無名指或小指彎一根",
             "aim": "READY  拇指壓到左側橘色區" if frame.armed else "AIM  拇指抬到右側綠色區"}[state]
    if calibrating and state == "aim":
        title = "校正中  請壓下拇指後按 D"
    elif flash and not frame.armed:
        title = "FIRE  已開槍，抬起拇指再射"
    panel = Image.new("RGB", (w, 124), "#111b2b")
    draw = ImageDraw.Draw(panel)
    green, orange = "#58e0ae", "#ffb360"
    draw.text((12,4), title, fill=green if frame.armed and state=="aim" else orange, font=ui_font(20))
    draw.text((w-12,4), f"{'預覽' if preview else 'Unity'}   射擊 {count} 次",
              fill="white", font=ui_font(20), anchor="ra")
    limit = max(1.5, trigger.up * 1.18)
    def bar_x(value):
        return 14 + int((w-28)*max(0,min(1,value/limit)))
    draw.rectangle((14,39,w-14,49), fill="#3c4a62")
    draw.rectangle((14,39,bar_x(trigger.down),49), fill=orange)
    draw.rectangle((bar_x(trigger.up),39,w-14,49), fill=green)
    if state not in ("lost", "track"):
        x = bar_x(gap)
        draw.rectangle((x-3,34,x+3,54), fill="white", outline="#111b2b")
    draw.text((12,56), f"壓下 {trigger.down:.2f} 以下", font=ui_font(16), fill=orange)
    draw.text((w-12,56), f"抬起 {trigger.up:.2f} 以上", font=ui_font(16), fill=green, anchor="ra")
    reading = "—" if state in ("lost", "track") else f"{gap:.2f}"
    draw.text((w//2,56), f"目前 {reading}    {fps:.0f} fps", font=ui_font(16),
              fill="white", anchor="ma")
    draw.text((12,90), prompt, fill="white", font=ui_font(17))
    bgr = cv.cvtColor(np.asarray(panel), cv.COLOR_RGB2BGR)
    return np.vstack((bgr[:84], image, bgr[84:]))


def camera(args, sender):
    import cv2 as cv
    import numpy as np

    tracker.prepare_model()
    backend = tracker.wsl_detector if args.wsl else tracker.local_detector
    trigger = load_trigger(args.up, args.down)
    gaps = deque(maxlen=6)
    raised = None
    prompt = "抬起按 U，壓下按 D 校正    R 還原自動    Q 離開"
    with backend() as detect:
        if args.check:
            result = detect(np.zeros((480, 640, 3), np.uint8))
            if result[0]:
                raise RuntimeError("Unexpected detection on blank frame")
            print("Model OK", "WSL" if args.wsl else "local")
            return
        cap = cv.VideoCapture(args.camera, cv.CAP_DSHOW if sys.platform == "win32" else cv.CAP_ANY)
        try:
            if not cap.isOpened() and sys.platform == "win32":
                cap.open(args.camera, cv.CAP_MSMF)
            if not cap.isOpened():
                raise RuntimeError("攝影機開啟失敗。請關閉佔用相機的程式，或試 --camera 1")
            cap.set(cv.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv.CAP_PROP_FRAME_HEIGHT, 480)
            window = "Hand Range - Q / Esc to exit"
            cv.namedWindow(window, cv.WINDOW_NORMAL)
            width = 640 if args.preview else 496
            cv.resizeWindow(window, width, round(width * 604 / 640))
            count, flash_until, fps = 0, 0, 0
            previous = time.monotonic()
            while True:
                ok, image = cap.read()
                if not ok:
                    raise RuntimeError("攝影機暫時無法讀取畫面。")
                image = cv.flip(image, 1)
                points, state, gap = detect(image)
                pose = state == "aim"
                now = time.monotonic()
                tip = points[8] if points else None
                frame = trigger.update(now, tip, gap, pose_ok=pose and raised is None)
                if sender:
                    sender.send(frame)
                if frame.fire:
                    count += 1
                    flash_until = now + 0.36
                    print(f"SHOT {count}   {frame.x:.2f}, {frame.y:.2f}", flush=True)
                fps += 0.15 * (1 / max(now - previous, 0.001) - fps)
                previous = now
                if pose:
                    gaps.append(gap)
                else:
                    gaps.clear()
                display = draw_preview(cv, image, points, frame, state, gap, now < flash_until and not frame.armed,
                                       count, fps, args.preview, trigger, prompt, raised is not None)
                cv.imshow(window, display)
                key = chr(cv.waitKey(1) & 255).lower()
                if key in ("q", chr(27)):
                    break
                if cv.getWindowProperty(window, cv.WND_PROP_VISIBLE) < 1:
                    break
                if key in ("u", "d", "r"):
                    if key == "r":
                        raised, trigger = None, Trigger(adaptive=True)
                        CALIBRATION.unlink(missing_ok=True)
                        prompt = "已還原自動判定。抬起按 U，壓下按 D 可重新校正。"
                    elif len(gaps) < 4:
                        prompt = "請伸出食指，後三指任一根彎曲，穩定後再按 " + key.upper()
                    elif key == "u":
                        raised = median(gaps)
                        gaps.clear()
                        trigger.reset()
                        flash_until = 0
                        prompt = f"已記錄抬起 {raised:.2f}。拇指壓下，維持半秒後按 D。"
                    elif raised is None:
                        prompt = "請先抬起拇指，按 U 記錄。"
                    else:
                        try:
                            up, down = thresholds(raised, median(gaps))
                        except ValueError:
                            prompt = "兩個姿勢太接近。拇指靠近食指根部再按 D，或按 R 還原。"
                            continue
                        CALIBRATION.write_text(json.dumps(dict(up=up, down=down)), encoding="utf-8")
                        trigger, raised = Trigger(up, down), None
                        prompt = "校正已儲存。抬起再壓下試射，按 R 還原自動判定。"
        finally:
            cap.release()
            cv.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description="食指瞄準，拇指壓下射擊")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--preview", action="store_true", help="只預覽手勢，不送 UDP")
    modes.add_argument("--demo", action="store_true", help="模擬瞄準和開槍，不開相機")
    modes.add_argument("--check", action="store_true", help="使用空白畫面檢查模型")
    parser.add_argument("--wsl", action="store_true", help="交由 Ubuntu 的 whitathon 辨識")
    parser.add_argument("--shots", type=int, default=0, help="模擬發數，預設持續執行")
    parser.add_argument("--camera", type=int, default=0, help="攝影機編號")
    parser.add_argument("--port", type=int, default=5052, help="Unity UDP 連接埠")
    parser.add_argument("--up", type=float, help="手動固定抬起門檻，只指定 down 時採用 0.65")
    parser.add_argument("--down", type=float, help="手動固定壓下門檻，只指定 up 時採用 0.40")
    args = parser.parse_args()
    if not (0 < (.40 if args.down is None else args.down) < (.65 if args.up is None else args.up)
            and 0 < args.port < 65536 and args.shots >= 0):
        parser.error("請確認 0 < down < up、port 介於 1 至 65535、shots 不可為負")
    if args.preview or args.check:
        camera(args, None)
        return
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sender = Sender(sock, args.port)
        try:
            if args.demo:
                demo(sender, args.shots)
            else:
                camera(args, sender)
        finally:
            sender.send(Frame())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ImportError) as error:
        sys.exit(str(error))
