"""純 Python 手勢判定。輸入 MediaPipe 的 21 個世界座標，與攝影機、Unity 無關。"""
from collections import deque
from dataclasses import dataclass
from math import dist, exp, sqrt
from statistics import median


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def clamp(value):
    return max(0.0, min(1.0, value))


def thresholds(raised, pressed):
    # 保留兩段緩衝，避免手輕微顫抖就觸發。
    span = raised - pressed
    if span < .10 or pressed < 0:
        raise ValueError("請拉大拇指抬起和壓下的距離")
    return raised - .30 * span, pressed + .35 * span


def finger_cosine(base, joint, tip):
    # 以 PIP 關節為頂點，接近 -1 表示手指伸直。
    a, b = subtract(base, joint), subtract(tip, joint)
    return dot(a, b) / max(1e-10, sqrt(dot(a, a) * dot(b, b)))


def analyze(points):
    """區分手指姿勢與拇指動作。左右手共用，不依賴畫面朝向。"""
    width = dist(points[5], points[17])
    if width < 1e-6:
        return "lost", 0.0

    def straightness(i):
        return finger_cosine(points[i], points[i + 1], points[i + 3])

    # 這裡只檢查能不能開槍。食指微彎、側向鏡頭時也允許待發。
    index_out = (straightness(5) < -0.40 and
                 dist(points[0], points[8]) > .94 * dist(points[0], points[6]))
    folded = sum(straightness(i) > -0.60 or
                 dist(points[0], points[i + 3]) < dist(points[0], points[i + 1])
                 for i in (9, 13, 17))
    # 投影到食指根部至第一個關節間，讓拇指壓在食指側面也能觸發。
    axis = subtract(points[6], points[5])
    offset = subtract(points[4], points[5])
    t = clamp(dot(offset, axis) / max(1e-10, dot(axis, axis)))
    gap = dist(offset, tuple(t * v for v in axis)) / width
    if not index_out:
        return "index", gap
    if folded == 0:
        return "curl", gap
    return "aim", gap


def measure(points):
    state, gap = analyze(points)
    return state == "aim", gap


@dataclass(frozen=True)
class Frame:
    x: float = 0.5
    y: float = 0.5
    aiming: bool = False
    armed: bool = False
    fire: bool = False


class AimFilter:
    """用三幀中位數排除單幀跳點，停住時濾抖，移動時快速跟隨。"""
    def __init__(self):
        self.tips = deque(maxlen=3)
        self.position = None

    def update(self, tip, dt):
        point = tuple(map(clamp, tip))
        if self.position is None:
            self.position = point
            self.tips.append(point)
        self.tips.append(point)
        center = tuple(median(axis) for axis in zip(*self.tips))
        delta = dist(self.position, center)
        # 微調後指尖穩定停住時，讓準星貼近新位置。零星跳動仍用原本的濾波。
        settled = len(self.tips) == 3 and all(dist(p, center) < .003 for p in self.tips)
        if delta > (.0015 if settled else .008):
            speed = clamp((delta - .012) / .05)
            tau = (.07 if settled else .16) / (1 + 7 * speed)
            alpha = 1 - exp(-max(0, dt) / tau)
            self.position = tuple(old + alpha * (new - old)
                                  for old, new in zip(self.position, center))
        return self.position


class Trigger:
    """抬起並穩定後才上膛。壓下只發一槍，失去手勢就解除。時間單位為秒。"""
    def __init__(self, up=None, down=None, *, adaptive=False):
        if up is None:
            up = .36 if adaptive else .65
        if down is None:
            down = .21 if adaptive else .40
        if not 0 < down < up:
            raise ValueError("請設定 0 < down < up")
        self.base_up = up
        self.base_down = down
        self.adaptive = adaptive
        self.high_samples = deque(maxlen=5)
        self.low_samples = deque(maxlen=3)
        self.last_shot = -1.0
        self.reset()

    def reset(self):
        self.filter = AimFilter()
        self.aim = None
        self.last_seen = None
        self.disarm()

    def disarm(self):
        # 解除開火狀態時不重設指尖濾波器，避免準星消失或跳回原點。
        self.up, self.down = self.base_up, self.base_down
        self.high_samples.clear()
        self.low_samples.clear()
        self.armed = False
        self.since = None
        self.last_pose = None

    def update(self, now, tip=None, gap=0.0, *, pose_ok=True):
        if tip is None:
            self.reset()
            return Frame()
        if self.last_seen is not None and now - self.last_seen > 0.25:
            self.reset()
        dt = 0 if self.last_seen is None else now - self.last_seen
        self.last_seen = now
        # 壓下第一幀食指可能已偏移。沿用先前看到的準星位置，直到射擊動作結束。
        pressing = pose_ok and self.armed and gap <= self.down
        if self.aim is None or (not pressing and now - self.last_shot >= .085):
            self.aim = self.filter.update(tip, dt)
        if not pose_ok:
            # 只要還有食指尖座標，就持續瞄準。姿勢不對時禁止觸發。
            self.since = None
            if self.last_pose is not None and now - self.last_pose > .12:
                self.disarm()
            return Frame(*self.aim, True, self.armed)
        self.last_pose = now
        if self.adaptive and not self.armed and now - self.last_shot < .20:
            # 以上一發實際壓到的位置估計再抬起的幅度，避免一次大動作後卡在 AIM。
            self.low_samples.append(gap)
            if len(self.low_samples) == 3:
                self.up = min(self.up, max(self.base_up, median(self.low_samples) + .10))
                self.down = min(self.down, self.up - .10)
        if self.adaptive and gap >= self.up:
            self.high_samples.append(gap)
        if not self.armed:
            if gap < self.up or now - self.last_shot < 0.20:
                self.since = None
                self.high_samples.clear()
            else:
                if self.since is None:
                    self.since = now
                elif now - self.since >= (.030 if self.adaptive else .065):
                    self.armed = True
                    self.down = self.base_down
                    self.since = None
        if self.armed and self.adaptive and len(self.high_samples) >= 2:
            # 快速抬起只有兩幀時取較小值，避免單幀跳動抬高門檻。
            reference = (min(self.high_samples) if len(self.high_samples) == 2
                         else median(self.high_samples))
            self.down = max(self.down, min(.82, reference * .74, reference - .10))
            # 手指壓住時即使仍高於原上膛值，也必須明顯抬起才能再發。
            self.up = max(self.base_up, self.down + .10)
        if not self.armed:
            return Frame(*self.aim, True)
        fire = False
        if gap > self.down:
            self.since = None
        elif self.since is None:
            self.since = now
        elif now - self.since >= 0.020:
            self.armed = False
            self.high_samples.clear()
            self.low_samples.clear()
            self.low_samples.append(gap)
            self.last_shot = now
            self.since = None
            fire = True
        return Frame(*self.aim, True, self.armed, fire)
