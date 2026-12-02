import random
import threading
import time
import traceback
from typing import Callable, Dict, List
from apidefs import api

class ClearWaitableEvent:
    def __init__(self, initially_set = False):
        self._condition = threading.Condition()
        self._flag = initially_set

    def is_set(self):
        with self._condition:
            return self._flag

    def set(self):
        with self._condition:
            self._flag = True
            self._condition.notify_all()

    def clear(self):
        with self._condition:
            self._flag = False
            self._condition.notify_all()

    def wait(self, timeout=None):
        with self._condition:
            return self._condition.wait_for(lambda: self._flag, timeout)

    def wait_clear(self, timeout=None):
        with self._condition:
            return self._condition.wait_for(lambda: not self._flag, timeout)
     
class Animation:
    def __init__(self, name:str):
        self.name = name
        self._running = ClearWaitableEvent()
    def run(self):
        pass
    def run_managed(self):
        AnimationManager.run(self)
    def can_run(self):
        return True
    def is_running(self):
        return self._running.is_set()
    def stop(self):
        pass



class AnimationManager:
    _current_anim: Animation = None
    _starting = ClearWaitableEvent()
    _running = ClearWaitableEvent()
    _animating_speech = ClearWaitableEvent()
    @classmethod
    def run(cls, animation:Animation):
        cls._starting.wait_clear()
        cls._starting.set()
        cls._running.set()
        def stop_and_run():
            cls.stop_current()
            cls._current_anim = animation
            animation.run()
            cls._starting.clear()
            animation._running.wait_clear()
            cls._running.clear()
        threading.Thread(target=stop_and_run, daemon=True).start()

    @classmethod
    def stop_current(cls):
        if cls._current_anim and cls._current_anim.is_running():
            cls._current_anim.stop()
            print("stopping current")
            cls._running.wait_clear()

    @classmethod
    def is_running(cls):
        return cls._running.is_set()

    @classmethod
    def animate_speech(cls, text:str):
        """Blocking until speech is done"""
        posture_filter = f"animations/{api.ALRobotPosture.getPosture()}/BodyTalk/Speaking"
        anims = [a for a in api.ALAnimationPlayer._getAnimations() if a.startswith(posture_filter)]
        done = threading.Event()
        def speak():
            api.ALTextToSpeech.say(text)
            done.set()
        threading.Thread(target=speak, daemon=True).start()
        while not done.is_set():
            if not cls.is_running():
                cls._animating_speech.set()
                api.ALAnimationPlayer.run(random.choice(anims))
                cls._animating_speech.clear()
                done.wait(.5)

class OnboardAnimation(Animation):
    def __init__(self, name, path):
        super().__init__(name)
        self.path = path
        self.remote_future:api.robot_client.RemoteFuture = None
    def run(self):
        self._running.set()
        def anim_done(fut):
            self.remote_future = None
            self._running.clear()
        self.remote_future = api.robot_client.call_async(api.ALAnimationPlayer.run, self.path).on_done(anim_done)
    def stop(self):
        try:
            if self.remote_future:
                self.remote_future.cancel()
        except:
            traceback.print_exc()

class CustomAnimation(Animation):
    def __init__(self, name:str, run_func:Callable[[threading.Event], None]):
        super().__init__(name)
        self._run_func = run_func
        self._stop_event = threading.Event()
    def run(self):
        self._stop_event.clear()
        self._running.set()
        def runit():
            self._run_func(self._stop_event)
            self._running.clear()
        threading.Thread(target=runit, daemon=True).start()
    def can_run(self):
        return True
    def stop(self):
        self._stop_event.set()



if __name__ == "__main__":
    api.robot_client.init("192.168.0.147")
    done = threading.Event()
    def speak():
        AnimationManager.animate_speech("For camera-based human posture recognition in Python, there are several mature computer vision frameworks that can run in real time using an ordinary RGB camera, without requiring specialized hardware or depth sensors.")
        done.set()
    threading.Thread(target=speak, daemon=True).start()
    anim = OnboardAnimation("wave", "animations/Stand/Gestures/Hey_1")
    anim.run_managed()
    done.wait()

    


