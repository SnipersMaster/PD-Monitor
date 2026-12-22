"""The first extraction profiles. They are general ones, tried only on invented sample photos.
Each machine model and log form in real use needs its own, tested against labelled photos."""

DATE = r"([0-9]{4}\s?[-/.]\s?[0-9]{1,2}\s?[-/.]\s?[0-9]{1,2}|[0-9]{1,2}\s?[-/.]\s?[0-9]{1,2}\s?[-/.]\s?[0-9]{4})"
LOOK = {"clear": ["clear", "صاف", "صافٍ"], "cloudy": ["cloudy", "عكر"]}

PROFILES = [
    ("General cycler summary", "apd_machine", {
        "patterns": {"apd_date": [DATE]},
        "labels": {
            "apd_start": ["Start", "Start time", "وقت البدء"],
            "apd_end": ["End", "End time", "وقت الانتهاء"],
            "apd_duration": ["Treatment time", "Duration", "Total time"],
            "apd_cycles": ["Cycles", "Number of cycles", "عدد الدورات"],
            "apd_initial_drain": ["Initial drain", "I-Drain"],
            "apd_uf_total": ["Total UF", "UF total", "Total ultrafiltration"],
            "apd_last_fill": ["Last fill", "Last fill volume"],
            "apd_alarms": ["Alarms", "Alarm"],
        },
    }),
    ("General CAPD daily log", "capd_log", {
        "patterns": {"capd_date": [DATE]},
        "table": {
            "row": ["Exchange", "No", "التبديل"],
            "columns": {
                "capd_fill_time": ["Fill time", "وقت التعبئة"],
                "capd_drain_time": ["Drain time", "وقت التصريف"],
                "capd_concentration": ["Strength", "Concentration", "التركيز"],
                "capd_fill_volume": ["Fill (mL)", "Fill volume", "حجم التعبئة"],
                "capd_drain_volume": ["Drain (mL)", "Drain volume", "حجم التصريف"],
                "capd_uf": ["UF (mL)", "UF", "الترشيح"],
                "capd_appearance": ["Notes", "Fluid", "ملاحظات"],
            },
        },
        "words": {"capd_appearance": LOOK},
    }),
    # Bag fields are named without "apd_" or "capd_": the submission decides which.
    ("General bag label", "bag_label", {
        "patterns": {
            "concentration": [r"([0-9][.,][0-9]{1,2})\s?%"],
            "bag_volume": [r"\b([0-9]{4})\s?ml\b"],
            "bag_expiry": [r"exp\D{0,12}" + DATE],
            "concentration_form": [r"\b(anhydrous|monohydrate)\b"],
        },
        "words": {"concentration_form": {"anhydrous": ["anhydrous"], "monohydrate": ["monohydrate"]}},
    }),
    ("General blood pressure monitor", "blood_pressure", {
        "patterns": {"measured_on": [DATE], "measured_at": [r"\b([0-9]{1,2}:[0-9]{2})\b"]},
        "labels": {
            "bp_systolic": ["SYS", "Systolic", "SYS mmHg"],
            "bp_diastolic": ["DIA", "Diastolic", "DIA mmHg"],
            "pulse_rate": ["PULSE", "PUL", "Pulse /min", "Heart rate"],
        },
    }),
    ("General scale", "weight", {"largest": "body_weight"}),
    ("General thermometer", "temperature", {"largest": "body_temperature"}),
]
