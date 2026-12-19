"""
Voice-Controlled AI Assistant for Smart Devices
------------------------------------------------
Pipeline: Wake word -> Speech-to-Text -> Intent Parser -> Device Control -> Text-to-Speech

Run:
    python main.py            # voice mode (microphone)
    python main.py --text     # type commands instead of speaking (no mic needed)
    python main.py --mqtt     # also publish commands to an MQTT broker (ESP32 etc.)

Supports English + Hindi (Hinglish) commands, e.g.
    "turn on the bedroom light"
    "fan band kar do"
    "turn off all lights"
    "status"
"""

import re
import sys
import json
import datetime

# ---- Optional libraries (the program still runs without them) ----
try:
    import speech_recognition as sr
except ImportError:
    sr = None
try:
    import pyttsx3
except ImportError:
    pyttsx3 = None
try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

WAKE_WORD = "hey assistant"
MQTT_BROKER = "localhost"
MQTT_PORT = 1883

# ---------------------------------------------------------------
# 1. Device registry (simulated smart home)
# ---------------------------------------------------------------
DEVICES = {
    ("bedroom", "light"): "off",
    ("bedroom", "fan"): "off",
    ("kitchen", "light"): "off",
    ("hall", "light"): "off",
    ("hall", "tv"): "off",
    ("hall", "ac"): "off",
}

DEVICE_WORDS = {
    "light": ["light", "lights", "lamp", "bulb", "batti", "roshni"],
    "fan": ["fan", "pankha"],
    "tv": ["tv", "television"],
    "ac": ["ac", "air conditioner", "cooler"],
}
ROOM_WORDS = {
    "bedroom": ["bedroom", "bed room", "room", "kamre", "kamra"],
    "kitchen": ["kitchen", "rasoi"],
    "hall": ["hall", "living room", "drawing room"],
}
ON_WORDS = ["turn on", "switch on", " on", "start", "chalu", "chala", "on kar", "on karo"]
OFF_WORDS = ["turn off", "switch off", " off", "stop", "band", "bandh", "off kar", "off karo", "bujha"]
ALL_WORDS = ["all", "every", "sab", "saare", "sare"]
STATUS_WORDS = ["status", "state", "kya chal", "which devices", "what is on"]


# ---------------------------------------------------------------
# 2. Intent understanding (rule-based NLU)
# ---------------------------------------------------------------
def _find_key(text, table):
    for key, words in table.items():
        for w in words:
            if re.search(r"\b" + re.escape(w.strip()) + r"\b", text):
                return key
    return None


def parse_intent(text):
    """Convert raw text into {action, device, room, all}."""
    t = " " + text.lower().strip() + " "

    if any(w in t for w in STATUS_WORDS):
        return {"action": "status"}

    if any(w in t for w in [" time ", "samay", "kitne baje"]):
        return {"action": "time"}

    action = None
    # check OFF first so "turn off" is not confused with " on"
    if any(w in t for w in OFF_WORDS):
        action = "off"
    elif any(w in t for w in ON_WORDS):
        action = "on"

    device = _find_key(t, DEVICE_WORDS)
    room = _find_key(t, ROOM_WORDS)
    apply_all = any(re.search(r"\b" + w + r"\b", t) for w in ALL_WORDS)

    if action and device:
        return {"action": action, "device": device, "room": room, "all": apply_all}
    return {"action": "unknown"}


# ---------------------------------------------------------------
# 3. Device control
# ---------------------------------------------------------------
mqtt_client = None


def publish(room, device, state):
    if mqtt_client:
        topic = f"home/{room}/{device}"
        mqtt_client.publish(topic, state.upper())


def control(intent):
    action = intent["action"]

    if action == "status":
        on = [f"{r} {d}" for (r, d), s in DEVICES.items() if s == "on"]
        return "Currently on: " + ", ".join(on) if on else "Everything is off."

    if action == "time":
        return "The time is " + datetime.datetime.now().strftime("%I:%M %p")

    if action == "unknown":
        return "Sorry, I did not understand that command."

    device, room, state = intent["device"], intent["room"], intent["action"]
    targets = [
        (r, d) for (r, d) in DEVICES
        if d == device and (intent["all"] or room is None or r == room)
    ]
    # single-target default: if no room said and several exist, apply to all
    if not targets:
        return f"I could not find a {device}" + (f" in the {room}." if room else ".")

    for r, d in targets:
        DEVICES[(r, d)] = state
        publish(r, d, state)

    if len(targets) == 1:
        r, d = targets[0]
        return f"Okay, {r} {d} is now {state}."
    return f"Okay, {len(targets)} {device}s are now {state}."


# ---------------------------------------------------------------
# 4. Speech I/O
# ---------------------------------------------------------------
engine = None


def speak(text):
    print("Assistant:", text)
    global engine
    if pyttsx3 is None:
        return
    try:
        if engine is None:
            engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
    except Exception:
        pass  # TTS is optional


def listen(recognizer, mic, timeout=6):
    with mic as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.3)
        try:
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=6)
        except sr.WaitTimeoutError:
            return ""
    try:
        # en-IN understands Indian English and common Hindi words
        return recognizer.recognize_google(audio, language="en-IN").lower()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError:
        print("[!] Speech service unreachable (check internet).")
        return ""


# ---------------------------------------------------------------
# 5. Main loop
# ---------------------------------------------------------------
def handle(command):
    intent = parse_intent(command)
    print("Intent:", json.dumps(intent))
    speak(control(intent))


def run_text_mode():
    print("Text mode. Type commands, or 'quit' to exit.")
    while True:
        cmd = input("You: ").strip()
        if cmd.lower() in ("quit", "exit"):
            break
        if cmd:
            handle(cmd)


def run_voice_mode():
    if sr is None:
        print("SpeechRecognition not installed. Run: pip install -r requirements.txt")
        print("Falling back to text mode.\n")
        return run_text_mode()
    try:
        recognizer = sr.Recognizer()
        mic = sr.Microphone()
    except Exception as e:
        print(f"Microphone not available ({e}). Falling back to text mode.\n")
        return run_text_mode()

    speak("Assistant ready. Say 'hey assistant' to wake me up.")
    while True:
        heard = listen(recognizer, mic)
        if not heard:
            continue
        print("Heard:", heard)
        if WAKE_WORD in heard:
            # command may follow the wake word in the same sentence
            command = heard.split(WAKE_WORD, 1)[1].strip()
            if not command:
                speak("Yes?")
                command = listen(recognizer, mic)
            if command:
                if any(w in command for w in ("goodbye", "exit", "quit")):
                    speak("Goodbye!")
                    break
                handle(command)


if __name__ == "__main__":
    if "--mqtt" in sys.argv:
        if mqtt is None:
            print("paho-mqtt not installed; continuing without MQTT.")
        else:
            try:
                mqtt_client = mqtt.Client()
                mqtt_client.connect(MQTT_BROKER, MQTT_PORT)
                mqtt_client.loop_start()
                print("Connected to MQTT broker.")
            except Exception as e:
                print(f"MQTT connection failed ({e}); continuing in simulation mode.")
                mqtt_client = None

    if "--text" in sys.argv:
        run_text_mode()
    else:
        run_voice_mode()
