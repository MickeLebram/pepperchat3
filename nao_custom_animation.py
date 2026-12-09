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
    "HeadPitch": 0.0,                                                                                                                                                                                                                                                                    
    "LShoulderPitch": 1.49,                                                                                                                                                                                                                                                              
    "LShoulderRoll": 0.19,
    "LElbowYaw": -1.22,
    "LElbowRoll": -0.54,
    "LWristYaw": 0.1,
    "LHipYawPitch": -0.15,
    "LHipRoll": 0.13,
    "LHipPitch": 0.18,
    "LKneePitch": -0.09,
    "LAnklePitch": 0.07,
    "LAnkleRoll": -0.12,
    "RHipYawPitch": -0.15,
    "RHipRoll": -0.07,
    "RHipPitch": 0.17,
    "RKneePitch": -0.08,
    "RAnklePitch": 0.07,
    "RAnkleRoll": 0.07,
    "RShoulderPitch": 1.46,
    "RShoulderRoll": -0.17,
    "RElbowYaw": 1.29,
    "RElbowRoll": 0.45,
    "RWristYaw": 0.15
}


def _set_posture_with_speed(posture:Dict[str,float], fraction_of_max_speed:float):
    api.ALMotion.angleInterpolationWithSpeed(list(posture.keys()), list(posture.values()), fraction_of_max_speed)

def _set_posture(posture:Dict[str,float], dur):
    api.ALMotion.angleInterpolation(list(posture.keys()), [[ang] for ang in posture.values()], [[dur] for _ in range(len(posture))], True)    


_MIRRORED_JOINTS = {"ShoulderRoll", "ElbowYaw", "ElbowRoll", "WristYaw", "HipRoll", "AnkleRoll"}  # sign flips between sides
#api.ALMotion.getBodyNames("Body")
_VALID_JOINT_NAMES = ['HeadYaw', 'HeadPitch', 'LShoulderPitch', 'LShoulderRoll', 'LElbowYaw', 'LElbowRoll', 'LWristYaw', 'LHand', 'LHipYawPitch', 'LHipRoll', 'LHipPitch', 'LKneePitch', 'LAnklePitch', 'LAnkleRoll', 'RHipYawPitch', 'RHipRoll', 'RHipPitch', 'RKneePitch', 'RAnklePitch', 'RAnkleRoll', 'RShoulderPitch', 'RShoulderRoll', 'RElbowYaw', 'RElbowRoll', 'RWristYaw', 'RHand']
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
            # "LHipRoll": 0,            
        })
        arm_up = to_lr({
            "LShoulderPitch": -1.46,
            "LShoulderRoll": 0.72,
            "LElbowYaw": -1.22,
            "LElbowRoll": -0.03,
            "LWristYaw": 0.1,
            "LHand": 1,
            "HeadPitch":-.5, 
            #"LHipRoll":.4, 
            "HeadYaw":1.2
        })

        def hip_sway(amount):        
            hips = {name:amount + _NEUTRAL_POSTURE[name] for name in ["LHipRoll", "RHipRoll"]}
            ankles = {name:-amount + _NEUTRAL_POSTURE[name] for name in ["LAnkleRoll", "RAnkleRoll"]}
            return hips | ankles
        _set_posture_with_speed(arm_in[LEFT] | arm_in[RIGHT], safe_speed)
        dur = 1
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



@contextmanager
def _ctx_stand_on_one_leg(evt_cancel:threading.Event, left:bool):
    LIFT_POSTURE = {'HipPitch': -1.15, 'KneePitch': 2.1, 'AnklePitch': -0.78}
    support_leg = "LLeg" if left else "RLeg"
    other_leg = "RLeg" if left else "LLeg"
    other_leg_joint_names = [other_leg[0] + joint for joint in LIFT_POSTURE]
    def set_other_leg_angs(angs):
        api.ALMotion.angleInterpolationWithSpeed(other_leg_joint_names, angs, .2)
    with motion_utils.no_autonomous_movement():
        stand_angles = None
        api.ALRobotPosture.goToPosture("StandInit", 0.8)
        if not evt_cancel.is_set():
            api.ALMotion.wbEnable(True)
            api.ALMotion.wbFootState("Fixed", support_leg)
            api.ALMotion.wbEnableBalanceConstraint(True, support_leg)
            stand_angles = api.ALMotion.getAngles(other_leg_joint_names, False)
            is_balanced = api.ALMotion.wbGoToBalance(support_leg, 1)
            if is_balanced and not evt_cancel.is_set():
                api.ALMotion.wbFootState("Free", other_leg)
                set_other_leg_angs(list(LIFT_POSTURE.values()))
        try:
            yield
        finally:
            if stand_angles:
                set_other_leg_angs(stand_angles)
            api.ALMotion.wbFootState("Fixed", "Legs")
            api.ALMotion.wbEnable(False)
            api.ALRobotPosture.goToPosture("Stand", 0.5)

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

def _flap_on_one_leg(evt_cancel:threading.Event):
    with _ctx_stand_on_one_leg(evt_cancel, True):
        _flap(evt_cancel, 3, .4)

animations:List[CustomAnimation] = []
def _add(a:CustomAnimation)->CustomAnimation:
    animations.append(a)
    return a

DANCE = _add(CustomAnimation("dance", _dance))
LOOK_STRAIGHT_AHEAD = _add(CustomAnimation("look straight ahead", _look_straight_ahead))
FLAP_LIKE_A_BIRD = _add(CustomAnimation("flap like a bird", lambda evt_cancel: _flap(evt_cancel, 5, .6)))
FLAP_ON_ONE_LEG = _add(CustomAnimation("flap like a bird standing on one leg", _flap_on_one_leg))

if __name__ == "__main__":
    api.robot_client.init("192.168.0.147")
    anim = DANCE
    anim.run_managed()
    input("Stoppa med enter")
    anim.stop()

