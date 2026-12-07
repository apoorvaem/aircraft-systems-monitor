# The test questions used to check the assistant. Each one has the manual page that should be found.
# A page of None means the manual has no answer, so the assistant should say it could not find one.
# Some of the questions use different words than the manual on purpose, to make the test harder.
QUESTIONS = [
    ("What should I do if the engine is overheating?", 1),
    ("The engine temperature went over 100, is that critical?", 1),
    ("How hot is too hot for the engine?", 1),
    ("What is the warning limit for the fuel level?", 2),
    ("Why does the fuel drop faster when the engine works harder?", 2),
    ("When should I plan to refuel?", 2),
    ("What happens to the fuel pump when electrical power is lost?", 3),
    ("What is the normal voltage of the electrical system?", 3),
    ("What should I fix first during a power failure?", 3),
    ("Why did the fuel pressure drop to zero?", 4),
    ("What is the normal fuel pressure in PSI?", 4),
    ("What should I check if the pressure is low but the voltage is fine?", 4),
    ("How many RPM raises a critical alert?", 5),
    ("Which scenario makes the engine speed go up?", 5),
    ("What does an invalid reading mean?", 6),
    ("How do I fix a sensor that keeps sending bad values?", 6),
    ("How do I bake a chocolate cake?", None),
    ("Who won the hockey game last night?", None),
    ("What is the capital of France?", None),
    ("How do I change the tires on a car?", None),
]
