import random
import threading
import time
import traceback
from typing import Callable, Dict, List
from apidefs import api
from syslogger import syslogger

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
    def run_blocking(self):
        pass
    def run_managed(self):
        if self.can_run():
            AnimationManager.run_animation(self)
            return True
        return False
    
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
    _speech_animations_by_posture:Dict[str,List[str]] = {}
    @classmethod
    def run_animation(cls, animation:Animation):
        if not api.robot_client.robot_connected():
            return
        cls._starting.wait_clear()
        cls._starting.set()
        def doit():
            cls.stop_current(True)
            cls._animating_speech.wait_clear()
            cls._current_anim = animation
            cls._running.set()
            cls._starting.clear()
            animation.run_blocking()
            cls._running.clear()
        threading.Thread(target=doit, daemon=True).start()

    @classmethod
    def stop_current(cls, wait=False):
        if cls._current_anim:
            cls._current_anim.stop()
            print("stopping current")
            if wait:
                cls._running.wait_clear()

    @classmethod
    def is_running(cls):
        return cls._running.is_set()

    @classmethod
    def animate_speech(cls, text:str):
        """
        Safer alternative to ALAnimatedSpeech.say(), which gestures can clash with custom animations
            Uses body language when no other animation is running
            Blocking until speech is done, just as ALAnimatedSpeech.say() does
        """
        if not api.robot_client.robot_connected():
            return
        api.ALTextToSpeech.stopAll()
        cls._animating_speech.wait_clear()
        speech_done = threading.Event()
        anim_fut:api.robot_client.RemoteFuture = None
        def animate_while_speaking():
            nonlocal anim_fut
            posture = api.ALRobotPosture.getPosture()
            if posture.startswith("Stand"):
                posture="Stand"
            posture_filter = f"animations/{posture}/BodyTalk/Speaking"
            anims = [a for a in api.ALAnimationPlayer._getAnimations() if a.startswith(posture_filter)]
            if not anims:
                syslogger.info(f"No speech animations found for posture:{posture}")
                return
            while not speech_done.is_set():
                if not cls.is_running():
                    cls._animating_speech.set()
                    anim = random.choice(anims)
                    anim_fut = api.robot_client.call_async(api.ALAnimationPlayer.run, anim)
                    anim_fut.wait()
                    cls._animating_speech.clear()
                speech_done.wait(.5)
        threading.Thread(target=animate_while_speaking, daemon=True).start()
        try:
            api.ALTextToSpeech.say(text)
        except Exception as e:
            # An exception is raised if ALTextToSpeech.stopAll() is called during speech
            if str(e) != "Future canceled.":
                traceback.print_exc()
        speech_done.set()
        if anim_fut:
            anim_fut.cancel()
        cls._animating_speech.clear()

class OnboardAnimation(Animation):
    def __init__(self, name, path):
        super().__init__(name)
        self.path = path
        self.remote_future:api.robot_client.RemoteFuture = None
    def run_blocking(self):
        self.stop()
        self._running.wait_clear()
        self._running.set()
        self.remote_future = api.robot_client.call_async(api.ALAnimationPlayer.run, self.path)
        self.remote_future.wait()
        self._running.clear()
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
        self._evt_cancel = threading.Event()
    def run_blocking(self):
        self.stop()
        self._running.wait_clear()
        self._running.set()
        self._evt_cancel.clear()
        self._run_func(self._evt_cancel)
        self._running.clear()
    def can_run(self):
        return True
    def stop(self):
        self._evt_cancel.set()



if __name__ == "__main__":
    api.robot_client.init("192.168.0.147")
    done = threading.Event()
    def speak():
        AnimationManager.animate_speech("bla bla bla, " * 20)
        done.set()
    threading.Thread(target=speak, daemon=True).start()
    input("sdf")
    api.ALTextToSpeech.stopAll()
    input("sddfh")


    


