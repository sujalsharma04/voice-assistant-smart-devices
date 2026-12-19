# Voice-Controlled AI Assistant for Smart Devices

## 1. Abstract
This project implements a voice-controlled assistant that lets a user operate smart home devices (lights, fans, TV, AC) using natural spoken commands in English and Hindi (Hinglish). The system listens for a wake word, converts speech to text, extracts the user's intent with a rule-based NLU module, controls the target device (simulated, or real via MQTT), and replies with spoken feedback.

## 2. Objectives
- Provide hands-free control of household devices.
- Support English and Hindi commands.
- Give audio feedback for every action.
- Keep the design modular so real hardware (ESP32 relays) can be attached via MQTT.

## 3. System Architecture
```
Microphone -> Wake Word ("hey assistant") -> Speech-to-Text -> Intent Parser
                                                                  |
                      Text-to-Speech <- Response <- Device Controller -> MQTT -> ESP32 / Relay
```

| Module | Technology | Role |
|---|---|---|
| Wake word | String match on recognised text | Activates assistant |
| Speech-to-Text | SpeechRecognition (Google API, en-IN) | Audio to text |
| Intent parser | Python regex / keyword rules | Extracts action, device, room |
| Device controller | Python state dictionary + paho-mqtt | Updates state, publishes `home/<room>/<device>` |
| Text-to-Speech | pyttsx3 (offline) | Spoken reply |

## 4. Working
1. The assistant continuously listens for the wake word.
2. The command is transcribed, e.g. "turn on the bedroom light".
3. The parser produces `{"action": "on", "device": "light", "room": "bedroom"}`.
4. The controller updates the device state and, if enabled, publishes `ON` to the MQTT topic `home/bedroom/light`.
5. The assistant confirms: "Okay, bedroom light is now on."

Supported commands: on/off for any device, room-specific or "all" devices, status query, current time, Hindi words (chalu, band, batti, pankha, sab).

## 5. How to Run
```
pip install -r requirements.txt
python main.py --text     # no microphone needed
python main.py            # voice mode
python main.py --mqtt     # publish to MQTT broker (e.g. Mosquitto)
```

## 6. Sample Test Results
| Input | Parsed Intent | Output |
|---|---|---|
| turn on the bedroom light | on / light / bedroom | Okay, bedroom light is now on. |
| fan band kar do | off / fan | Okay, bedroom fan is now off. |
| turn on all lights | on / light / all | Okay, 3 lights are now on. |
| hall ka tv chalu karo | on / tv / hall | Okay, hall tv is now on. |
| status | status | Currently on: hall tv |
| blah blah | unknown | Sorry, I did not understand that command. |

## 7. Hardware Extension (optional)
An ESP32 subscribed to `home/#` over Wi-Fi can switch a relay module when it receives `ON`/`OFF`, allowing real appliances to be controlled.

## 8. Limitations
- Online speech recognition needs internet (can be replaced by offline Whisper/Vosk).
- Rule-based parsing handles fixed phrasing; an LLM or Rasa NLU can improve flexibility.
- Wake word is detected from transcribed text, not a dedicated engine like Porcupine.

## 9. Future Scope
- Offline recognition using Whisper.
- Dedicated wake-word engine.
- Scheduling/routines and a web dashboard.
- More regional languages (Marathi).
- Speaker verification for security.

## 10. Conclusion
The project demonstrates an end-to-end voice interface for smart devices that is modular, bilingual, and extensible to real hardware.
