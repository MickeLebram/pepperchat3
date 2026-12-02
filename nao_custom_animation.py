from dataclasses import dataclass
import threading
import time
import traceback
from typing import Callable, Dict, List
from apidefs import api
from motion import AnimationManager, CustomAnimation

class CustomMotionRunner:
    _thread:threading.Thread = None
    _motions:Dict[str, Callable[[None], None]] = {}
    _stopping = threading.Event()
    @classmethod
    def is_running(cls):
        return cls._thread and cls._thread.is_alive()
    
    @classmethod
    def run(cls, motion_name:str):
        return cls._motions.get(motion_name)()
    
    @classmethod
    def stop_current(cls):
        if cls._thread and cls._thread.is_alive():
            cls._stopping.set()
            while cls._thread.is_alive():
                time.sleep(.1)

    @classmethod
    def get_motions(cls):
        return cls._motions

    @classmethod
    def add_motion(cls, name, cbk):
        def run():
            cls.stop_current()
            cls._stopping.clear()
            cls._thread = threading.Thread(target=cbk, daemon=True)
            cls._thread.start()
            return True
        cls._motions[name] = run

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


def _set_posture_with_safe_speed(posture:Dict[str,float]):
    api.ALMotion.angleInterpolationWithSpeed(list(posture.keys()), list(posture.values()), 0.5)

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
 

def _dance(stop_event:threading.Event):
    LEFT = 0
    RIGHT = 1
    def set_posture(posture:Dict[str,float], dur):
        if not stop_event.is_set():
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
            "LHipRoll": 0            
        })
        arm_up = to_lr({
            "LShoulderPitch": -1.46,
            "LShoulderRoll": 0.72,
            "LElbowYaw": -1.22,
            "LElbowRoll": -0.03,
            "LWristYaw": 0.1,
            "LHand": 1,
            "HeadPitch":-.5, 
            "LHipRoll":.4, 
            "HeadYaw":1.2
        })
        _set_posture_with_safe_speed(arm_in[LEFT] | arm_in[RIGHT])
        dur = 1
        for _ in range(cnt):
            for side in [LEFT, RIGHT]:
                set_posture(arm_up[side], dur)
                set_posture(arm_in[side], dur)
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
        _set_posture_with_safe_speed(down[LEFT] | down[RIGHT])
        set_posture(over[LEFT], dur)
        for _ in range(cnt):
            set_posture(out[LEFT], dur)
            set_posture(down[LEFT] | over[RIGHT], dur)
            set_posture(out[RIGHT], dur)
            set_posture(down[RIGHT] | over[LEFT], dur)
        set_posture(out[LEFT], dur)
        set_posture(down[LEFT], dur)
    pulp(1)
    disco(2)

def _look_straight_ahead(stop_event:threading.Event):
    api.ALMotion.setAngles(['HeadYaw', 'HeadPitch'],[0,0],.2)
    

DANCE = CustomAnimation("dance", _dance)
LOOK_STRAIGHT_AHEAD = CustomAnimation("look straight ahead", _look_straight_ahead)


if __name__ == "__main__":
    api.robot_client.init("192.168.0.147")
    api.ALAudioDevice.setOutputVolume(50)
    done = threading.Event()
    AnimationManager.animate_speech("Hello")
    def speak():
        AnimationManager.animate_speech("For camera-based human posture recognition in Python, there are several mature computer vision frameworks that can run in real time using an ordinary RGB camera, without requiring specialized hardware or depth sensors.")
        AnimationManager.animate_speech("For camera-based human posture recognition in Python, there are several mature computer vision frameworks that can run in real time using an ordinary RGB camera, without requiring specialized hardware or depth sensors.")
        AnimationManager.animate_speech("For camera-based human posture recognition in Python, there are several mature computer vision frameworks that can run in real time using an ordinary RGB camera, without requiring specialized hardware or depth sensors.")
        done.set()
    threading.Thread(target=speak, daemon=True).start()
    anim = DANCE
    anim.run_managed()
    time.sleep(5)
    anim.stop()
    while not done.is_set():
        time.sleep(.5)
