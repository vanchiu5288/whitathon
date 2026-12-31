"""Windows 選單。攝影機與 Unity 可各自關閉、重新啟動。"""
from pathlib import Path
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
GAME = ROOT / "HandRange" / "Build" / "HandRange.exe"
LOG = GAME.parent / "verify.log"


def port_in_use():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.bind(("127.0.0.1", 5052))
        except OSError:
            return True
        return False


def open_game(test=False):
    if port_in_use():
        if test:
            raise RuntimeError("測試前請先關閉佔用 UDP 5052 的遊戲或 Unity Play。")
        print("UDP 5052 使用中，將訊號送往現有視窗。")
        return
    if not GAME.exists():
        raise RuntimeError("找不到 Windows 版。請先在 Unity 開啟 HandRange 場景並按 Play。")
    options = ["-batchmode", "-rangeTest", "-logFile", str(LOG),
               "-screen-width", "1152", "-screen-height", "648", "-screen-fullscreen", "0"] if test else []
    print("正在啟動 Unity…", flush=True)
    game = subprocess.Popen([str(GAME), *options], cwd=GAME.parent)
    for _ in range(250):
        if game.poll() is not None:
            raise RuntimeError("Unity 已關閉，請確認遊戲能正常執行。")
        if port_in_use():
            return game
        time.sleep(.1)
    raise RuntimeError("等待 Unity 連線逾時，請確認 UDP 5052 是否可用。")


def run_tracker(*args):
    cmd = [sys.executable, "-X", "utf8", str(ROOT / "handTracking.py"), *args]
    return subprocess.call(cmd, cwd=ROOT)


def verify():
    game = open_game(test=True)
    if run_tracker("--demo", "--shots", "9") != 0:
        raise RuntimeError("模擬訊號失敗")
    game.wait(timeout=25)
    log = LOG.read_text(encoding="utf-8", errors="replace")
    if game.returncode != 0 or "HandRange shot=9 target=Bean hits=9 kills=3" not in log:
        raise RuntimeError(f"測試未通過，詳見 {LOG}")
    print("通過。9 次命中、3 次擊倒，重生成功。")


def menu():
    while True:
        print("""
  HAND RANGE  /  手勢射擊
  1   手勢預覽與校正      不啟動遊戲
  2   Unity 自動試射     不開攝影機，模擬 9 發
  3   手勢打怪           Windows 攝影機 + WSL whitathon
  4   手勢打怪           僅使用 Windows
  5   手勢預覽與校正      僅使用 Windows
  0   離開選單
""")
        option = input("請輸入數字並按 Enter > ").strip()
        if option == "0":
            return
        try:
            if option in ("2", "3", "4"):
                open_game()
            if option == "2":
                run_tracker("--demo", "--shots", "9")
            elif option in ("1", "3", "4", "5"):
                args = ["--wsl"] if option in ("1", "3") else []
                if option in ("1", "5"):
                    args.append("--preview")
                print("準星會跟著食指尖。要開槍時伸出食指，後三指任選一根彎曲。")
                print("看相機視窗的白線，先抬拇指到綠區，看到 READY 後壓到橘區。")
                print("需要校正時，點相機視窗，抬起按 U，壓下按 D，按 R 還原自動判定。")
                print("請在相機視窗按 Q 停止相機。", flush=True)
                if run_tracker(*args):
                    print("啟動失敗。若 WSL 無法使用，請選 4 或 5。")
        except (OSError, RuntimeError) as error:
            print(error)


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--test"]:
            verify()
        else:
            menu()
    except (KeyboardInterrupt, EOFError):
        pass
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
