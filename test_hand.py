import json
import socket
import unittest

from gesture import Frame, Trigger, analyze, measure, thresholds
from handTracking import Sender


def sample(open_hand=False):
    # 以公尺為單位，掌寬 7.5 公分。
    points = [(0, 0, 0)] * 21
    for i, x in zip((5, 9, 13, 17), (-.04, -.015, .01, .035)):
        points[i] = x, .08, 0
        points[i + 1] = x, .12, 0
        points[i + 3] = (x, .16, 0) if i == 5 or open_hand else (x, .07, .02)
    points[4] = -.11, .08, 0
    return points


class HandTests(unittest.TestCase):
    def test_open_palm_tracks_index_without_firing(self):
        t = Trigger(adaptive=True)
        hand = sample(open_hand=True)
        for i in range(24):
            hand[4] = (-.10 if i % 8 < 4 else -.05, .08, 0)
            state, gap = analyze(hand)
            tip = (.24, .6) if i < 10 else (.76, .4)
            f = t.update(i / 30, tip, gap, pose_ok=state == "aim")
            self.assertTrue(f.aiming)
            self.assertFalse(f.armed or f.fire)
        self.assertAlmostEqual(f.x, .76, delta=.002)
        self.assertAlmostEqual(f.y, .4, delta=.002)

    def test_relaxed_index_and_one_curled_finger_can_fire(self):
        hand = sample(open_hand=True)
        hand[8] = (-.006, .14, 0)
        hand[20] = (.035, .07, .02)
        t = Trigger(adaptive=True)
        frames = []
        for i, g in enumerate([.39, .40, .27, .26, .25, .26]):
            hand[4] = (-.04 - .075*g, .08, 0)
            state, gap = analyze(hand)
            self.assertEqual(state, "aim")
            frames.append(t.update(i/30, (.41,.33), gap, pose_ok=state == "aim"))
        self.assertTrue(frames[1].armed)
        self.assertEqual([i for i, f in enumerate(frames) if f.fire], [3])

    def test_relaxing_fingers_disarms_but_keeps_cursor(self):
        t = Trigger(adaptive=True)
        for i in range(5):
            f = t.update(i/30, (.25,.45), .40)
        self.assertTrue(f.armed)
        for i in range(5, 18):
            f = t.update(i/30, (.6,.52), .19, pose_ok=False)
            self.assertTrue(f.aiming)
            self.assertFalse(f.fire)
        self.assertFalse(f.armed)
        self.assertAlmostEqual(f.x, .6, delta=.002)
        self.assertFalse(t.update(.61).aiming)

    def test_fine_adjustment_can_reach_fingertip(self):
        t = Trigger(adaptive=True)
        t.update(0, (.5,.5), .4)
        for i in range(1, 10):
            f = t.update(i/30, (.506,.5), .4)
        self.assertAlmostEqual(f.x, .506, delta=.0015)

    def test_single_raised_frame_never_arms(self):
        t = Trigger(adaptive=True)
        for i, g in enumerate([.2,.37,.22,.38,.18,.6,.15,.16]):
            f = t.update(i/30, (.4,.4), g)
            self.assertFalse(f.armed or f.fire)

    def test_smaller_thumb_motion_and_rearm(self):
        t = Trigger(adaptive=True)
        gaps = [.55]*10 + [.33]*7 + [.53]*10 + [.34]*7
        frames = [t.update(i/30, (.5,.5), g) for i,g in enumerate(gaps)]
        self.assertTrue(frames[5].armed)
        self.assertEqual([i for i,f in enumerate(frames) if f.fire], [11, 28])

    def test_rearm_after_large_then_small_motion(self):
        t = Trigger(adaptive=True)
        gaps = [1.1]*8 + [.32]*10 + [.53]*8 + [.34]*15
        self.assertEqual(sum(t.update(i/30, (.5,.5), g).fire for i,g in enumerate(gaps)), 2)

    def test_aim_holds_through_outlier_and_tracks_real_movement(self):
        for fps in (15, 30, 60):
            t = Trigger(adaptive=True)
            tips = [(.24,.6)]*5 + [(.88,.17), (.243,.599), (.237,.603)]*3
            for i, tip in enumerate(tips):
                f = t.update(i/fps, tip, .55)
                self.assertEqual((f.x, f.y), (.24,.6))
            for i in range(len(tips), len(tips) + 1 + round(.1*fps)):
                f = t.update(i/fps, (.76,.6), .55)
            self.assertAlmostEqual(f.x, .76, delta=.025)

    def test_aim_does_not_move_during_thumb_press(self):
        t = Trigger(adaptive=True)
        for i in range(5):
            t.update(i/30, (.24,.6), .55)
        for i in range(5,9):
            f = t.update(i/30, (.65,.3), .31)
            self.assertEqual((f.x, f.y), (.24,.6))
            self.assertEqual(f.fire, i == 6)

    def test_manual_calibration_keeps_its_thresholds(self):
        t = Trigger(*thresholds(.42,.30))
        expected = t.up, t.down
        frames = [t.update(i/30, (.5,.5), g) for i,g in enumerate([.42]*8+[.30]*9)]
        self.assertEqual(sum(f.fire for f in frames), 1)
        self.assertEqual((t.up,t.down), expected)

    def test_adaptive_press_with_shallow_motion(self):
        t = Trigger(adaptive=True)
        gaps = [1.04]*6 + [.58]*30 + [1.02]*6 + [.59]*30
        shots = [i for i,g in enumerate(gaps) if t.update(i/30, (.4,.4), g).fire]
        self.assertEqual(shots, [7, 43])

    def test_quick_press_and_single_frame_glitch(self):
        t = Trigger(adaptive=True)
        gaps = [.91]*6 + [.32] + [.85]*3 + [.37, .36] + [.88]*5
        shots = [i for i,g in enumerate(gaps) if t.update(i/30, (.5,.5), g).fire]
        self.assertEqual(shots, [11])

    def test_pose_flicker_vs_hand_loss(self):
        t = Trigger(adaptive=True)
        for i in range(5):
            t.update(i/30, (.4,.4), 1.1)
        held = t.update(5/30, (.9,.9), .3, pose_ok=False)
        self.assertTrue(held.armed and not held.fire)
        self.assertEqual(held.x, .4)
        self.assertFalse(t.update(6/30, (.4,.4), .55).fire)
        self.assertTrue(t.update(7/30, (.4,.4), .55).fire)
        for i in range(8,22):
            t.update(i/30, (.4,.4), 1.1)
        self.assertTrue(t.armed)
        self.assertFalse(t.update(22/30).armed)
        for i in range(23,30):
            self.assertFalse(t.update(i/30, (.4,.4), .27).fire)

    def test_hold_shake_does_not_rearm_or_fire(self):
        t = Trigger(adaptive=True)
        gaps = [1.15]*7 + [1.45] + [1.05]*4 + [.9,.97]*6 + [.73]*8 + [.76,.8]*12
        self.assertEqual(sum(t.update(i/30, (.5,.4), g).fire for i,g in enumerate(gaps)), 1)

    def test_posture_hints(self):
        self.assertEqual(analyze(sample(True))[0], "curl")
        hand = sample()
        hand[8] = (-.04,.07,.02)
        self.assertEqual(analyze(hand)[0], "index")
        self.assertEqual(analyze(sample())[0], "aim")

    def test_calibration(self):
        up, down = thresholds(1.1, .55)
        self.assertTrue(.55 < down < up < 1.1)
        for a,b in ((.5, .47), (.2, .8)):
            with self.assertRaises(ValueError):
                thresholds(a, b)

    def test_world_measurement(self):
        points = sample()
        valid, up = measure(points)
        self.assertTrue(valid)
        self.assertGreater(up, .65)
        points[4] = -.055, .10, 0
        self.assertLess(measure(points)[1], .40)
        self.assertFalse(measure(sample(open_hand=True))[0])
        points[8] = -.04, .07, .02
        self.assertFalse(measure(points)[0])
        self.assertFalse(measure([(0, 0, 0)] * 21)[0])

    def test_left_right_rotation_and_distance(self):
        original = sample()
        valid, gap = measure([(2*y, 2*x, 2*z) for x,y,z in original])
        self.assertTrue(valid)
        self.assertAlmostEqual(gap, measure(original)[1])

    def test_no_fire_while_closed_or_unsteady(self):
        trigger = Trigger()
        for i, gap in enumerate([.1, .1, .9, .3, .9, .4, .91, .1]):
            self.assertFalse(trigger.update(i * .04, (.5, .5), gap).fire)

    def test_one_shot_per_cycle(self):
        trigger = Trigger()
        gaps = [.95]*4 + [.27]*10 + [.9]*4 + [.29]*6
        shots = [i for i,gap in enumerate(gaps) if trigger.update(i*.05, (.3,.4), gap).fire]
        self.assertEqual(shots, [5, 19])

    def test_tracking_loss_disarms(self):
        trigger = Trigger()
        trigger.update(0, (.2,.2), .9)
        self.assertTrue(trigger.update(.12, (.2,.2), .9).armed)
        self.assertFalse(trigger.update(.14).aiming)
        for i in range(8):
            self.assertFalse(trigger.update(.2+.05*i, (.1,.9), .2).fire)
        trigger.update(1, (.5,.5), .9)
        self.assertTrue(trigger.update(1.15, (.5,.5), .9).armed)
        self.assertFalse(trigger.update(1.7, (.5,.5), .1).armed)

    def test_trigger_jitter_and_aim(self):
        trigger = Trigger()
        for i, gap in enumerate([.9, .9, .9, .38, .53, .41, .36]):
            state = trigger.update(i*.06, (.21,.4), gap)
            self.assertFalse(state.fire)
        shot = trigger.update(.42, (.7,.3), .28)
        self.assertTrue(shot.fire)
        self.assertAlmostEqual(shot.x, .21)
        self.assertAlmostEqual(shot.y, .4)

    def test_udp_loopback(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rx, \
             socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tx:
            rx.bind(("127.0.0.1", 0))
            rx.settimeout(1)
            sender = Sender(tx, rx.getsockname()[1])
            sender.send(Frame(.25, .3, True, False, True))
            sender.send(Frame())
            a, b = json.loads(rx.recv(512)), json.loads(rx.recv(512))
            self.assertEqual(a["session"], b["session"])
            self.assertEqual((a["v"], a["seq"], b["seq"]), (1, 1, 2))
            self.assertEqual((a["x"], a["y"]), (.25, .3))
            self.assertTrue(a["aiming"] and a["fire"])
            self.assertFalse(b["aiming"] or b["fire"])


if __name__ == "__main__":
    unittest.main()
