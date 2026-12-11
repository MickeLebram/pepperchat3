from typing import Callable, Dict, List

from apidefs import api, rc
import traceback
import defs
import threading, time, json, os
from datetime import datetime
import motion
from pepper_text_speaker import PepperTextSpeaker
import pcm_utils
import subtitles
from chat.oaichat import OaiChat
from chat.query import Query
from chat.turn_taking import GroupTurnTaking
from chat.actions_instruction import ActionsInstruction
from chat.look_instruction import LookInstruction
import gui
from syslogger import syslogger
from config import config
import utils
from PIL import Image
import io
import animation_collection
from face_detection import facing_timeline
import chat.situation

def main():
    syslogger.debug("main")
    gui.show_init_dialog()
    robot = api.ALSystem.robotName()
    print("robot", robot)

    cleanups:List[Callable[[], None]] = [] # Called before exit
    IS_NAO = robot == "nao"
    IS_PEPPER = robot == "pepper"
    if IS_NAO:
        api.ALMemory.insertData("NaoSchool/Disabled", True)
        api.ALAutonomousLife.stopFocus()
        cleanups.append(lambda: api.ALMemory.insertData("NaoSchool/Disabled", False))

    pts = PepperTextSpeaker(subtitles.SubtitleServer())

    mute_mic_until = 0
    def mute_mic_a_while(dur):
        nonlocal mute_mic_until
        mute_mic_until = max(mute_mic_until, time.time() + dur)
    last_head_touch_time = 0
    def ontouch(data):
        nonlocal last_head_touch_time
        for sensor in data:
            bodypart, touched = sensor[:2]
            if touched and bodypart == "Head":
                # Several touch events can arrive for one touch
                if time.time() - last_head_touch_time > 2:
                    syslogger.info("Head touched, please be quiet")
                    #mute_mic_a_while(3)
                    oai.cancel_current()
                    pts.stop_talking()
                    oai.add_system_message(
                        "The user made a non verbal request for you to stop talking. "
                    )
                    chat.situation.QuietUntilNamed.set_enabled(True)
                last_head_touch_time = time.time()
    api.event.TouchChanged.subscribe(ontouch)

    logfile = os.path.join(defs.LOG_DIR, datetime.now().strftime("dialogue_%Y-%m-%d_%H%M%S.log"))
    syslogger.info(f"Logging to {logfile}")
    

    def log_query(query:Query):
        entry = {
            'time': datetime.fromtimestamp(query.start_time).isoformat(),
            'user': query.query_text.strip(),
            'response': query.response_text.strip(),
            'duration': round(query.duration, 2)
        }
        with open(logfile, 'a', encoding='utf-8') as f:
            json.dump(entry, f, ensure_ascii=False)
            f.write(',\n')

    def on_query_update(query:Query):
        #print(query)
        if query.query_text and not query.response_text:
            syslogger.info(f"USER: {query.query_text.strip()}")
        if query.done:
            syslogger.info(query)
            log_query(query)

    actions={anim.name:anim.run_managed for anim in animation_collection.get_robot_animations(robot)}
    actions["stop"] = lambda: motion.AnimationManager.stop_current() or True
    def perform_robot_action(action:str):
        if cbk := actions.get(action):
            return cbk()
        return False


    def get_head_cam_image() -> bytes:
        """Get jpeg bytes from an image captured with the head cam"""
        cam = api.ALVideoDevice.subscribeCamera("testcam", 0, 1, 11, 5)
        image_data = api.ALVideoDevice.getImageRemote(cam)
        width, height, pixels = image_data[0], image_data[1], image_data[6]
        api.ALVideoDevice.unsubscribe(cam)
        image = Image.frombytes("RGB", (width, height), pixels)
        file = defs.TMP_DIR / "head_cam_image.jpg"
        image.save(file)
        return open(file, "br").read()


    def run_face_detection():
        # Face detection mainly finds faces turned towards the camera, so it works as a facing detector.
        # It reports about 10 times per second while a face is visible, and once with no faces when it's lost
        name = "PepperchatFacing"
        api.ALFaceDetection.subscribe(name)
        cleanups.append(lambda: api.ALFaceDetection.unsubscribe(name))
        #api.event.FaceDetected.subscribe(lambda faces: situation.record_facing(bool(faces)))
        api.event.FaceDetected.subscribe(lambda faces: facing_timeline.record_facing(bool(faces)))
        chat.situation.PersonFacingRobot.set_provider(facing_timeline.get_facing_fraction)

    run_face_detection()

    oai = OaiChat(
        api_key=config.openai_api_key,
        conversation_prompt=config.get_prompt(),
        modules=[
            GroupTurnTaking(robot_name=robot.capitalize() if robot else "Pepper"),
            # ActionsInstruction(["wave", "shake your head", "dance", "play air guitar"], perform_robot_action),
            ActionsInstruction(list(actions.keys()), perform_robot_action),
            LookInstruction(get_head_cam_image),
        ],
    )
    oai.query_update_callbacks.append(on_query_update)
    oai.intermediate_response_text_callbacks.append(pts.push_text)
    oai.silero.threshold = .5

    def run_eye_feedback():
        # Color shows whether a face is detected (green) or not (blue).
        # Brightness shows whether the robot is listening (full) or not (dim)
        api.ALAutonomousBlinking.setEnabled(False) # Blinking would override the eye color
        def loop():
            prev_color = None
            prev_update = 0
            while True:
                try:
                    brightness = 1 if oai.is_listening() else .15
                    color = (0, brightness, 0) if facing_timeline.is_facing() else (0, 0, brightness)
                    # Refresh now and then, in case something else (e.g. an animation) changed the eyes
                    if color != prev_color or time.time() - prev_update > 1:
                        api.ALLeds.fadeRGB("FaceLeds", *color, .1)
                        prev_color = color
                        prev_update = time.time()
                except Exception:
                    traceback.print_exc()
                time.sleep(.1)
        threading.Thread(target=loop, daemon=True).start()

        def cleanup():
            api.ALAutonomousBlinking.setEnabled(True)
        cleanups.append(cleanup)
    run_eye_feedback()
    def muter():
        was_speaking = False
        while True:
            speaking = pts.speaking
            if was_speaking and not speaking:
                chat.situation.TimeSinceRobotSpeechEnd.speech_ended()
            was_speaking = speaking
            if oai.state == oai.STATE_RECEIVING_RESPONSE or pts.speaking:
                mute_mic_a_while(.2)
            oai.set_listening(time.time() > mute_mic_until)
            time.sleep(.1)
    threading.Thread(target=muter, daemon=True).start()
    pcm_utils.listen_on_local_mic(24000,[oai.push_pcm16_frames])

    try:
        gui.run(oai)
    finally:
        for cleanup in cleanups:
            cleanup()

if __name__ == "__main__":
    main()
