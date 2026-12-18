from typing import List
from motion import Animation, OnboardAnimation

_common_onboard = {
    "wave" : "animations/Stand/Gestures/Hey_1",
    "shake your head" : "animations/Stand/Reactions/ShakeBody_1",
    "play air guitar" : "animations/Stand/Waiting/AirGuitar_1",
}

def get_robot_animations(robot_name:str)->List[Animation]:
    if not robot_name:
        return []
    ret = [OnboardAnimation(name, path) for name, path in _common_onboard.items()]
    if robot_name.lower() == "pepper":
        import pepper_custom_animation
        ret.extend(pepper_custom_animation.animations)
    elif robot_name.lower() == "nao":
        import nao_custom_animation
        ret.extend(nao_custom_animation.animations)
    return ret
    