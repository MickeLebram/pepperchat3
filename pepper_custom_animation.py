from contextlib import contextmanager
from dataclasses import dataclass
import threading
import time
import traceback
from typing import Callable, Dict, List
from apidefs import api
from motion import AnimationManager, CustomAnimation
import motion_utils

_NEUTRAL_POSTURE = {
    "HeadYaw": 0.0,
    "HeadPitch": -0.137,
    "LShoulderPitch": 1.591,
    "LShoulderRoll": 0.087,
    "LElbowYaw": -1.424,
    "LElbowRoll": -0.196,
    "LWristYaw": -0.361,
    "LHand": 0.518,
    "HipRoll": -0.005,
    "HipPitch": -0.115,
    "KneePitch": 0.015,
    "RShoulderPitch": 1.598,
    "RShoulderRoll": -0.086,
    "RElbowYaw": 1.474,
    "RElbowRoll": 0.202,
    "RWristYaw": 0.402,
    "RHand": 0.533,
    "WheelFL": 0.0,
    "WheelFR": 0.0,
    "WheelB": 0.0
}



def _set_posture_with_speed(posture:Dict[str,float], fraction_of_max_speed:float):
    api.ALMotion.angleInterpolationWithSpeed(list(posture.keys()), list(posture.values()), fraction_of_max_speed)

def _set_posture(posture:Dict[str,float], dur):
    api.ALMotion.angleInterpolation(list(posture.keys()), [[ang] for ang in posture.values()], [[dur] for _ in range(len(posture))], True)    


_MIRRORED_JOINTS = {"ShoulderRoll", "ElbowYaw", "ElbowRoll", "WristYaw", "HipRoll"}  # sign flips between sides
#api.ALMotion.getBodyNames("Body")
_VALID_JOINT_NAMES = _NEUTRAL_POSTURE.keys()
def _mirror(pose:dict[str, float]) -> dict[str, float]:
    """The other side's version of a pose: L and R swapped in the names, roll and yaw angles negated"""
    other = {"L": "R", "R": "L"}
    ret = {}
    for name, angle in pose.items():
        common_name = name[1:]
        other_name = other.get(name[0],"") + common_name
        if other_name in _VALID_JOINT_NAMES:
            ret[other_name] = -angle if common_name in _MIRRORED_JOINTS else angle
        else:
            ret[name] = angle
    return ret
 

def _dance(evt_cancel:threading.Event):
    LEFT = 0
    RIGHT = 1
    safe_speed = .5
    def set_posture(posture:Dict[str,float], dur):
        if not evt_cancel.is_set():
            _set_posture(posture, dur)
    def to_lr(p):
        ret = {LEFT:p,RIGHT:_mirror(p)}
        if "HeadYaw" in p:
            ret[RIGHT]["HeadYaw"] *= -1
        return ret
    
    def disco(cnt):
        arm_in = to_lr({
            "LShoulderPitch": 0.93,
            "LShoulderRoll": -0.05,
            "LElbowYaw": -0.23,
            "LElbowRoll": -1.15,
            "LWristYaw": 0.1,
            "LHand": 0,
            "HeadPitch":.5, 
            "HeadYaw": 0, 
        })
        arm_up = to_lr({
            "LShoulderPitch": -1.46,
            "LShoulderRoll": 0.72,
            "LElbowYaw": -1.22,
            "LElbowRoll": -0.03,
            "LWristYaw": 0.1,
            "LHand": 1,
            "HeadPitch":-.5, 
            "HeadYaw":1.2
        })

        def hip_sway(amount):        
            return {"HipRoll":amount + _NEUTRAL_POSTURE["HipRoll"]}
        _set_posture_with_speed(arm_in[LEFT] | arm_in[RIGHT], safe_speed)
        dur = 1.3
        for _ in range(cnt):
            for side in [LEFT, RIGHT]:
                set_posture(arm_up[side] | hip_sway(.15 * (1 if side==LEFT else -1)), dur)
                set_posture(arm_in[side] | hip_sway(0), dur)
        set_posture({"HeadPitch":0}, dur)

    def pulp(cnt):
        dur = 1
        over = to_lr({
            "LShoulderPitch": -0.84,
            "LShoulderRoll": -0.14,
            "LElbowYaw": 0.0,
            "LElbowRoll": -1.17,
            "LWristYaw": -1.85,
            "LHand": 1
        })
        over = to_lr({
            "LShoulderPitch": -1.14,
            "LShoulderRoll": -0.03,
            "LElbowYaw": 0.19,
            "LElbowRoll": -1.0,
            "LWristYaw": -1.77,
            "LHand": .5
        })
        out = to_lr({
            "LShoulderPitch": -0.85,
            "LShoulderRoll": 0.99,
            "LElbowYaw": -0.01,
            "LElbowRoll": -1.56,
            "LWristYaw": -1.84,
            "LHand": 1
        })
        down = to_lr({
            "LShoulderPitch": 1.2,
            "LShoulderRoll": 0.09,
            "LElbowYaw": 0.38,
            "LElbowRoll": -0.21,
            "LWristYaw": -1.29,
            "LHand": 0
        })
        _set_posture_with_speed(down[LEFT] | down[RIGHT], safe_speed)
        set_posture(over[LEFT], dur)
        for _ in range(cnt):
            set_posture(out[LEFT], dur)
            set_posture(down[LEFT] | over[RIGHT], dur)
            set_posture(out[RIGHT], dur)
            set_posture(down[RIGHT] | over[LEFT], dur)
        set_posture(out[LEFT], dur)
        set_posture(down[LEFT], dur)
    with motion_utils.no_autonomous_movement():
        pulp(1)
        disco(2)

def _look_straight_ahead(stop_event:threading.Event):
    #Resetta basic awareness så att inte blicken direkt går tillbaka
    awareness = api.ALBasicAwareness.isEnabled()
    api.ALBasicAwareness.setEnabled(False)
    _set_posture_with_speed({'HeadYaw':0, 'HeadPitch':0}, .2)
    api.ALBasicAwareness.setEnabled(awareness)

def _flap(evt_cancel:threading.Event, flaps, max_speed_fraction = .3):
    up=1.2
    down=0.2
    left_arm_down = {"LShoulderRoll": down, "LShoulderPitch": 1.5, "LElbowYaw": -1.57, "LElbowRoll": -0.05, "LWristYaw": 0.0, "LHand": 1.0}
    _set_posture_with_speed(left_arm_down | _mirror(left_arm_down), max_speed_fraction)
    def go(ang):
        _set_posture_with_speed({"LShoulderRoll":ang, "RShoulderRoll":-ang}, max_speed_fraction)

    for i in range(flaps):
        if not evt_cancel.is_set():
            go(up)
            go(down)


animations:List[CustomAnimation] = []
def _add(a:CustomAnimation)->CustomAnimation:
    animations.append(a)
    return a

DANCE = _add(CustomAnimation("dance", _dance))
LOOK_STRAIGHT_AHEAD = _add(CustomAnimation("look straight ahead", _look_straight_ahead))
FLAP_LIKE_A_BIRD = _add(CustomAnimation("flap like a bird", lambda evt_cancel: _flap(evt_cancel, 5, .6)))

if __name__ == "__main__":
    #api.robot_client.init("192.168.0.147")
    api.robot_client.init("192.168.1.12")
    anim = DANCE
    anim.run_managed()
    input("Stoppa med enter")
    anim.stop()

